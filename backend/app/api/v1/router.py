from fastapi import APIRouter

from app.api.v1.routes import auth, documents, health, knowledge_bases

api_router = APIRouter()
api_router.include_router(health.router, tags=["health"])
api_router.include_router(auth.router, tags=["authentication"])
api_router.include_router(knowledge_bases.router)
api_router.include_router(documents.router)
