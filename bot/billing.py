"""Yuki Pro. Only Telegram updates and authenticated provider queries settle orders."""

import asyncio
import os
import hmac
import time
from urllib.parse import urlencode
from datetime import datetime, timedelta
from decimal import Decimal
from urllib.parse import urlsplit
from uuid import UUID

import httpx
from aiogram.types import LabeledPrice

from . import db, utils as t

RAZOR = "https://api.razorpay.com/v1/payments/qr_codes"
NOW = "https://api.nowpayments.io/v1/payment"
ENV = os.getenv


class CheckoutError(Exception):
    pass


def relay_origin():
    raw = ENV("BINANCE_API_BASE", "").strip().rstrip("/")
    if raw.endswith("/sapi/v1/pay/transactions"):
        raw = raw.removesuffix("/sapi/v1/pay/transactions")
    try:
        parsed = urlsplit(raw)
        if (
            parsed.scheme == "https"
            and parsed.hostname
            and not parsed.username
            and not parsed.password
            and not parsed.path
            and not parsed.query
            and not parsed.fragment
            and not any(c.isspace() for c in raw)
            and parsed.port in (None, 443)
        ):
            return raw
    except ValueError:
        pass
    return ""


def setup_issues():
    # Only the authenticated owner can see these variable names. Never return values.
    required = {
        "stars": [],
        "razorpay": ["RAZORPAY_KEY_ID", "RAZORPAY_KEY_SECRET"],
        "binance": [
            "BINANCE_API_BASE",
            "BINANCE_API_KEY",
            "BINANCE_API_SECRET",
            "BINANCE_PAY_ID",
        ],
        "nowpayments": ["NOWPAYMENTS_API_KEY"],
    }
    result = {
        provider: [key for key in keys if not ENV(key, "").strip()]
        for provider, keys in required.items()
    }
    if ENV("BINANCE_API_BASE", "").strip() and not relay_origin():
        result["binance"].append("BINANCE_API_BASE (HTTPS relay origin)")
    if ENV("BINANCE_PAY_ID", "").strip() and not ENV("BINANCE_PAY_ID").isdecimal():
        result["binance"].append("BINANCE_PAY_ID (digits only)")
    return result


def configured():
    return {k: not v for k, v in setup_issues().items()}


def prices(mini):
    def amount(key):
        raw = ENV(key, "")
        return int(raw) if raw.isdecimal() and len(raw) <= 8 else 0

    offers = {}
    if mini:
        if 0 < (n := amount("PRO_STARS")) <= 10000:
            offers["stars"] = (n, "XTR")
        return offers
    available = configured()
    if available["razorpay"] and (n := amount("PRO_INR_PAISE")) and n >= 100:
        offers["razorpay"] = (n, "INR")
    if n := amount("PRO_USD_CENTS"):
        if available["binance"] and n >= 100:
            offers["binance"] = (n, "USDT")
        if available["nowpayments"]:
            offers["nowpayments"] = (n, "USD")
    return offers


def stamp(value):
    return datetime.fromisoformat(value)


def money(order):
    return Decimal(order["amount"]) / 100


def https(url):
    u = urlsplit(url)
    if u.scheme != "https" or not u.hostname or u.username:
        raise CheckoutError()
    return url


async def gateway(provider, method, path="", data=None):
    if provider == "razorpay":
        url = RAZOR + path
        opts = {"auth": (ENV("RAZORPAY_KEY_ID"), ENV("RAZORPAY_KEY_SECRET"))}
    else:
        url = NOW + path
        opts = {"headers": {"x-api-key": ENV("NOWPAYMENTS_API_KEY", "")}}
    try:
        r = await db.client.request(method, url, json=data, timeout=12, **opts)
        r.raise_for_status()
        body = r.json()
        return body
    except (httpx.HTTPError, KeyError, ValueError, TypeError) as exc:
        raise CheckoutError() from exc


async def binance_history(row):
    # The deployed relay forwards signed GET queries to Binance unchanged.
    base = relay_origin()
    if not base:
        raise CheckoutError()
    now = int(time.time() * 1000)
    start = int(stamp(row["created_at"]).timestamp() * 1000)
    end = min(now, int(stamp(row["expires_at"]).timestamp() * 1000))
    params = urlencode(
        dict(
            startTime=start - 1000,
            endTime=max(end, start),
            limit=100,
            recvWindow=10000,
            timestamp=now,
        )
    )
    signature = hmac.digest(
        ENV("BINANCE_API_SECRET", "").encode(), params.encode(), "sha256"
    ).hex()
    try:
        r = await db.client.get(
            base + "/sapi/v1/pay/transactions?" + params + "&signature=" + signature,
            headers={"X-MBX-APIKEY": ENV("BINANCE_API_KEY", "")},
            timeout=10,
        )
        r.raise_for_status()
        response = r.json()
        if str(response.get("code")) != "000000" or not isinstance(
            response.get("data"), list
        ):
            raise CheckoutError()
        return response["data"]
    except (httpx.HTTPError, ValueError, AttributeError) as exc:
        raise CheckoutError() from exc


async def initiate(row):
    terms = row.get("checkout", {}).get("terms", {})
    days = terms.get("days", 30)
    name = terms.get("name", "Yuki Pro")
    label = f"{days} day" + ("s" if days != 1 else "")
    oid, p = row["id"], row["provider"]
    expiry = int(stamp(row["expires_at"]).timestamp())
    if p == "stars":
        url = await t.bot.create_invoice_link(
            title=name,
            description="Voluntary support for Yuki. Your alias and total Stars appear on the donor leaderboard. No Pro access."
            if terms.get("kind") == "donation"
            else f"{label} of access with {terms.get('history_days', 90)} days of activity history. One-time purchase.",
            payload=oid,
            currency="XTR",
            provider_token="",
            prices=[LabeledPrice(label=label, amount=row["amount"])],
        )
        return oid, {"invoice": url}
    if p == "razorpay":
        qr = await gateway(
            p,
            "POST",
            data={
                "type": "upi_qr",
                "name": "Yuki Pro",
                "usage": "single_use",
                "fixed_amount": True,
                "payment_amount": row["amount"],
                "close_by": expiry,
                "notes": {"order": oid},
            },
        )
        return qr["id"], {"image": https(qr["image_url"])}
    if p == "binance":
        # Reserve an order-specific six-decimal USDT quote in Postgres.
        await binance_history(row)
        quote = await db.rpc("yuki_quote", oid=oid)
        if not quote:
            raise CheckoutError()
        return oid, {"pay_id": ENV("BINANCE_PAY_ID"), "usdt": quote}
    coin = ENV("NOWPAYMENTS_COIN", "usdttrc20").lower()
    result = await gateway(
        p,
        "POST",
        data={
            "price_amount": float(money(row)),
            "price_currency": "usd",
            "pay_currency": coin,
            "order_id": oid,
            "order_description": f"{name} · {label}",
        },
    )
    if result["pay_currency"] != coin or Decimal(str(result["pay_amount"])) <= 0:
        raise CheckoutError()
    return str(result["payment_id"]), {
        "address": result["pay_address"],
        "coin": coin,
        "amount": str(result["pay_amount"]),
        "memo": result.get("payin_extra_id"),
    }


async def create(user, provider, price, terms):
    async with db.locks["bill", user, provider]:
        amount, currency = price
        now = db.now()
        recent = await db.get(
            "yuki_orders",
            user_id=f"eq.{user}",
            provider="eq." + provider,
            created_at="gt." + (now - timedelta(minutes=15)).isoformat(),
            order="created_at.desc",
            limit=6,
        )
        for row in recent:
            if (
                row["state"] == "pending"
                and stamp(row["expires_at"]) > now + timedelta(seconds=45)
                and row["amount"] == amount
                and row["currency"] == currency
                and row["checkout"].get("terms") == terms
                and not row.get("precheckout")
            ):
                return row
        if len(recent) >= 6:
            raise ValueError("Too many checkout attempts. Try again in 15 minutes.")
        row = await db.put(
            "yuki_orders",
            id=db.uid(),
            user_id=user,
            provider=provider,
            amount=amount,
            currency=currency,
            checkout={"terms": terms},
            expires_at=(now + timedelta(minutes=15)).isoformat(),
        )
        try:
            ref, checkout = await initiate(row)
            if not ref or ref == "None":
                raise CheckoutError()
        except Exception as exc:
            await db.patch("yuki_orders", {"state": "failed"}, id=row["id"])
            raise CheckoutError() from exc
        updated = await db.patch(
            "yuki_orders",
            {"state": "pending", "ref": ref, "checkout": {**checkout, "terms": terms}},
            id=row["id"],
        )
        return updated[0]


async def settle(row, receipt, refund=False):
    if not receipt:
        return False
    return await db.rpc(
        "yuki_settle",
        oid=row["id"],
        buyer=row["user_id"],
        gateway=row["provider"],
        price=row["amount"],
        unit=row["currency"],
        receipt=str(receipt),
        refund=refund,
    )


async def check(row):
    provider, ref = row["provider"], row["ref"]
    if provider == "stars":
        return
    if provider == "razorpay":
        result = await gateway(provider, "GET", f"/{ref}/payments")
        for pay in result["items"]:
            if (
                pay.get("status") == "captured"
                and pay.get("captured") is True
                and pay["amount"] == row["amount"]
                and pay["currency"] == "INR"
                and not pay.get("amount_refunded")
                and pay["method"] == "upi"
            ):
                return await settle(row, pay["id"])
    elif provider == "binance":
        if row["checkout"]["pay_id"] != ENV("BINANCE_PAY_ID"):
            raise CheckoutError()
        start, end = [
            int(stamp(row[k]).timestamp() * 1000) for k in ("created_at", "expires_at")
        ]
        for pay in await binance_history(row):
            if (
                pay.get("currency") == "USDT"
                and pay.get("transactionId")
                and start <= int(pay["transactionTime"]) <= end
                and Decimal(str(pay["amount"])) == Decimal(row["checkout"]["usdt"]) > 0
                and pay.get("orderType") in ("C2C", "PAY", "PAYMENT", "TRANSFER")
                and pay.get("status", "SUCCESS") in ("SUCCESS", "COMPLETED", "PAID")
            ):
                return await settle(row, pay["transactionId"])
    elif provider == "nowpayments":
        pay = await gateway(provider, "GET", "/" + ref)
        quote = row["checkout"]
        if (
            pay.get("payment_status") == "finished"
            and str(pay["payment_id"]) == ref
            and pay["order_id"] == row["id"]
            and pay["price_currency"].lower() == "usd"
            and pay["pay_currency"] == quote["coin"]
            and Decimal(str(pay["price_amount"])) == money(row)
            and Decimal(str(pay["actually_paid"])) >= Decimal(quote["amount"]) > 0
        ):
            return await settle(row, ref)


async def sync(row):
    async with db.locks["order", row["id"]]:
        current = await db.one("yuki_orders", id=row["id"])
        if not current or current["state"] not in ("pending", "expired"):
            return current
        now = db.now()
        if (
            current.get("checked_at")
            and (now - stamp(current["checked_at"])).total_seconds() < 8
        ):
            return current
        patch = {"checked_at": now.isoformat()}
        if now >= stamp(current["expires_at"]):
            patch["state"] = "expired"
        await db.patch("yuki_orders", patch, id=row["id"], state=current["state"])
        try:
            await check(current)
        except (KeyError, TypeError, ArithmeticError, ValueError) as exc:
            raise CheckoutError() from exc
        return await db.one("yuki_orders", id=row["id"])


star_offset = 0


async def recover_stars():
    # Catch receipts missed during restarts. Regular successful_payment updates still settle immediately.
    global star_offset
    from . import plans

    if not await plans.orders_available():
        return
    pending = await db.get(
        "yuki_orders",
        provider="eq.stars",
        state="in.(pending,expired)",
        precheckout="not.is.null",
        created_at="gt." + (db.now() - timedelta(days=3)).isoformat(),
        limit=100,
        order="checked_at.asc.nullsfirst",
        select="id,user_id,provider,amount,currency",
    )
    if not pending:
        return
    by_id = {r["id"]: r for r in pending}
    for _ in range(5):
        batch = await t.bot.get_star_transactions(offset=star_offset, limit=100)
        for tx in batch.transactions:
            source = tx.source
            item = by_id.get(getattr(source, "invoice_payload", None))
            if (
                item
                and source.type == "user"
                and source.user.id == item["user_id"]
                and tx.amount == item["amount"]
            ):
                await settle(item, tx.id)
        if len(batch.transactions) < 100:
            star_offset = 0
            return
        star_offset += 100


async def reconcile():
    from . import plans

    if (
        not any(v for k, v in configured().items() if k != "stars")
        or not await plans.orders_available()
    ):
        return
    now = db.now()
    rows = await db.get(
        "yuki_orders",
        state="in.(pending,expired)",
        provider="neq.stars",
        created_at="gt." + (now - timedelta(days=3)).isoformat(),
        order="checked_at.asc.nullsfirst",
        limit=20,
        **{
            "or": f"(checked_at.is.null,checked_at.lt.{(now - timedelta(seconds=45)).isoformat()})"
        },
    )
    for row in rows:
        try:
            await sync(row)
        except Exception as exc:
            await db.error(exc)


async def star_order(payment, user):
    try:
        oid = str(UUID(payment.invoice_payload))
    except ValueError:
        return None
    row = await db.one("yuki_orders", id=oid, user_id=user, provider="stars")
    if row and payment.currency == "XTR" and payment.total_amount == row["amount"]:
        return row


async def approve(query):
    accepted = False
    try:
        row = await asyncio.wait_for(star_order(query, query.from_user.id), 6)
        if row and row["state"] == "pending" and stamp(row["expires_at"]) > db.now():
            accepted = row.get("precheckout") == query.id or bool(
                await asyncio.wait_for(
                    db.request(
                        "PATCH",
                        "yuki_orders",
                        {"precheckout": query.id},
                        id="eq." + row["id"],
                        state="eq.pending",
                        precheckout="is.null",
                    ),
                    2,
                )
            )

    except Exception:
        pass
    await query.answer(
        ok=accepted,
        error_message=None if accepted else "Open Yuki and request a new invoice.",
    )


async def receipt(message):
    payment = message.successful_payment or message.refunded_payment
    row = await star_order(payment, message.chat.id)
    if not row:
        raise ValueError("Unmatched Stars receipt")
    refund = bool(message.refunded_payment)
    from .plans import donated, snapshot

    if await settle(row, payment.telegram_payment_charge_id, refund):
        if donated(row):
            return await message.answer(
                "Your Stars donation was refunded."
                if refund
                else f"Thank you for supporting Yuki with {row['amount']} Stars! See the leaderboard with /donate."
            )
        terms = snapshot(row)
        await message.answer(
            f"Your {terms.name} purchase was refunded."
            if refund
            else f"❄️ {terms.name} payment verified · {terms.days} days of access added. Open /dashboard to view your reports."
        )
