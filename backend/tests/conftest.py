"""Bộ kiểm thử HANGUL FLOW — dùng database SQLite tạm, không ảnh hưởng dữ liệu thật."""
from __future__ import annotations

import os
import tempfile

# Chuyển database sang file tạm TRƯỚC khi import app
_test_db = os.path.join(tempfile.gettempdir(), "hangul_flow_test.db")
if os.path.exists(_test_db):
    os.remove(_test_db)
os.environ["DATABASE_URL"] = f"sqlite:///{_test_db.replace(os.sep, '/')}"

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.database import Base, engine


@pytest.fixture(scope="session", autouse=True)
def _setup_db():
    Base.metadata.create_all(bind=engine)
    yield
    engine.dispose()
    if os.path.exists(_test_db):
        os.remove(_test_db)


@pytest.fixture()
def client():
    """Client đã đăng nhập bằng một tài khoản mặc định (mỗi test một tài khoản mới)."""
    with TestClient(app) as c:
        user = make_user(c)
        login(c, user["username"], user["password"])
        yield c


@pytest.fixture()
def anon_client():
    """Client chưa đăng nhập — dùng cho test bảo mật."""
    with TestClient(app) as c:
        yield c


# ---------------------------------------------------------------------------
# Helper xác thực
# ---------------------------------------------------------------------------

_seq = {"n": 0}


def make_user(client: TestClient, username: str | None = None, password: str = "mat-khau-test-123", is_admin: bool = False):
    """Tạo tài khoản trực tiếp trong DB (bỏ qua API — endpoint tạo user chỉ dành cho admin)."""
    from app.database import SessionLocal
    from app.auth_models import User
    from app.security import hash_password
    import uuid

    _seq["n"] += 1
    username = username or f"nguoidung{_seq['n']}"
    db = SessionLocal()
    try:
        user = User(
            id=uuid.uuid4().hex,
            username=username,
            display_name=username,
            password_hash=hash_password(password),
            is_admin=is_admin,
        )
        db.add(user)
        db.commit()
        return {"id": user.id, "username": username, "password": password}
    finally:
        db.close()


def login(client: TestClient, username: str, password: str):
    res = client.post("/api/v1/auth/login", json={"username": username, "password": password})
    assert res.status_code == 200, res.text
    return res.json()


def auth_client(client: TestClient, user: dict) -> TestClient:
    """Đăng nhập và gắn cookie phiên cho mọi request tiếp theo."""
    login(client, user["username"], user["password"])
    return client


@pytest.fixture()
def sample_lesson(client):
    """Bài học đã xác nhận với 3 từ + 1 ngữ pháp — của người dùng đang đăng nhập (client)."""
    from app.database import SessionLocal

    # Lấy thông tin người dùng hiện tại của client
    me = client.get("/api/v1/auth/me").json()
    user = {"id": me["id"], "username": me["username"], "password": "mat-khau-test-123"}
    payload = {
        "title": "Buổi kiểm thử: Đồ vật trong nhà",
        "lesson_date": "2026-12-10",
        "class_note": "Ghi chú kiểm thử",
        "vocabularies": [
            {"korean": "의자", "vietnamese": "cái ghế", "pos": "danh từ", "example_ko": "의자에 앉아요.", "example_vi": "Ngồi trên ghế."},
            {"korean": "책상", "vietnamese": "cái bàn", "pos": "danh từ"},
            {"korean": "창문", "vietnamese": "cửa sổ", "pos": "danh từ"},
        ],
        "grammar_points": [
            {
                "structure": "N에 있어요/없어요",
                "meaning": "có/không có tại một nơi",
                "usage": "Nơi chốn + 에 + 있어요/없어요",
                "examples": [{"ko": "책상 위에 책이 있어요.", "vi": "Trên bàn có quyển sách."}],
            }
        ],
    }
    res = client.post("/api/v1/lessons/confirm", json=payload)
    assert res.status_code == 201, res.text
    lesson = res.json()
    return {"user": user, "lesson": lesson, "password": "mat-khau-test-123"}
