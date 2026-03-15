"""Async Celery task: update the personalized_question_bank for a user.

Triggered every N quizzes (configured by personalization_update_interval).
Runs in the background so the quiz submission endpoint stays fast.
"""

import asyncio
import uuid

import structlog
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.config import settings
from app.services.personalization_service import PersonalizationService
from app.tasks.celery_app import celery_app

logger = structlog.get_logger()


def _get_async_session() -> async_sessionmaker[AsyncSession]:
    engine = create_async_engine(settings.database_url, pool_size=5)
    return async_sessionmaker(engine, expire_on_commit=False)


async def _run_update(user_id_str: str) -> int:
    session_factory = _get_async_session()
    async with session_factory() as session:
        try:
            service = PersonalizationService(session)
            count = await service.update_personalized_bank(uuid.UUID(user_id_str))
            await session.commit()
            return count
        except Exception:
            await session.rollback()
            raise


@celery_app.task(name="update_personalization", bind=True, max_retries=3)
def update_personalization_task(self, user_id: str) -> dict:
    try:
        count = asyncio.run(_run_update(user_id))
        return {"status": "success", "user_id": user_id, "questions_updated": count}
    except Exception as exc:
        logger.exception("Personalization update failed", user_id=user_id)
        raise self.retry(exc=exc, countdown=30)
