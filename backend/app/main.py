import secrets
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.v1.router import api_router
from app.core.config import get_settings
from app.db.session import engine

settings = get_settings()
SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    yield
    await engine.dispose()


app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    description="Document intelligence and knowledge management API.",
    lifespan=lifespan,
)


@app.middleware("http")
async def csrf_protection(request: Request, call_next):
    if request.method not in SAFE_METHODS and (
        request.url.path.endswith(
            ("/auth/register", "/auth/login", "/auth/refresh", "/auth/logout")
        )
        or "knowbase_access" in request.cookies
    ):
        cookie_token = request.cookies.get("knowbase_csrf")
        header_token = request.headers.get("X-CSRF-Token")
        if (
            not cookie_token
            or not header_token
            or not secrets.compare_digest(cookie_token, header_token)
        ):
            return JSONResponse(
                status_code=403,
                content={"detail": "CSRF token missing or invalid"},
            )
    return await call_next(request)


app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_origin],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["Content-Type", "X-CSRF-Token", "Authorization"],
)

app.include_router(api_router, prefix=settings.api_v1_prefix)
