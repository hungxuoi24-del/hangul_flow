"""Them tai khoan nguoi dung va phan tach du lieu theo user

Revision ID: a2c7e8f1b3d4
Revises: f113d1093492
Create Date: 2026-12-11

Migration an toan cho du lieu cu:
- Tao bang users, user_sessions moi.
- Them cot user_id vao cac bang du lieu hoc tap (cho phep NULL tam thoi).
- Neu co du lieu cu: tao tai khoan "legacy" de so huu du lieu cu (nhap mat khau
  qua CLI `reset-password legacy`), gan toan bo du lieu cu cho tai khoan nay.
- Cuoi cung buoc user_id thanh NOT NULL.
"""
from __future__ import annotations

import datetime as dt
import uuid
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "a2c7e8f1b3d4"
down_revision: Union[str, None] = "f113d1093492"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_DATA_TABLES = ["lessons", "vocabularies", "grammar_points", "tasks", "practice_logs", "review_schedule"]


def _has_rows(table: str) -> bool:
    conn = op.get_bind()
    return (conn.execute(sa.text(f"SELECT COUNT(*) FROM {table}")).scalar() or 0) > 0


def upgrade() -> None:
    # 1. Bảng tài khoản
    op.create_table(
        "users",
        sa.Column("id", sa.String(32), primary_key=True),
        sa.Column("username", sa.String(60), nullable=False, unique=True),
        sa.Column("display_name", sa.String(120), nullable=False, server_default=""),
        sa.Column("password_hash", sa.String(300), nullable=False),
        sa.Column("is_admin", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("failed_logins", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("locked_until", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_users_username", "users", ["username"], unique=True)
    op.create_table(
        "user_sessions",
        sa.Column("id", sa.String(32), primary_key=True),
        sa.Column("user_id", sa.String(32), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("token_hash", sa.String(64), nullable=False, unique=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("expires_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_user_sessions_user_id", "user_sessions", ["user_id"])
    op.create_index("ix_user_sessions_token_hash", "user_sessions", ["token_hash"], unique=True)

    # 2. Thêm cột user_id (cho phép NULL trong lúc chuyển đổi)
    for table in _DATA_TABLES:
        op.add_column(table, sa.Column("user_id", sa.String(32), nullable=True))

    # 3. Nếu có dữ liệu cũ: tạo tài khoản "legacy" sở hữu toàn bộ
    has_old_data = any(_has_rows(t) for t in _DATA_TABLES)
    if has_old_data:
        legacy_id = uuid.uuid4().hex
        # Mật khẩu không thể xác định trước — admin dùng CLI `reset-password legacy`
        # để đặt mật khẩu. Hash tạm vô hiệu (không đăng nhập được cho đến khi reset).
        conn = op.get_bind()
        conn.execute(
            sa.text(
                "INSERT INTO users (id, username, display_name, password_hash, is_admin, is_active, failed_logins, created_at) "
                "VALUES (:id, 'legacy', 'Tài khoản dữ liệu cũ', :ph, 0, 1, 0, :now)"
            ),
            {"id": legacy_id, "ph": "disabled$no-login", "now": dt.datetime.now(dt.UTC)},
        )
        for table in _DATA_TABLES:
            conn.execute(sa.text(f"UPDATE {table} SET user_id = :uid WHERE user_id IS NULL"), {"uid": legacy_id})

    # 4. Buộc NOT NULL + khóa ngoại + index (batch mode cho SQLite —
    #    batch_alter_table tái tạo bảng với ràng buộc mới)
    for table in _DATA_TABLES:
        with op.batch_alter_table(table) as batch:
            batch.alter_column(
                "user_id",
                existing_type=sa.String(32),
                nullable=False,
                existing_foreign_key=None,
            )
            # Thêm FK ngay trong batch (ALTER FK riêng không được SQLite hỗ trợ)
            batch.create_foreign_key(f"fk_{table}_user_id", "users", ["user_id"], ["id"], ondelete="CASCADE")
        op.create_index(f"ix_{table}_user_id", table, ["user_id"])

    # 5. settings: chuyển khóa chính thành (user_id, key)
    op.drop_table("settings")
    op.create_table(
        "settings",
        sa.Column("user_id", sa.String(32), sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("key", sa.String(60), primary_key=True),
        sa.Column("value", sa.JSON(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("settings")
    op.create_table(
        "settings",
        sa.Column("key", sa.String(60), primary_key=True),
        sa.Column("value", sa.JSON(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
    )
    for table in _DATA_TABLES:
        op.drop_index(f"ix_{table}_user_id", table_name=table)
        with op.batch_alter_table(table) as batch:
            batch.drop_column("user_id")
    op.drop_table("user_sessions")
    op.drop_table("users")
