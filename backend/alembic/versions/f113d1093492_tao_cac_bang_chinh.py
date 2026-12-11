"""Tao cac bang chinh: lessons, vocabularies, grammar_points, tasks, practice_logs, review_schedule, settings

Revision ID: f113d1093492
Revises:
Create Date: 2026-12-11
"""
from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "f113d1093492"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "lessons",
        sa.Column("id", sa.String(32), primary_key=True),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("lesson_date", sa.Date(), nullable=False),
        sa.Column("class_note", sa.Text(), nullable=False),
        sa.Column("source_type", sa.String(20), nullable=False),
        sa.Column("status", sa.Enum("draft", "confirmed", name="lessonstatus"), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "vocabularies",
        sa.Column("id", sa.String(32), primary_key=True),
        sa.Column("lesson_id", sa.String(32), sa.ForeignKey("lessons.id", ondelete="CASCADE"), nullable=True),
        sa.Column("korean", sa.String(120), nullable=False),
        sa.Column("vietnamese", sa.String(300), nullable=False),
        sa.Column("pos", sa.String(30), nullable=True),
        sa.Column("pronunciation", sa.String(120), nullable=True),
        sa.Column("example_ko", sa.Text(), nullable=True),
        sa.Column("example_vi", sa.Text(), nullable=True),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("related", sa.JSON(), nullable=True),
        sa.Column("common_mistake", sa.Text(), nullable=True),
        sa.Column("is_favorite", sa.Boolean(), nullable=False),
        sa.Column("from_ocr", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "grammar_points",
        sa.Column("id", sa.String(32), primary_key=True),
        sa.Column("lesson_id", sa.String(32), sa.ForeignKey("lessons.id", ondelete="CASCADE"), nullable=True),
        sa.Column("structure", sa.String(200), nullable=False),
        sa.Column("meaning", sa.Text(), nullable=False),
        sa.Column("usage", sa.Text(), nullable=True),
        sa.Column("conjugation", sa.Text(), nullable=True),
        sa.Column("examples", sa.JSON(), nullable=True),
        sa.Column("context_note", sa.Text(), nullable=True),
        sa.Column("comparison", sa.Text(), nullable=True),
        sa.Column("common_mistake", sa.Text(), nullable=True),
        sa.Column("from_ocr", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "tasks",
        sa.Column("id", sa.String(32), primary_key=True),
        sa.Column("lesson_id", sa.String(32), sa.ForeignKey("lessons.id", ondelete="SET NULL"), nullable=True),
        sa.Column("kind", sa.Enum("review_old", "learn_vocab", "learn_grammar", "handwriting", "recall", "quiz", "listening", "final_test", name="taskkind"), nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("goal", sa.String(300), nullable=False),
        sa.Column("estimated_minutes", sa.Integer(), nullable=False),
        sa.Column("due_date", sa.Date(), nullable=False),
        sa.Column("status", sa.Enum("pending", "in_progress", "done", "skipped", name="taskstatus"), nullable=False),
        sa.Column("result", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("completed_at", sa.DateTime(), nullable=True),
    )
    op.create_table(
        "practice_logs",
        sa.Column("id", sa.String(32), primary_key=True),
        sa.Column("vocabulary_id", sa.String(32), sa.ForeignKey("vocabularies.id", ondelete="CASCADE"), nullable=True),
        sa.Column("grammar_point_id", sa.String(32), sa.ForeignKey("grammar_points.id", ondelete="CASCADE"), nullable=True),
        sa.Column("task_id", sa.String(32), sa.ForeignKey("tasks.id", ondelete="SET NULL"), nullable=True),
        sa.Column("exercise_type", sa.String(40), nullable=False),
        sa.Column("is_correct", sa.Boolean(), nullable=False),
        sa.Column("rating", sa.Integer(), nullable=True),
        sa.Column("answer_given", sa.Text(), nullable=True),
        sa.Column("time_ms", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "review_schedule",
        sa.Column("id", sa.String(32), primary_key=True),
        sa.Column("vocabulary_id", sa.String(32), sa.ForeignKey("vocabularies.id", ondelete="CASCADE"), nullable=True),
        sa.Column("grammar_point_id", sa.String(32), sa.ForeignKey("grammar_points.id", ondelete="CASCADE"), nullable=True),
        sa.Column("state", sa.Enum("new", "learning", "reviewing", "mastered", name="reviewstate"), nullable=False),
        sa.Column("ease", sa.Float(), nullable=False),
        sa.Column("interval_days", sa.Integer(), nullable=False),
        sa.Column("repetitions", sa.Integer(), nullable=False),
        sa.Column("lapses", sa.Integer(), nullable=False),
        sa.Column("due_date", sa.Date(), nullable=False),
        sa.Column("last_reviewed_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_review_schedule_vocabulary_id", "review_schedule", ["vocabulary_id"], unique=True)
    op.create_index("ix_review_schedule_grammar_point_id", "review_schedule", ["grammar_point_id"], unique=True)
    op.create_table(
        "settings",
        sa.Column("key", sa.String(60), primary_key=True),
        sa.Column("value", sa.JSON(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("settings")
    op.drop_index("ix_review_schedule_grammar_point_id", table_name="review_schedule")
    op.drop_index("ix_review_schedule_vocabulary_id", table_name="review_schedule")
    op.drop_table("review_schedule")
    op.drop_table("practice_logs")
    op.drop_table("tasks")
    op.drop_table("grammar_points")
    op.drop_table("vocabularies")
    op.drop_table("lessons")
    for enum_name in ["lessonstatus", "taskkind", "taskstatus", "reviewstate"]:
        sa.Enum(name=enum_name).drop(op.get_bind(), checkfirst=True)
