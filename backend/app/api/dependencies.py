from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.embeddings import EmbeddingError, OpenAIEmbeddingClient
from app.ai.llm import OpenAIChatClient
from app.core.config import get_settings
from app.core.security import decode_access_token
from app.db.session import get_db_session
from app.models.user import User
from app.storage.local import LocalStorage

bearer_scheme = HTTPBearer(auto_error=False)
SessionDep = Annotated[AsyncSession, Depends(get_db_session)]


def get_storage() -> LocalStorage:
    settings = get_settings()
    return LocalStorage(settings.storage_local_path)


def get_embeddings() -> OpenAIEmbeddingClient:
    try:
        settings = get_settings()
        if settings.embedding_provider != "openai" or not settings.embedding_api_key:
            raise EmbeddingError("Embedding provider is not configured")
        return OpenAIEmbeddingClient(
            api_key=settings.embedding_api_key,
            model=settings.embedding_model,
        )
    except EmbeddingError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Embedding provider is not configured",
        ) from None


def get_llm() -> OpenAIChatClient:
    settings = get_settings()
    if settings.llm_provider != "openai" or not settings.llm_api_key:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Answer generation provider is not configured",
        )
    return OpenAIChatClient(api_key=settings.llm_api_key, model=settings.llm_model)


StorageDep = Annotated[LocalStorage, Depends(get_storage)]
EmbeddingsDep = Annotated[OpenAIEmbeddingClient, Depends(get_embeddings)]
LLMDep = Annotated[OpenAIChatClient, Depends(get_llm)]


async def get_current_user(
    request: Request,
    session: SessionDep,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
) -> User:
    unauthorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or missing access token",
        headers={"WWW-Authenticate": "Bearer"},
    )
    token = request.cookies.get("knowbase_access")
    if not token and credentials is not None:
        token = credentials.credentials
    if not token:
        raise unauthorized
    try:
        user_id = decode_access_token(token)
    except (jwt.InvalidTokenError, ValueError, KeyError):
        raise unauthorized from None
    user = await session.scalar(select(User).where(User.id == user_id))
    if user is None or not user.is_active:
        raise unauthorized
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]
