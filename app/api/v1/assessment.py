"""Pre-assessment endpoints — the 3-test onboarding pipeline for new users."""

import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.dependencies import get_db, get_redis
from app.models.user import User
from app.schemas.quiz import (
    QuizGenerateResponse,
    QuizSubmitRequest,
    QuizSubmitResponse,
)
from app.services.personalization_service import PersonalizationService
from app.services.quiz_service import QuizService
from app.services.similarity_service import SimilarityService
from app.utils.embeddings import generate_user_profile_embedding

router = APIRouter()


@router.post("/start", response_model=QuizGenerateResponse)
async def start_assessment(
    user_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
):
    """Start or continue the pre-assessment sequence.

    A new user must complete 3 pre-assessment quizzes before being onboarded.
    """
    result = await db.execute(select(User).where(User.user_id == user_id))
    user = result.scalar_one_or_none()
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")

    if user.is_onboarded:
        raise HTTPException(
            status_code=400,
            detail="User is already onboarded. Use /quiz/generate for regular quizzes.",
        )

    if user.pre_assessment_count >= settings.pre_assessment_count:
        raise HTTPException(
            status_code=400,
            detail="All pre-assessments completed. User needs to be finalized.",
        )

    try:
        redis_client = await get_redis()
    except Exception:
        redis_client = None

    service = QuizService(db, redis_client)
    return await service.generate_quiz(user_id)


@router.post("/submit", response_model=QuizSubmitResponse)
async def submit_assessment(
    request: QuizSubmitRequest,
    db: AsyncSession = Depends(get_db),
):
    """Submit a pre-assessment quiz and trigger onboarding if all 3 are done."""
    result = await db.execute(select(User).where(User.user_id == request.user_id))
    user = result.scalar_one_or_none()
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")

    try:
        redis_client = await get_redis()
    except Exception:
        redis_client = None

    service = QuizService(db, redis_client)
    quiz_result = await service.submit_quiz(
        user_id=request.user_id,
        quiz_id=request.quiz_id,
        answers=request.answers,
        quiz_type="pre_assessment",
    )

    await db.refresh(user)

    if user.pre_assessment_count >= settings.pre_assessment_count:
        await _finalize_onboarding(db, user)

    return quiz_result


async def _finalize_onboarding(db: AsyncSession, user: User) -> None:
    """After all pre-assessments, compute IQ, generate embedding, bootstrap personalization."""
    from app.models.quiz_attempt import QuizAttempt

    attempts_result = await db.execute(
        select(QuizAttempt)
        .where(
            QuizAttempt.user_id == user.user_id,
            QuizAttempt.quiz_type == "pre_assessment",
        )
        .order_by(QuizAttempt.completed_at.asc())
    )
    attempts = attempts_result.scalars().all()

    if not attempts:
        return

    # Compute IQ score as weighted average of pre-assessment performance
    total_correct = sum(a.correct_count for a in attempts)
    total_questions = sum(a.total_questions for a in attempts)
    raw_score = total_correct / total_questions if total_questions > 0 else 0.5

    # Normalize to an IQ-like scale (100 = average, std dev = 15)
    user.iq_score = round(100 + (raw_score - 0.5) * 60, 1)

    # Build aggregate topic scores for embedding
    aggregate_topic_scores: dict[str, dict] = {}
    for attempt in attempts:
        if attempt.topic_scores:
            for tid, scores in attempt.topic_scores.items():
                if tid not in aggregate_topic_scores:
                    aggregate_topic_scores[tid] = {"correct": 0, "total": 0, "level": "medium"}
                aggregate_topic_scores[tid]["correct"] += scores.get("correct", 0)
                aggregate_topic_scores[tid]["total"] += scores.get("total", 0)

    user.embedding = await generate_user_profile_embedding(user.iq_score, aggregate_topic_scores)

    # Try to bootstrap from a similar user
    similarity_service = SimilarityService(db)
    bootstrapped = await similarity_service.bootstrap_new_user(user)

    if not bootstrapped:
        personalization = PersonalizationService(db)
        await personalization.initialize_default_bank(user.user_id)

    user.is_onboarded = True
    await db.flush()
