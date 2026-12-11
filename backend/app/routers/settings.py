"""API Cài đặt cá nhân và Tổng quan (dashboard). Theo tài khoản đăng nhập."""
from __future__ import annotations

import datetime as dt

from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import get_current_user
from app.models import GrammarPoint, Lesson, PracticeLog, ReviewSchedule, ReviewState, Setting, Task, TaskStatus, Vocabulary
from app.auth_models import User
from app.schemas import SettingsUpdate

router = APIRouter(prefix="/api/v1", tags=["settings"])


DEFAULT_SETTINGS = {
    "daily_goal_minutes": 20,
    "difficulty": "trung bình",
    "sound_enabled": True,
    "show_romaja": True,
}


@router.get("/settings")
def get_settings(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    result = dict(DEFAULT_SETTINGS)
    rows = db.query(Setting).filter(Setting.user_id == user.id).all()
    for row in rows:
        result[row.key] = row.value
    return result


@router.patch("/settings")
def update_settings(payload: SettingsUpdate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    data = payload.model_dump(exclude_unset=True)
    for key, value in data.items():
        if value is None:
            continue
        row = db.get(Setting, (user.id, key))
        if row is None:
            row = Setting(user_id=user.id, key=key, value=value)
            db.add(row)
        else:
            row.value = value
    db.commit()
    return get_settings(db=db, user=user)


@router.delete("/settings/data")
def reset_progress(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """Xóa toàn bộ dữ liệu học tập CỦA TÀI KHOẢN HIỆN TẠI (giữ cài đặt)."""
    uid = user.id
    db.query(PracticeLog).filter(PracticeLog.user_id == uid).delete()
    db.query(ReviewSchedule).filter(ReviewSchedule.user_id == uid).delete()
    db.query(Task).filter(Task.user_id == uid).delete()
    db.query(Vocabulary).filter(Vocabulary.user_id == uid).delete()
    db.query(GrammarPoint).filter(GrammarPoint.user_id == uid).delete()
    db.query(Lesson).filter(Lesson.user_id == uid).delete()
    db.commit()
    return {"ok": True, "message": "Đã xóa toàn bộ dữ liệu học tập của tài khoản này."}


@router.get("/dashboard")
def dashboard(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """Dữ liệu trang Tổng quan — tất cả từ dữ liệu thật của người dùng."""
    today = dt.date.today()
    uid = user.id

    # Nhiệm vụ hôm nay (bao gồm nhiệm vụ quá hạn chưa xong)
    tasks_today = (
        db.query(Task)
        .filter(
            Task.user_id == uid,
            Task.due_date <= today,
            Task.status.in_([TaskStatus.pending, TaskStatus.in_progress]),
        )
        .order_by(Task.due_date, Task.created_at)
        .all()
    )
    from app.schemas import TaskOut
    tasks_out = [TaskOut.model_validate(t).model_dump(mode="json") for t in tasks_today]

    # Nội dung đến hạn ôn
    due_count = (
        db.query(func.count(ReviewSchedule.id))
        .filter(ReviewSchedule.user_id == uid, ReviewSchedule.due_date <= today, ReviewSchedule.state != ReviewState.new)
        .scalar()
        or 0
    )

    # Số từ đang học
    vocab_count = db.query(func.count(Vocabulary.id)).filter(Vocabulary.user_id == uid).scalar() or 0
    grammar_count = db.query(func.count(GrammarPoint.id)).filter(GrammarPoint.user_id == uid).scalar() or 0

    # Thời gian dự kiến hôm nay (tổng nhiệm vụ còn lại)
    est_minutes = sum(t.estimated_minutes for t in tasks_today)

    # Bài học gần đây
    recent_lessons = db.query(Lesson).filter(Lesson.user_id == uid).order_by(Lesson.updated_at.desc()).limit(5).all()
    from app.schemas import LessonOut
    recent_out = []
    for l in recent_lessons:
        vc = db.query(func.count(Vocabulary.id)).filter(Vocabulary.lesson_id == l.id).scalar() or 0
        gc = db.query(func.count(GrammarPoint.id)).filter(GrammarPoint.lesson_id == l.id).scalar() or 0
        lo = LessonOut.model_validate(l).model_dump(mode="json")
        lo["vocabulary_count"] = vc
        lo["grammar_count"] = gc
        recent_out.append(lo)

    # Bài học đang dở (có nhiệm vụ chưa xong, quá hạn)
    in_progress_lesson = (
        db.query(Lesson)
        .join(Task, Task.lesson_id == Lesson.id)
        .filter(Task.user_id == uid, Task.status != TaskStatus.done, Task.due_date < today)
        .distinct()
        .first()
    )

    # Tiến độ tuần này: số lượt luyện 7 ngày qua
    week_ago = dt.datetime.now(dt.UTC) - dt.timedelta(days=7)
    week_practices = (
        db.query(func.count(PracticeLog.id)).filter(PracticeLog.user_id == uid, PracticeLog.created_at >= week_ago).scalar() or 0
    )

    # Lịch sử học gần đây (lượt luyện gần nhất)
    recent_logs = (
        db.query(PracticeLog)
        .filter(PracticeLog.user_id == uid)
        .order_by(PracticeLog.created_at.desc())
        .limit(8)
        .all()
    )
    history = []
    for log in recent_logs:
        name = None
        if log.vocabulary:
            name = log.vocabulary.korean
        elif log.grammar_point:
            name = log.grammar_point.structure
        history.append(
            {
                "item": name,
                "exercise_type": log.exercise_type,
                "is_correct": log.is_correct,
                "created_at": log.created_at.isoformat(),
            }
        )

    return {
        "greeting_name": user.display_name or user.username,
        "tasks_today": tasks_out,
        "due_review_count": int(due_count),
        "vocab_count": int(vocab_count),
        "grammar_count": int(grammar_count),
        "estimated_minutes_today": int(est_minutes),
        "recent_lessons": recent_out,
        "in_progress_lesson": (
            {"id": in_progress_lesson.id, "title": in_progress_lesson.title} if in_progress_lesson else None
        ),
        "week_practices": int(week_practices),
        "recent_history": history,
        "has_data": vocab_count > 0 or grammar_count > 0 or len(recent_out) > 0,
    }
