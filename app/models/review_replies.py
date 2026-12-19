# app/models/review_replies.py
from sqlalchemy import Column, Integer, Text, DateTime, Boolean, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.sql import func
from app.database import Base


class ReviewReply(Base):
    __tablename__ = "review_replies"

    id = Column(Integer, primary_key=True, index=True)
    review_id = Column(Integer, ForeignKey("reviews.id", ondelete="CASCADE"), nullable=False)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    comment = Column(Text, nullable=True)
    comment_date = Column(DateTime, default=func.now())
    is_active = Column(Boolean, default=True)

    review = relationship("Review", back_populates="replies")
    user = relationship("User", back_populates="replies")

    def __repr__(self):
        return f"<ReviewReply(id={self.id}, review_id={self.review_id}, user_id={self.user_id})>"
