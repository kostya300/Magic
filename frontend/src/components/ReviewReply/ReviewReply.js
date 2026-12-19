import { useState } from "react";

import '../../styles/components/ReviewReply/ReviewReply.css';

export default function ReviewReply({ reviewId, replies = [], onReplyAdded }) {
  const [replyingTo, setReplyingTo] = useState(null);
  const [comment, setComment] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState("");
  
  // Состояния для редактирования ответа
  const [editingReplyId, setEditingReplyId] = useState(null);
  const [editComment, setEditComment] = useState("");
  const [editingSubmitting, setEditingSubmitting] = useState(false);
  const [editError, setEditError] = useState("");

  // Проверка что ответ принадлежит текущему пользователю
  const isOwnReply = (reply) => {
    const token = localStorage.getItem("access_token");
    if (!token) return false;
    try {
      const payload = JSON.parse(atob(token.split('.')[1]));
      return payload.sub;
    } catch {
      return false;
    }
  };

  const startReply = () => {
    setReplyingTo(reviewId);
    setComment("");
    setSubmitError("");
  };

  const cancelReply = () => {
    setReplyingTo(null);
    setComment("");
    setSubmitError("");
  };

  const handleSubmitReply = async (e) => {
    e.preventDefault();
    
    if (!comment.trim()) {
      setSubmitError("Напишите ответ");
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
      const res = await fetch(`/reviews/${reviewId}/replies`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify({
          review_id: reviewId,
          comment: comment.trim(),
        }),
      });

      if (res.ok) {
        const newReply = await res.json();
        setComment("");
        setReplyingTo(null);
        if (onReplyAdded) {
          onReplyAdded(newReply);
        }
      } else {
        const data = await res.json();
        setSubmitError(data.detail || "Ошибка при отправке ответа");
      }
    } catch (err) {
      setSubmitError("Не удалось отправить ответ");
      console.error(err);
    } finally {
      setSubmitting(false);
    }
  };

  const formatDate = (dateStr) => {
    if (!dateStr) return "";
    const d = new Date(dateStr);
    return d.toLocaleDateString("ru-RU", {
      day: "2-digit",
      month: "2-digit",
      year: "numeric",
      hour: "2-digit",
      minute: "2-digit",
    });
  };

  // --- Редактирование ответа ---
  const startEditing = (reply) => {
    setEditingReplyId(reply.id);
    setEditComment(reply.comment || "");
    setEditError("");
  };

  const cancelEditing = () => {
    setEditingReplyId(null);
    setEditComment("");
    setEditError("");
  };

  const handleSaveEdit = async (replyId) => {
    if (!editComment.trim()) {
      setEditError("Напишите ответ");
      return;
    }

    const token = localStorage.getItem("access_token");
    if (!token) {
      window.location.href = "/login";
      return;
    }

    setEditingSubmitting(true);
    setEditError("");

    try {
      const res = await fetch(`/reviews/replies/${replyId}`, {
        method: "PUT",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify({
          comment: editComment.trim(),
          review_id: reviewId,
        }),
      });

      if (res.ok) {
        if (onReplyAdded) {
          loadReplies(reviewId).then(() => {
            cancelEditing();
          });
        }
      } else {
        const data = await res.json();
        setEditError(data.detail || "Ошибка при сохранении");
      }
    } catch (err) {
      setEditError("Не удалось сохранить");
      console.error(err);
    } finally {
      setEditingSubmitting(false);
    }
  };

  // --- Удаление ответа ---
  const handleDeleteReply = async (replyId) => {
    const userConfirmed = window.confirm("Удалить этот ответ?");
    if (!userConfirmed) return;

    const token = localStorage.getItem("access_token");
    if (!token) {
      window.location.href = "/login";
      return;
    }

    try {
      const res = await fetch(`/reviews/replies/${replyId}`, {
        method: "DELETE",
        headers: {
          Authorization: `Bearer ${token}`,
        },
      });

      if (res.ok) {
        if (onReplyAdded) {
          loadReplies(reviewId);
        }
      } else {
        const data = await res.json();
        alert(data.detail || "Ошибка при удалении");
      }
    } catch (err) {
      alert("Не удалось удалить");
      console.error(err);
    }
  };

  // Загрузка ответов
  const loadReplies = async (reviewId) => {
    const token = localStorage.getItem("access_token");
    try {
      const res = await fetch(`/reviews/${reviewId}/replies`, {
        headers: token ? { Authorization: `Bearer ${token}` } : {}
      });
      if (res.ok) {
        const replies = await res.json();
        // Обновляем через onReplyAdded, чтобы родитель обновил состояние
        if (onReplyAdded) {
          onReplyAdded({ _replies: replies });
        }
      }
    } catch (err) {
      console.error("Error loading replies:", err);
    }
  };

  return (
    <div className="rr-wrapper">
      {/* Форма ответа */}
      {replyingTo === reviewId && (
        <form onSubmit={handleSubmitReply} className="rr-reply-form">
          {submitError && (
            <div className="rr-reply-error">{submitError}</div>
          )}
          
          <textarea
            className="rr-reply-textarea"
            placeholder="Напишите ваш ответ..."
            value={comment}
            onChange={(e) => setComment(e.target.value)}
            rows={3}
          />
          
          <div className="rr-reply-actions">
            <button
              type="submit"
              className="rr-reply-btn rr-reply-btn-submit"
              disabled={submitting}
            >
              {submitting ? "Отправка..." : "Ответить"}
            </button>
            <button
              type="button"
              className="rr-reply-btn rr-reply-btn-cancel"
              onClick={cancelReply}
            >
              Отмена
            </button>
          </div>
        </form>
      )}

      {/* Кнопка ответа */}
      {!replyingTo && (
        <button
          className="rr-reply-btn rr-reply-btn-main"
          onClick={startReply}
        >
          Ответить
        </button>
      )}

      {/* Список ответов */}
      {replies.length > 0 && (
        <div className="rr-replies-list">
          {replies.map((reply) => {
            const isOwner = isOwnReply(reply);
            const isEditing = editingReplyId === reply.id;

            return (
              <div key={reply.id} className="rr-reply-card">
                {isEditing ? (
                  <div>
                    <textarea
                      className="rr-reply-textarea"
                      value={editComment}
                      onChange={(e) => setEditComment(e.target.value)}
                      rows={3}
                      style={{ width: "100%", marginBottom: "8px", padding: "8px" }}
                    />
                    {editError && (
                      <div className="rr-reply-error" style={{ marginBottom: "8px" }}>{editError}</div>
                    )}
                    <div className="rr-reply-actions">
                      <button
                        onClick={() => handleSaveEdit(reply.id)}
                        disabled={editingSubmitting}
                        className="rr-reply-btn rr-reply-btn-submit"
                        style={{ marginRight: "8px" }}
                      >
                        {editingSubmitting ? "Сохранение..." : "Сохранить"}
                      </button>
                      <button
                        onClick={cancelEditing}
                        className="rr-reply-btn rr-reply-btn-cancel"
                      >
                        Отмена
                      </button>
                    </div>
                  </div>
                ) : (
                  <>
                    <div className="rr-reply-header">
                      <div>
                        <p className="rr-reply-author">
                          {reply.user_name || reply.user_id || "Пользователь"}
                        </p>
                        <p className="rr-reply-date">{formatDate(reply.comment_date)}</p>
                      </div>
                    </div>
                    <p className="rr-reply-text">{reply.comment}</p>
                    
                    {/* Кнопки управления — только для автора */}
                    {isOwner && (
                      <div className="rr-reply-actions" style={{ marginTop: "8px" }}>
                        <button
                          onClick={() => startEditing(reply)}
                          style={{ background: 'none', border: 'none', cursor: 'pointer', color: '#888', padding: '0', fontSize: '12px', marginRight: '12px' }}
                          title="Редактировать ответ"
                        >
                          ред.
                        </button>
                        <button
                          onClick={() => handleDeleteReply(reply.id)}
                          style={{ background: 'none', border: 'none', cursor: 'pointer', color: '#ef4444', padding: '0', fontSize: '12px' }}
                          title="Удалить ответ"
                        >
                          удал.
                        </button>
                      </div>
                    )}
                  </>
                )}
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
