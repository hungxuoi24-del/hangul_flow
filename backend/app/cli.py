"""CLI tạo tài khoản — dùng cho admin đầu tiên và tạo tài khoản người học.

Cách dùng (chạy trong thư mục backend):
    python -m app.cli create-admin <username>
    python -m app.cli create-user <username> [display_name]
    python -m app.cli list-users
    python -m app.cli reset-password <username>
    python -m app.cli set-admin <username> on|off

Mật khẩu được nhập ẩn (getpass), yêu cầu nhập 2 lần khớp nhau, tối thiểu 8 ký tự.
Không bao giờ in mật khẩu ra màn hình hay log.
"""
from __future__ import annotations

import getpass
import sys
import uuid

from app.database import SessionLocal
from app.models import User  # noqa: F401 — đăng ký bảng
from app.auth_models import User as AuthUser
from app.security import hash_password


def _read_password(twice: bool = True) -> str:
    p1 = getpass.getpass("Mật khẩu (tối thiểu 8 ký tự): ")
    if len(p1) < 8:
        print("LỖI: Mật khẩu phải có ít nhất 8 ký tự.")
        sys.exit(1)
    if twice:
        p2 = getpass.getpass("Nhập lại mật khẩu: ")
        if p1 != p2:
            print("LỖI: Hai lần nhập mật khẩu không khớp.")
            sys.exit(1)
    return p1


def create_user(username: str, display_name: str, is_admin: bool) -> None:
    db = SessionLocal()
    try:
        exists = db.query(AuthUser).filter(AuthUser.username == username).first()
        if exists:
            print(f"LỖI: Tên đăng nhập '{username}' đã tồn tại.")
            sys.exit(1)
        password = _read_password()
        user = AuthUser(
            id=uuid.uuid4().hex,
            username=username,
            display_name=display_name or username,
            password_hash=hash_password(password),
            is_admin=is_admin,
        )
        db.add(user)
        db.commit()
        print(f"Đã tạo tài khoản '{username}' ({'quản trị' if is_admin else 'người học'}).")
    finally:
        db.close()


def list_users() -> None:
    db = SessionLocal()
    try:
        users = db.query(AuthUser).order_by(AuthUser.created_at).all()
        if not users:
            print("Chưa có tài khoản nào.")
            return
        for u in users:
            role = "quản trị" if u.is_admin else "người học"
            status = "bình thường" if u.is_active else "BỊ KHÓA"
            print(f"- {u.username} | {u.display_name} | {role} | {status}")
    finally:
        db.close()


def reset_password(username: str) -> None:
    db = SessionLocal()
    try:
        user = db.query(AuthUser).filter(AuthUser.username == username).first()
        if not user:
            print(f"LỖI: Không tìm thấy tài khoản '{username}'.")
            sys.exit(1)
        user.password_hash = hash_password(_read_password())
        user.failed_logins = 0
        user.locked_until = None
        db.commit()
        print(f"Đã đặt lại mật khẩu cho '{username}'.")
    finally:
        db.close()


def set_admin(username: str, on_off: str) -> None:
    db = SessionLocal()
    try:
        user = db.query(AuthUser).filter(AuthUser.username == username).first()
        if not user:
            print(f"LỖI: Không tìm thấy tài khoản '{username}'.")
            sys.exit(1)
        user.is_admin = on_off.lower() in ("on", "1", "true", "yes")
        db.commit()
        print(f"Tài khoản '{username}': quyền quản trị = {'BẬT' if user.is_admin else 'TẮT'}.")
    finally:
        db.close()


def main() -> None:
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)
    cmd = sys.argv[1]
    if cmd == "create-admin" and len(sys.argv) >= 3:
        create_user(sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else "", is_admin=True)
    elif cmd == "create-user" and len(sys.argv) >= 3:
        create_user(sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else "", is_admin=False)
    elif cmd == "list-users":
        list_users()
    elif cmd == "reset-password" and len(sys.argv) >= 3:
        reset_password(sys.argv[2])
    elif cmd == "set-admin" and len(sys.argv) >= 4:
        set_admin(sys.argv[2], sys.argv[3])
    else:
        print(__doc__)
        sys.exit(1)


if __name__ == "__main__":
    main()
