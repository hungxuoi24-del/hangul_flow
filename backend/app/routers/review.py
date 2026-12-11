"""API Ôn tập — nội dung đến hạn hôm nay, lịch sử ôn. Theo tài khoản."""
from __future__ import annotations

import datetime as dt

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.deps import get_current_user
from app.models import PracticeLog, ReviewSchedule, ReviewState
from app.auth_models import User
from app.schemas import ReviewDueOut

router = APIRouter(prefix="/api/v1/review", tags=["review"])


@router.get("/due", response_model=list[ReviewDueOut])
def due_items(limit: int = 50, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """Danh sách nội dung cần ôn hôm nay (bao gồm cả quá hạn), yếu nhất trước."""
    today = dt.date.today()
    rows = (
        db.query(ReviewSchedule)
        .options(joinedload(ReviewSchedule.vocabulary), joinedload(ReviewSchedule.grammar_point))
        .filter(
            ReviewSchedule.user_id == user.id,
            ReviewSchedule.due_date <= today,
            ReviewSchedule.state != ReviewState.new,
        )
        .order_by(ReviewSchedule.due_date, ReviewSchedule.lapses.desc())
        .limit(limit)
        .all()
    )
    result: list[ReviewDueOut] = []
    for r in rows:
        times_wrong = r.lapses
        if r.vocabulary:
            result.append(
                ReviewDueOut(
                    vocabulary=r.vocabulary,
                    grammar=None,
                    state=r.state.value,
                    due_date=r.due_date,
                    is_overdue=r.due_date < today,
                    times_wrong=times_wrong,
                )
            )
        elif r.grammar_point:
            result.append(
                ReviewDueOut(
                    vocabulary=None,
                    grammar=r.grammar_point,
                    state=r.state.value,
                    due_date=r.due_date,
                    is_overdue=r.due_date < today,
                    times_wrong=times_wrong,
                )
            )
    return result


@router.get("/history")
def review_history(limit: int = 30, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """Các lần ôn gần đây (dựa trên practice_logs có rating)."""
    logs = (
        db.query(PracticeLog)
        .filter(
            PracticeLog.user_id == user.id,
            PracticeLog.exercise_type.in_(["recall", "recognize", "write", "listen"]),
        )
        .order_by(PracticeLog.created_at.desc())
        .limit(limit)
        .all()
    )
    out = []
    for log in logs:
        item_name = None
        if log.vocabulary:
            item_name = log.vocabulary.korean
        elif log.grammar_point:
            item_name = log.grammar_point.structure
        out.append(
            {
                "id": log.id,
                "item": item_name,
                "exercise_type": log.exercise_type,
                "is_correct": log.is_correct,
                "rating": log.rating,
                "created_at": log.created_at.isoformat(),
            }
        )
    return out
