"""Tạo tài khoản admin đầu tiên + các tài khoản mẫu cho kiểm thử (chạy 1 lần, từ thư mục backend)."""
import os
import sys
import uuid

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.database import SessionLocal
from app.auth_models import User
from app.security import hash_password


def main():
    db = SessionLocal()
    try:
        if not db.query(User).filter(User.username == "quantri").first():
            db.add(User(
                id=uuid.uuid4().hex,
                username="quantri",
                display_name="Quản trị viên",
                password_hash=hash_password(os.environ["HF_ADMIN_PASS"]),
                is_admin=True,
            ))
            db.commit()
            print("Da tao admin 'quantri'")
        else:
            print("admin 'quantri' da ton tai")
    finally:
        db.close()


if __name__ == "__main__":
    main()
