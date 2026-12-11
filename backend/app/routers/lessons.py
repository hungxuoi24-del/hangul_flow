"""API Bài học — tạo, xem, sửa, tìm kiếm, lọc, xác nhận."""
from __future__ import annotations

import datetime as dt

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.deps import get_current_user
from app.models import GrammarPoint, Lesson, LessonStatus, Task, Vocabulary
from app.auth_models import User
from app.schemas import GrammarCreate, GrammarOut, LessonConfirm, LessonCreate, LessonOut, LessonUpdate, VocabularyCreate, VocabularyOut
from app.services.task_generator import generate_tasks_for_lesson

router = APIRouter(prefix="/api/v1/lessons", tags=["lessons"])


def _lesson_to_out(db: Session, lesson: Lesson) -> LessonOut:
    vocab_count = db.query(func.count(Vocabulary.id)).filter(Vocabulary.lesson_id == lesson.id).scalar() or 0
    grammar_count = db.query(func.count(GrammarPoint.id)).filter(GrammarPoint.lesson_id == lesson.id).scalar() or 0
    return LessonOut(
        id=lesson.id,
        title=lesson.title,
        lesson_date=lesson.lesson_date,
        class_note=lesson.class_note,
        source_type=lesson.source_type,
        status=lesson.status.value,
        created_at=lesson.created_at,
        updated_at=lesson.updated_at,
        vocabulary_count=vocab_count,
        grammar_count=grammar_count,
    )


def _own_lesson(db: Session, lesson_id: str, user: User) -> Lesson:
    """Lấy bài học thuộc quyền sở hữu — mọi ID của người khác trả về 404."""
    lesson = db.get(Lesson, lesson_id)
    if not lesson or lesson.user_id != user.id:
        raise HTTPException(status_code=404, detail="Không tìm thấy bài học.")
    return lesson


@router.get("", response_model=list[LessonOut])
def list_lessons(
    q: str | None = Query(default=None, description="Tìm theo tên hoặc ghi chú"),
    status: str | None = Query(default=None, pattern="^(draft|confirmed)$"),
    date_from: dt.date | None = None,
    date_to: dt.date | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    query = db.query(Lesson).filter(Lesson.user_id == user.id)
    if q:
        like = f"%{q}%"
        query = query.filter(or_(Lesson.title.ilike(like), Lesson.class_note.ilike(like)))
    if status:
        query = query.filter(Lesson.status == LessonStatus(status))
    if date_from:
        query = query.filter(Lesson.lesson_date >= date_from)
    if date_to:
        query = query.filter(Lesson.lesson_date <= date_to)
    lessons = query.order_by(Lesson.lesson_date.desc(), Lesson.created_at.desc()).all()
    return [_lesson_to_out(db, l) for l in lessons]


@router.post("", response_model=LessonOut, status_code=201)
def create_lesson(payload: LessonCreate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    lesson = Lesson(
        user_id=user.id,
        title=payload.title,
        lesson_date=payload.lesson_date or dt.date.today(),
        class_note=payload.class_note,
        source_type="manual",
    )
    db.add(lesson)
    db.commit()
    db.refresh(lesson)
    return _lesson_to_out(db, lesson)


@router.get("/{lesson_id}", response_model=LessonOut)
def get_lesson(lesson_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    lesson = _own_lesson(db, lesson_id, user)
    return _lesson_to_out(db, lesson)


@router.patch("/{lesson_id}", response_model=LessonOut)
def update_lesson(lesson_id: str, payload: LessonUpdate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    lesson = _own_lesson(db, lesson_id, user)
    if payload.title is not None:
        lesson.title = payload.title
    if payload.lesson_date is not None:
        lesson.lesson_date = payload.lesson_date
    if payload.class_note is not None:
        lesson.class_note = payload.class_note
    if payload.status == "confirmed" and lesson.status != LessonStatus.confirmed:
        lesson.status = LessonStatus.confirmed
        generate_tasks_for_lesson(db, lesson)
    db.commit()
    db.refresh(lesson)
    return _lesson_to_out(db, lesson)


@router.delete("/{lesson_id}", status_code=204)
def delete_lesson(lesson_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    lesson = _own_lesson(db, lesson_id, user)
    db.delete(lesson)
    db.commit()


@router.get("/{lesson_id}/vocabularies", response_model=list[VocabularyOut])
def get_lesson_vocab(lesson_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    lesson = _own_lesson(db, lesson_id, user)
    return lesson.vocabularies


@router.get("/{lesson_id}/grammar", response_model=list[GrammarOut])
def get_lesson_grammar(lesson_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    lesson = _own_lesson(db, lesson_id, user)
    return lesson.grammar_points


@router.get("/{lesson_id}/tasks", response_model=list)
def get_lesson_tasks(lesson_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    from app.schemas import TaskOut

    lesson = _own_lesson(db, lesson_id, user)
    tasks = db.query(Task).filter(Task.lesson_id == lesson_id, Task.user_id == user.id).order_by(Task.created_at).all()
    return [TaskOut.model_validate(t).model_dump(mode="json") for t in tasks]


@router.post("/confirm", response_model=LessonOut, status_code=201)
def confirm_lesson(payload: LessonConfirm, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """Tạo bài học chính thức từ nội dung đã được người dùng xem và xác nhận.

    Dùng cho cả nhập tay và kết quả OCR/AI: chỉ những gì nằm trong payload
    (đã qua người dùng) mới được lưu — hệ thống không tự thêm nội dung nào khác.
    """
    lesson = Lesson(
        user_id=user.id,
        title=payload.title,
        lesson_date=payload.lesson_date or dt.date.today(),
        class_note=payload.class_note,
        source_type="manual",
        status=LessonStatus.confirmed,
    )
    for v in payload.vocabularies:
        lesson.vocabularies.append(
            Vocabulary(
                user_id=user.id,
                korean=v.korean,
                vietnamese=v.vietnamese,
                pos=v.pos,
                pronunciation=v.pronunciation,
                example_ko=v.example_ko,
                example_vi=v.example_vi,
                note=v.note,
                related=v.related,
                common_mistake=v.common_mistake,
                from_ocr=v.from_ocr,
            )
        )
    for g in payload.grammar_points:
        lesson.grammar_points.append(
            GrammarPoint(
                user_id=user.id,
                structure=g.structure,
                meaning=g.meaning,
                usage=g.usage,
                conjugation=g.conjugation,
                examples=[e.model_dump() for e in g.examples],
                context_note=g.context_note,
                comparison=g.comparison,
                common_mistake=g.common_mistake,
                from_ocr=g.from_ocr,
            )
        )
    db.add(lesson)
    db.commit()
    db.refresh(lesson)
    # Sinh nhiệm vụ ngay sau xác nhận
    generate_tasks_for_lesson(db, lesson)
    db.commit()
    return _lesson_to_out(db, lesson)
