import os
from pathlib import Path
import httpx
from aiogram.exceptions import TelegramAPIError
from fastapi import FastAPI, Depends, Request
from fastapi.responses import JSONResponse, FileResponse
from fastapi.openapi.docs import get_swagger_ui_html
from fastapi.staticfiles import StaticFiles
from bot import config, db, premium
from . import auth
from .routes import (
    broadcast,
    global_admin,
    pro,
    dashboard,
    settings,
    members,
    moderation,
    content,
    engagement,
)

app = FastAPI(title="Aegis", docs_url=None, redoc_url=None, openapi_url=None)
for module in (
    broadcast,
    global_admin,
    pro,
    auth,
    dashboard,
    settings,
    members,
    moderation,
    content,
    engagement,
):
    app.include_router(module.router, prefix="/api")


@app.middleware("http")
async def protect(request: Request, call_next):
    if request.method not in ("GET", "HEAD", "OPTIONS"):
        if (
            request.headers.get("origin") != config.PANEL
            or request.headers.get("x-aegis") != "1"
        ):
            return JSONResponse({"detail": "Invalid request origin."}, 403)
        if int(request.headers.get("content-length", 0)) > 2000000:
            return JSONResponse({"detail": "Payload too large."}, 413)
    response = await call_next(request)
    if request.url.path == "/app":
        # Telegram Web embeds the Mini App in an iframe.
        response.headers["Content-Security-Policy"] = (
            "frame-ancestors https://web.telegram.org https://webk.telegram.org https://webz.telegram.org"
        )
        response.headers["Cache-Control"] = "no-store"
    else:
        response.headers["X-Frame-Options"] = "DENY"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "strict-origin"
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response


@app.exception_handler(PermissionError)
async def denied(request, e):
    if isinstance(e, premium.Locked):
        return JSONResponse({"detail": str(e), "premium": e.key}, 403)
    return JSONResponse({"detail": str(e)}, 403)


@app.exception_handler(ValueError)
async def invalid(request, e):
    return JSONResponse({"detail": str(e)[:300]}, 422)


@app.exception_handler(TelegramAPIError)
async def telegram(request, e):
    return JSONResponse({"detail": e.message[:200]}, 409)


@app.exception_handler(httpx.HTTPError)
async def unavailable(request, e):
    await db.error(e)
    return JSONResponse({"detail": "Data service temporarily unavailable."}, 503)


docs = (
    [] if os.getenv("PUBLIC_DOCS", "false").lower() == "true" else [Depends(auth.owner)]
)


@app.get("/api/docs", dependencies=docs, include_in_schema=False)
async def swagger():
    return get_swagger_ui_html(openapi_url="/api/openapi.json", title="Aegis API")


@app.get("/api/openapi.json", dependencies=docs, include_in_schema=False)
async def spec():
    return app.openapi()


@app.get("/health")
async def health():
    import asyncio

    ok = True
    try:
        await asyncio.wait_for(db.get("groups", select="chat_id", limit=1), 4)
    except Exception:
        ok = False
    running = getattr(app.state, "polling", lambda: False)()
    return JSONResponse(
        {"bot": running, "db": ok}, status_code=200 if running and ok else 503
    )


dist = Path(__file__).resolve().parents[1] / "frontend" / "dist"
app.mount("/assets", StaticFiles(directory=dist / "assets", check_dir=False))


@app.get("/leaderboard", include_in_schema=False)
@app.get("/pro", include_in_schema=False)
@app.get("/app", include_in_schema=False)
@app.get("/owner", include_in_schema=False)
@app.get("/", include_in_schema=False)
async def index():
    return FileResponse(dist / "index.html")
