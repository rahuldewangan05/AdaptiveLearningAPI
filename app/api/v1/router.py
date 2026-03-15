from fastapi import APIRouter

from app.api.v1.health import router as health_router
from app.api.v1.users import router as users_router
from app.api.v1.quiz import router as quiz_router
from app.api.v1.assessment import router as assessment_router
from app.api.v1.admin import router as admin_router

api_v1_router = APIRouter()

api_v1_router.include_router(health_router, tags=["Health"])
api_v1_router.include_router(users_router, prefix="/users", tags=["Users"])
api_v1_router.include_router(quiz_router, prefix="/quiz", tags=["Quiz"])
api_v1_router.include_router(assessment_router, prefix="/assessment", tags=["Assessment"])
api_v1_router.include_router(admin_router, prefix="/admin", tags=["Admin"])
