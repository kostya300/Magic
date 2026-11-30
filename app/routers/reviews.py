# app/routers/reviews.py
from sqlalchemy.ext.asyncio import AsyncSession
from app.db_depends import get_async_db
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy import select, update, and_, func
from typing import Optional, List
from app.models.reviews import Review as ReviewModel
from app.models.users import User as UserModel
from app.models.products import Product as ProductModel
from app.schemas import ReviewInDB, ReviewCreate, ReviewUpdate
from app.auth import get_current_user
from app.auth import get_optional_current_user

from sqlalchemy.orm import selectinload
from app.models.review_likes import ReviewLike

router = APIRouter(
    prefix="/reviews",
    tags=["reviews"],
)


async def update_product_rating(db: AsyncSession, product_id: int) -> float:
    result = await db.execute(
        select(func.avg(ReviewModel.grade)).where(
            ReviewModel.product_id == product_id,
            ReviewModel.is_active == True
        )
    )
    avg_rating = result.scalar() or 0.0
    product = await db.get(ProductModel, product_id)
    if not product:
        raise HTTPException(status_code=404, detail="Product not found when updating rating")
    product.rating = avg_rating
    await db.flush()
    return avg_rating


async def add_like_counts(db: AsyncSession, reviews: list, current_user: UserModel = None) -> list:
    """Добавляет likes, dislikes и user_liked к каждому отзыву"""
    reviews_with_likes = []
    for r in reviews:
        likes_count = await db.scalar(
            select(func.count()).select_from(ReviewLike).where(
                ReviewLike.review_id == r.id,
                ReviewLike.is_like == True
            )
        )
        dislikes_count = await db.scalar(
            select(func.count()).select_from(ReviewLike).where(
                ReviewLike.review_id == r.id,
                ReviewLike.is_like == False
            )
        )
        
        # Проверяем лайкнул ли текущий пользователь
        user_liked = False
        if current_user:
            user_like_result = await db.scalars(
                select(ReviewLike).where(
                    ReviewLike.review_id == r.id,
                    ReviewLike.user_id == current_user.id
                )
            )
            user_like = user_like_result.first()
            print(f'DEBUG add_like_counts: review_id={r.id}, user_id={current_user.id}, user_like={user_like}, is_like={user_like.is_like if user_like else None}')
            user_liked = user_like.is_like if user_like else False
        
        review_dict = {
            "id": r.id,
            "user_id": r.user_id,
            "product_id": r.product_id,
            "comment": r.comment,
            "comment_date": r.comment_date,
            "grade": r.grade,
            "is_active": r.is_active,
            "user_name": r.user.name if r.user else None,
            "likes": likes_count or 0,
            "dislikes": dislikes_count or 0,
            "user_liked": user_liked,
            "is_owner": current_user.id == r.user_id if current_user else False,
        }
        reviews_with_likes.append(review_dict)
    return reviews_with_likes


# 1. GET /reviews/ - получить все активные отзывы
@router.get("/", status_code=status.HTTP_200_OK)
async def get_all_reviews(
        product_id: Optional[int] = Query(None, description="Фильтр по ID товара"),
        user_id: Optional[int] = Query(None, description="Фильтр по ID пользователя"),
        min_grade: Optional[int] = Query(None, ge=1, le=5, description="Минимальная оценка"),
        max_grade: Optional[int] = Query(None, ge=1, le=5, description="Максимальная оценка"),
        limit: int = Query(100, ge=1, le=1000, description="Количество записей"),
        offset: int = Query(0, ge=0, description="Смещение для пагинации"),
        db: AsyncSession = Depends(get_async_db),
        current_user: UserModel | None = Depends(get_optional_current_user)
):
    """
    Возвращает список всех активных отзывов.
    """
    stmt = select(ReviewModel).where(ReviewModel.is_active == True)

    if product_id:
        stmt = stmt.where(ReviewModel.product_id == product_id)
    if user_id:
        stmt = stmt.where(ReviewModel.user_id == user_id)
    if min_grade:
        stmt = stmt.where(ReviewModel.grade >= min_grade)
    if max_grade:
        stmt = stmt.where(ReviewModel.grade <= max_grade)

    stmt = stmt.options(selectinload(ReviewModel.user)).order_by(ReviewModel.comment_date.desc()).offset(offset).limit(limit)

    result = await db.execute(stmt)
    reviews = result.scalars().all()
    
    # Добавляем имена и лайки
    reviews_with_likes = await add_like_counts(db, reviews, current_user)
    
    return reviews_with_likes

# 2. GET /products/{product_id}/reviews/ - получить отзывы о конкретном товаре
@router.get("/products/{product_id}/reviews/", status_code=status.HTTP_200_OK)
async def get_product_reviews(
        product_id: int,
        limit: int = Query(100, ge=1, le=1000, description="Количество записей"),
        offset: int = Query(0, ge=0, description="Смещение для пагинации"),
        db: AsyncSession = Depends(get_async_db),
        current_user: UserModel | None = Depends(get_optional_current_user)
):
    """
    Возвращает список активных отзывов для указанного товара.
    """
    product_result = await db.scalars(
        select(ProductModel).where(
            and_(ProductModel.id == product_id, ProductModel.is_active == True)
        )
    )
    product = product_result.first()
    if not product:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Product not found or inactive"
        )

    stmt = select(ReviewModel).where(
        and_(
            ReviewModel.product_id == product_id,
            ReviewModel.is_active == True
        )
    ).options(selectinload(ReviewModel.user)).order_by(ReviewModel.comment_date.desc()).offset(offset).limit(limit)
    
    result = await db.execute(stmt)
    reviews = result.scalars().all()
    
    # Добавляем имена и лайки
    reviews_with_likes = await add_like_counts(db, reviews, current_user)
    
    return reviews_with_likes


# 3. POST /reviews/ - создать отзыв
@router.post("/", response_model=ReviewInDB, status_code=status.HTTP_201_CREATED)
async def create_review(
        review: ReviewCreate,
        db: AsyncSession = Depends(get_async_db),
        current_user: UserModel = Depends(get_current_user)
):
    """
    Создаёт новый отзыв (только для 'buyer').
    """
    if current_user.role != "buyer":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only buyers can create reviews"
        )

    product_result = await db.scalars(
        select(ProductModel).where(
            and_(ProductModel.id == review.product_id, ProductModel.is_active == True)
        )
    )
    if not product_result.first():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Product not found or inactive"
        )

    existing_review_result = await db.scalars(
        select(ReviewModel).where(
            and_(
                ReviewModel.user_id == current_user.id,
                ReviewModel.product_id == review.product_id,
                ReviewModel.is_active == True
            )
        )
    )
    if existing_review_result.first():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You have already reviewed this product"
        )

    if not (1 <= review.grade <= 5):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Grade must be between 1 and 5"
        )
    db_review = ReviewModel(
        **review.model_dump(),
        user_id=current_user.id,
        is_active=True
    )

    db.add(db_review)
    await db.flush()
    await db.refresh(db_review)
    new_rating = await update_product_rating(db, review.product_id)
    await db.commit()

    return {
        "id": db_review.id,
        "user_id": db_review.user_id,
        "product_id": db_review.product_id,
        "comment": db_review.comment,
        "comment_date": db_review.comment_date,
        "grade": db_review.grade,
        "is_active": db_review.is_active,
        "user_name": current_user.name,
        "rating": new_rating,
    }


# 4. DELETE /reviews/{review_id} - мягкое удаление отзыва (только admin)
@router.delete("/{review_id}", status_code=status.HTTP_200_OK)
async def delete_review(
        review_id: int,
        db: AsyncSession = Depends(get_async_db),
        current_user: UserModel = Depends(get_current_user)
):
    """
    Выполняет мягкое удаление отзыва (только для администратора).
    """
    if not current_user:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authenticated"
        )
    if current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only admin can delete reviews"
        )

    result = await db.scalars(
        select(ReviewModel).where(
            and_(ReviewModel.id == review_id, ReviewModel.is_active == True)
        )
    )
    review = result.first()

    if not review:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Review not found or already inactive"
        )


    product_id = review.product_id
    await db.execute(
        update(ReviewModel)
        .where(ReviewModel.id == review_id)
        .values(is_active=False)
    )
    await db.flush()
    await update_product_rating(db, product_id)
    await db.commit()
    return {"message": "Review deleted"}

# 5. PUT /reviews/{review_id} - обновление отзыва пользователем
@router.put("/{review_id}", response_model=ReviewInDB, status_code=status.HTTP_200_OK)
async def update_review(
        review_id: int,
        review_update: ReviewUpdate,
        db: AsyncSession = Depends(get_async_db),
        current_user: UserModel = Depends(get_current_user)
):
    """
    Обновляет существующий отзыв.
    Только автор отзыва может его редактировать.
    Ограничение по времени: 30 минут с момента создания.
    """
    import datetime as dt

    # 1. Получаем отзыв
    review = await db.get(ReviewModel, review_id)
    if not review:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Review not found"
        )

    # 2. Проверка: это автор отзыва?
    if review.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the author can update their review"
        )

    # 3. Проверка: не вышло ли 30 минут?
    time_diff = dt.datetime.now() - review.comment_date
    if time_diff.total_seconds() > 1800:  # 30 минут
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can only edit your review within 30 minutes of creation"
        )

    # 4. Soft-delete: если отзыв неактивен — нельзя редактировать
    if not review.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot update an inactive review"
        )

    # 5. Обновляем поля (только что прислали)
    if review_update.comment is not None:
        review.comment = review_update.comment
    if review_update.grade is not None:
        review.grade = review_update.grade

    # 6. Сохраняем
    await db.flush()

    # 7. Пересчитываем рейтинг товара
    await update_product_rating(db, review.product_id)
    await db.commit()

    # 8. Возвращаем обновлённый отзыв
    return {
        "id": review.id,
        "user_id": review.user_id,
        "product_id": review.product_id,
        "comment": review.comment,
        "comment_date": review.comment_date,
        "grade": review.grade,
        "is_active": review.is_active,
        "user_name": current_user.name,
    }


#like-Dislike

@router.post("/{review_id}/like")
async def toggle_like(review_id: int, db: AsyncSession = Depends(get_async_db),current_user: UserModel = Depends(get_current_user)):
    """
    Лайк/дизлайк отзыва.
    Если уже был лайк — убирает его (toggle).
    Если был дизлайк — меняет на лайк и наоборот.
    """
    # 1. Проверяем существование отзыва
    review = await db.get(ReviewModel, review_id)
    if not review:
        raise HTTPException(status_code=404, detail="Review not found")
    
    # 2. Ищем текущий лайк этого пользователя
    result = await db.scalars(
        select(ReviewLike).where(
            ReviewLike.review_id == review_id,
            ReviewLike.user_id == current_user.id
        )
    )
    existing_like = result.first()
    
    # 3. Если лайка нет — создаём лайк
    if not existing_like:
        new_like = ReviewLike(
            review_id=review_id,
            user_id=current_user.id,
            is_like=True
        )
        db.add(new_like)
        await db.flush()
    # 4. Если был лайк — убираем его
    elif existing_like.is_like:
        await db.delete(existing_like)
        await db.flush()
    # 5. Если был дизлайк — меняем на лайк
    else:
        existing_like.is_like = True
        await db.flush()
    
    # 6. Коммитим изменения
    await db.commit()
    
    # 7. Считаем лайки и дизлайки
    likes_count = await db.scalar(
        select(func.count()).select_from(ReviewLike).where(
            ReviewLike.review_id == review_id,
            ReviewLike.is_like == True
        )
    )
    dislikes_count = await db.scalar(
        select(func.count()).select_from(ReviewLike).where(
            ReviewLike.review_id == review_id,
            ReviewLike.is_like == False
        )
    )
    
    return {
        "likes": likes_count or 0,
        "dislikes": dislikes_count or 0,
        "user_liked": existing_like.is_like if existing_like else True,
        "user_disliked": not (existing_like.is_like if existing_like else True)
    }


@router.get("/{review_id}/like-stats")
async def get_like_stats(
        review_id: int,
        db: AsyncSession = Depends(get_async_db),
        current_user: UserModel | None = Depends(get_optional_current_user)
):
    """Получает статистику лайков и статус текущего пользователя"""

    # Считаем лайки и дизлайки
    likes_result = await db.scalar(
        select(func.count()).select_from(ReviewLike).where(
            ReviewLike.review_id == review_id,
            ReviewLike.is_like == True
        )
    )
    dislikes_result = await db.scalar(
        select(func.count()).select_from(ReviewLike).where(
            ReviewLike.review_id == review_id,
            ReviewLike.is_like == False
        )
    )

    # Проверяем лайкнул ли текущий пользователь
    user_like_result = await db.scalars(
        select(ReviewLike).where(
            ReviewLike.review_id == review_id,
            ReviewLike.user_id == current_user.id
        )
    )
    user_like = user_like_result.first()

    return {
        "likes": likes_result or 0,
        "dislikes": dislikes_result or 0,
        "user_liked": user_like.is_like if user_like else False,
        "user_disliked": not user_like.is_like if user_like else False
    }