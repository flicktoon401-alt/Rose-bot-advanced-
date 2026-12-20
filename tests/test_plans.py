from datetime import timedelta
from unittest.mock import AsyncMock
import pytest
from pydantic import ValidationError
from fastapi import HTTPException
from api.auth import User
from api.routes import pro
from bot import db, config, billing, plans


def product(**changes):
    return plans.Plan.model_validate(
        {
            **plans.LEGACY.model_dump(),
            "state": "active",
            "prices": {
                "stars": 35,
                "razorpay": 1000,
                "binance": 100,
                "nowpayments": 130,
            },
            "days": 9,
            **changes,
        }
    )


@pytest.mark.parametrize(
    "changes",
    [
        dict(days=0),
        dict(history_days=366),
        dict(name=" "),
        dict(prices={}),
        dict(prices={"stars": 1.2}),
        dict(prices={"stars": True}),
        dict(prices={"binance": 99}),
        dict(prices={"nowpayments": -100}),
        dict(prices={"other": 5}),
        dict(state="invalid"),
    ],
)
def test_invalid_plan(changes):
    with pytest.raises(ValidationError):
        product(**changes)


def test_rates_and_archive(monkeypatch):
    monkeypatch.setattr(
        billing,
        "configured",
        lambda: dict(stars=True, razorpay=True, binance=True, nowpayments=False),
    )
    assert product().offers(True) == dict(stars=(35, "XTR"))
    assert product().offers(False) == dict(
        razorpay=(1000, "INR"), binance=(100, "USDT")
    )
    assert product(state="draft").offers(True) == {}
    assert product(state="archived").offers(False) == {}
    with pytest.raises(ValidationError):
        plans.Catalog(plans=[product(), product()], revision="x")


def test_paid_snapshot_expiration_and_stacking():
    now = db.now()
    old = dict(paid_at=(now - timedelta(days=31)).isoformat(), checkout={})
    new = dict(
        paid_at=(now - timedelta(days=3)).isoformat(),
        checkout={"terms": product(groups=False).terms()},
    )
    terms, end = plans.entitlement([old, new], now)
    assert not terms.groups and end == now + timedelta(days=8)
    assert plans.entitlement([new], now)[1] == now + timedelta(days=6)
    assert plans.entitlement([old], now) is None
    assert plans.entitlement([old, new], end) is None


@pytest.mark.asyncio
async def test_checkout_uses_current_authoritative_terms(monkeypatch):
    user = User(9, "Ana", "sid", mini=True)
    monkeypatch.setattr(config, "OWNER", 99)
    catalog = plans.Catalog(plans=[product()], revision="v3")
    monkeypatch.setattr(plans, "current", AsyncMock(return_value=catalog))
    monkeypatch.setattr(plans, "entitlement_for", AsyncMock(return_value=None))
    row = dict(
        id=db.uid(),
        state="pending",
        provider="stars",
        amount=35,
        currency="XTR",
        created_at=db.now().isoformat(),
        expires_at=(db.now() + timedelta(minutes=15)).isoformat(),
        checkout=dict(terms=product().terms(), invoice="invoice"),
    )
    monkeypatch.setattr(billing, "create", AsyncMock(return_value=row))
    args = dict(
        provider="stars", amount=35, currency="XTR", revision="v3", plan_id=plans.BASE
    )
    for patch in [
        dict(revision="v2"),
        dict(plan_id="no"),
        dict(amount=2),
        dict(provider="razorpay"),
    ]:
        with pytest.raises(HTTPException) as err:
            await pro.purchase(pro.Purchase(**{**args, **patch}), user)
        assert err.value.status_code == 409
    billing.create.assert_not_awaited()
    order = await pro.purchase(pro.Purchase(**args), user)
    assert order["terms"]["days"] == 9 and order["checkout"] == dict(invoice="invoice")
    billing.create.assert_awaited_once_with(9, "stars", (35, "XTR"), product().terms())


@pytest.mark.asyncio
async def test_feature_enforcement(monkeypatch):
    user = User(8, "Admin", "sid")
    monkeypatch.setattr(config, "OWNER", 99)
    terms = product(groups=False, csv=False, history_days=14)
    monkeypatch.setattr(
        plans,
        "entitlement_for",
        AsyncMock(return_value=(terms, db.now() + timedelta(days=1))),
    )
    monkeypatch.setattr(db, "all_rows", AsyncMock(return_value=[]))
    assert len(await pro.activity(14, user)) == 14
    with pytest.raises(HTTPException):
        await pro.activity(15, user)
    with pytest.raises(HTTPException):
        await pro.activity(7, user, True)
    with pytest.raises(HTTPException):
        await pro.insights(-1, user)
    terms.csv = True
    assert (await pro.activity(14, user, True)).body.startswith(b"day,messages,xp")


@pytest.mark.asyncio
async def test_invoice_reuse_must_match_terms(monkeypatch):
    previous = product().terms()
    order = dict(
        id=db.uid(),
        checkout=dict(terms=previous),
        amount=35,
        currency="XTR",
        state="pending",
        expires_at=(db.now() + timedelta(minutes=10)).isoformat(),
    )
    monkeypatch.setattr(db, "get", AsyncMock(return_value=[order]))
    monkeypatch.setattr(db, "put", AsyncMock(return_value=order))
    monkeypatch.setattr(db, "patch", AsyncMock(return_value=[order]))
    monkeypatch.setattr(
        billing, "initiate", AsyncMock(return_value=("x", {"invoice": "new"}))
    )
    assert await billing.create(2, "stars", (35, "XTR"), previous) == order
    db.put.assert_not_awaited()
    changed = product(days=15).terms()
    await billing.create(2, "stars", (35, "XTR"), changed)
    assert db.patch.await_args.args[1]["checkout"]["terms"]["days"] == 15


@pytest.mark.asyncio
async def test_active_catalog_visible_to_owners_and_unconfigured_channels(monkeypatch):
    from bot import premium

    catalog = plans.Catalog(revision="r", plans=[product(prices={"stars": 25})])
    monkeypatch.setattr(plans, "current", AsyncMock(return_value=catalog))
    monkeypatch.setattr(premium, "read", AsyncMock(return_value=("x", {"ai"})))
    monkeypatch.setattr(
        pro, "access", AsyncMock(return_value=(False, None, plans.LEGACY))
    )
    data = await pro.summary(User(1, "Ana", "x"))
    assert data["active"] and not data["ready"] and data["plans"] == []
    data = await pro.summary(User(1, "Ana", "x", mini=True))
    assert data["plans"][0]["listed"] == {"stars": (25, "XTR")}
    assert data["premium_tools"] == ["AI moderation settings"]


@pytest.mark.asyncio
async def test_no_stars_web_store_and_order_validation(monkeypatch):
    from bot import premium

    plan = product(prices={"razorpay": 19900, "binance": 240})
    private = product(id=db.uid(), state="draft", name="Internal")
    catalog = plans.Catalog(revision="v1", plans=[plan, private])
    monkeypatch.setattr(plans, "current", AsyncMock(return_value=catalog))
    monkeypatch.setattr(premium, "read", AsyncMock(return_value=("x", {"ai"})))
    monkeypatch.setattr(plans, "orders_available", AsyncMock(return_value=True))
    monkeypatch.setattr(
        billing,
        "configured",
        lambda: dict(razorpay=True, binance=True, stars=True, nowpayments=False),
    )
    shop = await pro.web_store()
    assert set(shop) == {"plans", "ready", "revision", "premium_tools"}
    assert len(shop["plans"]) == 1
    assert shop["plans"][0]["offers"] == dict(
        razorpay=(19900, "INR"), binance=(240, "USDT")
    )
    mini_shop = await pro.offers_for(True, True)
    assert mini_shop == shop
    monkeypatch.setattr(pro, "access", AsyncMock(return_value=(True, None, None)))
    buyer = User(5, "Mina", "x")
    for provider, (amount, currency) in shop["plans"][0]["offers"].items():
        order = dict(
            id=db.uid(),
            provider=provider,
            amount=amount,
            currency=currency,
            state="pending",
            created_at=db.now().isoformat(),
            expires_at=(db.now() + timedelta(minutes=15)).isoformat(),
            checkout={"terms": plan.terms()},
        )
        monkeypatch.setattr(billing, "create", AsyncMock(return_value=order))
        payload = pro.Purchase(
            plan_id=plan.id,
            revision="v1",
            provider=provider,
            amount=amount,
            currency=currency,
        )
        for signed in (buyer, User(5, "Mina", "x", mini=True)):
            billing.create.reset_mock()
            assert (await pro.purchase(payload, signed))["amount"] == amount
            billing.create.assert_awaited_once_with(
                5, provider, (amount, currency), plan.terms()
            )
        monkeypatch.setattr(db, "one", AsyncMock(return_value=order))
        monkeypatch.setattr(billing, "sync", AsyncMock(return_value=order))
        assert (await pro.status(order["id"], signed))["state"] == "pending"
        db.one.assert_awaited_once_with("yuki_orders", id=order["id"], user_id=5)
        monkeypatch.setattr(db, "get", AsyncMock(return_value=[order]))
        assert (await pro.summary(signed))["orders"][0]["id"] == order["id"]
        assert provider in db.get.await_args.kwargs["provider"]
        assert db.get.await_args.kwargs["user_id"] == "eq.5"
    monkeypatch.setattr(
        billing, "configured", lambda: dict(razorpay=True, binance=False)
    )
    entry = (await pro.web_store())["plans"][0]
    assert "binance" in entry["listed"] and set(entry["offers"]) == {"razorpay"}
    assert (await pro.offers_for(True, True))["plans"][0] == entry


@pytest.mark.asyncio
async def test_mini_gateway_boundaries(monkeypatch):
    plan = product(prices={"razorpay": 49900, "binance": 500, "nowpayments": 500})
    catalog = plans.Catalog(revision="v2", plans=[plan])
    monkeypatch.setattr(plans, "current", AsyncMock(return_value=catalog))
    monkeypatch.setattr(
        billing,
        "configured",
        lambda: dict(razorpay=True, binance=True, nowpayments=True),
    )
    monkeypatch.setattr(billing, "create", AsyncMock())
    assert plan.offers(True) == {"razorpay": (49900, "INR"), "binance": (500, "USDT")}
    assert "nowpayments" in plan.offers(False)
    user = User(5, "Mina", "x", mini=True)
    for provider, amount, currency in [
        ("nowpayments", 500, "USD"),
        ("stars", 75, "XTR"),
        ("binance", 1, "USDT"),
        ("razorpay", 49900, "USD"),
    ]:
        payload = pro.Purchase(
            plan_id=plan.id,
            revision="v2",
            provider=provider,
            amount=amount,
            currency=currency,
        )
        with pytest.raises(HTTPException) as err:
            await pro.purchase(payload, user)
        assert err.value.status_code == 409
    billing.create.assert_not_awaited()
    monkeypatch.setattr(billing, "sync", AsyncMock())
    for row in (None, {"provider": "nowpayments"}):
        monkeypatch.setattr(db, "one", AsyncMock(return_value=row))
        with pytest.raises(HTTPException) as err:
            await pro.status(db.uid(), user)
        assert err.value.status_code == 404
    billing.sync.assert_not_awaited()


def test_relay_validation(monkeypatch):
    monkeypatch.setenv(
        "BINANCE_API_BASE", "https://merchant.example/sapi/v1/pay/transactions/"
    )
    assert billing.relay_origin() == "https://merchant.example"
    for raw in [
        "http://merchant.example",
        "https://a:b@merchant.example",
        "https://merchant.example/api/relay",
        "https://merchant.example?wrong=value",
    ]:
        monkeypatch.setenv("BINANCE_API_BASE", raw)
        assert not billing.relay_origin()
        assert "BINANCE_API_BASE" in str(billing.setup_issues()["binance"])
