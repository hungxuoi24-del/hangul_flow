"""Xác thực phiên đăng nhập bằng cookie HttpOnly.

- Token phiên nằm trong cookie `hf_session`: HttpOnly (JS không đọc được),
  SameSite=Lax, Secure trong production (HTTPS).
- Backend xác định người dùng từ cookie — KHÔNG tin user_id do frontend gửi.
- Endpoint admin (quản lý tài khoản) kiểm tra is_admin riêng.
"""
from __future__ import annotations

import datetime as dt

from fastapi import Depends, HTTPException, Request, Response
from sqlalchemy.orm import Session

from app.auth_models import SESSION_TTL_DAYS, User, UserSession
from app.config import settings
from app.database import get_db
from app.security import hash_token, new_session_token

COOKIE_NAME = "hf_session"


def _is_secure(request: Request) -> bool:
    # HTTPS trực tiếp, sau proxy, hoặc request cross-site từ frontend HTTPS.
    origin = request.headers.get("origin", "")
    return (
        settings.secure_cookies
        or request.url.scheme == "https"
        or request.headers.get("x-forwarded-proto") == "https"
        or origin.startswith("https://")
    )


def _cookie_samesite(request: Request) -> str:
    # Frontend Vercel và API Render là cross-site; SameSite=None cần Secure.
    return "none" if _is_secure(request) else "lax"


def set_session_cookie(request: Request, response: Response, token: str) -> None:
    response.set_cookie(
        key=COOKIE_NAME,
        value=token,
        max_age=SESSION_TTL_DAYS * 24 * 3600,
        httponly=True,
        secure=_is_secure(request),
        samesite=_cookie_samesite(request),
        path="/",
    )


def clear_session_cookie(request: Request, response: Response) -> None:
    response.delete_cookie(
        key=COOKIE_NAME,
        path="/",
        httponly=True,
        secure=_is_secure(request),
        samesite=_cookie_samesite(request),
    )


def create_session(db: Session, user: User) -> str:
    """Tạo phiên mới, trả về token gốc (chỉ xuất hiện trong cookie)."""
    token = new_session_token()
    session = UserSession(
        id=token[:32],
        user_id=user.id,
        token_hash=hash_token(token),
        expires_at=dt.datetime.now(dt.UTC) + dt.timedelta(days=SESSION_TTL_DAYS),
    )
    db.add(session)
    db.commit()
    return token


def destroy_session(db: Session, token: str | None) -> None:
    if not token:
        return
    db.query(UserSession).filter(UserSession.token_hash == hash_token(token)).delete()
    db.commit()


def _utcnow() -> dt.datetime:
    """Thời điểm hiện tại UTC-aware; SQLite trả datetime naive nên chuẩn hóa về UTC."""
    return dt.datetime.now(dt.UTC)


def _as_utc(value: dt.datetime) -> dt.datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=dt.UTC)
    return value


def get_current_user(request: Request, db: Session = Depends(get_db)) -> User:
    """Dependency bắt buộc đăng nhập — dùng cho mọi endpoint dữ liệu."""
    token = request.cookies.get(COOKIE_NAME)
    if not token:
        raise HTTPException(status_code=401, detail="Chưa đăng nhập. Vui lòng đăng nhập để tiếp tục.")
    session = db.query(UserSession).filter(UserSession.token_hash == hash_token(token)).first()
    if session is None or _as_utc(session.expires_at) < _utcnow():
        raise HTTPException(status_code=401, detail="Phiên đăng nhập đã hết hạn. Vui lòng đăng nhập lại.")
    user = db.get(User, session.user_id)
    if user is None or not user.is_active:
        raise HTTPException(status_code=401, detail="Tài khoản không khả dụng.")
    return user


def get_admin_user(user: User = Depends(get_current_user)) -> User:
    """Dependency yêu cầu tài khoản quản trị."""
    if not user.is_admin:
        raise HTTPException(status_code=403, detail="Chỉ quản trị viên mới thực hiện được thao tác này.")
    return user
