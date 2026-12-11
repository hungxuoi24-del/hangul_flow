"""API Tiến độ — chỉ số thật từ practice_logs của chính người dùng."""
from __future__ import annotations

import datetime as dt

from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.deps import get_current_user
from app.models import GrammarPoint, PracticeLog, ReviewSchedule, ReviewState, Vocabulary
from app.auth_models import User
from app.schemas import ProgressOut

router = APIRouter(prefix="/api/v1/progress", tags=["progress"])


def _accuracy(db: Session, user_id: str, exercise_type: str) -> float | None:
    total = (
        db.query(func.count(PracticeLog.id))
        .filter(PracticeLog.user_id == user_id, PracticeLog.exercise_type == exercise_type)
        .scalar()
        or 0
    )
    if total == 0:
        return None  # không đủ dữ liệu → không hiển thị
    correct = (
        db.query(func.count(PracticeLog.id))
        .filter(
            PracticeLog.user_id == user_id,
            PracticeLog.exercise_type == exercise_type,
            PracticeLog.is_correct.is_(True),
        )
        .scalar()
        or 0
    )
    return round(correct / total * 100, 1)


@router.get("", response_model=ProgressOut)
def get_progress(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    today = dt.date.today()
    uid = user.id

    total_vocab = db.query(func.count(Vocabulary.id)).filter(Vocabulary.user_id == uid).scalar() or 0
    total_grammar = db.query(func.count(GrammarPoint.id)).filter(GrammarPoint.user_id == uid).scalar() or 0

    # Từ đã luyện ít nhất 1 lần
    vocab_learned = (
        db.query(func.count(func.distinct(PracticeLog.vocabulary_id)))
        .filter(PracticeLog.user_id == uid, PracticeLog.vocabulary_id.isnot(None))
        .scalar()
        or 0
    )
    grammar_practiced = (
        db.query(func.count(func.distinct(PracticeLog.grammar_point_id)))
        .filter(PracticeLog.user_id == uid, PracticeLog.grammar_point_id.isnot(None))
        .scalar()
        or 0
    )
    vocab_mastered = (
        db.query(func.count(ReviewSchedule.id))
        .filter(ReviewSchedule.user_id == uid, ReviewSchedule.vocabulary_id.isnot(None), ReviewSchedule.state == ReviewState.mastered)
        .scalar()
        or 0
    )

    total_practices = db.query(func.count(PracticeLog.id)).filter(PracticeLog.user_id == uid).scalar() or 0

    total_ms = (
        db.query(func.sum(PracticeLog.time_ms)).filter(PracticeLog.user_id == uid).scalar() or 0
    )
    total_study_minutes = int(total_ms / 60000)

    # Tiến bộ 7 ngày gần nhất
    weekly: list[dict] = []
    for i in range(6, -1, -1):
        day = today - dt.timedelta(days=i)
        day_start = dt.datetime.combine(day, dt.time.min)
        day_end = dt.datetime.combine(day, dt.time.max)
        base = PracticeLog.user_id == uid
        count = (
            db.query(func.count(PracticeLog.id))
            .filter(base, PracticeLog.created_at >= day_start, PracticeLog.created_at <= day_end)
            .scalar()
            or 0
        )
        correct = (
            db.query(func.count(PracticeLog.id))
            .filter(
                base,
                PracticeLog.created_at >= day_start,
                PracticeLog.created_at <= day_end,
                PracticeLog.is_correct.is_(True),
            )
            .scalar()
            or 0
        )
        weekly.append({"date": day.isoformat(), "count": count, "correct": correct})

    # Nội dung yếu: lặp lại sai >= 2
    weak: list[dict] = []
    weak_vocab = (
        db.query(ReviewSchedule)
        .options(joinedload(ReviewSchedule.vocabulary))
        .filter(ReviewSchedule.user_id == uid, ReviewSchedule.vocabulary_id.isnot(None), ReviewSchedule.lapses >= 2)
        .order_by(ReviewSchedule.lapses.desc())
        .limit(10)
        .all()
    )
    for r in weak_vocab:
        if r.vocabulary:
            weak.append({"type": "vocab", "id": r.vocabulary.id, "label": r.vocabulary.korean, "meaning": r.vocabulary.vietnamese, "times_wrong": r.lapses})
    weak_grammar = (
        db.query(ReviewSchedule)
        .options(joinedload(ReviewSchedule.grammar_point))
        .filter(ReviewSchedule.user_id == uid, ReviewSchedule.grammar_point_id.isnot(None), ReviewSchedule.lapses >= 2)
        .order_by(ReviewSchedule.lapses.desc())
        .limit(10)
        .all()
    )
    for r in weak_grammar:
        if r.grammar_point:
            weak.append({"type": "grammar", "id": r.grammar_point.id, "label": r.grammar_point.structure, "meaning": r.grammar_point.meaning, "times_wrong": r.lapses})

    return ProgressOut(
        total_vocab=total_vocab,
        total_grammar=total_grammar,
        vocab_learned=vocab_learned,
        vocab_mastered=vocab_mastered,
        grammar_practiced=grammar_practiced,
        recognition_accuracy=_accuracy(db, uid, "recognize"),
        recall_accuracy=_accuracy(db, uid, "recall"),
        write_accuracy=_accuracy(db, uid, "write"),
        use_accuracy=_accuracy(db, uid, "use"),
        listening_accuracy=_accuracy(db, uid, "listen"),
        total_practices=total_practices,
        total_reviews=db.query(func.count(ReviewSchedule.id)).filter(ReviewSchedule.user_id == uid, ReviewSchedule.last_reviewed_at.isnot(None)).scalar() or 0,
        total_study_minutes=total_study_minutes,
        weekly_practices=weekly,
        weak_items=weak,
    )
