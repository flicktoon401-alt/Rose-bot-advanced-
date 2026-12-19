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
