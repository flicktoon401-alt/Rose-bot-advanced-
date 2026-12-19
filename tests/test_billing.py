import hmac
import secrets
from types import SimpleNamespace
from datetime import timedelta
from unittest.mock import AsyncMock

import httpx
import pytest
from fastapi import HTTPException

from api.auth import User, owner
from api.routes import pro
from bot import db, billing, config


def row(provider="stars", amount=75, currency="XTR"):
    return dict(
        id=db.uid(),
        provider=provider,
        ref="p1",
        state="pending",
        user_id=51,
        amount=amount,
        currency=currency,
        created_at=db.now().isoformat(),
        expires_at=(db.now() + timedelta(minutes=15)).isoformat(),
        checkout={},
    )


def test_prices(monkeypatch):
    for key in ("PRO_STARS", "PRO_INR_PAISE", "PRO_USD_CENTS"):
        monkeypatch.delenv(key, raising=False)
    assert billing.prices(True) == billing.prices(False) == {}
    for key, value in dict(
        PRO_STARS="75",
        PRO_INR_PAISE="9900",
        PRO_USD_CENTS="150",
        RAZORPAY_KEY_ID="a",
        RAZORPAY_KEY_SECRET="b",
        BINANCE_API_BASE="https://example.org",
        BINANCE_API_KEY="a",
        BINANCE_API_SECRET="b",
        BINANCE_PAY_ID="123",
        NOWPAYMENTS_API_KEY="a",
    ).items():
        monkeypatch.setenv(key, value)
    assert billing.prices(True) == {"stars": (75, "XTR")}
    assert billing.prices(False) == {
        "razorpay": (9900, "INR"),
        "binance": (150, "USDT"),
        "nowpayments": (150, "USD"),
    }


@pytest.mark.asyncio
async def test_razorpay(monkeypatch):
    order = row("razorpay", 9900, "INR")
    payment = dict(
        amount=9900,
        method="upi",
        currency="INR",
        captured=True,
        status="captured",
        id="payment",
    )
    call = AsyncMock(
        return_value={"id": "qr_1", "image_url": "https://example.org/image"}
    )
    monkeypatch.setattr(billing, "gateway", call)
    monkeypatch.setattr(billing, "settle", AsyncMock())
    ref, checkout = await billing.initiate(order)
    assert ref == "qr_1" and checkout["image"].startswith("https://")
    assert call.await_args.kwargs["data"]["fixed_amount"] is True
    for diff in [
        dict(amount=990),
        dict(status="authorized"),
        dict(currency="USD"),
        dict(amount_refunded=1),
        dict(captured=False),
    ]:
        call.return_value = {"items": [{**payment, **diff}]}
        await billing.check(order)
    billing.settle.assert_not_awaited()
    call.return_value = {"items": [payment]}
    await billing.check(order)
    assert call.await_args.args == ("razorpay", "GET", "/p1/payments")
    billing.settle.assert_awaited_once_with(order, "payment")


@pytest.mark.asyncio
async def test_relay(monkeypatch):
    order = row("binance", 150, "USDT")
    secret = secrets.token_hex()
    monkeypatch.setenv("BINANCE_API_BASE", "https://relay.example.org/")
    monkeypatch.setenv("BINANCE_API_KEY", "test")
    monkeypatch.setenv("BINANCE_API_SECRET", secret)
    monkeypatch.setenv("BINANCE_PAY_ID", "12")
    monkeypatch.setattr(db, "rpc", AsyncMock(return_value="1.492345"))
    monkeypatch.setattr(billing, "settle", AsyncMock())
    tx = dict(
        transactionId="receipt",
        orderType="C2C",
        amount="1.49234500",
        currency="USDT",
        transactionTime=int(db.now().timestamp() * 1000) + 1,
    )
    result = []

    def transport(req):
        assert req.url.path == "/sapi/v1/pay/transactions"
        query, signature = req.url.query.split(b"&signature=")
        assert hmac.digest(secret.encode(), query, "sha256").hex() == signature.decode()
        assert req.headers["X-MBX-APIKEY"] == "test"
        assert secret not in str(req.url)
        return httpx.Response(200, json={"code": "000000", "data": result})

    async with httpx.AsyncClient(transport=httpx.MockTransport(transport)) as client:
        monkeypatch.setattr(db, "client", client)
        ref, order["checkout"] = await billing.initiate(order)
        assert ref == order["id"]
        result.extend(
            [
                {**tx, **diff}
                for diff in [
                    dict(transactionTime=1),
                    dict(amount="-1.492345"),
                    dict(amount="1.49"),
                    dict(currency="BTC"),
                    dict(status="FAILED"),
                ]
            ]
        )
        await billing.check(order)
        billing.settle.assert_not_awaited()
        result.append(tx)
        await billing.check(order)
        billing.settle.assert_awaited_once_with(order, "receipt")


@pytest.mark.asyncio
async def test_nowpayments(monkeypatch):
    order = row("nowpayments", 150, "USD")
    order["checkout"] = {"coin": "usdttrc20", "amount": "1.58"}
    payment = dict(
        payment_id="p1",
        order_id=order["id"],
        payment_status="finished",
        price_currency="usd",
        price_amount="1.50",
        pay_currency="usdttrc20",
        actually_paid="1.58",
    )
    call = AsyncMock()
    monkeypatch.setattr(billing, "gateway", call)
    monkeypatch.setattr(billing, "settle", AsyncMock())
    for diff in [
        dict(payment_status="partially_paid"),
        dict(order_id=db.uid()),
        dict(price_amount="1.48"),
        dict(actually_paid="1.50"),
        dict(pay_currency="eth"),
    ]:
        call.return_value = {**payment, **diff}
        await billing.check(order)
    billing.settle.assert_not_awaited()
    call.return_value = payment
    await billing.check(order)
    billing.settle.assert_awaited_once_with(order, "p1")


@pytest.mark.asyncio
async def test_stars(monkeypatch):
    order = row()
    monkeypatch.setattr(db, "one", AsyncMock(return_value=order))
    monkeypatch.setattr(billing, "settle", AsyncMock(return_value=True))
    monkeypatch.setattr(db, "request", AsyncMock(return_value=[order]))
    payment = SimpleNamespace(
        id="pre-check",
        from_user=SimpleNamespace(id=51),
        invoice_payload=order["id"],
        currency="XTR",
        total_amount=71,
        answer=AsyncMock(),
        telegram_payment_charge_id="receipt",
    )
    await billing.approve(payment)
    assert not payment.answer.await_args.kwargs["ok"]
    payment.total_amount = 75
    await billing.approve(payment)
    assert payment.answer.await_args.kwargs["ok"]
    db.one.assert_awaited_with(
        "yuki_orders", id=order["id"], user_id=51, provider="stars"
    )
    billing.settle.assert_not_awaited()
    message = SimpleNamespace(
        successful_payment=payment,
        refunded_payment=None,
        chat=SimpleNamespace(id=51),
        answer=AsyncMock(),
    )
    await billing.receipt(message)
    billing.settle.assert_awaited_once_with(order, "receipt", False)
    message.successful_payment = None
    message.refunded_payment = payment
    await billing.receipt(message)
    billing.settle.assert_awaited_with(order, "receipt", True)


@pytest.mark.asyncio
async def test_boundaries(monkeypatch):
    user = User(123, "Owner", "sid", mini=True)
    monkeypatch.setattr(config, "OWNER", user.id)
    with pytest.raises(HTTPException):
        await owner(user)
    monkeypatch.setattr(config, "OWNER", 456)
    monkeypatch.setattr(db, "get", AsyncMock(return_value=[]))
    monkeypatch.setattr(db, "rpc", AsyncMock(return_value=None))
    with pytest.raises(HTTPException):
        await pro.activity(90, user)
    monkeypatch.setenv("PRO_STARS", "75")
    for provider in ("razorpay", "stars"):
        with pytest.raises(HTTPException):
            await pro.purchase(
                pro.Purchase(
                    provider=provider,
                    amount=1,
                    currency="XTR",
                    revision="initial",
                    plan_id=pro.plans.BASE,
                ),
                user,
            )
    monkeypatch.setattr(pro, "boards", {})
    db.rpc.return_value = [dict(user_id=123, xp=50, messages=12, name="Private")]
    ranks = await pro.ranks(7)
    assert ranks == [dict(alias=pro.alias(123), xp=50, messages=12)]
    assert "user_id" not in ranks[0] and "name" not in ranks[0]


@pytest.mark.asyncio
async def test_star_recovery(monkeypatch):
    monkeypatch.setenv("PRO_STARS", "50")
    order = row()
    monkeypatch.setattr(db, "get", AsyncMock(return_value=[order]))
    monkeypatch.setattr(billing, "settle", AsyncMock())
    partner = SimpleNamespace(
        type="user", user=SimpleNamespace(id=51), invoice_payload=order["id"]
    )
    transactions = [
        SimpleNamespace(source=partner, id="ok", amount=75),
        SimpleNamespace(source=partner, id="wrong", amount=8),
    ]
    bot = SimpleNamespace(
        get_star_transactions=AsyncMock(
            return_value=SimpleNamespace(transactions=transactions)
        )
    )
    monkeypatch.setattr(billing.t, "bot", bot)
    await billing.recover_stars()
    billing.settle.assert_awaited_once_with(order, "ok")


@pytest.mark.asyncio
async def test_leaderboard_without_upgrade(monkeypatch):
    monkeypatch.setattr(pro, "boards", {})
    req = httpx.Request("POST", "https://example.org")
    response = httpx.Response(404, json={"code": "PGRST202"}, request=req)
    monkeypatch.setattr(
        db,
        "rpc",
        AsyncMock(
            side_effect=httpx.HTTPStatusError("missing", request=req, response=response)
        ),
    )
    monkeypatch.setattr(
        db,
        "all_rows",
        AsyncMock(
            return_value=[
                dict(user_id=1, xp=12, messages=22),
                dict(user_id=1, xp=50, messages=1),
            ]
        ),
    )
    assert await pro.ranks(0) == [dict(alias=pro.alias(1), xp=62, messages=23)]
    monkeypatch.setattr(db, "all_rows", db.rpc)
    assert await pro.access(User(5, "Alex", "sid")) == (False, None, None)
