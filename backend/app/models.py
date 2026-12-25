"""Model database HANGUL FLOW.

Sơ đồ quan hệ:
  User 1--* Lesson 1--* Vocabulary / GrammarPoint / Task
  Vocabulary/GrammarPoint 1--* PracticeLog
  Vocabulary/GrammarPoint 1--1 ReviewSchedule
Mọi bảng dữ liệu học tập đều có user_id — dữ liệu tách biệt hoàn toàn theo tài khoản.
"""
from __future__ import annotations

import datetime as dt
import enum
import uuid
from typing import Any

from sqlalchemy import JSON, Boolean, Date, DateTime, Enum, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def _uuid() -> str:
    return uuid.uuid4().hex


def _now() -> dt.datetime:
    return dt.datetime.now(dt.UTC)


# ---------------------------------------------------------------------------
# Enum
# ---------------------------------------------------------------------------

class LessonStatus(str, enum.Enum):
    draft = "draft"          # vừa OCR/nhập, chờ người dùng xác nhận
    confirmed = "confirmed"  # người dùng đã xác nhận → sinh nhiệm vụ


class TaskStatus(str, enum.Enum):
    pending = "pending"
    in_progress = "in_progress"
    done = "done"
    skipped = "skipped"


class TaskKind(str, enum.Enum):
    review_old = "review_old"        # ôn kiến thức cũ
    learn_vocab = "learn_vocab"      # học từ mới
    learn_grammar = "learn_grammar"  # hiểu ngữ pháp mới
    handwriting = "handwriting"      # luyện viết vào vở
    recall = "recall"                # tự nhớ lại không nhìn đáp án
    quiz = "quiz"                    # quiz theo ngữ cảnh
    listening = "listening"          # luyện nghe/phản xạ
    final_test = "final_test"        # kiểm tra cuối buổi


class ReviewState(str, enum.Enum):
    new = "new"            # chưa từng luyện
    learning = "learning"  # đang học, khoảng cách ngắn
    reviewing = "reviewing"
    mastered = "mastered"


class AnswerRating(int, enum.Enum):
    """Tự đánh giá của người học (như SM-2 quality 0-5, rút gọn 4 mức)."""
    blackout = 0   # không nhớ
    hard = 3       # nhớ nhưng rất khó
    good = 4       # nhớ bình thường
    easy = 5       # nhớ dễ dàng


# ---------------------------------------------------------------------------
# Lesson
# ---------------------------------------------------------------------------

class Lesson(Base):
    __tablename__ = "lessons"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(String(32), ForeignKey("users.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(200))
    lesson_date: Mapped[dt.date] = mapped_column(Date, default=dt.date.today)
    class_note: Mapped[str] = mapped_column(Text, default="")     # ghi chú trên lớp
    source_type: Mapped[str] = mapped_column(String(20), default="manual")  # manual | ocr
    status: Mapped[LessonStatus] = mapped_column(Enum(LessonStatus), default=LessonStatus.draft)
    created_at: Mapped[dt.datetime] = mapped_column(DateTime, default=_now)
    updated_at: Mapped[dt.datetime] = mapped_column(DateTime, default=_now, onupdate=_now)

    vocabularies: Mapped[list[Vocabulary]] = relationship(back_populates="lesson", cascade="all, delete-orphan")
    grammar_points: Mapped[list[GrammarPoint]] = relationship(back_populates="lesson", cascade="all, delete-orphan")
    tasks: Mapped[list[Task]] = relationship(back_populates="lesson", cascade="all, delete-orphan")


# ---------------------------------------------------------------------------
# Vocabulary
# ---------------------------------------------------------------------------

class Vocabulary(Base):
    __tablename__ = "vocabularies"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(String(32), ForeignKey("users.id", ondelete="CASCADE"), index=True)
    lesson_id: Mapped[str | None] = mapped_column(ForeignKey("lessons.id", ondelete="CASCADE"), nullable=True)
    korean: Mapped[str] = mapped_column(String(120))
    vietnamese: Mapped[str] = mapped_column(String(300))
    pos: Mapped[str | None] = mapped_column(String(30))          # từ loại: danh từ, động từ...
    pronunciation: Mapped[str | None] = mapped_column(String(120))  # hướng dẫn đọc
    example_ko: Mapped[str | None] = mapped_column(Text)
    example_vi: Mapped[str | None] = mapped_column(Text)
    note: Mapped[str | None] = mapped_column(Text)               # ghi chú cách dùng
    related: Mapped[list | None] = mapped_column(JSON, default=list)   # từ liên quan
    common_mistake: Mapped[str | None] = mapped_column(Text)     # lỗi thường gặp
    is_favorite: Mapped[bool] = mapped_column(Boolean, default=False)
    from_ocr: Mapped[bool] = mapped_column(Boolean, default=False)  # có từ sách/AI không
    created_at: Mapped[dt.datetime] = mapped_column(DateTime, default=_now)

    lesson: Mapped[Lesson | None] = relationship(back_populates="vocabularies")
    practice_logs: Mapped[list[PracticeLog]] = relationship(back_populates="vocabulary", cascade="all, delete-orphan")
    review: Mapped[ReviewSchedule | None] = relationship(back_populates="vocabulary", uselist=False, cascade="all, delete-orphan")


# ---------------------------------------------------------------------------
# Grammar
# ---------------------------------------------------------------------------

class GrammarPoint(Base):
    __tablename__ = "grammar_points"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(String(32), ForeignKey("users.id", ondelete="CASCADE"), index=True)
    lesson_id: Mapped[str | None] = mapped_column(ForeignKey("lessons.id", ondelete="CASCADE"), nullable=True)
    structure: Mapped[str] = mapped_column(String(200))       # vd: N에 있어요/없어요
    meaning: Mapped[str] = mapped_column(Text)                # ý nghĩa (tiếng Việt)
    usage: Mapped[str | None] = mapped_column(Text)           # cách sử dụng
    conjugation: Mapped[str | None] = mapped_column(Text)     # quy tắc kết hợp/biến đổi
    examples: Mapped[list | None] = mapped_column(JSON, default=list)  # [{ko, vi}]
    context_note: Mapped[str | None] = mapped_column(Text)    # ngữ cảnh sử dụng
    comparison: Mapped[str | None] = mapped_column(Text)      # so sánh cấu trúc dễ nhầm
    common_mistake: Mapped[str | None] = mapped_column(Text)
    from_ocr: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[dt.datetime] = mapped_column(DateTime, default=_now)

    lesson: Mapped[Lesson | None] = relationship(back_populates="grammar_points")
    practice_logs: Mapped[list[PracticeLog]] = relationship(back_populates="grammar_point", cascade="all, delete-orphan")
    review: Mapped[ReviewSchedule | None] = relationship(back_populates="grammar_point", uselist=False, cascade="all, delete-orphan")


# ---------------------------------------------------------------------------
# Task (nhiệm vụ hằng ngày)
# ---------------------------------------------------------------------------

class Task(Base):
    __tablename__ = "tasks"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(String(32), ForeignKey("users.id", ondelete="CASCADE"), index=True)
    lesson_id: Mapped[str | None] = mapped_column(ForeignKey("lessons.id", ondelete="SET NULL"), nullable=True)
    kind: Mapped[TaskKind] = mapped_column(Enum(TaskKind))
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text, default="")   # hướng dẫn tiếng Việt
    goal: Mapped[str] = mapped_column(String(300), default="")
    estimated_minutes: Mapped[int] = mapped_column(Integer, default=5)
    due_date: Mapped[dt.date] = mapped_column(Date, default=dt.date.today)
    status: Mapped[TaskStatus] = mapped_column(Enum(TaskStatus), default=TaskStatus.pending)
    result: Mapped[dict | None] = mapped_column(JSON, nullable=True)  # kết quả sau hoàn thành
    created_at: Mapped[dt.datetime] = mapped_column(DateTime, default=_now)
    completed_at: Mapped[dt.datetime | None] = mapped_column(DateTime, nullable=True)

    lesson: Mapped[Lesson | None] = relationship(back_populates="tasks")


# ---------------------------------------------------------------------------
# Practice log + lịch ôn
# ---------------------------------------------------------------------------

class PracticeLog(Base):
    """Một lần trả lời/luyện tập — dùng cho tiến độ và cá nhân hóa."""
    __tablename__ = "practice_logs"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(String(32), ForeignKey("users.id", ondelete="CASCADE"), index=True)
    vocabulary_id: Mapped[str | None] = mapped_column(ForeignKey("vocabularies.id", ondelete="CASCADE"))
    grammar_point_id: Mapped[str | None] = mapped_column(ForeignKey("grammar_points.id", ondelete="CASCADE"))
    task_id: Mapped[str | None] = mapped_column(ForeignKey("tasks.id", ondelete="SET NULL"))
    exercise_type: Mapped[str] = mapped_column(String(40))   # recognize/recall/write/use/listen
    is_correct: Mapped[bool] = mapped_column(Boolean)
    rating: Mapped[int | None] = mapped_column(Integer)      # AnswerRating 0/3/4/5 nếu tự đánh giá
    answer_given: Mapped[str | None] = mapped_column(Text)
    time_ms: Mapped[int | None] = mapped_column(Integer)     # thời gian phản hồi
    created_at: Mapped[dt.datetime] = mapped_column(DateTime, default=_now)

    vocabulary: Mapped[Vocabulary | None] = relationship(back_populates="practice_logs")
    grammar_point: Mapped[GrammarPoint | None] = relationship(back_populates="practice_logs")


class ReviewSchedule(Base):
    """Lịch ôn cách quáng — một dòng cho mỗi từ vựng/ngữ pháp, cập nhật sau mỗi lần luyện."""
    __tablename__ = "review_schedule"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(String(32), ForeignKey("users.id", ondelete="CASCADE"), index=True)
    vocabulary_id: Mapped[str | None] = mapped_column(ForeignKey("vocabularies.id", ondelete="CASCADE"), unique=True)
    grammar_point_id: Mapped[str | None] = mapped_column(ForeignKey("grammar_points.id", ondelete="CASCADE"), unique=True)
    state: Mapped[ReviewState] = mapped_column(Enum(ReviewState), default=ReviewState.new)
    ease: Mapped[float] = mapped_column(Float, default=2.5)       # hệ số dễ (SM-2)
    interval_days: Mapped[int] = mapped_column(Integer, default=0)
    repetitions: Mapped[int] = mapped_column(Integer, default=0)
    lapses: Mapped[int] = mapped_column(Integer, default=0)       # số lần quên
    due_date: Mapped[dt.date] = mapped_column(Date, default=dt.date.today)
    last_reviewed_at: Mapped[dt.datetime | None] = mapped_column(DateTime)
    created_at: Mapped[dt.datetime] = mapped_column(DateTime, default=_now)

    vocabulary: Mapped[Vocabulary | None] = relationship(back_populates="review")
    grammar_point: Mapped[GrammarPoint | None] = relationship(back_populates="review")


class Setting(Base):
    """Cài đặt người học — mỗi dòng là (user_id, key) của một người."""
    __tablename__ = "settings"

    user_id: Mapped[str] = mapped_column(String(32), ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    key: Mapped[str] = mapped_column(String(60), primary_key=True)
    value: Mapped[Any] = mapped_column(JSON)
    updated_at: Mapped[dt.datetime] = mapped_column(DateTime, default=_now, onupdate=_now)


# ---------------------------------------------------------------------------
# Study session — quy trình học hôm nay theo thứ tự bắt buộc
# ---------------------------------------------------------------------------

class StudyStep(str, enum.Enum):
    write_vocab = "write_vocab"        # 1. Viết lại từ vựng đã học
    check_notebook = "check_notebook"  # 2. Chụp vở và xác nhận
    quiz = "quiz"                      # 3. Trắc nghiệm 25 câu
    writing = "writing"                # 4. Luyện viết và ngữ pháp 20 câu
    listening = "listening"            # 5. Luyện nghe
    report = "report"                  # 6. Báo cáo tổng kết
    homework = "homework"              # 7. Bài tập về nhà


# Thứ tự bắt buộc của quy trình — index nhỏ hơn phải xong trước khi mở bước sau
STUDY_STEP_ORDER: list[StudyStep] = [
    StudyStep.write_vocab,
    StudyStep.check_notebook,
    StudyStep.quiz,
    StudyStep.writing,
    StudyStep.listening,
    StudyStep.report,
    StudyStep.homework,
]


class StudySession(Base):
    """Phiên học của một ngày — tối đa 1 phiên/người/ngày.

    Lưu bước hiện tại và kết quả từng bước (JSON) để khôi phục tiến độ
    sau khi tải lại trang hoặc chuyển thiết bị. Bước sau chỉ mở khi bước
    trước hoàn thành — kiểm tra ở backend, không chỉ khóa nút trên frontend.
    """
    __tablename__ = "study_sessions"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(String(32), ForeignKey("users.id", ondelete="CASCADE"), index=True)
    session_date: Mapped[dt.date] = mapped_column(Date, default=dt.date.today)
    current_step: Mapped[StudyStep] = mapped_column(Enum(StudyStep), default=StudyStep.write_vocab)
    finished: Mapped[bool] = mapped_column(Boolean, default=False)
    # Kết quả từng bước: {step: {...kết quả chấm/số liệu...}}
    step_results: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[dt.datetime] = mapped_column(DateTime, default=_now)
    updated_at: Mapped[dt.datetime] = mapped_column(DateTime, default=_now, onupdate=_now)
