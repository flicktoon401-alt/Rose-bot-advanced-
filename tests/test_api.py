import time
import hashlib
import hmac
import secrets
from unittest.mock import AsyncMock
import pytest
import jwt
import httpx
import pytest_asyncio
from api.app import app
from api.auth import verify
from bot import config, db, utils as t


def sign(token, at):
    data = dict(first_name="Ana", auth_date=at, id=123)
    raw = f"auth_date={at}\nfirst_name=Ana\nid=123"
    return {
        **data,
        "hash": hmac.new(
            hashlib.sha256(token.encode()).digest(), raw.encode(), hashlib.sha256
        ).hexdigest(),
    }


def test_verify():
    token = secrets.token_hex(32)
    d = sign(token, 1000)
    assert verify(d, token, 1010)
    assert not verify(d, token, 1400)
    assert not verify({**d, "id": 999}, token, 1000)
    assert not verify(d, "invalid", 1000)


@pytest_asyncio.fixture
async def web(monkeypatch):
    for k, v in dict(
        PANEL="https://testserver",
        OWNER=999,
        SECRET=secrets.token_hex(32),
        TOKEN=secrets.token_hex(32),
    ).items():
        monkeypatch.setattr(config, k, v)
    monkeypatch.setattr(db, "put", AsyncMock())
    monkeypatch.setattr(db, "one", AsyncMock(return_value={"active": True}))
    monkeypatch.setattr(t, "role", AsyncMock(return_value="moderator"))
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url=config.PANEL,
        headers={"Origin": config.PANEL, "X-Aegis": "1"},
    ) as client:
        yield client


async def login(web):
    r = await web.post("/api/auth/login", json=sign(config.TOKEN, int(time.time())))
    assert r.status_code == 200
    assert "HttpOnly" in r.headers["set-cookie"] and "Secure" in r.headers["set-cookie"]


@pytest.mark.asyncio
async def test_roles(web):
    assert (await web.get("/api/docs")).status_code == 401
    assert (await web.get("/api/groups/-123/log")).status_code == 401
    await login(web)
    assert (await web.get("/api/global")).status_code == 403
    assert (await web.get("/api/openapi.json")).status_code == 403
    assert (
        await web.patch("/api/groups/-123/settings", json={"xp": 2})
    ).status_code == 403
    assert (
        await web.post("/api/groups/-123/members/456", json={"action": "ban"})
    ).status_code == 403
    assert (await web.post("/api/groups/-123/broadcast", json={})).status_code == 403
    t.role.return_value = None
    assert (await web.get("/api/groups/-123/dashboard")).status_code == 403


@pytest.mark.asyncio
async def test_csrf_and_expiry(web):
    assert (
        await web.post(
            "/api/auth/login", json={}, headers={"origin": "https://elsewhere.example"}
        )
    ).status_code == 403
    web.cookies.set(
        "session",
        jwt.encode(
            dict(exp=1, jti="s", sub="123", name="Ana"),
            config.SECRET,
            algorithm="HS256",
        ),
    )
    assert (await web.get("/api/me")).status_code == 401


@pytest.mark.asyncio
async def test_documentation(web, monkeypatch):
    monkeypatch.setattr(config, "OWNER", 123)
    await login(web)
    assert (await web.get("/api/docs")).status_code == 200
    paths = (await web.get("/api/openapi.json")).json()["paths"]
    assert "/api/groups/{c}/broadcast" in paths and "/api/global" in paths


@pytest.mark.asyncio
async def test_health(web, monkeypatch):
    monkeypatch.setattr(db, "get", AsyncMock(return_value=[]))
    monkeypatch.setattr(app.state, "polling", lambda: True, raising=False)
    assert (await web.get("/health")).json() == {"db": True, "bot": True}


@pytest.mark.asyncio
async def test_owner_scope(web, monkeypatch):
    paths = [
        ("GET", "/api/global"),
        ("GET", "/api/owner/users"),
        ("GET", "/api/owner/log"),
        ("GET", "/api/owner/broadcasts"),
        ("POST", "/api/owner/broadcasts"),
        ("DELETE", "/api/owner/broadcasts/" + str(db.uid())),
        ("POST", "/api/owner/sign-out-others"),
    ]
    for method, path in paths:
        assert (await web.request(method, path)).status_code == 401
    await login(web)
    t.role.return_value = "owner"
    for method, path in paths:
        assert (await web.request(method, path)).status_code == 403
    monkeypatch.setattr(config, "OWNER", 123)
    mock = AsyncMock(return_value=[])
    monkeypatch.setattr(db, "get", mock)
    assert (await web.get("/api/owner/users?q=123&page=2")).status_code == 200
    mock.assert_awaited_with(
        "members", order="user_id,chat_id", offset=50, limit=26, user_id="eq.123"
    )
    assert (await web.get("/api/owner/users?q=a,b)")).status_code == 422
    assert (await web.get("/api/owner/users?scope=panel_sessions")).status_code == 422
    assert (await web.get("/api/owner/log?source=web&chat_id=-12")).status_code == 200
    assert mock.await_args.kwargs["chat_id"] == "eq.-12"
    assert mock.await_args.kwargs["source"] == "eq.web"
    monkeypatch.setattr(db, "request", AsyncMock(return_value=[]))
    assert (await web.post("/api/owner/sign-out-others")).status_code == 200
    args = db.request.await_args
    assert args.args == ("DELETE", "panel_sessions")
    assert args.kwargs["user_id"] == "eq.123"
    sid = jwt.decode(web.cookies.get("session"), config.SECRET, algorithms=["HS256"])[
        "jti"
    ]
    assert args.kwargs["id"] == "neq." + sid
    assert db.put.await_args.kwargs["source"] == "web"


@pytest.mark.asyncio
async def test_owner_announcement(web, monkeypatch):
    monkeypatch.setattr(config, "OWNER", 123)
    await login(web)
    payload = dict(body="News", target="groups", due=db.now().isoformat())
    monkeypatch.setattr(db, "put", AsyncMock(return_value={"id": db.uid()}))
    assert (await web.post("/api/owner/broadcasts", json=payload)).status_code == 200
    assert db.put.await_args_list[0].kwargs["chat_id"] is None
    assert db.put.await_args_list[0].kwargs["admin_id"] == 123
    assert db.put.await_args.kwargs["action"] == "global_broadcast"
    monkeypatch.setattr(db, "request", AsyncMock(return_value=[]))
    assert (
        await web.delete("/api/owner/broadcasts/" + str(db.uid()))
    ).status_code == 409
    assert db.request.await_args.kwargs["due"].startswith("gt.")
    assert db.request.await_args.kwargs["chat_id"] == "is.null"


@pytest.mark.asyncio
async def test_group_delivery_cursor(monkeypatch):
    from api.routes import broadcast

    monkeypatch.setattr(config, "OWNER", 123)
    job = dict(
        id=db.uid(),
        chat_id=None,
        admin_id=123,
        target="groups",
        body="Hello",
        media=None,
        sent=50,
        failed=0,
        cursor_id=-50,
    )
    monkeypatch.setattr(
        db,
        "get",
        AsyncMock(side_effect=[[job], [{"chat_id": -51}], [{**job, "admin_id": 234}]]),
    )
    monkeypatch.setattr(db, "patch", AsyncMock())
    monkeypatch.setattr(t, "send", AsyncMock())
    await broadcast.deliver()
    assert db.get.await_args.kwargs["chat_id"] == "lt.-50"
    assert db.get.await_args.kwargs["active"] == "eq.true"
    assert db.patch.await_args.args[1] == dict(
        sent=51, failed=0, cursor_id=-51, complete=True
    )
    await broadcast.deliver()
    t.send.assert_awaited_once_with(-51, "Hello", None, g=None)
    assert db.patch.await_args.args[1]["failed"] == 1


@pytest.mark.asyncio
async def test_interrupted_announcement(monkeypatch):
    from api.routes import broadcast

    monkeypatch.setattr(config, "OWNER", 123)
    job = dict(
        id=db.uid(),
        chat_id=None,
        admin_id=123,
        target="users",
        body="Hello",
        media=None,
        sent=0,
        failed=0,
        cursor_id=0,
    )
    monkeypatch.setattr(
        db, "get", AsyncMock(side_effect=[[job], [{"user_id": 51}, {"user_id": 52}]])
    )
    monkeypatch.setattr(db, "patch", AsyncMock())
    monkeypatch.setattr(db, "error", AsyncMock())
    monkeypatch.setattr(t, "send", AsyncMock(side_effect=[True, TimeoutError()]))
    await broadcast.deliver()
    db.patch.assert_awaited_once_with(
        "broadcasts", dict(sent=1, failed=0, cursor_id=51), id=job["id"]
    )
    db.error.assert_awaited_once()


def launch(token, at, uid=321):
    import json
    from urllib.parse import urlencode

    fields = {
        "user": json.dumps(
            dict(id=uid, first_name="Mina ❄", username="yuki_member"),
            ensure_ascii=False,
        ),
        "auth_date": str(at),
        "query_id": "query+id=",
        "chat_type": "sender",
        "signature": "additional-telegram-field",
    }
    message = "\n".join(f"{k}={fields[k]}" for k in sorted(fields))
    secret = hmac.digest(b"WebAppData", token.encode(), "sha256")
    fields["hash"] = hmac.digest(secret, message.encode(), "sha256").hex()
    return urlencode(fields)


def test_mini_signature():
    from api.auth import telegram_user

    token = secrets.token_hex()
    raw = launch(token, 1000)
    assert telegram_user(raw, token, 1010)["id"] == 321
    assert telegram_user(raw.replace("321", "999"), token, 1010) is None
    assert telegram_user(raw + "&user=forged", token, 1010) is None
    assert telegram_user(raw, token, 1301) is None
    assert telegram_user(raw, token, 969) is None
    assert telegram_user(raw, token + "1", 1010) is None
    assert telegram_user(launch(token, 1000, False), token, 1010) is None
    assert telegram_user("user=invalid&hash=invalid", token, 1010) is None


@pytest.mark.asyncio
async def test_mini_session_and_personal_data(web, monkeypatch):
    monkeypatch.setattr(db, "get", AsyncMock(return_value=[]))
    raw = launch(config.TOKEN, int(time.time()))
    assert (
        await web.post("/api/auth/mini", json={"init_data": raw + "x"})
    ).status_code == 401
    assert (await web.get("/api/personal")).status_code == 401
    await login(web)
    result = await web.post("/api/auth/mini", json={"init_data": raw})
    assert result.status_code == 200 and "set-cookie" not in result.headers
    web.headers["Authorization"] = "Bearer " + result.json()["token"]
    monkeypatch.setattr(db, "all_rows", AsyncMock(return_value=[]))
    monkeypatch.setattr(t, "role", AsyncMock(return_value=None))
    me = (await web.get("/api/me")).json()
    assert me == dict(name="Mina ❄", owner=False, groups=[])
    assert (await web.get("/api/groups/-100/dashboard")).status_code == 403
    assert (await web.get("/api/global")).status_code == 403
    assert (await web.get("/api/personal?user_id=999")).status_code == 200
    assert db.all_rows.await_args.kwargs["user_id"] == "eq.321"
    assert "settings" not in db.all_rows.await_args.kwargs["select"]
    web.headers["Authorization"] = "Bearer broken"
    assert (await web.get("/api/me")).status_code == 401
    assert (await web.get("/api/personal")).status_code == 401


@pytest.mark.asyncio
async def test_mini_framing(web, tmp_path, monkeypatch):
    from api import app as app_module

    (tmp_path / "index.html").write_text("Mini App")
    monkeypatch.setattr(app_module, "dist", tmp_path)
    mini = await web.get("/app")
    assert mini.status_code == 200
    assert "x-frame-options" not in mini.headers
    assert "https://web.telegram.org" in mini.headers["content-security-policy"]
    assert (await web.get("/owner")).headers["x-frame-options"] == "DENY"
    assert (await web.get("/")).headers["x-frame-options"] == "DENY"


@pytest.mark.asyncio
async def test_plan_catalog_access_and_versions(web, monkeypatch):
    from bot.plans import LEGACY

    path = "/api/owner/plans"
    saved = []

    async def read(table, **kwargs):
        if table == "yuki_orders":
            return []
        assert table == "mod_log" and kwargs["action"] == "eq.plan_catalog"
        return saved[: kwargs["limit"]]

    async def put(table, **kwargs):
        assert (
            table == "mod_log"
            and kwargs["source"] == "web"
            and kwargs["admin_id"] == 123
        )
        row = dict(id=db.uid(), created_at=db.now().isoformat(), **kwargs)
        saved.insert(0, row)
        return row

    monkeypatch.setattr(db, "get", read)
    assert (await web.get(path)).status_code == 401
    await login(web)
    t.role.return_value = "owner"
    assert (await web.get(path)).status_code == 403
    assert (
        await web.put(path, json={"revision": "initial", "plans": []})
    ).status_code == 403
    monkeypatch.setattr(config, "OWNER", 123)
    monkeypatch.setattr(db, "put", put)
    result = (await web.get(path)).json()
    assert result["revision"] == "initial"
    plan = {
        **LEGACY.model_dump(),
        "name": "Quarter",
        "days": 90,
        "state": "active",
        "prices": {"stars": 150, "razorpay": 19900},
    }
    payload = dict(plans=[plan], revision="initial")
    r = await web.put(path, json=payload)
    assert r.status_code == 200 and r.json()["plans"][0]["prices"]["stars"] == 150
    assert (await web.put(path, json=payload)).status_code == 409
    payload["revision"] = r.json()["revision"]
    plan.update(days=365, name="Annual")
    assert (await web.put(path, json=payload)).status_code == 200
    result = (await web.get(path)).json()
    assert result["plans"][0]["days"] == 365
    assert result["history"][0]["plans"][0]["days"] == 90
    web.headers["Authorization"] = "Bearer " + jwt.encode(
        dict(exp=int(time.time()) + 60, name="Ana", sub="123", jti=db.uid(), mini=True),
        config.SECRET,
        algorithm="HS256",
    )
    assert (await web.get(path)).status_code == 403
    assert (await web.put(path, json=payload)).status_code == 403


@pytest.mark.asyncio
async def test_owner_controls_bot_and_api_locks(web, monkeypatch):
    from bot import premium, plans
    from bot.handlers import commands
    from types import SimpleNamespace
    from datetime import timedelta

    monkeypatch.setattr(premium, "_cache", None)
    saved = []

    async def get(table, **q):
        assert table == "mod_log" and q["action"] == "eq.premium_locks"
        return saved

    async def record(c, actor, action, reason, source):
        assert c is None and actor[0] == 123 and source == "web"
        saved.insert(0, dict(id=db.uid(), reason=reason))
        return saved[0]

    monkeypatch.setattr(db, "get", get)
    monkeypatch.setattr(db, "log", record)
    monkeypatch.setattr(plans, "orders_available", AsyncMock(return_value=True))
    monkeypatch.setattr(plans, "current", AsyncMock(return_value=plans.initial()))
    monkeypatch.setattr(plans, "entitlement_for", AsyncMock(return_value=None))
    await login(web)
    path = "/api/owner/features"
    payload = {"revision": "initial", "locked": ["ai", "giveaway", "schedule"]}
    assert (await web.put(path, json=payload)).status_code == 403
    monkeypatch.setattr(config, "OWNER", 123)
    assert (await web.get(path)).json()["locked"] == []
    assert (
        await web.put(path, json={**payload, "locked": ["bogus"]})
    ).status_code == 422
    assert (await web.put(path, json=payload)).status_code == 200
    assert (await web.put(path, json=payload)).status_code == 409
    assert (await web.get("/api/access")).json()["locked"] == {}
    monkeypatch.setattr(config, "OWNER", 999)
    assert set((await web.get("/api/access")).json()["locked"]) == set(
        payload["locked"]
    )
    t.role.return_value = "admin"
    response = await web.patch(
        "/api/groups/-123/settings", json={"ai_moderation": True}
    )
    assert response.status_code == 403 and response.json()["premium"] == "ai"
    response = await web.post(
        "/api/groups/-123/engagement/giveaway",
        json={"body": "Gift", "due": db.now().isoformat()},
    )
    assert response.status_code == 403 and response.json()["premium"] == "giveaway"
    msg = SimpleNamespace(
        chat=SimpleNamespace(id=123), from_user=SimpleNamespace(id=123, full_name="Ana")
    )
    with pytest.raises(premium.Locked):
        await commands.command(
            msg,
            dict(chat_id=-123, s=config.Settings(), disabled_commands=[]),
            "remind",
            "20m call",
            "admin",
        )
    await premium.require(123, "faq")
    plans.entitlement_for.return_value = (plans.LEGACY, db.now() + timedelta(days=1))
    await premium.require(123, "ai")
    assert (await web.get("/api/access")).json()["locked"] == {}


@pytest.mark.asyncio
async def test_donation_separate_from_pass(web, monkeypatch):
    from bot import plans, billing
    from api.routes import pro
    from datetime import timedelta

    await login(web)
    monkeypatch.setattr(plans, "orders_available", AsyncMock(return_value=True))
    path = "/api/donations"
    assert (await web.post(path, json={"amount": 20})).status_code == 403
    response = await web.post(
        "/api/auth/mini", json={"init_data": launch(config.TOKEN, int(time.time()))}
    )
    web.headers["Authorization"] = "Bearer " + response.json()["token"]
    for bad in [0, -1, 10001, 1.5, True]:
        assert (await web.post(path, json={"amount": bad})).status_code == 422
    row = dict(
        id=db.uid(),
        user_id=321,
        amount=50,
        currency="XTR",
        provider="stars",
        created_at=db.now().isoformat(),
        expires_at=(db.now() + timedelta(minutes=10)).isoformat(),
        state="pending",
        checkout={
            "terms": {"name": "Support Yuki", "kind": "donation", "days": 0},
            "invoice": "https://t.me/test",
        },
    )
    monkeypatch.setattr(billing, "create", AsyncMock(return_value=row))
    response = await web.post(path, json={"amount": 50})
    assert (
        response.status_code == 200 and response.json()["terms"]["kind"] == "donation"
    )
    billing.create.assert_awaited_once_with(
        321, "stars", (50, "XTR"), row["checkout"]["terms"]
    )
    assert (
        plans.entitlement([dict(row, paid_at=db.now().isoformat())], db.now()) is None
    )
    monkeypatch.setattr(
        db, "rpc", AsyncMock(return_value=[dict(user_id=321, stars=50, donations=1)])
    )
    assert (await web.get(path)).json() == dict(
        ready=True, leaders=[dict(alias=pro.alias(321), stars=50, donations=1)]
    )
