"""API Luyện tập — ghi nhận kết quả trả lời, cập nhật lịch ôn (SRS). Theo tài khoản."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import get_current_user
from app.models import GrammarPoint, PracticeLog, ReviewSchedule, Vocabulary
from app.auth_models import User
from app.schemas import PracticeTarget
from app.srs import schedule_review

router = APIRouter(prefix="/api/v1/practice", tags=["practice"])


@router.post("/log", status_code=201)
def log_practice(payload: PracticeTarget, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """Ghi nhận một lần luyện tập và cập nhật lịch ôn của nội dung liên quan.

    Nội dung phải thuộc quyền sở hữu của người dùng — tránh gắn log/lịch ôn
    vào từ vựng của người khác.
    """
    if not payload.vocabulary_id and not payload.grammar_point_id:
        raise HTTPException(status_code=422, detail="Cần chỉ định từ vựng hoặc điểm ngữ pháp.")

    vocab = None
    grammar = None
    if payload.vocabulary_id:
        vocab = db.get(Vocabulary, payload.vocabulary_id)
        if not vocab or vocab.user_id != user.id:
            raise HTTPException(status_code=404, detail="Không tìm thấy từ vựng.")
    if payload.grammar_point_id:
        grammar = db.get(GrammarPoint, payload.grammar_point_id)
        if not grammar or grammar.user_id != user.id:
            raise HTTPException(status_code=404, detail="Không tìm thấy điểm ngữ pháp.")

    log = PracticeLog(
        user_id=user.id,
        vocabulary_id=vocab.id if vocab else None,
        grammar_point_id=grammar.id if grammar else None,
        exercise_type=payload.log.exercise_type,
        is_correct=payload.log.is_correct,
        rating=payload.log.rating,
        answer_given=payload.log.answer_given,
        time_ms=payload.log.time_ms,
    )
    db.add(log)

    # Cập nhật lịch ôn: chất lượng = rating nếu có, đúng = 4, sai = 0
    quality = payload.log.rating if payload.log.rating is not None else (4 if payload.log.is_correct else 0)
    target = vocab if vocab else grammar
    review = db.query(ReviewSchedule).filter(
        (ReviewSchedule.vocabulary_id == vocab.id) if vocab else (ReviewSchedule.grammar_point_id == grammar.id)
    ).first()
    if review is None:
        review = ReviewSchedule(
            user_id=user.id,
            vocabulary_id=vocab.id if vocab else None,
            grammar_point_id=grammar.id if grammar else None,
        )
        db.add(review)
    schedule_review(review, quality)

    db.commit()
    return {
        "ok": True,
        "next_due": review.due_date.isoformat(),
        "state": review.state.value,
        "interval_days": review.interval_days,
    }


@router.get("/handwriting/{vocab_id}")
def get_handwriting_item(vocab_id: str, mode: str = "vi_to_ko", db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """Nội dung luyện viết: hiển thị gợi ý, ẩn đáp án (frontend tự che)."""
    vocab = db.get(Vocabulary, vocab_id)
    if not vocab or vocab.user_id != user.id:
        raise HTTPException(status_code=404, detail="Không tìm thấy từ vựng.")
    return {
        "id": vocab.id,
        "mode": mode,
        "hint_vi": vocab.vietnamese,
        "hint_pos": vocab.pos,
        "hint_pronunciation": vocab.pronunciation,
        # đáp án được gửi kèm để frontend "mở đáp án" khi người học yêu cầu
        "answer_ko": vocab.korean,
        "example_ko": vocab.example_ko,
        "example_vi": vocab.example_vi,
    }
