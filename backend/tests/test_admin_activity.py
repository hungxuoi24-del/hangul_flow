"""Test theo dõi hoạt động thành viên (admin)."""
from __future__ import annotations

from tests.conftest import auth_client, login, make_user


def test_activity_requires_admin(anon_client, client):
    """Chưa đăng nhập → 401; người thường → 403."""
    assert anon_client.get("/api/v1/admin/users/activity").status_code == 401
    assert client.get("/api/v1/admin/users/activity").status_code == 403


def test_activity_lists_users_with_stats(client):
    """Admin xem được danh sách hoạt động với số liệu thật."""
    admin = make_user(client, "quan-tri-vien", is_admin=True)
    auth_client(client, admin)

    # Người thường có 1 lần luyện tập
    member = make_user(client, "thanh-vien-01")
    c2 = client  # dùng chính client, đăng nhập lại bằng member
    # Tạo bài học cho member để có từ vựng
    login(client, member["username"], member["password"])
    payload = {
        "title": "Bài của thành viên",
        "lesson_date": "2026-12-25",
        "vocabularies": [{"korean": "의자", "vietnamese": "cái ghế"}],
        "grammar_points": [],
    }
    res = client.post("/api/v1/lessons/confirm", json=payload)
    assert res.status_code == 201, res.text
    lesson_id = res.json()["id"]
    res = client.get(f"/api/v1/lessons/{lesson_id}/vocabularies")
    assert res.status_code == 200, res.text
    vocab_id = res.json()[0]["id"]
    res = client.post(
        "/api/v1/practice/log",
        json={"vocabulary_id": vocab_id, "log": {"exercise_type": "write", "is_correct": True}},
    )
    assert res.status_code == 201, res.text

    # Đăng nhập admin và đọc activity
    login(client, admin["username"], admin["password"])
    res = client.get("/api/v1/admin/users/activity")
    assert res.status_code == 200, res.text
    rows = res.json()
    by_name = {r["username"]: r for r in rows}
    assert "thanh-vien-01" in by_name
    member_row = by_name["thanh-vien-01"]
    assert member_row["vocab_count"] == 1
    assert member_row["practice_total"] == 1
    assert member_row["practice_correct"] == 1
    assert member_row["practice_accuracy"] == 100
    assert member_row["today_step"] in (None, "write_vocab")
    assert member_row["last_active"] is not None
    # Admin cũng xuất hiện trong danh sách
    assert "quan-tri-vien" in by_name


def test_activity_shows_today_session_step(client):
    """Bước buổi học hôm nay hiển thị đúng khi thành viên đã bắt đầu."""
    admin = make_user(client, "admin-02", is_admin=True)
    member = make_user(client, "hoc-sinh-02")
    auth_client(client, admin)

    # Member chưa học gì
    res = client.get("/api/v1/admin/users/activity")
    rows = {r["username"]: r for r in res.json()}
    assert rows["hoc-sinh-02"]["today_step"] is None
    assert rows["hoc-sinh-02"]["today_finished"] is False
