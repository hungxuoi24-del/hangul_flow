"""Model người dùng và phiên đăng nhập."""
from __future__ import annotations

import datetime as dt

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def _now() -> dt.datetime:
    return dt.datetime.now(dt.UTC)


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    username: Mapped[str] = mapped_column(String(60), unique=True, index=True)
    display_name: Mapped[str] = mapped_column(String(120), default="")
    password_hash: Mapped[str] = mapped_column(String(300))
    is_admin: Mapped[bool] = mapped_column(Boolean, default=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)  # khóa/mở khóa tài khoản
    failed_logins: Mapped[int] = mapped_column(Integer, default=0)
    locked_until: Mapped[dt.datetime | None] = mapped_column(DateTime, nullable=True)  # tạm khóa sau nhiều lần sai
    created_at: Mapped[dt.datetime] = mapped_column(DateTime, default=_now)

    sessions: Mapped[list[UserSession]] = relationship(back_populates="user", cascade="all, delete-orphan")


class UserSession(Base):
    """Phiên đăng nhập — lưu SHA-256 của token, không lưu token gốc."""
    __tablename__ = "user_sessions"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    created_at: Mapped[dt.datetime] = mapped_column(DateTime, default=_now)
    expires_at: Mapped[dt.datetime] = mapped_column(DateTime)
    # Đánh dấu phiên đăng nhập dài hạn (đánh dấu "ghi nhớ máy"), hết hạn 30 ngày
    user: Mapped[User] = relationship(back_populates="sessions")


# Thời hạn phiên: 7 ngày
SESSION_TTL_DAYS = 7
# Giới hạn đăng nhập sai: 5 lần liên tiếp → khóa 15 phút
MAX_FAILED_LOGINS = 5
LOCKOUT_MINUTES = 15
