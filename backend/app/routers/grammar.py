"""API Ngữ pháp — CRUD, tìm kiếm. Mọi dữ liệu theo tài khoản đăng nhập."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import get_current_user
from app.models import GrammarPoint
from app.auth_models import User
from app.schemas import GrammarCreate, GrammarOut, GrammarUpdate

router = APIRouter(prefix="/api/v1/grammar", tags=["grammar"])


def _resolve_own_lesson(db: Session, user: User, lesson_id: str | None):
    """Nếu có lesson_id, phải là bài học của chính người dùng — không gắn chéo tài khoản."""
    if lesson_id:
        from app.models import Lesson

        lesson = db.get(Lesson, lesson_id)
        if not lesson or lesson.user_id != user.id:
            raise HTTPException(status_code=404, detail="Không tìm thấy bài học.")
    return lesson_id


@router.get("", response_model=list[GrammarOut])
def list_grammar(
    q: str | None = Query(default=None, description="Tìm theo cấu trúc hoặc ý nghĩa"),
    lesson_id: str | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    query = db.query(GrammarPoint).filter(GrammarPoint.user_id == user.id)
    if q:
        like = f"%{q}%"
        query = query.filter(or_(GrammarPoint.structure.ilike(like), GrammarPoint.meaning.ilike(like)))
    if lesson_id:
        query = query.filter(GrammarPoint.lesson_id == lesson_id, GrammarPoint.user_id == user.id)
    return query.order_by(GrammarPoint.created_at.desc()).all()


@router.post("", response_model=GrammarOut, status_code=201)
def create_grammar(payload: GrammarCreate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    own_lesson_id = _resolve_own_lesson(db, user, payload.lesson_id)
    gp = GrammarPoint(
        user_id=user.id,
        structure=payload.structure,
        meaning=payload.meaning,
        usage=payload.usage,
        conjugation=payload.conjugation,
        examples=[e.model_dump() for e in payload.examples],
        context_note=payload.context_note,
        comparison=payload.comparison,
        common_mistake=payload.common_mistake,
        lesson_id=own_lesson_id,
        from_ocr=payload.from_ocr,
    )
    db.add(gp)
    db.commit()
    db.refresh(gp)
    return gp


@router.get("/{grammar_id}", response_model=GrammarOut)
def get_grammar(grammar_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    gp = db.get(GrammarPoint, grammar_id)
    if not gp or gp.user_id != user.id:
        raise HTTPException(status_code=404, detail="Không tìm thấy điểm ngữ pháp.")
    return gp


@router.patch("/{grammar_id}", response_model=GrammarOut)
def update_grammar(grammar_id: str, payload: GrammarUpdate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    gp = db.get(GrammarPoint, grammar_id)
    if not gp or gp.user_id != user.id:
        raise HTTPException(status_code=404, detail="Không tìm thấy điểm ngữ pháp.")
    data = payload.model_dump(exclude_unset=True)
    if "examples" in data and data["examples"] is not None:
        data["examples"] = [e if isinstance(e, dict) else e.model_dump() for e in data["examples"]]
    for field, value in data.items():
        setattr(gp, field, value)
    db.commit()
    db.refresh(gp)
    return gp


@router.delete("/{grammar_id}", status_code=204)
def delete_grammar(grammar_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    gp = db.get(GrammarPoint, grammar_id)
    if not gp or gp.user_id != user.id:
        raise HTTPException(status_code=404, detail="Không tìm thấy điểm ngữ pháp.")
    db.delete(gp)
    db.commit()
