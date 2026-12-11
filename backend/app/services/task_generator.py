"""Sinh nhiệm vụ học tập từ bài học đã xác nhận.

Ưu tiên: ôn nội dung cũ đến hạn → học từ mới → ngữ pháp mới → luyện viết →
tự nhớ lại → quiz → kiểm tra cuối buổi. Khối lượng điều chỉnh theo mục tiêu
thời gian hằng ngày của người học và số nội dung cần ôn.
"""
from __future__ import annotations

import datetime as dt

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models import GrammarPoint, Lesson, ReviewSchedule, ReviewState, Task, TaskKind, Vocabulary


def _due_count(db: Session, user_id: str) -> int:
    today = dt.date.today()
    vocab_due = (
        db.query(func.count(ReviewSchedule.id))
        .join(Vocabulary, ReviewSchedule.vocabulary_id == Vocabulary.id)
        .filter(
            Vocabulary.user_id == user_id,
            ReviewSchedule.due_date <= today,
            ReviewSchedule.state.in_([ReviewState.learning, ReviewState.reviewing, ReviewState.mastered]),
        )
        .scalar()
        or 0
    )
    grammar_due = (
        db.query(func.count(ReviewSchedule.id))
        .join(GrammarPoint, ReviewSchedule.grammar_point_id == GrammarPoint.id)
        .filter(
            GrammarPoint.user_id == user_id,
            ReviewSchedule.due_date <= today,
            ReviewSchedule.state.in_([ReviewState.learning, ReviewState.reviewing, ReviewState.mastered]),
        )
        .scalar()
        or 0
    )
    return vocab_due + grammar_due


def _daily_goal_minutes(db: Session, user_id: str) -> int:
    from app.models import Setting

    row = db.get(Setting, (user_id, "daily_goal_minutes"))
    if row and isinstance(row.value, int):
        return max(5, min(300, row.value))
    return 20


def generate_tasks_for_lesson(db: Session, lesson: Lesson) -> list[Task]:
    """Sinh danh sách nhiệm vụ cho bài học vừa xác nhận (nhiệm vụ gắn với chủ sở hữu bài học)."""
    uid = lesson.user_id
    due = _due_count(db, uid)
    goal = _daily_goal_minutes(db, uid)
    # Nếu nhiều nội dung cần ôn (>= 10), giảm khối lượng nội dung mới
    heavy_review = due >= 10

    new_vocab_count = len(lesson.vocabularies)
    new_grammar_count = len(lesson.grammar_points)

    tasks: list[Task] = []
    today = dt.date.today()

    def add(kind: TaskKind, title: str, description: str, goal_text: str, minutes: int) -> None:
        tasks.append(
            Task(
                user_id=uid,
                lesson_id=lesson.id,
                kind=kind,
                title=title,
                description=description,
                goal=goal_text,
                estimated_minutes=minutes,
                due_date=today,
            )
        )

    # 1. Ôn kiến thức cũ (nếu có)
    if due > 0:
        add(
            TaskKind.review_old,
            f"Ôn tập {due} nội dung đến hạn",
            "Mở trang Ôn tập và hoàn thành các thẻ ôn hôm nay. Trả lời sai sẽ được xếp lịch ôn lại sớm hơn.",
            f"Nhớ lại {due} từ vựng/ngữ pháp đã học",
            min(15, max(5, due)),
        )

    if heavy_review:
        # Nhiều nội dung cần ôn → chỉ học một phần nhỏ nội dung mới hôm nay
        vocab_limit = max(3, new_vocab_count // 3)
        add(
            TaskKind.learn_vocab,
            f"Học {vocab_limit} từ vựng mới đầu bài",
            f"Hôm nay có nhiều nội dung cần ôn, nên chỉ học {vocab_limit} từ đầu tiên. "
            "Các từ còn lại sẽ được đưa vào buổi học sau.",
            "Nhận diện và hiểu nghĩa của các từ mới",
            5,
        )
        if new_grammar_count > 0:
            add(
                TaskKind.learn_grammar,
                "Đọc hiểu 1 điểm ngữ pháp chính",
                "Xem mục Ngữ pháp, đọc kỹ ý nghĩa, cách dùng và ví dụ của cấu trúc đầu tiên trong bài.",
                "Hiểu ý nghĩa và ngữ cảnh của cấu trúc",
                5,
            )
    else:
        if new_vocab_count > 0:
            add(
                TaskKind.learn_vocab,
                f"Học {new_vocab_count} từ vựng mới",
                "Mở phần từ vựng của bài này, nghe cách đọc, xem nghĩa và ví dụ của từng từ.",
                "Nhận diện và hiểu nghĩa của tất cả từ mới",
                max(5, new_vocab_count * 2),
            )
        if new_grammar_count > 0:
            add(
                TaskKind.learn_grammar,
                f"Hiểu {new_grammar_count} điểm ngữ pháp mới",
                "Xem mục Ngữ pháp: đọc ý nghĩa, cách kết hợp và các ví dụ tiếng Hàn kèm dịch.",
                "Hiểu ý nghĩa và biết cách dùng cấu trúc",
                max(5, new_grammar_count * 5),
            )

    # 2. Luyện viết vào vở
    if new_vocab_count > 0 or new_grammar_count > 0:
        add(
            TaskKind.handwriting,
            "Luyện viết vào vở",
            "Mở chế độ Luyện viết, viết từng từ tiếng Hàn vào vở thật, sau đó tự so sánh với đáp án.",
            "Viết đúng chính tả ít nhất một nửa số từ",
            8,
        )

    # 3. Tự nhớ lại (recall)
    if new_vocab_count > 0:
        add(
            TaskKind.recall,
            "Tự nhớ lại không nhìn đáp án",
            "Xem nghĩa tiếng Việt và tự viết/gọi tên từ tiếng Hàn mà KHÔNG nhìn đáp án, rồi tự đánh giá mức nhớ.",
            "Ghi nhớ chủ động ít nhất 5 từ",
            6,
        )

    # 4. Quiz theo ngữ cảnh
    if new_vocab_count > 0 or new_grammar_count > 0:
        add(
            TaskKind.quiz,
            "Làm quiz theo tình huống",
            "Hoàn thành bài quiz của bài học: chọn nghĩa đúng, điền từ vào câu, chọn trợ từ phù hợp.",
            "Trả lời đúng ít nhất 70% câu hỏi",
            8,
        )

    # 5. Luyện nghe (nếu trình duyệt có tổng hợp giọng nói)
    if new_vocab_count > 0:
        add(
            TaskKind.listening,
            "Luyện nghe và phản xạ",
            "Bật chế độ luyện nghe: nghe âm thanh tiếng Hàn rồi chọn nghĩa đúng. Có thể nghe lại nhiều lần.",
            "Nhận diện đúng từ qua âm thanh",
            5,
        )

    # 6. Kiểm tra cuối buổi
    total_items = new_vocab_count + new_grammar_count
    if total_items > 0:
        add(
            TaskKind.final_test,
            "Kiểm tra cuối buổi",
            "Làm bài kiểm tra tổng hợp ngắn gồm nội dung mới và ôn tập để hoàn thành buổi học hôm nay.",
            "Hoàn thành bài kiểm tra tổng hợp",
            7,
        )

    # Cắt nhiệm vụ theo mục tiêu thời gian (nếu vượt quá ~1.5x mục tiêu)
    budget = goal * 2
    kept: list[Task] = []
    used = 0
    for t in tasks:
        if used + t.estimated_minutes <= budget or not kept:
            kept.append(t)
            used += t.estimated_minutes
        else:
            break
    for t in kept:
        db.add(t)
    db.flush()
    return kept
