"""API AI (Google Gemini) — nhận diện ảnh, tạo quiz, kế hoạch hằng ngày, giải thích câu sai.

Lưu ý bảo mật:
- Khóa API nằm ở backend (.env), frontend không bao giờ thấy khóa.
- Ảnh gửi đi Gemini API có phân tích hình ảnh — người dùng được thông báo.
- Kết quả AI là bản nháp/gợi ý — dữ liệu học vẫn qua các endpoint chính thức có kiểm quyền.
- Khi thiếu khóa hoặc hết quota: quiz/kế hoạch có phương án dự phòng không AI.
"""
from __future__ import annotations

import datetime as dt

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.auth_models import User
from app.database import get_db
from app.deps import get_current_user
from app.models import (
    GrammarPoint,
    Lesson,
    LessonStatus,
    PracticeLog,
    ReviewSchedule,
    ReviewState,
    Task,
    TaskKind,
    TaskStatus,
    Vocabulary,
)
from app.schemas import ExplainIn
from app.services import ai_service, quiz_generator, task_generator

router = APIRouter(prefix="/api/v1/ai", tags=["ai"])


@router.get("/status")
def ai_status():
    """Trạng thái tích hợp AI — frontend dùng để hiện/ẩn các tính năng AI."""
    return {"ai_enabled": ai_service.is_enabled()}


@router.post("/extract-lesson")
async def extract_lesson(
    files: list[UploadFile] = File(..., description="Ảnh trang sách/ghi chú (tối đa 5 ảnh)"),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Nhận ảnh, gửi đến Gemini để nhận diện từ vựng và ngữ pháp.

    Kết quả chỉ là BẢN NHÁP — người dùng phải kiểm tra, sửa và xác nhận.
    Kết quả không được lưu vĩnh viễn ở backend.
    """
    if len(files) > 5:
        raise HTTPException(status_code=413, detail="Chỉ nhận tối đa 5 ảnh mỗi lần.")
    images: list[tuple[bytes, str]] = []
    for f in files:
        data = await f.read()
        mime = f.content_type or "image/jpeg"
        err = ai_service._check_image(data, mime)
        if err:
            raise HTTPException(status_code=400, detail=err)
        images.append((data, mime))
    if not images:
        raise HTTPException(status_code=400, detail="Chưa chọn ảnh nào.")
    return ai_service.extract_from_images(images)


# ---------------------------------------------------------------------------
# Quiz bằng AI
# ---------------------------------------------------------------------------

@router.get("/quiz/lesson/{lesson_id}")
def ai_lesson_quiz(
    lesson_id: str,
    num_questions: int = 8,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Tạo quiz bằng Gemini từ bài học ĐÃ XÁC NHẬN của chính người dùng.

    Khi chưa có khóa/hết quota → tự động dùng quiz generator nội bộ (không AI).
    """
    lesson = db.get(Lesson, lesson_id)
    if not lesson or lesson.user_id != user.id:
        raise HTTPException(status_code=404, detail="Không tìm thấy bài học.")
    if lesson.status != LessonStatus.confirmed:
        raise HTTPException(status_code=409, detail="Bài học chưa được xác nhận. Hãy xác nhận nội dung trước khi làm quiz.")
    vocabs = db.query(Vocabulary).filter(Vocabulary.lesson_id == lesson_id, Vocabulary.user_id == user.id).all()
    grammars = db.query(GrammarPoint).filter(GrammarPoint.lesson_id == lesson_id, GrammarPoint.user_id == user.id).all()
    if not vocabs and not grammars:
        raise HTTPException(status_code=404, detail="Bài học chưa có từ vựng hoặc ngữ pháp.")

    num_questions = max(3, min(15, num_questions))
    if not ai_service.is_enabled():
        questions = quiz_generator.build_vocab_quiz(vocabs, num_questions=num_questions)
        questions += quiz_generator.build_grammar_quiz(grammars, num_questions=max(2, num_questions // 3))
        return {"questions": questions[:num_questions], "source": "fallback"}

    vocab_data = [
        {"id": v.id, "korean": v.korean, "vietnamese": v.vietnamese, "pos": v.pos or "", "example_ko": v.example_ko or ""}
        for v in vocabs
    ]
    grammar_data = [
        {"id": g.id, "structure": g.structure, "meaning": g.meaning, "usage": g.usage or ""}
        for g in grammars
    ]
    try:
        questions = ai_service.generate_quiz_with_ai(lesson.title, vocab_data, grammar_data, num_questions)
        return {"questions": questions, "source": "ai"}
    except ai_service.GeminiError:
        # Hết quota/lỗi API → dự phòng không AI, không dừng việc học
        questions = quiz_generator.build_vocab_quiz(vocabs, num_questions=num_questions)
        questions += quiz_generator.build_grammar_quiz(grammars, num_questions=max(2, num_questions // 3))
        return {"questions": questions[:num_questions], "source": "fallback"}


# ---------------------------------------------------------------------------
# Kế hoạch hằng ngày bằng AI
# ---------------------------------------------------------------------------

def _fallback_daily_plan(db: Session, user: User) -> list[Task]:
    """Kế hoạch dự phòng không AI: chọn bài học gần nhất đã xác nhận và sinh nhiệm vụ."""
    lesson = (
        db.query(Lesson)
        .filter(Lesson.user_id == user.id, Lesson.status == LessonStatus.confirmed)
        .order_by(Lesson.created_at.desc())
        .first()
    )
    if lesson:
        return task_generator.generate_tasks_for_lesson(db, lesson)
    # Chưa có bài học nào → nhiệm vụ ôn tập tổng quát nếu có nội dung đến hạn
    today = dt.date.today()
    due = (
        db.query(ReviewSchedule)
        .filter(
            ReviewSchedule.user_id == user.id,
            ReviewSchedule.due_date <= today,
            ReviewSchedule.state != ReviewState.new,
        )
        .count()
    )
    if not due:
        return []
    task = Task(
        user_id=user.id,
        kind=TaskKind.review_old,
        title=f"Ôn tập {due} nội dung đến hạn",
        description="Mở trang Ôn tập và hoàn thành các thẻ ôn hôm nay.",
        goal=f"Nhớ lại {due} từ vựng/ngữ pháp đã học",
        estimated_minutes=min(15, max(5, due)),
        due_date=today,
    )
    db.add(task)
    db.flush()
    return [task]


@router.post("/daily-plan")
def ai_daily_plan(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """Sinh kế hoạch học hằng ngày cá nhân hóa bằng Gemini, dựa trên dữ liệu thực.

    Khi chưa có khóa/hết quota → dùng task generator nội bộ (không AI).
    Tránh trùng lặp: nếu đã có kế hoạch AI hôm nay thì trả lại kế hoạch đó.
    """
    from app.models import Setting

    today = dt.date.today()
    existing = (
        db.query(Task)
        .filter(
            Task.user_id == user.id,
            Task.due_date == today,
            Task.status == TaskStatus.pending,
            Task.result.isnot(None),
        )
        .all()
    )
    if existing:
        return {
            "source": "ai_cached",
            "tasks": existing,
            "message": None,
        }

    # Xóa nhiệm vụ fallback chưa làm của hôm nay trước khi sinh kế hoạch mới
    db.query(Task).filter(
        Task.user_id == user.id,
        Task.due_date == today,
        Task.status == TaskStatus.pending,
        Task.result.is_(None),
    ).delete(synchronize_session=False)

    due_count = (
        db.query(func.count(ReviewSchedule.id))
        .filter(
            ReviewSchedule.user_id == user.id,
            ReviewSchedule.due_date <= today,
            ReviewSchedule.state.in_([ReviewState.learning, ReviewState.reviewing, ReviewState.mastered]),
        )
        .scalar()
        or 0
    )
    vocab_count = db.query(func.count(Vocabulary.id)).filter(Vocabulary.user_id == user.id).scalar() or 0
    grammar_count = db.query(func.count(GrammarPoint.id)).filter(GrammarPoint.user_id == user.id).scalar() or 0
    week_ago = dt.datetime.now(dt.UTC) - dt.timedelta(days=7)
    total_practices = (
        db.query(func.count(PracticeLog.id))
        .filter(PracticeLog.user_id == user.id, PracticeLog.created_at >= week_ago)
        .scalar()
        or 0
    )
    correct_practices = (
        db.query(func.count(PracticeLog.id))
        .filter(PracticeLog.user_id == user.id, PracticeLog.created_at >= week_ago, PracticeLog.is_correct.is_(True))
        .scalar()
        or 0
    )
    recent_stats = {
        "practices_last_7_days": total_practices,
        "accuracy_last_7_days": round(correct_practices / total_practices, 2) if total_practices else None,
    }

    # Nội dung yếu: nhiều lần sai nhất
    weak_rows = (
        db.query(ReviewSchedule)
        .filter(ReviewSchedule.user_id == user.id, ReviewSchedule.lapses > 0)
        .order_by(ReviewSchedule.lapses.desc())
        .limit(5)
        .all()
    )
    weak_items = []
    for r in weak_rows:
        if r.vocabulary_id:
            v = db.get(Vocabulary, r.vocabulary_id)
            if v:
                weak_items.append({"type": "vocab", "korean": v.korean, "vietnamese": v.vietnamese, "lapses": r.lapses})
        elif r.grammar_point_id:
            g = db.get(GrammarPoint, r.grammar_point_id)
            if g:
                weak_items.append({"type": "grammar", "structure": g.structure, "meaning": g.meaning, "lapses": r.lapses})

    row = db.get(Setting, (user.id, "daily_goal_minutes"))
    goal_minutes = max(5, min(300, row.value)) if row and isinstance(row.value, int) else 20

    if not ai_service.is_enabled():
        tasks = _fallback_daily_plan(db, user)
        db.commit()
        return {"source": "fallback", "tasks": tasks, "message": None}

    try:
        plan = ai_service.generate_daily_plan_with_ai(
            goal_minutes=goal_minutes,
            due_count=due_count,
            recent_stats=recent_stats,
            weak_items=weak_items,
            vocab_count=vocab_count,
            grammar_count=grammar_count,
        )
    except ai_service.GeminiError:
        tasks = _fallback_daily_plan(db, user)
        db.commit()
        return {"source": "fallback", "tasks": tasks, "message": "AI tạm thời không khả dụng — dùng kế hoạch chuẩn."}

    created = []
    for t in plan["tasks"]:
        task = Task(
            user_id=user.id,
            kind=TaskKind(t["kind"]),
            title=t["title"],
            description=t["description"],
            goal=t["goal"],
            estimated_minutes=t["estimated_minutes"],
            due_date=today,
            result={"generated_by": "ai"},
        )
        db.add(task)
        created.append(task)
    db.commit()
    return {"source": "ai", "tasks": created, "message": None}


# ---------------------------------------------------------------------------
# Chụp vở đối chiếu (bước 2 của buổi học)
# ---------------------------------------------------------------------------

@router.post("/check-notebook")
async def check_notebook(
    file: UploadFile = File(..., description="Ảnh vở đã viết bài (1 ảnh/lần)"),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Gửi ảnh vở, Gemini đối chiếu với các từ người học đang học.

    Kết quả chỉ là GỢI Ý chấm — người dùng xác nhận trước khi lưu vào phiên học.
    Khi thiếu key/hết quota → trả 503 kèm hướng dẫn tự đối chiếu.
    """
    from fastapi import status as http_status

    data = await file.read()
    mime = file.content_type or "image/jpeg"
    if not ai_service.is_enabled():
        raise HTTPException(
            status_code=http_status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Chức năng chụp vở cần Gemini API. Bạn vẫn có thể tự đối chiếu bài vở và tự đánh giá.",
        )
    # Danh sách từ được giao: từ vựng gần nhất của người học (tối đa 20)
    vocabs = (
        db.query(Vocabulary)
        .filter(Vocabulary.user_id == user.id)
        .order_by(Vocabulary.created_at.desc())
        .limit(20)
        .all()
    )
    if not vocabs:
        raise HTTPException(status_code=409, detail="Bạn chưa có từ vựng nào được giao. Hãy tạo bài học trước.")
    assigned = [{"korean": v.korean, "vietnamese": v.vietnamese} for v in vocabs]
    try:
        result = ai_service.check_notebook(data, mime, assigned)
    except ai_service.GeminiError as exc:
        raise HTTPException(status_code=http_status.HTTP_503_SERVICE_UNAVAILABLE, detail=exc.message) from exc
    return result


# ---------------------------------------------------------------------------
# Giải thích câu sai
# ---------------------------------------------------------------------------

@router.post("/explain")
def ai_explain(
    payload: ExplainIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Giải thích câu sai bằng tiếng Việt dễ hiểu, kèm ví dụ tiếng Hàn khi phù hợp.

    Yêu cầu đã đăng nhập. Không lưu lịch sử giải thích — chỉ trả lời tức thời.
    """
    if not ai_service.is_enabled():
        raise HTTPException(
            status_code=503,
            detail="Chức năng giải thích bằng AI chưa được cấu hình. Vui lòng đọc phần giải thích có sẵn trong quiz.",
        )
    try:
        explanation = ai_service.explain_wrong_answer(
            question=payload.question,
            correct_answer=payload.correct_answer,
            user_answer=payload.user_answer,
            context_ko=payload.context_ko,
            context_vi=payload.context_vi,
        )
    except ai_service.GeminiError as exc:
        raise HTTPException(status_code=503, detail=exc.message) from exc
    return {"explanation": explanation}
