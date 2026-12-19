import asyncio
from collections import defaultdict
from datetime import timedelta
import hmac
import time
from typing import Literal
from uuid import UUID

import httpx
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel

from api.auth import session, member, User, owner
from bot import db, config, billing

router = APIRouter()
boards = {}


def alias(uid):
    key = hmac.digest(config.SECRET.encode(), f"leaderboard:{uid}".encode(), "sha256")
    return "Player " + key.hex()[:8].upper()


def missing(exc):
    return exc.response.status_code == 404 and any(
        x in exc.response.text for x in ("PGRST202", "PGRST205", "42P01")
    )


async def ranks(period):
    async with db.locks["ranking", period]:
        cached = boards.get(period)
        if cached and cached[0] > time.monotonic():
            return cached[1]
        try:
            rows = await db.rpc("yuki_ranks", period_days=period)
        except httpx.HTTPStatusError as exc:
            if not missing(exc):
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
    try:
        until = await db.rpc("yuki_until", buyer=user.id)
    except httpx.HTTPStatusError as exc:
        if not missing(exc):
            raise
        return False, None, user.id == config.OWNER
    return (
        True,
        until,
        user.id == config.OWNER or bool(until and billing.stamp(until) > db.now()),
    )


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
        "checkout": order["checkout"] if state == "pending" else {},
    }


@router.get("/pro")
async def summary(user: User = Depends(session)):
    ready, until, active = await access(user)
    orders = (
        await db.get(
            "yuki_orders",
            user_id=f"eq.{user.id}",
            provider="eq.stars" if user.mini else "neq.stars",
            order="created_at.desc",
            limit=25,
        )
        if ready
        else []
    )
    return dict(
        alias=alias(user.id),
        active=active,
        until=until,
        offers=billing.prices(user.mini) if ready else {},
        orders=[exposed(o) for o in orders if (o["provider"] == "stars") == user.mini],
    )


class Purchase(BaseModel):
    provider: Literal["stars", "razorpay", "binance", "nowpayments"]
    amount: int
    currency: str


@router.post("/pro/orders")
async def purchase(data: Purchase, user: User = Depends(session)):
    offer = billing.prices(user.mini).get(data.provider)
    if (
        not offer
        or offer != (data.amount, data.currency)
        or not (await access(user))[0]
    ):
        raise HTTPException(409, "This offer is unavailable. Refresh the page.")
    try:
        return exposed(await billing.create(user.id, data.provider, offer))
    except billing.CheckoutError:
        raise HTTPException(
            502,
            "The provider could not create a checkout. Check the merchant configuration or minimum purchase amount.",
        )


@router.get("/pro/orders/{oid}")
async def status(oid: UUID, user: User = Depends(session)):
    row = await db.one("yuki_orders", id=str(oid), user_id=user.id)
    if not row or (row["provider"] == "stars") != user.mini:
        raise HTTPException(404, "Order not found.")
    try:
        return exposed(await billing.sync(row))
    except billing.CheckoutError:
        raise HTTPException(
            502, "Waiting for the payment provider. Your order is saved."
        )


async def require_pro(user):
    if not (await access(user))[2]:
        raise HTTPException(403, "Yuki Pro required.")


def report(days):
    today = db.now().date()
    return [(today - timedelta(days=i)).isoformat() for i in reversed(range(days))]


@router.get("/pro/activity")
async def activity(days: int = 7, user: User = Depends(session)):
    if days not in (7, 90):
        raise ValueError("Choose 7 or 90 days.")
    if days == 90:
        await require_pro(user)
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
    return list(result.values())


@router.get("/groups/{c}/pro")
async def insights(c: int, user: User = Depends(member)):
    await require_pro(user)
    dates = report(90)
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
    return dict(
        hours=buckets,
        series=[
            {"day": d, **{k: data.get(d, {}).get(k, 0) for k in keys}} for d in dates
        ],
    )


@router.get("/owner/payments")
async def payments(page: int = Query(0, ge=0, le=100000), user: User = Depends(owner)):
    ready, _, _ = await access(user)
    offers = {**billing.prices(True), **billing.prices(False)}
    rows = (
        await db.get(
            "yuki_orders",
            select="id,user_id,provider,currency,amount,state,created_at,paid_at,expires_at",
            order="created_at.desc,id",
            offset=page * 25,
            limit=26,
        )
        if ready
        else []
    )
    for row in rows:
        if row["state"] == "pending" and billing.stamp(row["expires_at"]) <= db.now():
            row["state"] = "expired"
    return dict(ready=ready, offers=offers, orders=rows)
