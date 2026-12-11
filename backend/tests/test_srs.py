"""Kiểm thử thuật toán SRS độc lập."""
from __future__ import annotations

import datetime as dt

from app.models import ReviewSchedule, ReviewState
from app.srs import is_due, schedule_review


def make_review() -> ReviewSchedule:
    return ReviewSchedule(vocabulary_id="v1", grammar_point_id=None)


def test_first_correct_gives_1_day():
    r = make_review()
    schedule_review(r, 4, today=dt.date(2026, 12, 10))
    assert r.interval_days == 1
    assert r.due_date == dt.date(2026, 12, 11)
    assert r.state == ReviewState.reviewing


def test_second_correct_gives_6_days():
    r = make_review()
    schedule_review(r, 4)
    schedule_review(r, 4)
    assert r.interval_days == 6


def test_wrong_resets_and_marks_lapse():
    r = make_review()
    schedule_review(r, 4)
    schedule_review(r, 4)
    before = r.lapses or 0
    schedule_review(r, 0)  # quên hoàn toàn
    assert r.repetitions == 0
    assert (r.lapses or 0) == before + 1
    assert r.interval_days == 1
    assert r.state == ReviewState.learning


def test_interval_grows_with_repetitions():
    r = make_review()
    for _ in range(5):
        schedule_review(r, 4)
    assert r.interval_days > 6


def test_mastered_after_long_interval():
    r = make_review()
    for _ in range(7):
        schedule_review(r, 5)
    assert r.state == ReviewState.mastered
    assert r.interval_days >= 21


def test_never_negative_interval():
    r = make_review()
    schedule_review(r, 0)
    assert r.interval_days >= 1


def test_is_due_logic():
    r = make_review()
    today = dt.date(2026, 12, 10)
    # Trạng thái new → không đến hạn
    assert not is_due(r, today)
    schedule_review(r, 4, today=dt.date(2026, 11, 1))
    assert is_due(r, today)  # 11/02 <= 12/10 (quá hạn lâu)


def test_progress_not_deleted_after_break():
    """Nghỉ 30 ngày: tiến độ vẫn còn, chỉ chuyển sang quá hạn."""
    r = make_review()
    schedule_review(r, 4, today=dt.date(2026, 12, 1))
    schedule_review(r, 4, today=dt.date(2026, 12, 7))
    long_after = dt.date(2027, 1, 15)
    assert r.repetitions == 2  # tiến độ còn nguyên
    assert is_due(r, long_after)  # và đến hạn ôn lại
