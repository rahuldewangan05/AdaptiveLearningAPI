from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.dependencies import get_db, get_redis
from app.schemas.quiz import (
    QuizGenerateRequest,
    QuizGenerateResponse,
    QuizSubmitRequest,
    QuizSubmitResponse,
)
from app.services.quiz_service import QuizService

router = APIRouter()


@router.post("/generate", response_model=QuizGenerateResponse)
async def generate_quiz(
    request: QuizGenerateRequest,
    db: AsyncSession = Depends(get_db),
):
    try:
        redis_client = await get_redis()
    except Exception:
        redis_client = None

    service = QuizService(db, redis_client)
    try:
        return await service.generate_quiz(request.user_id)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.post("/submit", response_model=QuizSubmitResponse)
async def submit_quiz(
    request: QuizSubmitRequest,
    db: AsyncSession = Depends(get_db),
):
    try:
        redis_client = await get_redis()
    except Exception:
        redis_client = None

    service = QuizService(db, redis_client)
    try:
        return await service.submit_quiz(
            user_id=request.user_id,
            quiz_id=request.quiz_id,
            answers=request.answers,
        )
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
