"""Schema Pydantic — xác thực dữ liệu vào/ra API."""
from __future__ import annotations

import datetime as dt
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

KOREAN_RE = None  # không ép buộc: người dùng có thể nhập romaja khi mới học


# ---------------------------------------------------------------------------
# Lesson
# ---------------------------------------------------------------------------

class LessonCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    lesson_date: dt.date | None = None
    class_note: str = ""


class LessonUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    lesson_date: dt.date | None = None
    class_note: str | None = None
    status: str | None = None  # "confirmed"


class LessonOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    title: str
    lesson_date: dt.date
    class_note: str
    source_type: str
    status: str
    created_at: dt.datetime
    updated_at: dt.datetime
    vocabulary_count: int = 0
    grammar_count: int = 0


# ---------------------------------------------------------------------------
# Vocabulary
# ---------------------------------------------------------------------------

class VocabularyCreate(BaseModel):
    korean: str = Field(min_length=1, max_length=120)
    vietnamese: str = Field(min_length=1, max_length=300)
    pos: str | None = None
    pronunciation: str | None = None
    example_ko: str | None = None
    example_vi: str | None = None
    note: str | None = None
    related: list[str] = Field(default_factory=list)
    common_mistake: str | None = None
    lesson_id: str | None = None
    from_ocr: bool = False


class VocabularyUpdate(BaseModel):
    korean: str | None = Field(default=None, min_length=1, max_length=120)
    vietnamese: str | None = Field(default=None, min_length=1, max_length=300)
    pos: str | None = None
    pronunciation: str | None = None
    example_ko: str | None = None
    example_vi: str | None = None
    note: str | None = None
    related: list[str] | None = None
    common_mistake: str | None = None
    is_favorite: bool | None = None


class VocabularyOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    lesson_id: str | None
    korean: str
    vietnamese: str
    pos: str | None
    pronunciation: str | None
    example_ko: str | None
    example_vi: str | None
    note: str | None
    related: list | None
    common_mistake: str | None
    is_favorite: bool
    from_ocr: bool
    created_at: dt.datetime


# ---------------------------------------------------------------------------
# Grammar
# ---------------------------------------------------------------------------

class GrammarExample(BaseModel):
    ko: str
    vi: str


class GrammarCreate(BaseModel):
    structure: str = Field(min_length=1, max_length=200)
    meaning: str = Field(min_length=1)
    usage: str | None = None
    conjugation: str | None = None
    examples: list[GrammarExample] = Field(default_factory=list)
    context_note: str | None = None
    comparison: str | None = None
    common_mistake: str | None = None
    lesson_id: str | None = None
    from_ocr: bool = False


class GrammarUpdate(BaseModel):
    structure: str | None = Field(default=None, min_length=1, max_length=200)
    meaning: str | None = None
    usage: str | None = None
    conjugation: str | None = None
    examples: list[GrammarExample] | None = None
    context_note: str | None = None
    comparison: str | None = None
    common_mistake: str | None = None


class GrammarOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    lesson_id: str | None
    structure: str
    meaning: str
    usage: str | None
    conjugation: str | None
    examples: list | None
    context_note: str | None
    comparison: str | None
    common_mistake: str | None
    from_ocr: bool
    created_at: dt.datetime


# ---------------------------------------------------------------------------
# Task
# ---------------------------------------------------------------------------

class TaskOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    lesson_id: str | None
    kind: str
    title: str
    description: str
    goal: str
    estimated_minutes: int
    due_date: dt.date
    status: str
    result: dict | None
    created_at: dt.datetime
    completed_at: dt.datetime | None


class TaskStatusUpdate(BaseModel):
    status: str = Field(pattern="^(pending|in_progress|done|skipped)$")
    result: dict | None = None


# ---------------------------------------------------------------------------
# Practice
# ---------------------------------------------------------------------------

class PracticeLogCreate(BaseModel):
    exercise_type: str = Field(pattern="^(recognize|recall|write|use|listen|grammar_choice|grammar_fill)$")
    is_correct: bool
    rating: int | None = Field(default=None, ge=0, le=5)
    answer_given: str | None = None
    time_ms: int | None = Field(default=None, ge=0)


class PracticeTarget(BaseModel):
    """Ghi nhận luyện tập gắn với một từ vựng hoặc điểm ngữ pháp."""
    vocabulary_id: str | None = None
    grammar_point_id: str | None = None
    log: PracticeLogCreate

    @field_validator("log")
    @classmethod
    def _target_required(cls, _v: PracticeLogCreate, info: Any) -> PracticeLogCreate:
        return _v


# ---------------------------------------------------------------------------
# AI / OCR
# ---------------------------------------------------------------------------

class OCRUploadOut(BaseModel):
    """Kết quả tạm (draft) — người dùng phải xác nhận trước khi thành bài học chính thức."""
    text: str
    confidence: float | None = None
    ai_unavailable: bool = False
    message: str | None = None


class ExtractOut(BaseModel):
    """Nội dung AI trích xuất — tất cả nằm ở tầng draft, chưa vào database chính thức."""
    vocabularies: list[VocabularyCreate] = []
    grammar_points: list[GrammarCreate] = []
    uncertain: list[str] = []          # phần AI không chắc chắn, cần người dùng kiểm tra
    ai_unavailable: bool = False
    message: str | None = None


class LessonConfirm(BaseModel):
    """Xác nhận bài học: danh sách nội dung đã được người dùng sửa/chọn giữ lại."""
    title: str = Field(min_length=1, max_length=200)
    lesson_date: dt.date | None = None
    class_note: str = ""
    vocabularies: list[VocabularyCreate] = Field(default_factory=list)
    grammar_points: list[GrammarCreate] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# AI — quiz / kế hoạch hằng ngày / giải thích câu sai
# ---------------------------------------------------------------------------

class AIQuizQuestionIn(BaseModel):
    """Định dạng câu hỏi AI trả về — xác thực trước khi đưa vào quiz."""
    question: str = Field(min_length=1, max_length=500)
    options: list[str] = Field(min_length=2, max_length=6)
    answer: str = Field(min_length=1, max_length=300)
    explanation_vi: str | None = None
    extra_example: GrammarExample | None = None
    vocab_id: str | None = None
    grammar_id: str | None = None

    @field_validator("answer")
    @classmethod
    def _answer_in_options(cls, v: str, info: Any) -> str:
        options = info.data.get("options")
        if options and v not in options:
            raise ValueError("Đáp án phải khớp một lựa chọn")
        return v


class AIQuizQuestionOut(BaseModel):
    """Câu hỏi AI sau chuẩn hóa — cùng schema với QuizQuestion của frontend."""
    type: str = "choice"
    mode: str = "ai_choice"
    question: str
    options: list[str]
    answer: str
    explanation_vi: str | None = None
    extra_example: GrammarExample | None = None
    vocab_id: str | None = None
    grammar_id: str | None = None

    model_config = ConfigDict(extra="ignore")


class AIPlanTaskOut(BaseModel):
    """Một nhiệm vụ trong kế hoạch hằng ngày AI trả về."""
    title: str = Field(min_length=1, max_length=200)
    description: str = ""
    goal: str = ""
    estimated_minutes: int = Field(default=5, ge=1, le=180)
    kind: str = "quiz"


class ExplainIn(BaseModel):
    """Yêu cầu giải thích câu sai."""
    question: str = Field(min_length=1, max_length=500)
    correct_answer: str = Field(min_length=1, max_length=300)
    user_answer: str = Field(min_length=1, max_length=300)
    context_ko: str = Field(default="", max_length=500)
    context_vi: str = Field(default="", max_length=500)


# ---------------------------------------------------------------------------
# Ôn tập
# ---------------------------------------------------------------------------

class ReviewDueOut(BaseModel):
    vocabulary: VocabularyOut | None = None
    grammar: GrammarOut | None = None
    state: str
    due_date: dt.date
    is_overdue: bool
    times_wrong: int


# ---------------------------------------------------------------------------
# Tiến độ
# ---------------------------------------------------------------------------

class ProgressOut(BaseModel):
    total_vocab: int
    total_grammar: int
    vocab_learned: int          # đã luyện ít nhất 1 lần
    vocab_mastered: int
    grammar_practiced: int
    recognition_accuracy: float | None = None   # tỉ lệ nhận diện đúng
    recall_accuracy: float | None = None        # tỉ lệ tự nhớ lại đúng
    write_accuracy: float | None = None         # tỉ lệ viết đúng
    use_accuracy: float | None = None           # tỉ lệ dùng trong câu đúng
    listening_accuracy: float | None = None
    total_practices: int
    total_reviews: int
    total_study_minutes: int
    weekly_practices: list[dict]   # 7 ngày gần nhất [{date, count, correct}]
    weak_items: list[dict]         # nội dung yếu cần khắc phục


# ---------------------------------------------------------------------------
# Cài đặt
# ---------------------------------------------------------------------------

class SettingsUpdate(BaseModel):
    daily_goal_minutes: int | None = Field(default=None, ge=5, le=300)
    difficulty: str | None = Field(default=None, pattern="^(de|khó|trung bình|dễ)$")
    sound_enabled: bool | None = None
    show_romaja: bool | None = None
