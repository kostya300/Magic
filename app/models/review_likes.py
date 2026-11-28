from sqlalchemy import Column, Integer, Boolean, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database import Base

class ReviewLike(Base):
    __tablename__ = 'review_likes'
    id = Column(Integer, primary_key=True, index=True)
    review_id = Column(Integer, ForeignKey('reviews.id'),nullable=False)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    is_like = Column(Boolean, nullable=False)  # True = лайк, False = дизлайк
    # Один пользователь может лайкнуть только один раз
    __table_args__ = (
        # Уникальность: один пользователь — один лайк на один отзыв
        # (будет в SQLAlchemy relationship)
    )
    review = relationship("Review", back_populates="likes")
    user = relationship("User", back_populates="review_likes")
