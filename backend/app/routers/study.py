"""API Buổi học hôm nay — quy trình 7 bước bắt buộc theo thứ tự.

Các bước:
1. write_vocab    — Viết lại từ vựng đã học (tự đánh giá, ghi SRS)
2. check_notebook — Chụp vở và xác nhận kết quả nhận diện (AI đối chiếu)
3. quiz           — Trắc nghiệm 25 câu
4. writing        — Luyện viết và ngữ pháp 20 câu (chấm tự động)
5. listening      — Luyện nghe
6. report         — Báo cáo tổng kết và phân tích điểm yếu
7. homework       — Bài tập về nhà cá nhân hóa

Nguyên tắc:
- Bước sau chỉ mở khi bước trước hoàn thành — KIỂM TRA Ở BACKEND.
- Mọi kết quả lưu vào study_sessions.step_results (JSON) nên khôi phục được
  tiến độ sau khi tải lại trang hoặc chuyển thiết bị.
- Một phiên/người/ngày; lấy theo ngày hiện tại (UTC+7 - Asia/Ho_Chi_Minh).
"""
from __future__ import annotations

import datetime as dt
import random

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.auth_models import User
from app.database import get_db
from app.deps import get_current_user
from app.models import (
    STUDY_STEP_ORDER,
    GrammarPoint,
    PracticeLog,
    ReviewSchedule,
    ReviewState,
    StudySession,
    StudyStep,
    Task,
    TaskKind,
    TaskStatus,
    Vocabulary,
)
from app.services import quiz_generator, writing_generator

router = APIRouter(prefix="/api/v1/study", tags=["study"])

# Múi giờ Việt Nam: dịch ngày ranh giới phiên học
_VIETNAM_TZ = dt.timezone(dt.timedelta(hours=7))


def _today() -> dt.date:
    return dt.datetime.now(_VIETNAM_TZ).date()


def _get_or_create_session(db: Session, user: User) -> StudySession:
    today = _today()
    session = (
        db.query(StudySession)
        .filter(StudySession.user_id == user.id, StudySession.session_date == today)
        .first()
    )
    if session is None:
        session = StudySession(user_id=user.id, session_date=today)
        db.add(session)
        db.commit()
        db.refresh(session)
    return session


def _step_index(step: StudyStep) -> int:
    return STUDY_STEP_ORDER.index(step)


def _require_step_open(session: StudySession, step: StudyStep) -> None:
    """Bước phải mở (bước hiện tại) — không cho nhảy bước."""
    if session.finished:
        raise HTTPException(status_code=409, detail="Buổi học hôm nay đã hoàn thành.")
    if step != session.current_step:
        raise HTTPException(
            status_code=409,
            detail=f"Bước này chưa được mở. Bạn đang ở bước: {_step_label(session.current_step)}.",
        )


def _step_label(step: StudyStep) -> str:
    labels = {
        StudyStep.write_vocab: "Viết lại từ vựng",
        StudyStep.check_notebook: "Chụp vở và xác nhận",
        StudyStep.quiz: "Trắc nghiệm 25 câu",
        StudyStep.writing: "Luyện viết 20 câu",
        StudyStep.listening: "Luyện nghe",
        StudyStep.report: "Báo cáo tổng kết",
        StudyStep.homework: "Bài tập về nhà",
    }
    return labels.get(step, step.value)


def _advance(session: StudySession, db: Session) -> None:
    """Chuyển sang bước tiếp theo hoặc đánh dấu hoàn thành."""
    idx = _step_index(session.current_step)
    if idx + 1 < len(STUDY_STEP_ORDER):
        session.current_step = STUDY_STEP_ORDER[idx + 1]
    else:
        session.finished = True
    db.commit()


def _user_vocab(db: Session, user: User, limit: int = 30) -> list[Vocabulary]:
    return (
        db.query(Vocabulary)
        .filter(Vocabulary.user_id == user.id)
        .order_by(Vocabulary.created_at.desc())
        .limit(limit)
        .all()
    )


def _user_grammar(db: Session, user: User, limit: int = 20) -> list[GrammarPoint]:
    return (
        db.query(GrammarPoint)
        .filter(GrammarPoint.user_id == user.id)
        .order_by(GrammarPoint.created_at.desc())
        .limit(limit)
        .all()
    )


# ---------------------------------------------------------------------------
# Khung phiên
# ---------------------------------------------------------------------------

@router.get("/session")
def get_session(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """Lấy phiên học hôm nay — khôi phục tiến độ hiện có (nếu đã bắt đầu)."""
    session = _get_or_create_session(db, user)
    return _session_out(session)


def _session_out(session: StudySession) -> dict:
    return {
        "id": session.id,
        "session_date": session.session_date.isoformat(),
        "current_step": session.current_step.value,
        "step_label": _step_label(session.current_step),
        "finished": session.finished,
        "step_results": session.step_results or {},
        "steps": [
            {"step": s.value, "label": _step_label(s), "done": s.value in (session.step_results or {})}
            for s in STUDY_STEP_ORDER
        ],
    }


# ---------------------------------------------------------------------------
# Bước 1 — Viết lại từ vựng
# ---------------------------------------------------------------------------

class WriteVocabSubmit(BaseModel):
    total_items: int = Field(ge=0)
    correct_items: int = Field(ge=0)
    practiced_vocab_ids: list[str] = Field(default_factory=list)


@router.post("/write-vocab/submit")
def submit_write_vocab(
    payload: WriteVocabSubmit,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Hoàn thành bước viết lại từ vựng (tự đánh giá đã ghi qua /practice/log)."""
    session = _get_or_create_session(db, user)
    _require_step_open(session, StudyStep.write_vocab)
    results = dict(session.step_results or {})
    results[StudyStep.write_vocab.value] = {
        "total": payload.total_items,
        "correct": payload.correct_items,
        "practiced": len(payload.practiced_vocab_ids),
    }
    session.step_results = results
    _advance(session, db)
    return _session_out(session)


# ---------------------------------------------------------------------------
# Bước 2 — Chụp vở đối chiếu
# ---------------------------------------------------------------------------

@router.post("/check-notebook/submit")
def submit_check_notebook(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Xác nhận bước chụp vở — kết quả đối chiếu đã lưu qua /ai/check-notebook."""
    session = _get_or_create_session(db, user)
    _require_step_open(session, StudyStep.check_notebook)
    results = dict(session.step_results or {})
    results[StudyStep.check_notebook.value] = {"confirmed": True}
    session.step_results = results
    _advance(session, db)
    return _session_out(session)


# ---------------------------------------------------------------------------
# Bước 3 — Trắc nghiệm 25 câu
# ---------------------------------------------------------------------------

QUIZ_QUESTIONS = 25


@router.get("/quiz")
def get_session_quiz(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """Sinh 25 câu trắc nghiệm tình huống từ toàn bộ kiến thức đã học."""
    session = _get_or_create_session(db, user)
    _require_step_open(session, StudyStep.quiz)
    vocabs = _user_vocab(db, user)
    grammars = _user_grammar(db, user)
    if not vocabs and not grammars:
        raise HTTPException(status_code=409, detail="Bạn chưa có bài học nào. Hãy tạo bài học trước khi vào buổi học.")

    from app.services.situational_quiz import build_situational_quiz

    questions = build_situational_quiz(vocabs, grammars, num_questions=QUIZ_QUESTIONS)
    if not questions:
        raise HTTPException(status_code=422, detail="Chưa tạo được câu hỏi từ nội dung hiện có.")
    # Lưu đề vào phiên để chấm đúng đề đã giao khi submit
    results = dict(session.step_results or {})
    results[StudyStep.quiz.value] = {
        "questions": [{"question": q["question"], "options": q["options"], "answer": q["answer"],
                       "vocab_id": q.get("vocab_id"), "grammar_id": q.get("grammar_id")}
                      for q in questions],
        "answers": {},
        "answered": 0,
        "correct": 0,
    }
    session.step_results = results
    db.commit()
    public = [{k: v for k, v in q.items() if k != "answer"} for q in questions]
    return {"questions": public, "total": len(questions)}


class QuizAnswer(BaseModel):
    index: int = Field(ge=0)
    selected: str = Field(min_length=1, max_length=300)


@router.post("/quiz/submit")
def submit_quiz_answer(payload: QuizAnswer, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """Chấm từng câu trắc nghiệm ở backend (đáp án không gửi xuống frontend)."""
    session = _get_or_create_session(db, user)
    _require_step_open(session, StudyStep.quiz)
    state = dict((session.step_results or {}).get(StudyStep.quiz.value, {}))
    questions = state.get("questions", [])
    if not questions:
        raise HTTPException(status_code=409, detail="Bạn chưa nhận đề trắc nghiệm. Hãy tải đề trước.")
    if payload.index >= len(questions):
        raise HTTPException(status_code=404, detail="Câu hỏi không tồn tại.")
    q = questions[payload.index]
    is_correct = payload.selected.strip() == q["answer"]
    log = PracticeLog(
        user_id=user.id,
        vocabulary_id=q.get("vocab_id"),
        grammar_point_id=q.get("grammar_id"),
        exercise_type="recognize",
        is_correct=is_correct,
        answer_given=payload.selected,
    )
    db.add(log)
    answers = dict(state.get("answers", {}))
    answers[str(payload.index)] = is_correct
    state["answers"] = answers
    state["correct"] = sum(1 for v in answers.values() if v)
    state["answered"] = len(answers)
    results = dict(session.step_results or {})
    results[StudyStep.quiz.value] = state
    session.step_results = results
    db.commit()
    return {"is_correct": is_correct, "answer": q["answer"], "explanation_vi": q.get("explanation_vi")}


@router.post("/quiz/finish")
def finish_quiz(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """Kết thúc bước trắc nghiệm — yêu cầu trả lời đủ câu của đề đã giao."""
    session = _get_or_create_session(db, user)
    _require_step_open(session, StudyStep.quiz)
    state = dict((session.step_results or {}).get(StudyStep.quiz.value, {}))
    total = len(state.get("questions", []))
    answered = state.get("answered", 0)
    if answered < total:
        raise HTTPException(
            status_code=409,
            detail=f"Bạn mới trả lời {answered}/{total} câu. Hoàn thành đủ trước khi tiếp tục.",
        )
    # Bỏ đề, giữ số liệu
    state.pop("questions", None)
    results = dict(session.step_results or {})
    results[StudyStep.quiz.value] = state
    session.step_results = results
    _advance(session, db)
    return _session_out(session)


# ---------------------------------------------------------------------------
# Bước 4 — Luyện viết 20 câu
# ---------------------------------------------------------------------------

WRITING_QUESTIONS = 20


@router.get("/writing")
def get_session_writing(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """Sinh bộ 20 câu luyện viết (6 dạng)."""
    session = _get_or_create_session(db, user)
    _require_step_open(session, StudyStep.writing)
    vocabs = _user_vocab(db, user)
    grammars = _user_grammar(db, user)
    if not vocabs and not grammars:
        raise HTTPException(status_code=409, detail="Bạn chưa có bài học nào. Hãy tạo bài học trước.")
    questions = writing_generator.generate_writing_set(vocabs, grammars, num_questions=WRITING_QUESTIONS)
    if not questions:
        raise HTTPException(status_code=422, detail="Chưa tạo được bài luyện viết từ nội dung hiện có.")
    # Lưu đề (kèm đáp án, chấp nhận, từ khóa) vào phiên để chấm đúng đề đã giao
    results = dict(session.step_results or {})
    results[StudyStep.writing.value] = {
        "questions": [
            {**{k: v for k, v in q.items() if k != "order"},
             "accept": q.get("accept", [q["answer"]]),
             "keyword": q.get("keyword"),
             "options": q.get("options")}
            for q in questions
        ],
        "answers": {},
        "answered": 0,
        "correct": 0,
        "errors": {},
    }
    session.step_results = results
    db.commit()
    public = [{k: v for k, v in q.items() if k not in ("answer", "accept", "keyword")} for q in questions]
    return {"questions": public, "total": len(questions)}


class WritingAnswer(BaseModel):
    index: int = Field(ge=0)
    text: str = Field(min_length=1, max_length=500)


@router.post("/writing/submit")
def submit_writing_answer(payload: WritingAnswer, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """Chấm một câu luyện viết và phân loại lỗi."""
    session = _get_or_create_session(db, user)
    _require_step_open(session, StudyStep.writing)
    state = dict((session.step_results or {}).get(StudyStep.writing.value, {}))
    questions = state.get("questions", [])
    if not questions:
        raise HTTPException(status_code=409, detail="Bạn chưa nhận đề luyện viết. Hãy tải đề trước.")
    if payload.index >= len(questions):
        raise HTTPException(status_code=404, detail="Câu hỏi không tồn tại.")
    stored = questions[payload.index]
    q = dict(stored)
    if q.get("options") is None:
        q.pop("options", None)
    grade = writing_generator.grade_answer(q, payload.text)

    log = PracticeLog(
        user_id=user.id,
        vocabulary_id=q.get("vocab_id"),
        grammar_point_id=q.get("grammar_id"),
        exercise_type="use" if q["type"] in ("write_sentence", "complete_sentence", "fix_error", "reorder") else "write",
        is_correct=grade["is_correct"],
        answer_given=payload.text,
    )
    db.add(log)

    answers = dict(state.get("answers", {}))
    answers[str(payload.index)] = {
        "is_correct": grade["is_correct"],
        "error_type": grade["error_type"],
    }
    state["answers"] = answers
    state["answered"] = len(answers)
    state["correct"] = sum(1 for a in answers.values() if a["is_correct"])
    errors: dict[str, int] = {}
    for a in answers.values():
        if not a["is_correct"] and a["error_type"]:
            errors[a["error_type"]] = errors.get(a["error_type"], 0) + 1
    state["errors"] = errors
    results = dict(session.step_results or {})
    results[StudyStep.writing.value] = state
    session.step_results = results
    db.commit()
    return grade


@router.post("/writing/finish")
def finish_writing(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    session = _get_or_create_session(db, user)
    _require_step_open(session, StudyStep.writing)
    state = dict((session.step_results or {}).get(StudyStep.writing.value, {}))
    total = len(state.get("questions", []))
    answered = state.get("answered", 0)
    if answered < total:
        raise HTTPException(
            status_code=409,
            detail=f"Bạn mới làm {answered}/{total} câu. Hoàn thành đủ trước khi tiếp tục.",
        )
    # Bỏ đề, giữ số liệu
    state.pop("questions", None)
    results = dict(session.step_results or {})
    results[StudyStep.writing.value] = state
    session.step_results = results
    _advance(session, db)
    return _session_out(session)


# ---------------------------------------------------------------------------
# Bước 5 — Luyện nghe
# ---------------------------------------------------------------------------

LISTENING_QUESTIONS = 8


@router.get("/listening")
def get_session_listening(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """Luyện nghe: câu hỏi nghe dựa trên từ vựng đã học (TTS phía trình duyệt)."""
    session = _get_or_create_session(db, user)
    _require_step_open(session, StudyStep.listening)
    vocabs = _user_vocab(db, user, limit=20)
    if not vocabs:
        raise HTTPException(status_code=409, detail="Bạn chưa có từ vựng nào để luyện nghe.")
    # Sinh đủ câu nghe: vòng lặp qua danh sách từ, mỗi vòng một đề mới
    listen_qs: list[dict] = []
    for round_num in range(4):
        shuffled = list(vocabs)
        random.shuffle(shuffled)
        questions = quiz_generator.build_vocab_quiz(shuffled, num_questions=LISTENING_QUESTIONS)
        for q in questions:
            if q.get("type") == "listen" and len(listen_qs) < LISTENING_QUESTIONS:
                listen_qs.append(q)
        if len(listen_qs) >= LISTENING_QUESTIONS:
            break
    if not listen_qs:
        raise HTTPException(status_code=422, detail="Chưa tạo được câu nghe. Trình duyệt cần hỗ trợ đọc giọng nói.")
    # Lưu đề vào phiên để submit chấm đúng đề đã giao (không phụ thuộc random lần sau)
    results = dict(session.step_results or {})
    results[StudyStep.listening.value] = {
        "questions": [{k: v for k, v in q.items() if k != "explanation_vi"} for q in listen_qs],
        "answers": {},
        "answered": 0,
        "correct": 0,
    }
    session.step_results = results
    db.commit()
    public = [{k: v for k, v in q.items() if k != "answer"} for q in listen_qs]
    return {"questions": public, "total": len(listen_qs)}


class ListeningAnswer(BaseModel):
    index: int = Field(ge=0)
    selected: str = Field(min_length=1, max_length=300)


@router.post("/listening/submit")
def submit_listening_answer(payload: ListeningAnswer, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    session = _get_or_create_session(db, user)
    _require_step_open(session, StudyStep.listening)
    state = dict((session.step_results or {}).get(StudyStep.listening.value, {}))
    questions = state.get("questions", [])
    if not questions:
        raise HTTPException(status_code=409, detail="Bạn chưa nhận đề luyện nghe. Hãy tải đề trước.")
    if payload.index >= len(questions):
        raise HTTPException(status_code=404, detail="Câu hỏi không tồn tại.")
    q = questions[payload.index]
    is_correct = payload.selected.strip() == q["answer"]
    log = PracticeLog(
        user_id=user.id,
        vocabulary_id=q.get("vocab_id"),
        exercise_type="listen",
        is_correct=is_correct,
        answer_given=payload.selected,
    )
    db.add(log)
    answers = dict(state.get("answers", {}))
    answers[str(payload.index)] = is_correct
    state["answers"] = answers
    state["correct"] = sum(1 for v in answers.values() if v)
    state["answered"] = len(answers)
    results = dict(session.step_results or {})
    results[StudyStep.listening.value] = state
    session.step_results = results
    db.commit()
    return {"is_correct": is_correct, "answer": q["answer"]}


@router.post("/listening/finish")
def finish_listening(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    session = _get_or_create_session(db, user)
    _require_step_open(session, StudyStep.listening)
    state = (session.step_results or {}).get(StudyStep.listening.value, {})
    total = len(state.get("questions", []))
    if state.get("answered", 0) < total:
        raise HTTPException(
            status_code=409,
            detail=f"Bạn mới nghe {state.get('answered', 0)}/{total} câu.",
        )
    # Giữ lại số liệu, bỏ đề để gọn
    state = dict(state)
    state.pop("questions", None)
    results = dict(session.step_results or {})
    results[StudyStep.listening.value] = state
    session.step_results = results
    _advance(session, db)
    return _session_out(session)


# ---------------------------------------------------------------------------
# Bước 6 — Báo cáo tổng kết
# ---------------------------------------------------------------------------

@router.get("/report")
def get_session_report(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """Báo cáo tổng kết phiên dựa trên dữ liệu thực tế của từng bước."""
    session = _get_or_create_session(db, user)
    _require_step_open(session, StudyStep.report)
    results = session.step_results or {}

    quiz = results.get(StudyStep.quiz.value, {})
    writing = results.get(StudyStep.writing.value, {})
    listening = results.get(StudyStep.listening.value, {})

    # Điểm yếu: lỗi luyện viết theo loại + từ hay sai (SRS lapses)
    weak_by_type = writing.get("errors", {})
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
                weak_items.append({"label": v.korean, "meaning": v.vietnamese, "lapses": r.lapses})

    strengths, weaknesses = [], []
    if quiz.get("answered"):
        pct = round(quiz["correct"] / quiz["answered"] * 100)
        (strengths if pct >= 70 else weaknesses).append(f"Trắc nghiệm: {quiz['correct']}/{quiz['answered']} đúng ({pct}%)")
    if writing.get("answered"):
        pct = round(writing["correct"] / writing["answered"] * 100)
        (strengths if pct >= 70 else weaknesses).append(f"Luyện viết: {writing['correct']}/{writing['answered']} đúng ({pct}%)")
    for etype, count in weak_by_type.items():
        weaknesses.append(f"Lỗi {etype}: {count} câu")
    if listening.get("answered"):
        pct = round(listening["correct"] / listening["answered"] * 100)
        (strengths if pct >= 70 else weaknesses).append(f"Luyện nghe: {listening['correct']}/{listening['answered']} đúng ({pct}%)")
    for item in weak_items:
        weaknesses.append(f"Từ hay quên: {item['label']} ({item['lapses']} lần sai)")

    report = {
        "quiz": {"correct": quiz.get("correct", 0), "answered": quiz.get("answered", 0)},
        "writing": {
            "correct": writing.get("correct", 0),
            "answered": writing.get("answered", 0),
            "errors": weak_by_type,
        },
        "listening": {"correct": listening.get("correct", 0), "answered": listening.get("answered", 0)},
        "strengths": strengths,
        "weaknesses": weaknesses,
        "weak_items": weak_items,
    }
    results = dict(results)
    results[StudyStep.report.value] = {"viewed": True}
    session.step_results = results
    db.commit()
    return report


@router.post("/report/finish")
def finish_report(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    session = _get_or_create_session(db, user)
    _require_step_open(session, StudyStep.report)
    _advance(session, db)
    return _session_out(session)


# ---------------------------------------------------------------------------
# Bước 7 — Bài tập về nhà
# ---------------------------------------------------------------------------

@router.get("/homework")
def get_session_homework(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """Bài tập về nhà cá nhân hóa: ưu tiên từ đã quên, lỗi ngữ pháp, câu sai."""
    session = _get_or_create_session(db, user)
    _require_step_open(session, StudyStep.homework)
    results = session.step_results or {}
    writing = results.get(StudyStep.writing.value, {})
    weak_types = sorted((writing.get("errors") or {}).items(), key=lambda kv: -kv[1])

    # Từ ưu tiên: lapses nhiều nhất trước
    due_rows = (
        db.query(ReviewSchedule)
        .filter(
            ReviewSchedule.user_id == user.id,
            ReviewSchedule.state != ReviewState.new,
        )
        .order_by(ReviewSchedule.lapses.desc(), ReviewSchedule.due_date)
        .limit(10)
        .all()
    )
    review_items = []
    for r in due_rows:
        if r.vocabulary_id:
            v = db.get(Vocabulary, r.vocabulary_id)
            if v:
                review_items.append({"id": v.id, "korean": v.korean, "vietnamese": v.vietnamese})

    tasks = []
    # Bài tập gắn vào ngày mai
    tomorrow = _today() + dt.timedelta(days=1)

    def add_task(kind: TaskKind, title: str, description: str, minutes: int) -> None:
        tasks.append({"kind": kind.value, "title": title, "description": description, "estimated_minutes": minutes})

    add_task(
        TaskKind.review_old,
        f"Ôn {len(review_items)} từ đã quên hoặc sắp đến hạn",
        "Mở trang Ôn tập và hoàn thành các thẻ ôn. Ưu tiên các từ bạn đã sai nhiều lần.",
        min(15, max(5, len(review_items))) if review_items else 5,
    )
    if weak_types:
        type_labels = {"vocab": "từ vựng", "grammar": "ngữ pháp", "particle": "trợ từ", "order": "trật tự từ", "spelling": "chính tả"}
        top = ", ".join(type_labels.get(t, t) for t, _ in weak_types[:2])
        add_task(
            TaskKind.quiz,
            f"Luyện khắc phục lỗi {top}",
            "Làm lại phần Trắc nghiệm/Luyện viết trong Phòng luyện tập, tập trung dạng câu bạn hay sai.",
            10,
        )
    add_task(
        TaskKind.handwriting,
        "Luyện viết lại 10 từ",
        "Viết vào vở 10 từ trong danh sách ôn tập, tự so sánh với đáp án.",
        8,
    )

    # Lưu nhiệm vụ thật vào bảng tasks của ngày mai (không chỉ hiển thị)
    for t in tasks:
        db.add(
            Task(
                user_id=user.id,
                kind=TaskKind(t["kind"]),
                title=t["title"],
                description=t["description"],
                goal="Bài tập về nhà từ buổi học hôm nay",
                estimated_minutes=t["estimated_minutes"],
                due_date=tomorrow,
            )
        )
    results = dict(results)
    results[StudyStep.homework.value] = {"generated": len(tasks)}
    session.step_results = results
    db.commit()
    return {"tasks": tasks, "review_items": review_items, "due_date": tomorrow.isoformat()}


@router.post("/homework/finish")
def finish_homework(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """Hoàn thành buổi học — phiên được đánh dấu xong."""
    session = _get_or_create_session(db, user)
    _require_step_open(session, StudyStep.homework)
    _advance(session, db)
    return _session_out(session)
