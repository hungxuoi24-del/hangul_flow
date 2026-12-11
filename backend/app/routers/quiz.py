"""API Bài tập (quiz) — sinh câu hỏi từ nội dung đã xác nhận của người dùng."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import get_current_user
from app.models import GrammarPoint, Lesson, LessonStatus, Vocabulary
from app.auth_models import User
from app.services import quiz_generator

router = APIRouter(prefix="/api/v1/quiz", tags=["quiz"])


@router.get("/lesson/{lesson_id}")
def lesson_quiz(lesson_id: str, num_questions: int = 10, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """Sinh quiz cho một bài học ĐÃ XÁC NHẬN của chính người dùng (không sinh từ bài nháp)."""
    lesson = db.get(Lesson, lesson_id)
    if not lesson or lesson.user_id != user.id:
        raise HTTPException(status_code=404, detail="Không tìm thấy bài học.")
    if lesson.status != LessonStatus.confirmed:
        raise HTTPException(status_code=409, detail="Bài học chưa được xác nhận. Hãy xác nhận nội dung trước khi làm quiz.")
    vocabs = db.query(Vocabulary).filter(Vocabulary.lesson_id == lesson_id, Vocabulary.user_id == user.id).all()
    grammars = db.query(GrammarPoint).filter(GrammarPoint.lesson_id == lesson_id, GrammarPoint.user_id == user.id).all()
    if not vocabs and not grammars:
        raise HTTPException(status_code=404, detail="Bài học chưa có từ vựng hoặc ngữ pháp.")
    questions = quiz_generator.build_vocab_quiz(vocabs, num_questions=num_questions)
    questions += quiz_generator.build_grammar_quiz(grammars, num_questions=max(2, num_questions // 3))
    if not questions:
        raise HTTPException(status_code=422, detail="Không thể tạo câu hỏi từ nội dung bài học này.")
    return {"lesson_id": lesson_id, "questions": questions}


@router.get("/final-test/{lesson_id}")
def final_test(lesson_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """Bài kiểm tra cuối buổi: trộn từ vựng và ngữ pháp của bài (của chính người dùng)."""
    lesson = db.get(Lesson, lesson_id)
    if not lesson or lesson.user_id != user.id:
        raise HTTPException(status_code=404, detail="Không tìm thấy bài học.")
    if lesson.status != LessonStatus.confirmed:
        raise HTTPException(status_code=409, detail="Bài học chưa được xác nhận.")
    vocabs = db.query(Vocabulary).filter(Vocabulary.lesson_id == lesson_id, Vocabulary.user_id == user.id).all()
    grammars = db.query(GrammarPoint).filter(GrammarPoint.lesson_id == lesson_id, GrammarPoint.user_id == user.id).all()
    questions = quiz_generator.build_final_test(vocabs, grammars, num_questions=8)
    if not questions:
        raise HTTPException(status_code=422, detail="Không thể tạo bài kiểm tra.")
    return {"lesson_id": lesson_id, "questions": questions}


@router.get("/review")
def review_quiz(limit: int = 10, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """Quiz ôn tập từ các nội dung đến hạn của người dùng (ưu tiên quá hạn và hay sai)."""
    import datetime as dt

    from app.models import ReviewSchedule, ReviewState

    today = dt.date.today()
    schedules = (
        db.query(ReviewSchedule)
        .filter(
            ReviewSchedule.user_id == user.id,
            ReviewSchedule.due_date <= today,
            ReviewSchedule.state != ReviewState.new,
        )
        .order_by(ReviewSchedule.lapses.desc(), ReviewSchedule.due_date)
        .limit(limit * 2)
        .all()
    )
    vocab_ids = [s.vocabulary_id for s in schedules if s.vocabulary_id]
    grammar_ids = [s.grammar_point_id for s in schedules if s.grammar_point_id]
    vocabs = db.query(Vocabulary).filter(Vocabulary.user_id == user.id, Vocabulary.id.in_(vocab_ids)).all() if vocab_ids else []
    grammars = db.query(GrammarPoint).filter(GrammarPoint.user_id == user.id, GrammarPoint.id.in_(grammar_ids)).all() if grammar_ids else []
    questions = quiz_generator.build_vocab_quiz(vocabs, num_questions=limit)
    questions += quiz_generator.build_grammar_quiz(grammars, num_questions=max(2, limit // 3))
    return {"questions": questions[: limit + 4]}
