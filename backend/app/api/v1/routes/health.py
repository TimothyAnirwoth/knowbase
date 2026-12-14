from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db_session

router = APIRouter()


@router.get("/health", summary="Application liveness")
async def liveness() -> dict[str, str]:
    """Confirm that the API process is running."""
    return {"status": "ok"}


@router.get("/health/ready", summary="Application readiness")
async def readiness(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> dict[str, str]:
    """Confirm that the API can reach its database."""
    await session.execute(text("SELECT 1"))
    return {"status": "ok", "database": "connected"}
