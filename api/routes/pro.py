import asyncio
from collections import defaultdict
from datetime import timedelta
import hmac
import time
from typing import Literal
from uuid import UUID

import httpx
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, StrictInt
from fastapi.responses import Response

from api.auth import session, member, User, owner
from bot import db, config, billing, plans, premium

router = APIRouter()
boards = {}


def alias(uid):
    key = hmac.digest(config.SECRET.encode(), f"leaderboard:{uid}".encode(), "sha256")
    return "Player " + key.hex()[:8].upper()


async def ranks(period):
    async with db.locks["ranking", period]:
        cached = boards.get(period)
        if cached and cached[0] > time.monotonic():
            return cached[1]
        try:
            rows = await db.rpc("yuki_ranks", period_days=period)
        except httpx.HTTPStatusError as exc:
            if not plans.missing(exc):
                raise
            # Existing deployments can publish anonymous rankings before upgrading.
            if period:
                entries = await db.all_rows(
                    "daily_users",
                    select="user_id,xp,messages",
                    order="chat_id,day,user_id",
                    day="gte." + (db.now().date() - timedelta(days=6)).isoformat(),
                )
            else:
                entries = await db.all_rows(
                    "members",
                    select="user_id,xp,messages:messages_count",
                    order="chat_id,user_id",
                )
            totals = defaultdict(lambda: [0, 0])
            for e in entries:
                v = totals[e["user_id"]]
                v[0] += e["xp"]
                v[1] += e["messages"]
            rows = [
                {"user_id": u, "xp": v[0], "messages": v[1]}
                for u, v in sorted(
                    totals.items(), key=lambda x: (-x[1][0], -x[1][1], x[0])
                )
                if any(v)
            ][:50]
        result = [
            dict(alias=alias(r["user_id"]), xp=r["xp"], messages=r["messages"])
            for r in rows
        ]
        boards[period] = (time.monotonic() + 60, result)
        return result


@router.get("/leaderboard")
async def leaderboard(window: Literal["week", "all"] = "week"):
    return await ranks(7 if window == "week" else 0)


async def access(user):
    is_owner = user.id == config.OWNER
    try:
        credit = await plans.entitlement_for(user.id)
    except httpx.HTTPStatusError as exc:
        if not plans.missing(exc):
            raise
        return False, None, plans.LEGACY if is_owner else None
    if is_owner:
        return True, None, plans.LEGACY
    if credit:
        return True, credit[1].isoformat(), credit[0]
    return True, None, None


def exposed(order):
    fields = (
        "id",
        "state",
        "amount",
        "currency",
        "provider",
        "created_at",
        "expires_at",
    )
    state = order["state"]
    if state == "pending" and billing.stamp(order["expires_at"]) <= db.now():
        state = "expired"
    return {
        **{k: order[k] for k in fields},
        "state": state,
        "terms": plans.order_label(order),
        "checkout": {k: v for k, v in order["checkout"].items() if k != "terms"}
        if state == "pending"
        else {},
    }


# Include native donation receipts and previous purchases in the same history.
ORDER_PROVIDERS = {
    True: ("razorpay", "binance", "stars"),
    False: ("razorpay", "binance", "nowpayments"),
}


@router.get("/pro")
async def summary(user: User = Depends(session)):
    ready, until, active = await access(user)
    orders = (
        await db.get(
            "yuki_orders",
            user_id=f"eq.{user.id}",
            provider="in.(" + ",".join(ORDER_PROVIDERS[user.mini]) + ")",
            order="created_at.desc",
            limit=25,
        )
        if ready
        else []
    )
    return dict(
        **await offers_for(user.mini, ready),
        alias=alias(user.id),
        active=bool(active),
        terms=active,
        until=until,
        orders=[
            exposed(o) for o in orders if o["provider"] in ORDER_PROVIDERS[user.mini]
        ],
    )


async def offers_for(mini, ready):
    catalog, policy = await asyncio.gather(plans.current(), premium.read())
    available = []
    for item in catalog.plans:
        if item.state != "active":
            continue
        listed = item.listed(mini)
        if not listed and not mini:
            continue
        available.append(
            {
                **item.terms(),
                "offers": item.offers(mini) if ready else {},
                "listed": listed,
            }
        )
    return dict(
        ready=ready,
        plans=available,
        revision=catalog.revision,
        premium_tools=[
            premium.FEATURES[k]["label"]
            for k in sorted(policy[1])
            if k in premium.FEATURES
        ],
    )


@router.get("/store")
async def web_store():
    """Published web prices only. Orders and account details require a session."""
    return await offers_for(False, await plans.orders_available())


class Purchase(BaseModel):
    provider: Literal["stars", "razorpay", "binance", "nowpayments"]
    amount: StrictInt
    currency: str
    plan_id: str
    revision: str


@router.post("/pro/orders")
async def purchase(data: Purchase, user: User = Depends(session)):
    catalog = await plans.current()
    item = next((p for p in catalog.plans if p.id == data.plan_id), None)
    if (
        catalog.revision != data.revision
        or not item
        or item.offers(user.mini).get(data.provider) != (data.amount, data.currency)
    ):
        raise HTTPException(409, "This offer has changed. Review the updated plans.")
    ready, _, active = await access(user)
    if not ready or active:
        raise HTTPException(409, "Checkout unavailable or an existing pass is active.")
    try:
        return exposed(
            await billing.create(
                user.id, data.provider, (data.amount, data.currency), item.terms()
            )
        )
    except billing.CheckoutError:
        raise HTTPException(
            502,
            "The provider could not create a checkout. Check the merchant configuration or minimum purchase amount.",
        )


@router.get("/pro/orders/{oid}")
async def status(oid: UUID, user: User = Depends(session)):
    row = await db.one("yuki_orders", id=str(oid), user_id=user.id)
    if not row or row["provider"] not in ORDER_PROVIDERS[user.mini]:
        raise HTTPException(404, "Order not found.")
    try:
        return exposed(await billing.sync(row))
    except billing.CheckoutError:
        raise HTTPException(
            502, "Waiting for the payment provider. Your order is saved."
        )


async def require_pro(user, group=False, export=False):
    terms = (await access(user))[2]
    if not terms or (group and not terms.groups) or (export and not terms.csv):
        raise HTTPException(403, "Your current plan does not include this report.")
    return terms


def csv_report(records):
    # All columns are server-controlled dates and numeric statistics.
    import csv
    import io

    stream = io.StringIO()
    writer = csv.DictWriter(stream, fieldnames=list(records[0]))
    writer.writeheader()
    writer.writerows(records)
    return Response(
        stream.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="yuki-report.csv"'},
    )


def report(days):
    today = db.now().date()
    return [(today - timedelta(days=i)).isoformat() for i in reversed(range(days))]


@router.get("/pro/activity")
async def activity(days: int = 7, user: User = Depends(session), export: bool = False):
    if not 1 <= days <= 365:
        raise ValueError("Choose 1 to 365 days.")
    if days > 7 or export:
        terms = await require_pro(user, export=export)
        if days > terms.history_days:
            raise HTTPException(403, "Report period exceeds your plan.")
    dates = report(days)
    result = {d: dict(day=d, messages=0, xp=0) for d in dates}
    for r in await db.all_rows(
        "daily_users",
        user_id=f"eq.{user.id}",
        day="gte." + dates[0],
        select="day,messages,xp",
        order="day,chat_id",
    ):
        if r["day"] in result:
            for k in ("messages", "xp"):
                result[r["day"]][k] += r[k]
    records = list(result.values())
    return csv_report(records) if export else records


@router.get("/groups/{c}/pro")
async def insights(c: int, user: User = Depends(member), export: bool = False):
    terms = await require_pro(user, group=True, export=export)
    dates = report(terms.history_days)
    daily, hours = await asyncio.gather(
        db.get("daily_stats", chat_id=f"eq.{c}", day="gte." + dates[0], order="day"),
        db.all_rows(
            "hourly_stats",
            chat_id=f"eq.{c}",
            day="gte." + dates[0],
            order="day,hour",
            select="hour,messages",
        ),
    )
    buckets = [0] * 24
    for h in hours:
        buckets[h["hour"]] += h["messages"]
    data = {r["day"]: r for r in daily}
    keys = ["messages", "active_users", "joins", "leaves", "spam_blocked", "actions"]
    series = [{"day": d, **{k: data.get(d, {}).get(k, 0) for k in keys}} for d in dates]
    return csv_report(series) if export else dict(hours=buckets, series=series)


@router.get("/owner/plans")
async def plan_editor(user: User = Depends(owner)):
    rows, ready = await asyncio.gather(plans.versions(10), plans.orders_available())
    catalog = plans.unpack(rows[0]) if rows else plans.initial()
    return dict(
        **catalog.model_dump(),
        ready=ready,
        configured=billing.configured(),
        setup_issues=billing.setup_issues(),
        channels={
            p.id: dict(mini=bool(p.offers(True)), web=bool(p.offers(False)))
            for p in catalog.plans
        },
        history=[
            {"date": row["created_at"], "plans": plans.unpack(row).plans}
            for row in rows[1:]
        ],
    )


@router.put("/owner/plans")
async def save_plans(data: plans.Catalog, user: User = Depends(owner)):
    saved = await plans.publish(data, user)
    if not saved:
        raise HTTPException(
            409, "Another session changed the plans. Reload before saving."
        )
    return saved


@router.get("/owner/payments")
async def payments(page: int = Query(0, ge=0, le=100000), user: User = Depends(owner)):
    ready = await plans.orders_available()
    rows = (
        await db.get(
            "yuki_orders",
            select="id,user_id,provider,currency,amount,state,created_at,paid_at,expires_at,checkout",
            order="created_at.desc,id",
            offset=page * 25,
            limit=26,
        )
        if ready
        else []
    )
    for row in rows:
        row["terms"] = plans.order_label(row)
        row.pop("checkout", None)
        if row["state"] == "pending" and billing.stamp(row["expires_at"]) <= db.now():
            row["state"] = "expired"
    return dict(
        ready=ready,
        configured=billing.configured(),
        setup_issues=billing.setup_issues(),
        orders=rows,
    )


class FeaturePolicy(BaseModel):
    revision: str
    locked: list[str]


@router.get("/owner/features")
async def feature_editor(user: User = Depends(owner)):
    (revision, locked), catalog, ready = await asyncio.gather(
        premium.read(True), plans.current(), plans.orders_available()
    )
    return dict(
        revision=revision,
        locked=sorted(locked),
        features=premium.FEATURES,
        sellable=ready
        and any(p.offers(True) or p.offers(False) for p in catalog.plans),
    )


@router.put("/owner/features")
async def change_features(data: FeaturePolicy, user: User = Depends(owner)):
    version = await premium.update(user, data.revision, data.locked)
    if not version:
        raise HTTPException(
            409, "Access changed in another tab. Refresh before saving."
        )
    return {"revision": version}


@router.get("/access")
async def restrictions(user: User = Depends(session)):
    locked = await premium.restricted(user.id)
    return {
        "locked": {k: premium.FEATURES[k]["label"] for k in locked},
        "fields": premium.SETTINGS,
    }


class Donation(BaseModel):
    amount: StrictInt


@router.post("/donations")
async def donate(data: Donation, user: User = Depends(session)):
    if not user.mini:
        raise HTTPException(403, "Open the Yuki Mini App in Telegram to donate.")
    if not 1 <= data.amount <= 10000:
        raise HTTPException(422, "Choose 1 to 10,000 Stars.")
    if not await plans.orders_available():
        raise HTTPException(
            503, "Donations are waiting for the owner to set up billing."
        )
    try:
        order = await billing.create(
            user.id,
            "stars",
            (data.amount, "XTR"),
            {"kind": "donation", "days": 0, "name": "Support Yuki"},
        )
    except billing.CheckoutError:
        raise HTTPException(
            502, "Telegram could not create an invoice. Try again later."
        )
    return exposed(order)


async def donor_totals(days):
    try:
        return await db.rpc("yuki_donors", period_days=days)
    except httpx.HTTPStatusError as exc:
        if not plans.missing(exc):
            raise
    # Also work on the original billing schema, before the optional aggregate RPC.
    filters = {"checkout->terms->>kind": "eq.donation"}
    if days:
        filters["paid_at"] = "gte." + (db.now().date() - timedelta(days=6)).isoformat()
    rows = await db.all_rows(
        "yuki_orders",
        provider="eq.stars",
        currency="eq.XTR",
        state="eq.paid",
        select="user_id,amount",
        order="id",
        **filters,
    )
    totals = defaultdict(lambda: [0, 0])
    for r in rows:
        item = totals[r["user_id"]]
        item[0] += r["amount"]
        item[1] += 1
    return [
        dict(user_id=uid, stars=value[0], donations=value[1])
        for uid, value in sorted(totals.items(), key=lambda x: (-x[1][0], x[0]))[:50]
    ]


@router.get("/donations")
async def donors(window: Literal["week", "all"] = "all"):
    ready = await plans.orders_available()
    rows = await donor_totals(7 if window == "week" else 0) if ready else []
    return dict(
        ready=ready,
        leaders=[
            dict(alias=alias(r["user_id"]), stars=r["stars"], donations=r["donations"])
            for r in rows
        ],
    )
