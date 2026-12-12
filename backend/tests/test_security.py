"""Kiểm thử bảo mật: đăng nhập, khóa tài khoản, tách biệt dữ liệu giữa hai người dùng."""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from tests.conftest import auth_client, login, make_user


# ---------------------------------------------------------------------------
# Đăng nhập
# ---------------------------------------------------------------------------

class TestLogin:
    def test_login_ok(self, client, anon_client):
        user = make_user(client, "dangnhap_ok")
        res = anon_client.post("/api/v1/auth/login", json={"username": user["username"], "password": user["password"]})
        assert res.status_code == 200
        assert res.json()["username"] == user["username"]
        # Cookie phiên đã được đặt
        assert "hf_session" in res.cookies

    def test_login_sets_cross_site_cookie_for_https_origin(self, client, anon_client):
        user = make_user(client, "cookie_cross_site")
        res = anon_client.post(
            "/api/v1/auth/login",
            json={"username": user["username"], "password": user["password"]},
            headers={"Origin": "https://hangul-flow.vercel.app"},
        )
        assert res.status_code == 200
        cookie = res.headers["set-cookie"].lower()
        assert "samesite=none" in cookie
        assert "secure" in cookie

        user = make_user(client, "dangnhap_sai")
        res = anon_client.post("/api/v1/auth/login", json={"username": user["username"], "password": "sai-roi"})
        assert res.status_code == 401
        # Thông báo chung — không tiết lộ username có tồn tại
        assert "không đúng" in res.json()["detail"]

    def test_login_unknown_user(self, client, anon_client):
        res = anon_client.post("/api/v1/auth/login", json={"username": "khong-ton-tai", "password": "bat-ky-123"})
        assert res.status_code == 401

    def test_me_requires_login(self, anon_client):
        assert anon_client.get("/api/v1/auth/me").status_code == 401

    def test_me_after_login(self, client):
        res = client.get("/api/v1/auth/me")
        assert res.status_code == 200
        assert res.json()["username"]

    def test_logout_invalidates_session(self, client):
        assert client.get("/api/v1/auth/me").status_code == 200
        res = client.post("/api/v1/auth/logout")
        assert res.status_code == 204
        # Phiên không còn hợp lệ
        assert client.get("/api/v1/auth/me").status_code == 401

    def test_lockout_after_5_failures(self, client, anon_client):
        user = make_user(client, "bi-khoa-tam")
        for _ in range(5):
            anon_client.post("/api/v1/auth/login", json={"username": user["username"], "password": "sai-nhiu-qua"})
        res = anon_client.post(
            "/api/v1/auth/login", json={"username": user["username"], "password": user["password"]}
        )
        # Đúng mật khẩu nhưng tài khoản tạm khóa
        assert res.status_code == 423

    def test_locked_account_rejects_even_correct_password(self, client, anon_client):
        """Tài khoản bị admin khóa (is_active=False) → 403 kể cả mật khẩu đúng."""
        from app.database import SessionLocal
        from app.auth_models import User

        user = make_user(client, "bi-admin-khoa")
        db = SessionLocal()
        try:
            u = db.query(User).filter(User.username == user["username"]).first()
            u.is_active = False
            db.commit()
        finally:
            db.close()
        res = anon_client.post("/api/v1/auth/login", json={"username": user["username"], "password": user["password"]})
        assert res.status_code == 403

    def test_change_password(self, client):
        me = client.get("/api/v1/auth/me").json()
        # Đổi mật khẩu
        res = client.patch("/api/v1/auth/password", json={"old_password": "mat-khau-test-123", "new_password": "mat-khau-moi-456"})
        assert res.status_code == 200
        # Đăng nhập bằng mật khẩu mới được
        client.post("/api/v1/auth/logout")
        res = client.post("/api/v1/auth/login", json={"username": me["username"], "password": "mat-khau-moi-456"})
        assert res.status_code == 200
        # Mật khẩu cũ không dùng được
        client.post("/api/v1/auth/logout")
        res = client.post("/api/v1/auth/login", json={"username": me["username"], "password": "mat-khau-test-123"})
        assert res.status_code == 401

    def test_change_password_wrong_old(self, client):
        res = client.patch("/api/v1/auth/password", json={"old_password": "khong-dung", "new_password": "mat-khau-moi-456"})
        assert res.status_code == 400

    def test_password_min_length(self, client):
        res = client.patch("/api/v1/auth/password", json={"old_password": "mat-khau-test-123", "new_password": "ngan"})
        assert res.status_code == 422


# ---------------------------------------------------------------------------
# Endpoint bắt buộc đăng nhập
# ---------------------------------------------------------------------------

class TestEndpointsRequireAuth:
    @pytest.mark.parametrize(
        "method,path",
        [
            ("get", "/api/v1/lessons"),
            ("post", "/api/v1/lessons"),
            ("get", "/api/v1/vocabularies"),
            ("post", "/api/v1/vocabularies"),
            ("get", "/api/v1/grammar"),
            ("get", "/api/v1/tasks"),
            ("get", "/api/v1/review/due"),
            ("get", "/api/v1/progress"),
            ("get", "/api/v1/dashboard"),
            ("get", "/api/v1/settings"),
            ("delete", "/api/v1/settings/data"),
            ("post", "/api/v1/practice/log"),
        ],
    )
    def test_401_without_login(self, anon_client, method, path):
        if method == "post":
            res = anon_client.post(path, json={})
        else:
            res = getattr(anon_client, method)(path)
        assert res.status_code == 401, f"{method} {path} phải yêu cầu đăng nhập"

    def test_data_endpoints_reject_anonymous(self, anon_client):
        assert anon_client.get("/api/v1/lessons").status_code == 401


# ---------------------------------------------------------------------------
# Tách biệt dữ liệu giữa hai tài khoản A và B
# ---------------------------------------------------------------------------

class TestDataIsolation:
    def _make_two_users(self, client):
        """Tạo user B; client hiện tại là user A (từ fixture client)."""
        user_b = make_user(client)
        return user_b

    def test_user_b_cannot_read_lesson_of_a(self, client, sample_lesson):
        user_b = self._make_two_users(client)
        lesson_a_id = sample_lesson["lesson"]["id"]

        auth_client(client, user_b)  # đổi phiên sang B
        res = client.get(f"/api/v1/lessons/{lesson_a_id}")
        assert res.status_code == 404  # trả 404, không lộ sự tồn tại

        res = client.get("/api/v1/lessons")
        assert res.json() == []  # danh sách B không có bài của A

    def test_user_b_cannot_modify_lesson_of_a(self, client, sample_lesson):
        user_b = self._make_two_users(client)
        lesson_a_id = sample_lesson["lesson"]["id"]
        auth_client(client, user_b)

        assert client.patch(f"/api/v1/lessons/{lesson_a_id}", json={"title": "Đã bị sửa"}).status_code == 404
        assert client.delete(f"/api/v1/lessons/{lesson_a_id}").status_code == 404

        # Xác nhận không sửa được: đăng nhập lại A vẫn thấy nguyên bản
        auth_client(client, sample_lesson["user"])
        res = client.get(f"/api/v1/lessons/{lesson_a_id}")
        assert res.json()["title"] == sample_lesson["lesson"]["title"]

    def test_user_b_cannot_see_vocab_of_a(self, client, sample_lesson):
        user_b = self._make_two_users(client)
        vocabs_a = client.get("/api/v1/vocabularies").json()  # đang là A
        assert len(vocabs_a) == 3

        auth_client(client, user_b)
        assert client.get("/api/v1/vocabularies").json() == []
        # Truy cập trực tiếp từng ID của A
        for v in vocabs_a:
            assert client.get(f"/api/v1/vocabularies/{v['id']}").status_code == 404
            assert client.patch(f"/api/v1/vocabularies/{v['id']}", json={"vietnamese": "hack"}).status_code == 404
            assert client.delete(f"/api/v1/vocabularies/{v['id']}").status_code == 404

    def test_user_b_cannot_log_practice_on_vocab_of_a(self, client, sample_lesson):
        user_b = self._make_two_users(client)
        vocabs_a = client.get("/api/v1/vocabularies").json()
        auth_client(client, user_b)

        body = {"vocabulary_id": vocabs_a[0]["id"], "log": {"exercise_type": "recall", "is_correct": True, "rating": 4}}
        assert client.post("/api/v1/practice/log", json=body).status_code == 404

    def test_user_b_cannot_read_tasks_of_a(self, client, sample_lesson):
        user_b = self._make_two_users(client)
        tasks_a = client.get("/api/v1/tasks").json()  # đang là A
        assert len(tasks_a) > 0
        auth_client(client, user_b)

        assert client.get("/api/v1/tasks").json() == []
        for t in tasks_a:
            assert client.get(f"/api/v1/tasks/{t['id']}").status_code == 404
            assert client.patch(f"/api/v1/tasks/{t['id']}/status", json={"status": "done"}).status_code == 404

    def test_progress_and_dashboard_isolated(self, client, sample_lesson):
        """A luyện tập → chỉ A có số liệu tiến độ."""
        user_b = self._make_two_users(client)
        vocabs_a = client.get("/api/v1/vocabularies").json()
        client.post("/api/v1/practice/log", json={"vocabulary_id": vocabs_a[0]["id"], "log": {"exercise_type": "recall", "is_correct": True, "rating": 5}})

        auth_client(client, user_b)
        assert client.get("/api/v1/progress").json()["total_practices"] == 0
        assert client.get("/api/v1/dashboard").json()["has_data"] is False

        auth_client(client, sample_lesson["user"])
        assert client.get("/api/v1/progress").json()["total_practices"] == 1

    def test_review_due_isolated(self, client, sample_lesson):
        user_b = self._make_two_users(client)
        vocabs_a = client.get("/api/v1/vocabularies").json()
        # A trả lời sai → nội dung vào điểm yếu
        client.post("/api/v1/practice/log", json={"vocabulary_id": vocabs_a[0]["id"], "log": {"exercise_type": "recognize", "is_correct": False}})

        auth_client(client, user_b)
        assert client.get("/api/v1/review/due").json() == []
        prog_b = client.get("/api/v1/progress").json()
        assert prog_b["weak_items"] == []

    def test_settings_isolated(self, client, sample_lesson):
        user_b = self._make_two_users(client)
        # A đặt mục tiêu 45 phút
        client.patch("/api/v1/settings", json={"daily_goal_minutes": 45})
        auth_client(client, user_b)
        # B vẫn thấy mặc định 20
        assert client.get("/api/v1/settings").json()["daily_goal_minutes"] == 20
        # B đặt 90 → không ảnh hưởng A
        client.patch("/api/v1/settings", json={"daily_goal_minutes": 90})
        auth_client(client, sample_lesson["user"])
        assert client.get("/api/v1/settings").json()["daily_goal_minutes"] == 45

    def test_reset_data_only_own(self, client, sample_lesson):
        user_b = self._make_two_users(client)
        lesson_a_id = sample_lesson["lesson"]["id"]
        # B xóa toàn bộ dữ liệu "của B"
        auth_client(client, user_b)
        res = client.delete("/api/v1/settings/data")
        assert res.status_code == 200
        # Dữ liệu của A vẫn nguyên
        auth_client(client, sample_lesson["user"])
        assert client.get(f"/api/v1/lessons/{lesson_a_id}").status_code == 200

    def test_confirm_lesson_cannot_attach_to_lesson_of_other(self, client, sample_lesson):
        """B không thể gắn từ vựng vào bài học của A qua lesson_id."""
        user_b = self._make_two_users(client)
        lesson_a_id = sample_lesson["lesson"]["id"]
        auth_client(client, user_b)

        res = client.post(
            "/api/v1/vocabularies",
            json={"korean": "침입", "vietnamese": "xâm nhập", "lesson_id": lesson_a_id},
        )
        # Tạo được nhưng bài học đó không thuộc B — không gắn được vào bài của A
        # (backend lọc danh sách theo user_id nên từ này không xuất hiện trong bài của A)
        auth_client(client, sample_lesson["user"])
        vocabs_a = client.get(f"/api/v1/lessons/{lesson_a_id}/vocabularies").json()
        assert all(v["korean"] != "침입" for v in vocabs_a)
