import secrets
import uuid
from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, HTTPException, Request, Response, status
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError

from app.api.dependencies import CurrentUser, SessionDep
from app.core.config import get_settings
from app.core.security import (
    create_access_token,
    create_refresh_token,
    hash_password,
    hash_refresh_token,
    verify_password,
)
from app.models.refresh_token import RefreshToken
from app.models.user import User
from app.schemas.auth import LoginRequest, RegisterRequest
from app.schemas.user import UserRead

router = APIRouter(prefix="/auth")
settings = get_settings()
ACCESS_COOKIE = "knowbase_access"
REFRESH_COOKIE = "knowbase_refresh"
CSRF_COOKIE = "knowbase_csrf"


def cookie_options() -> dict:
    return {
        "secure": settings.app_env == "production",
        "httponly": True,
        "samesite": "lax",
        "path": "/",
    }


def set_session_cookies(response: Response, user_id: uuid.UUID, refresh_token: str) -> None:
    options = cookie_options()
    response.set_cookie(
        ACCESS_COOKIE,
        create_access_token(user_id),
        max_age=settings.access_token_expire_minutes * 60,
        **options,
    )
    response.set_cookie(
        REFRESH_COOKIE,
        refresh_token,
        max_age=settings.refresh_token_expire_days * 86400,
        **options,
    )


def clear_session_cookies(response: Response) -> None:
    options = cookie_options()
    response.delete_cookie(
        ACCESS_COOKIE,
        path="/",
        secure=options["secure"],
        httponly=True,
        samesite="lax",
    )
    response.delete_cookie(
        REFRESH_COOKIE,
        path="/",
        secure=options["secure"],
        httponly=True,
        samesite="lax",
    )


async def issue_refresh_token(
    session: SessionDep,
    user: User,
    family_id: uuid.UUID | None = None,
) -> str:
    raw_refresh_token = create_refresh_token()
    session.add(
        RefreshToken(
            user_id=user.id,
            token_hash=hash_refresh_token(raw_refresh_token),
            family_id=family_id or uuid.uuid4(),
            expires_at=datetime.now(UTC) + timedelta(days=settings.refresh_token_expire_days),
        )
    )
    await session.commit()
    return raw_refresh_token


@router.get("/csrf")
async def get_csrf_token(request: Request, response: Response) -> dict[str, str]:
    token = request.cookies.get(CSRF_COOKIE) or secrets.token_urlsafe(32)
    response.set_cookie(
        CSRF_COOKIE,
        token,
        max_age=settings.refresh_token_expire_days * 86400,
        secure=settings.app_env == "production",
        httponly=False,
        samesite="lax",
        path="/",
    )
    return {"csrf_token": token}


@router.post("/register", status_code=status.HTTP_201_CREATED)
async def register(
    payload: RegisterRequest,
    session: SessionDep,
    response: Response,
) -> dict[str, bool]:
    user = User(
        email=str(payload.email).lower(),
        full_name=payload.full_name,
        password_hash=hash_password(payload.password),
    )
    session.add(user)
    try:
        await session.flush()
        refresh_token = await issue_refresh_token(session, user)
        set_session_cookies(response, user.id, refresh_token)
        return {"authenticated": True}
    except IntegrityError:
        await session.rollback()
        raise HTTPException(
            status_code=409,
            detail="An account with this email already exists",
        ) from None


@router.post("/login")
async def login(payload: LoginRequest, session: SessionDep, response: Response) -> dict[str, bool]:
    user = await session.scalar(select(User).where(User.email == str(payload.email).lower()))
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid email or password")
    if not user.is_active:
        raise HTTPException(status_code=403, detail="This account is inactive")
    refresh_token = await issue_refresh_token(session, user)
    set_session_cookies(response, user.id, refresh_token)
    return {"authenticated": True}


@router.post("/refresh")
async def refresh(request: Request, response: Response, session: SessionDep) -> dict[str, bool]:
    raw_token = request.cookies.get(REFRESH_COOKIE)
    if not raw_token:
        raise HTTPException(status_code=401, detail="Refresh session is missing")
    record = await session.scalar(
        select(RefreshToken)
        .where(RefreshToken.token_hash == hash_refresh_token(raw_token))
        .with_for_update()
    )
    if record is None:
        raise HTTPException(status_code=401, detail="Invalid refresh session")
    if record.revoked_at is not None:
        await session.execute(
            update(RefreshToken)
            .where(RefreshToken.family_id == record.family_id, RefreshToken.revoked_at.is_(None))
            .values(revoked_at=datetime.now(UTC))
        )
        await session.commit()
        clear_session_cookies(response)
        raise HTTPException(status_code=401, detail="Refresh token reuse detected; sign in again")
    now = datetime.now(UTC)
    expires_at = record.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=UTC)
    if expires_at <= now:
        record.revoked_at = now
        await session.commit()
        clear_session_cookies(response)
        raise HTTPException(status_code=401, detail="Refresh session has expired")
    user = await session.get(User, record.user_id)
    if user is None or not user.is_active:
        clear_session_cookies(response)
        raise HTTPException(status_code=401, detail="Account is unavailable")
    record.revoked_at = now
    await session.flush()
    next_token = await issue_refresh_token(session, user, family_id=record.family_id)
    set_session_cookies(response, user.id, next_token)
    return {"authenticated": True}


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(request: Request, response: Response, session: SessionDep) -> Response:
    raw_token = request.cookies.get(REFRESH_COOKIE)
    if raw_token:
        record = await session.scalar(
            select(RefreshToken).where(RefreshToken.token_hash == hash_refresh_token(raw_token))
        )
        if record is not None and record.revoked_at is None:
            record.revoked_at = datetime.now(UTC)
            await session.commit()
    clear_session_cookies(response)
    return response


@router.get("/me", response_model=UserRead)
async def read_current_user(user: CurrentUser) -> User:
    return user
