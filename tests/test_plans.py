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
    assert data["active"] and data["plans"][0]["name"] == "Yuki Pro"
    assert not data["ready"] and data["plans"][0]["offers"] == {}
    data = await pro.summary(User(1, "Ana", "x", mini=True))
    assert data["plans"][0]["listed"] == {"stars": (25, "XTR")}
    assert data["premium_tools"] == ["AI moderation settings"]
