"""Admin endpoints for managing the question bank (protected, manual operations)."""

import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.dependencies import get_db
from app.models.question import QuestionBank, Topic
from app.schemas.question import (
    QuestionBankResponse,
    QuestionCreate,
    TopicCreate,
    TopicResponse,
)

router = APIRouter()


# --- Topics ---


@router.post("/topics", response_model=TopicResponse, status_code=201)
async def create_topic(
    payload: TopicCreate,
    db: AsyncSession = Depends(get_db),
):
    existing = await db.execute(
        select(Topic).where(Topic.topic_name == payload.topic_name)
    )
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=409, detail="Topic already exists")

    topic = Topic(topic_name=payload.topic_name, category=payload.category)
    db.add(topic)
    await db.flush()
    return topic


@router.get("/topics", response_model=list[TopicResponse])
async def list_topics(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Topic).order_by(Topic.topic_name))
    return result.scalars().all()


# --- Questions ---


@router.post("/questions", response_model=QuestionBankResponse, status_code=201)
async def create_question(
    payload: QuestionCreate,
    db: AsyncSession = Depends(get_db),
):
    topic_result = await db.execute(
        select(Topic).where(Topic.topic_id == payload.topic_id)
    )
    topic = topic_result.scalar_one_or_none()
    if topic is None:
        raise HTTPException(status_code=404, detail="Topic not found")

    question = QuestionBank(
        topic_id=payload.topic_id,
        question=payload.question,
        option_a=payload.option_a,
        option_b=payload.option_b,
        option_c=payload.option_c,
        option_d=payload.option_d,
        correct_option=payload.correct_option,
        level=payload.level.value,
    )
    db.add(question)
    await db.flush()

    return QuestionBankResponse(
        question_id=question.question_id,
        question=question.question,
        option_a=question.option_a,
        option_b=question.option_b,
        option_c=question.option_c,
        option_d=question.option_d,
        correct_option=question.correct_option,
        topic_name=topic.topic_name,
        topic_id=question.topic_id,
        level=question.level,
        is_active=question.is_active,
    )


@router.get("/questions", response_model=list[QuestionBankResponse])
async def list_questions(
    topic_id: uuid.UUID | None = None,
    level: str | None = None,
    limit: int = 50,
    offset: int = 0,
    db: AsyncSession = Depends(get_db),
):
    query = (
        select(QuestionBank, Topic.topic_name)
        .join(Topic, QuestionBank.topic_id == Topic.topic_id)
        .where(QuestionBank.is_active.is_(True))
    )
    if topic_id:
        query = query.where(QuestionBank.topic_id == topic_id)
    if level:
        query = query.where(QuestionBank.level == level)

    query = query.offset(offset).limit(limit)
    result = await db.execute(query)

    return [
        QuestionBankResponse(
            question_id=q.question_id,
            question=q.question,
            option_a=q.option_a,
            option_b=q.option_b,
            option_c=q.option_c,
            option_d=q.option_d,
            correct_option=q.correct_option,
            topic_name=topic_name,
            topic_id=q.topic_id,
            level=q.level,
            is_active=q.is_active,
        )
        for q, topic_name in result.all()
    ]


@router.patch("/questions/{question_id}/deactivate")
async def deactivate_question(
    question_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(QuestionBank).where(QuestionBank.question_id == question_id)
    )
    question = result.scalar_one_or_none()
    if question is None:
        raise HTTPException(status_code=404, detail="Question not found")

    question.is_active = False
    await db.flush()
    return {"status": "deactivated", "question_id": str(question_id)}
