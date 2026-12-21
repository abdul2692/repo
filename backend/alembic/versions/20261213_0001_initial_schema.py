"""Initial RepoLearn schema

Revision ID: 20261213_0001
Revises:
Create Date: 2026-12-13 00:00:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "20261213_0001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("display_name", sa.String(length=120), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)

    op.create_table(
        "repos",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("owner_id", sa.String(length=36), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("source_url", sa.String(length=1024), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("progress_step", sa.String(length=255), nullable=False),
        sa.Column("summary", sa.Text(), nullable=True),
        sa.Column("architecture", sa.Text(), nullable=True),
        sa.Column("languages", sa.JSON(), nullable=False),
        sa.Column("file_count", sa.Integer(), nullable=False),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_repos_owner_id", "repos", ["owner_id"])
    op.create_index("ix_repos_owner_created", "repos", ["owner_id", "created_at"])

    op.create_table(
        "features",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("repo_id", sa.String(length=36), sa.ForeignKey("repos.id", ondelete="CASCADE"), nullable=False),
        sa.Column("feature_key", sa.String(length=120), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("files_involved", sa.JSON(), nullable=False),
        sa.Column("sort_order", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("repo_id", "feature_key", name="uq_features_repo_key"),
    )
    op.create_index("ix_features_repo_id", "features", ["repo_id"])
    op.create_index("ix_features_repo_order", "features", ["repo_id", "sort_order"])

    op.create_table(
        "questions",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("repo_id", sa.String(length=36), sa.ForeignKey("repos.id", ondelete="CASCADE"), nullable=False),
        sa.Column("feature_id", sa.String(length=36), sa.ForeignKey("features.id", ondelete="SET NULL"), nullable=True),
        sa.Column("type", sa.String(length=32), nullable=False),
        sa.Column("difficulty", sa.String(length=32), nullable=False),
        sa.Column("question", sa.Text(), nullable=False),
        sa.Column("answer", sa.Text(), nullable=False),
        sa.Column("source_file", sa.String(length=512), nullable=False),
        sa.Column("line_start", sa.Integer(), nullable=True),
        sa.Column("line_end", sa.Integer(), nullable=True),
        sa.Column("validation_score", sa.Float(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_questions_repo_id", "questions", ["repo_id"])
    op.create_index("ix_questions_feature_id", "questions", ["feature_id"])
    op.create_index("ix_questions_repo_filter", "questions", ["repo_id", "type", "difficulty"])

    op.create_table(
        "exercises",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("feature_id", sa.String(length=36), sa.ForeignKey("features.id", ondelete="CASCADE"), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("language", sa.String(length=32), nullable=False),
        sa.Column("scaffold_files", sa.JSON(), nullable=False),
        sa.Column("reference_files", sa.JSON(), nullable=False),
        sa.Column("verified", sa.Boolean(), nullable=False),
        sa.Column("pass_rate", sa.Float(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_exercises_feature_id", "exercises", ["feature_id"])

    op.create_table(
        "steps",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("exercise_id", sa.String(length=36), sa.ForeignKey("exercises.id", ondelete="CASCADE"), nullable=False),
        sa.Column("order", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("instructions", sa.Text(), nullable=False),
        sa.Column("test_code", sa.Text(), nullable=False),
        sa.Column("hints", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("exercise_id", "order", name="uq_steps_exercise_order"),
    )
    op.create_index("ix_steps_exercise_id", "steps", ["exercise_id"])
    op.create_index("ix_steps_exercise_order", "steps", ["exercise_id", "order"])

    op.create_table(
        "attempts",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("user_id", sa.String(length=36), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("exercise_id", sa.String(length=36), sa.ForeignKey("exercises.id", ondelete="CASCADE"), nullable=False),
        sa.Column("code_snapshot", sa.JSON(), nullable=False),
        sa.Column("steps_passed", sa.JSON(), nullable=False),
        sa.Column("hints_used", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_attempts_user_id", "attempts", ["user_id"])
    op.create_index("ix_attempts_exercise_id", "attempts", ["exercise_id"])
    op.create_index("ix_attempts_user_exercise_created", "attempts", ["user_id", "exercise_id", "created_at"])

    op.create_table(
        "subscriptions",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("user_id", sa.String(length=36), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("plan", sa.String(length=32), nullable=False),
        sa.Column("razorpay_subscription_id", sa.String(length=128), nullable=True),
        sa.Column("razorpay_plan_id", sa.String(length=128), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("current_end", sa.DateTime(timezone=True), nullable=True),
        sa.Column("is_mock", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_subscriptions_user_id", "subscriptions", ["user_id"])
    op.create_index("ix_subscriptions_user_status", "subscriptions", ["user_id", "status"])
    op.create_index("ix_subscriptions_razorpay_id", "subscriptions", ["razorpay_subscription_id"], unique=True)

    op.create_table(
        "usage_events",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("user_id", sa.String(length=36), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("event_type", sa.String(length=32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_usage_events_user_id", "usage_events", ["user_id"])
    op.create_index("ix_usage_user_type_created", "usage_events", ["user_id", "event_type", "created_at"])


def downgrade() -> None:
    op.drop_table("usage_events")
    op.drop_table("subscriptions")
    op.drop_table("attempts")
    op.drop_table("steps")
    op.drop_table("exercises")
    op.drop_table("questions")
    op.drop_table("features")
    op.drop_table("repos")
    op.drop_table("users")
