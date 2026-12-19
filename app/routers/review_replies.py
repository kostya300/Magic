# app/routers/review_replies.py
from sqlalchemy.ext.asyncio import AsyncSession
from app.db_depends import get_async_db
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy import select, update, and_, func
from typing import Optional, List
from app.models.reviews import Review as ReviewModel
from app.models.review_replies import ReviewReply as ReviewReplyModel
from app.models.users import User as UserModel
from app.schemas import ReviewReplyCreate, ReviewReplyInDB
from app.auth import get_current_user, get_optional_current_user
from sqlalchemy.orm import selectinload
import datetime as dt

router = APIRouter(
    prefix="/reviews",
    tags=["review_replies"],
)


# 1. POST /reviews/{review_id}/replies - создать ответ на отзыв
@router.post("/{review_id}/replies", response_model=ReviewReplyInDB, status_code=status.HTTP_201_CREATED)
async def create_review_reply(
        review_id: int,
        reply: ReviewReplyCreate,
        db: AsyncSession = Depends(get_async_db),
        current_user: UserModel = Depends(get_current_user)
):
    """
    Создаёт ответ на отзыв.
    Только авторизованные пользователи могут отвечать.
    """
    # 1. Проверяем что отзыв существует
    review = await db.get(ReviewModel, review_id)
    if not review:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Review not found"
        )

    # 2. Проверяем что отзыв активен
    if not review.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot reply to an inactive review"
        )

    # 3. Создаём ответ
    db_reply = ReviewReplyModel(
        review_id=review_id,
        user_id=current_user.id,
        comment=reply.comment,
        is_active=True
    )

    db.add(db_reply)
    await db.flush()
    await db.refresh(db_reply)
    await db.commit()

    return {
        "id": db_reply.id,
        "review_id": db_reply.review_id,
        "user_id": db_reply.user_id,
        "comment": db_reply.comment,
        "comment_date": db_reply.comment_date,
        "is_active": db_reply.is_active,
        "user_name": current_user.name,
    }


# 2. GET /reviews/{review_id}/replies - получить все ответы на отзыв
@router.get("/{review_id}/replies", response_model=List[ReviewReplyInDB], status_code=status.HTTP_200_OK)
async def get_review_replies(
        review_id: int,
        limit: int = Query(50, ge=1, le=500, description="Количество ответов"),
        offset: int = Query(0, ge=0, description="Смещение для пагинации"),
        db: AsyncSession = Depends(get_async_db),
        current_user: UserModel | None = Depends(get_optional_current_user)
):
    """
    Возвращает все ответы на отзыв с пагинацией.
    """
    # 1. Проверяем что отзыв существует
    review = await db.get(ReviewModel, review_id)
    if not review:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Review not found"
        )

    # 2. Считаем общее количество
    total_result = await db.execute(
        select(func.count()).select_from(ReviewReplyModel).where(
            and_(
                ReviewReplyModel.review_id == review_id,
                ReviewReplyModel.is_active == True
            )
        )
    )
    total = total_result.scalar() or 0

    # 3. Получаем ответы
    stmt = (
        select(ReviewReplyModel)
        .where(
            and_(
                ReviewReplyModel.review_id == review_id,
                ReviewReplyModel.is_active == True
            )
        )
        .options(selectinload(ReviewReplyModel.user))
        .order_by(ReviewReplyModel.comment_date.asc())
        .offset(offset)
        .limit(limit)
    )

    result = await db.execute(stmt)
    replies = result.scalars().all()

    # 4. Формируем ответ
    replies_list = []
    for r in replies:
        replies_list.append({
            "id": r.id,
            "review_id": r.review_id,
            "user_id": r.user_id,
            "comment": r.comment,
            "comment_date": r.comment_date,
            "is_active": r.is_active,
            "user_name": r.user.name if r.user else None,
        })

    return replies_list


# 3. PUT /reviews/replies/{reply_id} - обновить свой ответ
@router.put("/replies/{reply_id}", response_model=ReviewReplyInDB, status_code=status.HTTP_200_OK)
async def update_review_reply(
        reply_id: int,
        reply_update: ReviewReplyCreate,
        db: AsyncSession = Depends(get_async_db),
        current_user: UserModel = Depends(get_current_user)
):
    """
    Обновляет существующий ответ.
    Только автор ответа может его редактировать.
    Ограничение по времени: 30 минут.
    """
    # 1. Получаем ответ
    reply = await db.get(ReviewReplyModel, reply_id)
    if not reply:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Reply not found"
        )

    # 2. Проверка: это автор ответа?
    if reply.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the author can update their reply"
        )

    # 3. Проверка: не вышло ли 30 минут? (UTC)
    now = dt.datetime.now(dt.timezone.utc)
    comment_date = reply.comment_date
    if comment_date.tzinfo is None:
        comment_date = comment_date.replace(tzinfo=dt.timezone.utc)

    if (now - comment_date).total_seconds() > 1800:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can only edit your reply within 30 minutes of creation"
        )

    # 4. Soft-delete: если ответ неактивен — нельзя редактировать
    if not reply.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot update an inactive reply"
        )

    # 5. Обновляем комментарий
    if reply_update.comment is not None:
        reply.comment = reply_update.comment

    # 6. Сохраняем
    await db.flush()
    await db.refresh(reply)
    await db.commit()

    return {
        "id": reply.id,
        "review_id": reply.review_id,
        "user_id": reply.user_id,
        "comment": reply.comment,
        "comment_date": reply.comment_date,
        "is_active": reply.is_active,
        "user_name": current_user.name,
    }


# 4. DELETE /reviews/replies/{reply_id} - удалить ответ (автор или admin)
@router.delete("/replies/{reply_id}", status_code=status.HTTP_200_OK)
async def delete_review_reply(
        reply_id: int,
        db: AsyncSession = Depends(get_async_db),
        current_user: UserModel = Depends(get_current_user)
):
    """
    Выполняет мягкое удаление ответа.
    Только автор или admin.
    """
    reply = await db.get(ReviewReplyModel, reply_id)
    if not reply:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Reply not found"
        )

    # Только автор или admin
    if reply.user_id != current_user.id and current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the author or admin can delete this reply"
        )

    # Мягкое удаление
    reply.is_active = False
    await db.flush()
    await db.commit()

    return {"message": "Reply deleted"}
