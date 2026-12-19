import { useState, useEffect } from "react";
import '../../styles/components/productPage/Tabs.css';
import ReviewReply from '../ReviewReply/ReviewReply';

function Stars({ rating, size = 13, interactive = false, onRate }) {
  const [hovered, setHovered] = useState(0);

  return (
    <div className="tb-stars">
      {[1, 2, 3, 4, 5].map((i) => (
        <span
          key={i}
          className={`tb-star ${i <= (interactive ? (hovered || rating) : Math.round(rating)) ? "tb-star-filled" : ""}`}
          style={{ fontSize: size, cursor: interactive ? "pointer" : "default" }}
          onClick={() => interactive && onRate && onRate(i)}
          onMouseEnter={() => interactive && setHovered(i)}
          onMouseLeave={() => interactive && setHovered(0)}
        >
          ★
        </span>
      ))}
    </div>
  );
}

export default function Tabs({ product, reviewList = [], likedReviews = {}, onReviewAdded, onLikeUpdated, setReviews }) {
  const [activeTab, setActiveTab] = useState("desc");
  const [grade, setGrade] = useState(0);
  const [comment, setComment] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [submitSuccess, setSubmitSuccess] = useState(false);
  const [submitError, setSubmitError] = useState("");
  const [replyingTo, setReplyingTo] = useState(null);
  const [replyComment, setReplyComment] = useState("");
  const [replySubmitting, setReplySubmitting] = useState(false);
  const [replyError, setReplyError] = useState("");
  
  // Состояния для редактирования
  const [editingReviewId, setEditingReviewId] = useState(null);
  const [editComment, setEditComment] = useState("");
  const [editGrade, setEditGrade] = useState(0);
  const [editingSubmitting, setEditingSubmitting] = useState(false);
  
  // Хранилище ответов: { reviewId: [replies] }
  const [repliesMap, setRepliesMap] = useState({});

  const handleRate = (value) => {
    setGrade(value);
  };

  const handleToggleLike = async (reviewId) => {
    const token = localStorage.getItem("access_token");
    if (!token) {
      window.location.href = "/login";
      return;
    }

    try {
      const res = await fetch(`/reviews/${reviewId}/like`, {
        method: "POST",
        headers: { Authorization: `Bearer ${token}` }
      });

      console.log('Like response status:', res.status);
      if (res.ok) {
        // Перезагружаем отзывы
        if (onLikeUpdated) {
          onLikeUpdated();
        } else if (onReviewAdded) {
          onReviewAdded();
        }
      }
    } catch (err) {
      console.error("Like error:", err);
    }
  };

  const handleSubmit = async () => {
    if (grade === 0) {
      setSubmitError("Поставьте оценку");
      return;
    }
    if (!comment.trim()) {
      setSubmitError("Напишите отзыв");
      return;
    }

    const token = localStorage.getItem("access_token");
    if (!token) {
      window.location.href = "/login";
      return;
    }

    setSubmitting(true);
    setSubmitError("");

    try {
      const res = await fetch("/reviews/", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify({
          product_id: product.id,
          grade,
          comment: comment.trim(),
        }),
      });

      if (res.ok) {
        const newReview = await res.json();
        setGrade(0);
        setComment("");
        setSubmitSuccess(true);
        setTimeout(() => setSubmitSuccess(false), 3000);
        
        // Добавляем новый отзыв в список мгновенно
        const formattedReview = {
          ...newReview,
          likes: 0,
          dislikes: 0,
          user_liked: false,
        };
        setReviews(prev => [formattedReview, ...prev]);
        
        // Обновляем счётчик отзывов на продукте
        if (onReviewAdded) onReviewAdded(newReview.rating);
      } else {
        const data = await res.json();
        setSubmitError(data.detail || "Ошибка при отправке отзыва");
      }
    } catch (err) {
      setSubmitError("Не удалось отправить отзыв");
      console.error(err);
    } finally {
      setSubmitting(false);
    }
  };

  // --- Редактирование отзыва ---
  const startEditing = (review) => {
    setEditingReviewId(review.id);
    setEditComment(review.comment || "");
    setEditGrade(review.grade);
  };

  const cancelEditing = () => {
    setEditingReviewId(null);
    setEditComment("");
    setEditGrade(0);
  };

  const handleSaveEdit = async (reviewId) => {
    if (editGrade === 0) {
      setSubmitError("Поставьте оценку");
      return;
    }
    if (!editComment.trim()) {
      setSubmitError("Напишите отзыв");
      return;
    }

    const token = localStorage.getItem("access_token");
    if (!token) {
      window.location.href = "/login";
      return;
    }

    setEditingSubmitting(true);
    setSubmitError("");

    try {
      const res = await fetch(`/reviews/${reviewId}`, {
        method: "PUT",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify({
          comment: editComment.trim(),
          grade: editGrade,
        }),
      });

      if (res.ok) {
        const updated = await res.json();
        // Обновляем отзыв в списке
        setReviews(prev =>
          prev.map(r =>
            r.id === reviewId
              ? { ...r, comment: updated.comment, grade: updated.grade }
              : r
          )
        );
        cancelEditing();
      } else {
        const data = await res.json();
        setSubmitError(data.detail || "Ошибка при сохранении");
      }
    } catch (err) {
      setSubmitError("Не удалось сохранить");
      console.error(err);
    } finally {
      setEditingSubmitting(false);
    }
  };

  // --- Ответы на комментарии ---
  const loadReplies = async (reviewId) => {
    if (repliesMap[reviewId]) return; // Уже загружены
    
    const token = localStorage.getItem("access_token");
    try {
      const res = await fetch(`/reviews/${reviewId}/replies`, {
        headers: token ? { Authorization: `Bearer ${token}` } : {}
      });
      if (res.ok) {
        const replies = await res.json();
        setRepliesMap(prev => ({ ...prev, [reviewId]: replies }));
      }
    } catch (err) {
      console.error("Error loading replies:", err);
    }
  };

  const handleReplyAdded = (reviewId, newReply) => {
    if (newReply && newReply._replies) {
      // Это обновление списка ответов (после редактирования/удаления)
      setRepliesMap(prev => ({ ...prev, [reviewId]: newReply._replies }));
    } else if (newReply) {
      // Это новый ответ
      setRepliesMap(prev => ({
        ...prev,
        [reviewId]: [...(prev[reviewId] || []), newReply]
      }));
    }
  };
  
  // Загружаем ответы для всех отзывов при монтировании
  useEffect(() => {
    reviewList.forEach(r => loadReplies(r.id));
  }, [reviewList.length]);

  const formatDate = (dateStr) => {
    if (!dateStr) return "";
    const d = new Date(dateStr);
    return d.toLocaleDateString("ru-RU", {
      day: "2-digit",
      month: "2-digit",
      year: "numeric",
    });
  };

  const tabs = [
    { key: "desc", label: "Описание" },
    { key: "specs", label: "Характеристики" },
    { key: "reviews", label: `Отзывы (${reviewList.length})` },
  ];

  return (
    <div className="tb-wrapper">
      <div className="tb-header">
        {tabs.map((tab) => (
          <button
            key={tab.key}
            onClick={() => setActiveTab(tab.key)}
            className={`tb-tab ${activeTab === tab.key ? "tb-tab-active" : ""}`}
          >
            {tab.label}
          </button>
        ))}
      </div>

      {/* Description */}
      {activeTab === "desc" && (
        <div className="tb-content tb-content-desc">
          <p className="tb-text">
            {product?.description || "Описание товара отсутствует."}
          </p>
        </div>
      )}

      {/* Specs */}
      {activeTab === "specs" && product?.specs && (
        <div className="tb-content tb-content-specs">
          <div className="tb-specs-grid">
            {product.specs.map((spec) => (
              <div key={spec.label} className="tb-spec-row">
                <span className="tb-spec-label">{spec.label}</span>
                <span className="tb-spec-value">{spec.value}</span>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Reviews */}
      {activeTab === "reviews" && (
        <div className="tb-content tb-content-reviews">
          {/* Review form */}
          <div className="tb-review-form">
            <h3 className="tb-review-form-title">Оставить отзыв</h3>

            {submitSuccess && (
              <div className="tb-review-success">
                Спасибо! Ваш отзыв успешно отправлен.
              </div>
            )}

            {submitError && (
              <div className="tb-review-error">{submitError}</div>
            )}

            <div className="tb-review-form-row">
              <span className="tb-review-form-label">Ваша оценка:</span>
              <Stars rating={grade} interactive onRate={handleRate} size={24} />
            </div>

            <textarea
              className="tb-review-form-textarea"
              placeholder="Напишите ваш отзыв о товаре..."
              value={comment}
              onChange={(e) => setComment(e.target.value)}
              rows={4}
            />

            <button
              className="tb-review-form-btn"
              onClick={handleSubmit}
              disabled={submitting}
            >
              {submitting ? "Отправка..." : "Отправить"}
            </button>
          </div>

          {/* Reviews list */}
          {reviewList.length > 0 ? (
            <div className="tb-reviews-list">
              {reviewList.map((r) => {
                const isEditing = editingReviewId === r.id;

                return (
                  <div key={r.id} className="tb-review-card">
                    <div className="tb-review-header">
                      <div>
                        <p className="tb-review-author">
                          {r.user_name || r.user_id || "Пользователь"}
                        </p>
                        <p className="tb-review-date">{formatDate(r.comment_date)}</p>
                      </div>
                      <Stars rating={r.grade} size={13} />
                    </div>

                    {isEditing ? (
                      <div>
                        <textarea
                          className="tb-review-form-textarea"
                          value={editComment}
                          onChange={(e) => setEditComment(e.target.value)}
                          rows={4}
                          style={{ width: "100%", marginBottom: "8px", padding: "8px" }}
                        />
                        <div style={{ marginBottom: "8px" }}>
                          <label style={{ marginRight: "8px" }}>Оценка:</label>
                          <Stars
                            rating={editGrade}
                            interactive
                            onRate={setEditGrade}
                            size={20}
                          />
                        </div>
                        <button
                          onClick={() => handleSaveEdit(r.id)}
                          disabled={editingSubmitting}
                          style={{ marginRight: "8px", padding: "4px 12px" }}
                        >
                          {editingSubmitting ? "Сохранение..." : "Сохранить"}
                        </button>
                        <button
                          onClick={cancelEditing}
                          style={{ padding: "4px 12px" }}
                        >
                          Отмена
                        </button>
                      </div>
                    ) : (
                      <p className="tb-review-text">{r.comment}</p>
                    )}

                    <div className="tb-review-actions">
                      <button
                        className={`tb-like-btn ${likedReviews[r.id] ? 'tb-liked' : ''}`}
                        onClick={() => handleToggleLike(r.id)}
                      >
                        <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill={likedReviews[r.id] ? "currentColor" : "none"} stroke="currentColor" strokeWidth="2">
                          <path d="M20.84 4.61a5.5 5.5 0 0 0-7.78 0L12 5.67l-1.06-1.06a5.5 5.5 0 0 0-7.78 7.78l1.06 1.06L12 21.23l7.78-7.78 1.06-1.06a5.5 5.5 0 0 0 0-7.78z"/>
                        </svg>
                        <span className="tb-like-count">{r.likes || 0}</span>
                      </button>
                      
                      {/* Кнопка редактирования — только для автора */}
                      {r.is_owner === true && (
                        <span style={{ marginLeft: "12px", fontSize: "12px", color: "#888" }}>
                          <button
                            onClick={() => startEditing(r)}
                            style={{ background: 'none', border: 'none', cursor: 'pointer', color: '#888', padding: '0', fontSize: '12px' }}
                            title="Редактировать отзыв"
                          >
                            ред.
                          </button>
                        </span>
                      )}
                    </div>
                    
                    {/* Ответы на комментарий */}
                    <ReviewReply
                      reviewId={r.id}
                      replies={repliesMap[r.id] || []}
                      onReplyAdded={(newReply) => handleReplyAdded(r.id, newReply)}
                      currentUserId={null}
                    />
                  </div>
                );
              })}
            </div>
          ) : (
            <div className="tb-empty">
              <p className="tb-empty-text">Отзывов пока нет.</p>
              <p className="tb-empty-sub">
                Будьте первым, кто оставит отзыв!
              </p>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
