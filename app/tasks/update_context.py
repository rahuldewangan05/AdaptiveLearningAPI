"""Async Celery task: update context_dataset after every quiz submission.

Can be called synchronously during the request (current implementation)
or offloaded to Celery for heavy-traffic scenarios.
"""

import asyncio
import uuid

import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.config import settings
from app.models.quiz_attempt import QuizAttempt
from app.services.context_service import ContextService
from app.tasks.celery_app import celery_app

logger = structlog.get_logger()


def _get_async_session() -> async_sessionmaker[AsyncSession]:
    engine = create_async_engine(settings.database_url, pool_size=5)
    return async_sessionmaker(engine, expire_on_commit=False)


async def _run_context_update(user_id_str: str, attempt_id_str: str) -> int:
    session_factory = _get_async_session()
    async with session_factory() as session:
        try:
            result = await session.execute(
                select(QuizAttempt).where(
                    QuizAttempt.attempt_id == uuid.UUID(attempt_id_str)
                )
            )
            attempt = result.scalar_one_or_none()
            if attempt is None:
                logger.warning("Attempt not found for context update", attempt_id=attempt_id_str)
                return 0

            service = ContextService(session)
            updated = await service.update_context_after_quiz(
                uuid.UUID(user_id_str), attempt
            )
            await session.commit()
            return len(updated)
        except Exception:
            await session.rollback()
            raise


@celery_app.task(name="update_context", bind=True, max_retries=3)
def update_context_task(self, user_id: str, attempt_id: str) -> dict:
    try:
        count = asyncio.run(_run_context_update(user_id, attempt_id))
        return {"status": "success", "user_id": user_id, "topics_updated": count}
    except Exception as exc:
        logger.exception("Context update failed", user_id=user_id)
        raise self.retry(exc=exc, countdown=15)
