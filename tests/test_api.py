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
