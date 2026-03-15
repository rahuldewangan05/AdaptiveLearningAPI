import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.dependencies import get_db
from app.models.context import ContextDataset
from app.models.question import Topic
from app.models.quiz_attempt import QuizAttempt
from app.models.user import User
from app.schemas.user import UserCreate, UserProfile, UserResponse

router = APIRouter()


@router.post("/", response_model=UserResponse, status_code=201)
async def create_user(
    payload: UserCreate,
    db: AsyncSession = Depends(get_db),
):
    existing = await db.execute(select(User).where(User.email == payload.email))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=409, detail="Email already registered")

    user = User(email=payload.email, display_name=payload.display_name)
    db.add(user)
    await db.flush()
    return user


@router.get("/{user_id}", response_model=UserResponse)
async def get_user(
    user_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(User).where(User.user_id == user_id))
    user = result.scalar_one_or_none()
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    return user


@router.get("/{user_id}/profile", response_model=UserProfile)
async def get_user_profile(
    user_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(User).where(User.user_id == user_id))
    user = result.scalar_one_or_none()
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")

    # Topic strengths from context
    ctx_result = await db.execute(
        select(ContextDataset, Topic)
        .join(Topic, ContextDataset.topic_id == Topic.topic_id)
        .where(ContextDataset.user_id == user_id)
    )
    topic_strengths = {}
    for ctx, topic in ctx_result.all():
        topic_strengths[topic.topic_name] = ctx.level

    # Recent quiz performance
    attempts_result = await db.execute(
        select(QuizAttempt)
        .where(QuizAttempt.user_id == user_id)
        .order_by(QuizAttempt.completed_at.desc())
        .limit(10)
    )
    recent = [
        {
            "attempt_id": str(a.attempt_id),
            "score_pct": a.score_pct,
            "quiz_type": a.quiz_type,
            "completed_at": a.completed_at.isoformat() if a.completed_at else None,
        }
        for a in attempts_result.scalars().all()
    ]

    return UserProfile(
        user_id=user.user_id,
        email=user.email,
        display_name=user.display_name,
        iq_score=user.iq_score,
        is_onboarded=user.is_onboarded,
        pre_assessment_count=user.pre_assessment_count,
        total_quizzes_taken=user.total_quizzes_taken,
        created_at=user.created_at,
        topic_strengths=topic_strengths,
        recent_performance=recent,
    )


@router.get("/{user_id}/history")
async def get_quiz_history(
    user_id: uuid.UUID,
    limit: int = 20,
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(QuizAttempt)
        .where(QuizAttempt.user_id == user_id)
        .order_by(QuizAttempt.completed_at.desc())
        .limit(limit)
    )
    attempts = result.scalars().all()
    return [
        {
            "attempt_id": str(a.attempt_id),
            "quiz_type": a.quiz_type,
            "total_questions": a.total_questions,
            "correct_count": a.correct_count,
            "score_pct": a.score_pct,
            "difficulty_distribution": a.difficulty_distribution,
            "topic_scores": a.topic_scores,
            "completed_at": a.completed_at.isoformat() if a.completed_at else None,
        }
        for a in attempts
    ]
