"""Thuật toán ôn tập cách quáng — biến thể SM-2 giải thích được.

Quy tắc:
- Trả lời sai (quality < 3): lặp lại ngay trong phiên, khoảng cách trở về 1 ngày,
  giảm ease, tăng số lần quên.
- Trả lời đúng: tăng khoảng cách theo ease, cộng thêm khi trả lời "easy".
- Không bao giờ xóa tiến độ: nghỉ vài ngày chỉ khiến nội dung đến hạn sớm hơn.
"""
from __future__ import annotations

import datetime as dt

from app.models import AnswerRating, ReviewSchedule, ReviewState

# Khoảng cách ban đầu sau khi nhớ đúng lần 1, lần 2 (ngày)
FIRST_INTERVAL = 1
SECOND_INTERVAL = 6


def schedule_review(
    review: ReviewSchedule,
    quality: int,
    today: dt.date | None = None,
) -> ReviewSchedule:
    """Cập nhật lịch ôn theo chất lượng câu trả lời (SM-2, quality 0-5)."""
    if today is None:
        today = dt.date.today()

    q = max(0, min(5, int(quality)))

    if q < 3:
        # Quên → học lại từ đầu chuỗi
        review.repetitions = 0
        review.lapses = (review.lapses or 0) + 1
        review.interval_days = FIRST_INTERVAL
        review.ease = max(1.3, (review.ease or 2.5) - 0.2)
        review.state = ReviewState.learning
    else:
        review.repetitions = (review.repetitions or 0) + 1
        n = review.repetitions
        if n == 1:
            review.interval_days = FIRST_INTERVAL
        elif n == 2:
            review.interval_days = SECOND_INTERVAL
        else:
            review.interval_days = max(1, round((review.interval_days or 0) * (review.ease or 2.5)))
        # Điều chỉnh ease
        review.ease = max(1.3, (review.ease or 2.5) + (0.1 - (5 - q) * (0.08 + (5 - q) * 0.02)))
        if q == 5 and (review.interval_days or 0) >= 2:
            review.interval_days += 1
        if (review.interval_days or 0) >= 21:
            review.state = ReviewState.mastered
        else:
            review.state = ReviewState.reviewing

    review.due_date = today + dt.timedelta(days=review.interval_days)
    review.last_reviewed_at = dt.datetime.now(dt.UTC)
    return review


def ensure_review_schedule(vocabulary_id: str | None, grammar_point_id: str | None) -> ReviewSchedule:
    from app.models import ReviewSchedule as RS

    return RS(vocabulary_id=vocabulary_id, grammar_point_id=grammar_point_id)


def is_due(review: ReviewSchedule, today: dt.date | None = None) -> bool:
    if today is None:
        today = dt.date.today()
    if review.state == ReviewState.new or review.due_date is None:
        return False
    return review.due_date <= today
