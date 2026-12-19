import asyncio
import logging
import time
import uuid
from collections import Counter, defaultdict, deque
from weakref import WeakValueDictionary
from datetime import UTC, datetime

import httpx

from . import config


def now():
    return datetime.now(UTC)


def uid():
    return str(uuid.uuid4())


cache = {}
revisions = Counter()
subscribers = defaultdict(set)


class LockPool(WeakValueDictionary):
    def __missing__(self, key):
        lock = asyncio.Lock()
        self[key] = lock
        return lock

    def __getitem__(self, key):
        try:
            return super().__getitem__(key)
        except KeyError:
            return self.__missing__(key)


locks = LockPool()
client = httpx.AsyncClient(timeout=15)


def invalidate(c):
    cache.pop(c, None)
    revisions[c] += 1
    for event in subscribers.get(c, ()):
        event.set()


async def request(method, path, data=None, **query):
    headers = {
        "apikey": config.KEY,
        "Prefer": "resolution=merge-duplicates,return=representation",
    }
    if not config.KEY.startswith("sb_secret_"):
        headers["Authorization"] = "Bearer " + config.KEY
    for attempt in range(4):
        try:
            resp = await client.request(
                method,
                config.URL + "/rest/v1/" + path,
                headers=headers,
                params=query,
                json=data,
            )
            resp.raise_for_status()
            return resp.json() if resp.content else None
        except (httpx.RequestError, httpx.HTTPStatusError) as e:
            if attempt == 3 or (
                isinstance(e, httpx.HTTPStatusError)
                and e.response.status_code < 500
                and e.response.status_code != 429
            ):
                raise
            await asyncio.sleep(2**attempt)


async def get(table, **query):
    return await request("GET", table, **query)


async def all_rows(table, **q):
    rows = []
    while True:
        page = await get(table, **q, limit=500, offset=len(rows))
        rows.extend(page)
        if len(page) < 500:
            return rows


def eq(**keys):
    return {k: f"eq.{v}" for k, v in keys.items()}


async def one(table, **keys):
    return next(iter(await get(table, **eq(**keys), limit=1)), None)


async def put(table, **data):
    if table in (
        "mod_log",
        "scheduled_messages",
        "giveaways",
        "broadcasts",
        "errors",
        "federations",
        "warns",
    ):
        data.setdefault("id", uid())
    result = await request("POST", table, data)
    if table in config.TABLES or table == "groups":
        invalidate(data.get("chat_id"))
    return result[0]


async def patch(table, data, **keys):
    assert keys
    rows = await request("PATCH", table, data, **eq(**keys))
    if table in config.TABLES or table == "groups":
        invalidate(keys.get("chat_id"))
    return rows


async def remove(table, **keys):
    assert keys
    result = await request("DELETE", table, **eq(**keys))
    if table in config.TABLES or table == "groups":
        invalidate(keys.get("chat_id"))
    return result


async def rpc(name, **args):
    return await request("POST", "rpc/" + name, args)


async def group(c, title=None):
    async with locks["config", c]:
        if c in cache and cache[c][0] > time.monotonic():
            return cache[c][1]
        version = revisions[c]
        row = await one("groups", chat_id=c)
        if not row and title:
            row = await put("groups", chat_id=c, title=title)
        if not row:
            raise ValueError("Unknown group")
        query = ",".join(t + "(*)" for t in config.TABLES)
        nested = (await get("groups", chat_id=f"eq.{c}", select=query))[0]
        for k, v in nested.items():
            if isinstance(v, list) and len(v) >= 1000:
                nested[k] = await all_rows(
                    k,
                    chat_id=f"eq.{c}",
                    order="user_id" if k in ("group_roles", "approvals") else "name",
                )
        if isinstance(nested["ai_knowledge"], dict):
            nested["ai_knowledge"] = [nested["ai_knowledge"]]
        g = {
            **row,
            **{k: v or [] for k, v in nested.items()},
            "s": config.Settings(**row["settings"]),
        }
        if version == revisions[c]:
            cache[c] = (time.monotonic() + 300, g)
        return g


async def settings(c, changes):
    async with locks["write", c]:
        g = await group(c)
        s = config.Settings(**{**g["s"].model_dump(), **changes})
        await patch("groups", {"settings": s.model_dump()}, chat_id=c)
        return s


async def error(exc):
    detail = type(exc).__name__
    if isinstance(exc, httpx.HTTPStatusError):
        detail += f" HTTP {exc.response.status_code}"
    import traceback

    frames = traceback.extract_tb(exc.__traceback__)
    detail += " " + " → ".join(f"{f.name}:{f.lineno}" for f in frames[-5:])
    logging.error(detail)
    try:
        await put("errors", detail=detail)
    except httpx.HTTPError:
        pass


class Stats:
    def __init__(self):
        self.current = {}
        self.pending = deque()

    def count(self, c, event, user=None, xp=0):
        dt = now()
        day = dt.date().isoformat()
        row = self.current.setdefault(
            (c, day),
            dict(
                chat_id=c,
                day=day,
                messages=0,
                joins=0,
                leaves=0,
                spam_blocked=0,
                actions=0,
                hours=Counter(),
                people={},
            ),
        )
        row[event] += 1
        if user:
            row["hours"][dt.hour] += 1
            p = row["people"].setdefault(
                user.id,
                dict(
                    user_id=user.id,
                    name=user.full_name,
                    username=user.username,
                    messages=0,
                    xp=0,
                ),
            )
            p.update(at=dt.isoformat(), messages=p["messages"] + 1, xp=p["xp"] + xp)

    async def flush(self):
        if self.current:
            batch = list(self.current.values())
            self.current = {}
            for row in batch:
                row["people"] = list(row["people"].values())
            self.pending.append(dict(batch=uid(), rows_data=batch))
        levels = []
        while self.pending:
            levels.extend(await rpc("flush_stats", **self.pending[0]))
            self.pending.popleft()
        return levels


stats = Stats()


async def log(c, actor, action, target=None, reason="", source="bot"):
    if action in ("ban", "kick", "warn", "mute", "delete"):
        stats.count(c, "actions")
    row = await put(
        "mod_log",
        chat_id=c,
        admin_id=actor[0],
        admin_name=actor[1],
        action=action,
        user_id=target,
        reason=reason,
        source=source,
    )
    if c and (channel := (await group(c))["s"].log_channel):
        from .utils import bot

        if bot:
            try:
                await bot.send_message(
                    channel, f"{actor[1]} · {action} · {target or c}\n{reason}"[:4000]
                )
            except Exception as e:
                await error(e)
    return row
