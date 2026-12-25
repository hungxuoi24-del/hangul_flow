"""Them bang study_sessions cho quy trinh hoc hom nay

Revision ID: c9d2e4a5b6f7
Revises: a2c7e8f1b3d4
Create Date: 2026-12-25

Migration an toan: chi them bang moi, khong sua bang cu.
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision: str = "c9d2e4a5b6f7"
down_revision: str | None = "a2c7e8f1b3d4"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "study_sessions",
        sa.Column("id", sa.String(32), primary_key=True),
        sa.Column("user_id", sa.String(32), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("session_date", sa.Date, nullable=False),
        sa.Column("current_step", sa.Enum(
            "write_vocab", "check_notebook", "quiz", "writing", "listening", "report", "homework",
            name="study_step",
        ), nullable=False),
        sa.Column("finished", sa.Boolean, nullable=False, server_default=sa.text("0")),
        sa.Column("step_results", sa.JSON, nullable=False, server_default=sa.text("'{}'")),
        sa.Column("created_at", sa.DateTime, nullable=False),
        sa.Column("updated_at", sa.DateTime, nullable=False),
    )
    op.create_index("ix_study_sessions_user_date", "study_sessions", ["user_id", "session_date"], unique=True)


def downgrade() -> None:
    op.drop_index("ix_study_sessions_user_date", table_name="study_sessions")
    op.drop_table("study_sessions")
    sa.Enum(name="study_step").drop(op.get_bind(), checkfirst=True)
