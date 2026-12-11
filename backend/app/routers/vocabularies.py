"""API Từ vựng — CRUD, tìm kiếm, lọc, yêu thích. Mọi dữ liệu theo tài khoản đăng nhập."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import get_current_user
from app.models import Vocabulary
from app.auth_models import User
from app.schemas import VocabularyCreate, VocabularyOut, VocabularyUpdate

router = APIRouter(prefix="/api/v1/vocabularies", tags=["vocabularies"])


def _resolve_own_lesson(db: Session, user: User, lesson_id: str | None):
    """Nếu có lesson_id, phải là bài học của chính người dùng — không gắn chéo tài khoản."""
    if lesson_id:
        from app.models import Lesson

        lesson = db.get(Lesson, lesson_id)
        if not lesson or lesson.user_id != user.id:
            raise HTTPException(status_code=404, detail="Không tìm thấy bài học.")
    return lesson_id


@router.get("", response_model=list[VocabularyOut])
def list_vocabularies(
    q: str | None = Query(default=None, description="Tìm theo tiếng Hàn hoặc nghĩa tiếng Việt"),
    lesson_id: str | None = None,
    favorite: bool | None = None,
    limit: int = Query(default=200, le=500),
    offset: int = 0,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    query = db.query(Vocabulary).filter(Vocabulary.user_id == user.id)
    if q:
        like = f"%{q}%"
        query = query.filter(or_(Vocabulary.korean.ilike(like), Vocabulary.vietnamese.ilike(like)))
    if lesson_id:
        query = query.filter(Vocabulary.lesson_id == lesson_id, Vocabulary.user_id == user.id)
    if favorite is not None:
        query = query.filter(Vocabulary.is_favorite == favorite)
    return query.order_by(Vocabulary.created_at.desc()).offset(offset).limit(limit).all()


@router.post("", response_model=VocabularyOut, status_code=201)
def create_vocabulary(payload: VocabularyCreate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    own_lesson_id = _resolve_own_lesson(db, user, payload.lesson_id)
    vocab = Vocabulary(
        user_id=user.id,
        korean=payload.korean,
        vietnamese=payload.vietnamese,
        pos=payload.pos,
        pronunciation=payload.pronunciation,
        example_ko=payload.example_ko,
        example_vi=payload.example_vi,
        note=payload.note,
        related=payload.related,
        common_mistake=payload.common_mistake,
        lesson_id=own_lesson_id,
        from_ocr=payload.from_ocr,
    )
    db.add(vocab)
    db.commit()
    db.refresh(vocab)
    return vocab


@router.get("/{vocab_id}", response_model=VocabularyOut)
def get_vocabulary(vocab_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    vocab = db.get(Vocabulary, vocab_id)
    if not vocab or vocab.user_id != user.id:
        raise HTTPException(status_code=404, detail="Không tìm thấy từ vựng.")
    return vocab


@router.patch("/{vocab_id}", response_model=VocabularyOut)
def update_vocabulary(vocab_id: str, payload: VocabularyUpdate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    vocab = db.get(Vocabulary, vocab_id)
    if not vocab or vocab.user_id != user.id:
        raise HTTPException(status_code=404, detail="Không tìm thấy từ vựng.")
    data = payload.model_dump(exclude_unset=True)
    for field, value in data.items():
        setattr(vocab, field, value)
    db.commit()
    db.refresh(vocab)
    return vocab


@router.delete("/{vocab_id}", status_code=204)
def delete_vocabulary(vocab_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    vocab = db.get(Vocabulary, vocab_id)
    if not vocab or vocab.user_id != user.id:
        raise HTTPException(status_code=404, detail="Không tìm thấy từ vựng.")
    db.delete(vocab)
    db.commit()
