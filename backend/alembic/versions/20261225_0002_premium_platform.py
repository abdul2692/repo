"""Add premium platform tables and subscription billing interval columns

Revision ID: 20261225_0002
Revises: 20261213_0001
Create Date: 2026-12-25 00:00:00
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "20261225_0002"
down_revision: Union[str, None] = "20261213_0001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "subscriptions",
        sa.Column("billing_interval", sa.String(length=16), nullable=False, server_default="monthly"),
    )
    op.add_column(
        "subscriptions",
        sa.Column("amount_paise", sa.Integer(), nullable=False, server_default="14900"),
    )

    op.create_table(
        "repo_insights",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("repo_id", sa.String(length=36), sa.ForeignKey("repos.id", ondelete="CASCADE"), nullable=False),
        sa.Column("architecture_graph", sa.JSON(), nullable=False),
        sa.Column("file_metrics", sa.JSON(), nullable=False),
        sa.Column("api_routes", sa.JSON(), nullable=False),
        sa.Column("db_entities", sa.JSON(), nullable=False),
        sa.Column("dependencies", sa.JSON(), nullable=False),
        sa.Column("audit_snapshot", sa.JSON(), nullable=False),
        sa.Column("source_digest", sa.Text(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_repo_insights_repo_id", "repo_insights", ["repo_id"], unique=True)

    op.create_table(
        "mock_interview_sessions",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("user_id", sa.String(length=36), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("repo_id", sa.String(length=36), sa.ForeignKey("repos.id", ondelete="CASCADE"), nullable=False),
        sa.Column("difficulty", sa.String(length=32), nullable=False),
        sa.Column("focus", sa.String(length=64), nullable=False),
        sa.Column("total_questions", sa.Integer(), nullable=False),
        sa.Column("current_index", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("overall_score", sa.Float(), nullable=True),
        sa.Column("strengths", sa.JSON(), nullable=False),
        sa.Column("weak_areas", sa.JSON(), nullable=False),
        sa.Column("summary_feedback", sa.Text(), nullable=True),
        sa.Column("ai_mode", sa.String(length=32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_mock_interview_sessions_user_id", "mock_interview_sessions", ["user_id"])
    op.create_index("ix_mock_interview_sessions_repo_id", "mock_interview_sessions", ["repo_id"])
    op.create_index("ix_mock_interviews_user_repo", "mock_interview_sessions", ["user_id", "repo_id", "created_at"])

    op.create_table(
        "mock_interview_turns",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("session_id", sa.String(length=36), sa.ForeignKey("mock_interview_sessions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("order", sa.Integer(), nullable=False),
        sa.Column("topic", sa.String(length=120), nullable=False),
        sa.Column("source_file", sa.String(length=512), nullable=True),
        sa.Column("question", sa.Text(), nullable=False),
        sa.Column("follow_up_question", sa.Text(), nullable=True),
        sa.Column("user_answer", sa.Text(), nullable=True),
        sa.Column("follow_up_answer", sa.Text(), nullable=True),
        sa.Column("score", sa.Float(), nullable=True),
        sa.Column("rubric", sa.JSON(), nullable=False),
        sa.Column("feedback", sa.Text(), nullable=True),
        sa.Column("model_answer", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("answered_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("session_id", "order", name="uq_mock_turn_session_order"),
    )
    op.create_index("ix_mock_interview_turns_session_id", "mock_interview_turns", ["session_id"])
    op.create_index("ix_mock_turns_session_order", "mock_interview_turns", ["session_id", "order"])

    op.create_table(
        "debug_sessions",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("user_id", sa.String(length=36), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("repo_id", sa.String(length=36), sa.ForeignKey("repos.id", ondelete="SET NULL"), nullable=True),
        sa.Column("language", sa.String(length=32), nullable=False),
        sa.Column("error_message", sa.Text(), nullable=False),
        sa.Column("code_snippet", sa.Text(), nullable=False),
        sa.Column("root_cause", sa.Text(), nullable=False),
        sa.Column("explanation", sa.Text(), nullable=False),
        sa.Column("suggested_code", sa.Text(), nullable=False),
        sa.Column("prevention_tips", sa.JSON(), nullable=False),
        sa.Column("severity", sa.String(length=24), nullable=False),
        sa.Column("ai_mode", sa.String(length=32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_debug_sessions_user_id", "debug_sessions", ["user_id"])
    op.create_index("ix_debug_sessions_repo_id", "debug_sessions", ["repo_id"])
    op.create_index("ix_debug_sessions_user_created", "debug_sessions", ["user_id", "created_at"])

    op.create_table(
        "codebase_audits",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("repo_id", sa.String(length=36), sa.ForeignKey("repos.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_id", sa.String(length=36), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("overall_score", sa.Integer(), nullable=False),
        sa.Column("security_score", sa.Integer(), nullable=False),
        sa.Column("quality_score", sa.Integer(), nullable=False),
        sa.Column("performance_score", sa.Integer(), nullable=False),
        sa.Column("maintainability_score", sa.Integer(), nullable=False),
        sa.Column("tech_debt_score", sa.Integer(), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("findings", sa.JSON(), nullable=False),
        sa.Column("metrics", sa.JSON(), nullable=False),
        sa.Column("ai_mode", sa.String(length=32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_codebase_audits_repo_id", "codebase_audits", ["repo_id"])
    op.create_index("ix_codebase_audits_user_id", "codebase_audits", ["user_id"])
    op.create_index("ix_audits_repo_created", "codebase_audits", ["repo_id", "created_at"])

    op.create_table(
        "learning_roadmaps",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("repo_id", sa.String(length=36), sa.ForeignKey("repos.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_id", sa.String(length=36), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("target_days", sa.Integer(), nullable=False),
        sa.Column("experience_level", sa.String(length=32), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("ai_mode", sa.String(length=32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_learning_roadmaps_repo_id", "learning_roadmaps", ["repo_id"])
    op.create_index("ix_learning_roadmaps_user_id", "learning_roadmaps", ["user_id"])
    op.create_index("ix_roadmaps_user_repo", "learning_roadmaps", ["user_id", "repo_id", "created_at"])

    op.create_table(
        "roadmap_tasks",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("roadmap_id", sa.String(length=36), sa.ForeignKey("learning_roadmaps.id", ondelete="CASCADE"), nullable=False),
        sa.Column("day_number", sa.Integer(), nullable=False),
        sa.Column("order_index", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("task_type", sa.String(length=32), nullable=False),
        sa.Column("estimated_minutes", sa.Integer(), nullable=False),
        sa.Column("related_files", sa.JSON(), nullable=False),
        sa.Column("linked_exercise_id", sa.String(length=36), nullable=True),
        sa.Column("completed", sa.Boolean(), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_roadmap_tasks_roadmap_id", "roadmap_tasks", ["roadmap_id"])
    op.create_index("ix_roadmap_tasks_roadmap_day", "roadmap_tasks", ["roadmap_id", "day_number", "order_index"])

    op.create_table(
        "placement_plans",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("repo_id", sa.String(length=36), sa.ForeignKey("repos.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_id", sa.String(length=36), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("target_role", sa.String(length=120), nullable=False),
        sa.Column("readiness_score", sa.Integer(), nullable=False),
        sa.Column("elevator_pitch_60s", sa.Text(), nullable=False),
        sa.Column("elevator_pitch_2m", sa.Text(), nullable=False),
        sa.Column("resume_bullets", sa.JSON(), nullable=False),
        sa.Column("coding_challenges", sa.JSON(), nullable=False),
        sa.Column("interview_checklist", sa.JSON(), nullable=False),
        sa.Column("weak_areas", sa.JSON(), nullable=False),
        sa.Column("ai_mode", sa.String(length=32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("repo_id", "user_id", name="uq_placement_repo_user"),
    )
    op.create_index("ix_placement_plans_repo_id", "placement_plans", ["repo_id"])
    op.create_index("ix_placement_plans_user_id", "placement_plans", ["user_id"])


def downgrade() -> None:
    op.drop_table("placement_plans")
    op.drop_table("roadmap_tasks")
    op.drop_table("learning_roadmaps")
    op.drop_table("codebase_audits")
    op.drop_table("debug_sessions")
    op.drop_table("mock_interview_turns")
    op.drop_table("mock_interview_sessions")
    op.drop_table("repo_insights")
    op.drop_column("subscriptions", "amount_paise")
    op.drop_column("subscriptions", "billing_interval")
