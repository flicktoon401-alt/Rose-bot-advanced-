"""Versioned Yuki Pro catalog. Each publish is one private, append-only audit event."""

import json
from datetime import timedelta
from typing import Literal

import httpx
from pydantic import BaseModel, ConfigDict, Field, model_validator

from . import billing, db

CURRENCIES = {
    "stars": "XTR",
    "razorpay": "INR",
    "binance": "USDT",
    "nowpayments": "USD",
}
BASE = "00000000-0000-0000-0000-000000000001"
EVENT = "plan_catalog"


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, strict=True)


class Rates(Model):
    stars: int | None = Field(None, ge=1, le=10000)
    razorpay: int | None = Field(None, ge=100, le=99999999)
    binance: int | None = Field(None, ge=100, le=99999999)
    nowpayments: int | None = Field(None, ge=1, le=99999999)


class Terms(Model):
    id: str = Field(
        pattern=r"^[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}$"
    )
    name: str = Field(min_length=1, max_length=32, pattern=r"^[^\x00-\x1f]+$")
    description: str = Field("", max_length=200)
    days: int = Field(ge=1, le=3650)
    history_days: int = Field(ge=8, le=365)
    groups: bool
    csv: bool


class Plan(Terms):
    state: Literal["active", "draft", "archived"]
    prices: Rates

    @model_validator(mode="after")
    def validate_sale(self):
        if self.state == "active" and not any(self.prices.model_dump().values()):
            raise ValueError("Add a price before making the plan available.")
        return self

    def terms(self):
        return self.model_dump(exclude={"state", "prices"})

    def listed(self, mini):
        """Published amounts for a surface, independent of gateway health."""
        if self.state != "active":
            return {}
        providers = ("razorpay", "binance")
        if not mini:
            providers += ("nowpayments",)
        elif self.prices.stars:
            # Preserve explicitly priced native invoices on existing plans.
            providers = ("stars",)
        return {
            key: (amount, CURRENCIES[key])
            for key in providers
            if (amount := getattr(self.prices, key))
        }

    def offers(self, mini):
        available = billing.configured()
        return {k: v for k, v in self.listed(mini).items() if available.get(k)}


class Catalog(Model):
    revision: str = Field(max_length=64)
    plans: list[Plan] = Field(max_length=40)

    @model_validator(mode="after")
    def unique(self):
        if len({p.id for p in self.plans}) != len(self.plans):
            raise ValueError("Duplicate plan ID.")
        names = [p.name.casefold() for p in self.plans if p.state != "archived"]
        if len(names) != len(set(names)):
            raise ValueError("Choose a unique plan name.")
        return self


LEGACY = Terms(
    id=BASE, name="Yuki Pro", days=30, history_days=90, groups=True, csv=True
)


def initial():
    amounts = {
        k: price[0]
        for k, price in {**billing.prices(True), **billing.prices(False)}.items()
    }
    plan = Plan(
        **LEGACY.model_dump(),
        state="active" if amounts else "draft",
        prices=Rates(**amounts),
    )
    return Catalog(revision="initial", plans=[plan])


async def versions(limit=1):
    return await db.get(
        "mod_log",
        action="eq." + EVENT,
        chat_id="is.null",
        source="eq.web",
        select="id,reason,created_at",
        order="created_at.desc,id.desc",
        limit=limit,
    )


def unpack(row):
    return Catalog(revision=row["id"], plans=json.loads(row["reason"])["plans"])


async def current():
    rows = await versions()
    return unpack(rows[0]) if rows else initial()


async def publish(data, user):
    async with db.locks["catalog"]:
        latest = await current()
        if latest.revision != data.revision:
            return None
        # Keep the audit record and the full configuration in the same write.
        saved = await db.log(
            None, user.actor, EVENT, reason=data.model_dump_json(), source="web"
        )
        return unpack(saved)


async def orders_available():
    try:
        await db.get("yuki_orders", select="id", limit=1)
        return True
    except httpx.HTTPStatusError as exc:
        if missing(exc):
            return False
        raise


def missing(exc):
    return exc.response.status_code == 404 and any(
        x in exc.response.text for x in ("PGRST202", "PGRST205", "42P01")
    )


def donated(row):
    return ((row.get("checkout") or {}).get("terms") or {}).get("kind") == "donation"


def order_label(row):
    if donated(row):
        return {"name": "Stars donation", "kind": "donation", "days": 0}
    return snapshot(row).model_dump()


def snapshot(row):
    return Terms.model_validate(
        (row.get("checkout") or {}).get("terms") or LEGACY.model_dump()
    )


def entitlement(paid, now):
    """Queue passes in settlement order. Recompute from paid receipts after refunds."""
    end = None
    active = None
    for row in paid:
        if donated(row):
            continue
        start = billing.stamp(row["paid_at"])
        terms = snapshot(row)
        if end and end > start:
            start = end
        end = start + timedelta(days=terms.days)
        if start <= now < end:
            active = (terms, end)
    return active


async def entitlement_for(uid):
    rows = await db.all_rows(
        "yuki_orders",
        user_id=f"eq.{uid}",
        state="eq.paid",
        order="paid_at,id",
        select="paid_at,checkout",
    )
    return entitlement(rows, db.now())
