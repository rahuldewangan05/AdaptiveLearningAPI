from contextlib import asynccontextmanager
from collections.abc import AsyncGenerator

import structlog
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.dependencies import shutdown_resources

logger = structlog.get_logger()


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    logger.info("Starting AdaptiveLearningAPI", env=settings.app_env)
    yield
    logger.info("Shutting down AdaptiveLearningAPI")
    await shutdown_resources()


def create_app() -> FastAPI:
    application = FastAPI(
        title=settings.app_name,
        description="Personalized adaptive learning system with LLM-driven quiz generation",
        version="0.1.0",
        lifespan=lifespan,
        docs_url="/docs" if not settings.is_production else None,
        redoc_url="/redoc" if not settings.is_production else None,
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=["*"] if not settings.is_production else [],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    from app.api.v1.router import api_v1_router

    application.include_router(api_v1_router, prefix=settings.api_v1_prefix)

    return application


app = create_app()
