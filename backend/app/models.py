import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def _uuid() -> str:
    return str(uuid.uuid4())


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    display_name: Mapped[str] = mapped_column(String(120), nullable=False, default="Student")
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)

    repos: Mapped[list["Repo"]] = relationship(back_populates="owner", cascade="all, delete-orphan")
    attempts: Mapped[list["Attempt"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    subscriptions: Mapped[list["Subscription"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    usage_events: Mapped[list["UsageEvent"]] = relationship(back_populates="user", cascade="all, delete-orphan")


class Repo(Base):
    __tablename__ = "repos"
    __table_args__ = (Index("ix_repos_owner_created", "owner_id", "created_at"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    owner_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False, default="Repository")
    source_url: Mapped[str] = mapped_column(String(1024), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="queued")
    progress_step: Mapped[str] = mapped_column(String(255), nullable=False, default="Queued")
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    architecture: Mapped[str | None] = mapped_column(Text, nullable=True)
    languages: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    file_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)

    owner: Mapped["User"] = relationship(back_populates="repos")
    features: Mapped[list["Feature"]] = relationship(
        back_populates="repo",
        cascade="all, delete-orphan",
        order_by="Feature.sort_order",
    )
    questions: Mapped[list["Question"]] = relationship(back_populates="repo", cascade="all, delete-orphan")


class Feature(Base):
    __tablename__ = "features"
    __table_args__ = (
        UniqueConstraint("repo_id", "feature_key", name="uq_features_repo_key"),
        Index("ix_features_repo_order", "repo_id", "sort_order"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    repo_id: Mapped[str] = mapped_column(String(36), ForeignKey("repos.id", ondelete="CASCADE"), nullable=False, index=True)
    feature_key: Mapped[str] = mapped_column(String(120), nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    files_involved: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)

    repo: Mapped["Repo"] = relationship(back_populates="features")
    questions: Mapped[list["Question"]] = relationship(back_populates="feature")
    exercises: Mapped[list["Exercise"]] = relationship(back_populates="feature", cascade="all, delete-orphan")


class Question(Base):
    __tablename__ = "questions"
    __table_args__ = (Index("ix_questions_repo_filter", "repo_id", "type", "difficulty"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    repo_id: Mapped[str] = mapped_column(String(36), ForeignKey("repos.id", ondelete="CASCADE"), nullable=False, index=True)
    feature_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("features.id", ondelete="SET NULL"), nullable=True, index=True)
    type: Mapped[str] = mapped_column(String(32), nullable=False)
    difficulty: Mapped[str] = mapped_column(String(32), nullable=False)
    question: Mapped[str] = mapped_column(Text, nullable=False)
    answer: Mapped[str] = mapped_column(Text, nullable=False)
    source_file: Mapped[str] = mapped_column(String(512), nullable=False)
    line_start: Mapped[int | None] = mapped_column(Integer, nullable=True)
    line_end: Mapped[int | None] = mapped_column(Integer, nullable=True)
    validation_score: Mapped[float] = mapped_column(Float, nullable=False, default=1.0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)

    repo: Mapped["Repo"] = relationship(back_populates="questions")
    feature: Mapped["Feature | None"] = relationship(back_populates="questions")


class Exercise(Base):
    __tablename__ = "exercises"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    feature_id: Mapped[str] = mapped_column(String(36), ForeignKey("features.id", ondelete="CASCADE"), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    language: Mapped[str] = mapped_column(String(32), nullable=False, default="python")
    scaffold_files: Mapped[dict[str, str]] = mapped_column(JSON, nullable=False, default=dict)
    reference_files: Mapped[dict[str, str]] = mapped_column(JSON, nullable=False, default=dict)
    verified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    pass_rate: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)

    feature: Mapped["Feature"] = relationship(back_populates="exercises")
    steps: Mapped[list["Step"]] = relationship(
        back_populates="exercise",
        cascade="all, delete-orphan",
        order_by="Step.order",
    )
    attempts: Mapped[list["Attempt"]] = relationship(back_populates="exercise", cascade="all, delete-orphan")


class Step(Base):
    __tablename__ = "steps"
    __table_args__ = (
        UniqueConstraint("exercise_id", "order", name="uq_steps_exercise_order"),
        Index("ix_steps_exercise_order", "exercise_id", "order"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    exercise_id: Mapped[str] = mapped_column(String(36), ForeignKey("exercises.id", ondelete="CASCADE"), nullable=False, index=True)
    order: Mapped[int] = mapped_column(Integer, nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    instructions: Mapped[str] = mapped_column(Text, nullable=False)
    test_code: Mapped[str] = mapped_column(Text, nullable=False)
    hints: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)

    exercise: Mapped["Exercise"] = relationship(back_populates="steps")


class Attempt(Base):
    __tablename__ = "attempts"
    __table_args__ = (Index("ix_attempts_user_exercise_created", "user_id", "exercise_id", "created_at"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    exercise_id: Mapped[str] = mapped_column(String(36), ForeignKey("exercises.id", ondelete="CASCADE"), nullable=False, index=True)
    code_snapshot: Mapped[dict[str, str]] = mapped_column(JSON, nullable=False, default=dict)
    steps_passed: Mapped[list[bool]] = mapped_column(JSON, nullable=False, default=list)
    hints_used: Mapped[dict[str, int]] = mapped_column(JSON, nullable=False, default=dict)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="in_progress")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)

    user: Mapped["User"] = relationship(back_populates="attempts")
    exercise: Mapped["Exercise"] = relationship(back_populates="attempts")


class Subscription(Base):
    __tablename__ = "subscriptions"
    __table_args__ = (Index("ix_subscriptions_user_status", "user_id", "status"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    plan: Mapped[str] = mapped_column(String(32), nullable=False, default="pro")
    billing_interval: Mapped[str] = mapped_column(String(16), nullable=False, default="monthly")
    amount_paise: Mapped[int] = mapped_column(Integer, nullable=False, default=14900)
    razorpay_subscription_id: Mapped[str | None] = mapped_column(String(128), unique=True, nullable=True)
    razorpay_plan_id: Mapped[str] = mapped_column(String(128), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="created")
    current_end: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    is_mock: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)

    user: Mapped["User"] = relationship(back_populates="subscriptions")


class UsageEvent(Base):
    __tablename__ = "usage_events"
    __table_args__ = (Index("ix_usage_user_type_created", "user_id", "event_type", "created_at"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    event_type: Mapped[str] = mapped_column(String(32), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)

    user: Mapped["User"] = relationship(back_populates="usage_events")


class RepoInsight(Base):
    __tablename__ = "repo_insights"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    repo_id: Mapped[str] = mapped_column(String(36), ForeignKey("repos.id", ondelete="CASCADE"), nullable=False, unique=True, index=True)
    architecture_graph: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    file_metrics: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    api_routes: Mapped[list[dict]] = mapped_column(JSON, nullable=False, default=list)
    db_entities: Mapped[list[dict]] = mapped_column(JSON, nullable=False, default=list)
    dependencies: Mapped[list[dict]] = mapped_column(JSON, nullable=False, default=list)
    audit_snapshot: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    source_digest: Mapped[str | None] = mapped_column(Text, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow)


class MockInterviewSession(Base):
    __tablename__ = "mock_interview_sessions"
    __table_args__ = (Index("ix_mock_interviews_user_repo", "user_id", "repo_id", "created_at"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    repo_id: Mapped[str] = mapped_column(String(36), ForeignKey("repos.id", ondelete="CASCADE"), nullable=False, index=True)
    difficulty: Mapped[str] = mapped_column(String(32), nullable=False, default="medium")
    focus: Mapped[str] = mapped_column(String(64), nullable=False, default="mixed")
    total_questions: Mapped[int] = mapped_column(Integer, nullable=False, default=5)
    current_index: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="in_progress")
    overall_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    strengths: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    weak_areas: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    summary_feedback: Mapped[str | None] = mapped_column(Text, nullable=True)
    ai_mode: Mapped[str] = mapped_column(String(32), nullable=False, default="static_grounded")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    turns: Mapped[list["MockInterviewTurn"]] = relationship(
        back_populates="session",
        cascade="all, delete-orphan",
        order_by="MockInterviewTurn.order",
    )


class MockInterviewTurn(Base):
    __tablename__ = "mock_interview_turns"
    __table_args__ = (
        UniqueConstraint("session_id", "order", name="uq_mock_turn_session_order"),
        Index("ix_mock_turns_session_order", "session_id", "order"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    session_id: Mapped[str] = mapped_column(String(36), ForeignKey("mock_interview_sessions.id", ondelete="CASCADE"), nullable=False, index=True)
    order: Mapped[int] = mapped_column(Integer, nullable=False)
    topic: Mapped[str] = mapped_column(String(120), nullable=False, default="Architecture")
    source_file: Mapped[str | None] = mapped_column(String(512), nullable=True)
    question: Mapped[str] = mapped_column(Text, nullable=False)
    follow_up_question: Mapped[str | None] = mapped_column(Text, nullable=True)
    user_answer: Mapped[str | None] = mapped_column(Text, nullable=True)
    follow_up_answer: Mapped[str | None] = mapped_column(Text, nullable=True)
    score: Mapped[float | None] = mapped_column(Float, nullable=True)
    rubric: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    feedback: Mapped[str | None] = mapped_column(Text, nullable=True)
    model_answer: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)
    answered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    session: Mapped["MockInterviewSession"] = relationship(back_populates="turns")


class DebugSession(Base):
    __tablename__ = "debug_sessions"
    __table_args__ = (Index("ix_debug_sessions_user_created", "user_id", "created_at"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    repo_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("repos.id", ondelete="SET NULL"), nullable=True, index=True)
    language: Mapped[str] = mapped_column(String(32), nullable=False, default="javascript")
    error_message: Mapped[str] = mapped_column(Text, nullable=False)
    code_snippet: Mapped[str] = mapped_column(Text, nullable=False, default="")
    root_cause: Mapped[str] = mapped_column(Text, nullable=False)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    suggested_code: Mapped[str] = mapped_column(Text, nullable=False, default="")
    prevention_tips: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    severity: Mapped[str] = mapped_column(String(24), nullable=False, default="medium")
    ai_mode: Mapped[str] = mapped_column(String(32), nullable=False, default="static_grounded")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)


class CodebaseAudit(Base):
    __tablename__ = "codebase_audits"
    __table_args__ = (Index("ix_audits_repo_created", "repo_id", "created_at"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    repo_id: Mapped[str] = mapped_column(String(36), ForeignKey("repos.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    overall_score: Mapped[int] = mapped_column(Integer, nullable=False, default=70)
    security_score: Mapped[int] = mapped_column(Integer, nullable=False, default=70)
    quality_score: Mapped[int] = mapped_column(Integer, nullable=False, default=70)
    performance_score: Mapped[int] = mapped_column(Integer, nullable=False, default=70)
    maintainability_score: Mapped[int] = mapped_column(Integer, nullable=False, default=70)
    tech_debt_score: Mapped[int] = mapped_column(Integer, nullable=False, default=70)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    findings: Mapped[list[dict]] = mapped_column(JSON, nullable=False, default=list)
    metrics: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    ai_mode: Mapped[str] = mapped_column(String(32), nullable=False, default="static_grounded")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)


class LearningRoadmap(Base):
    __tablename__ = "learning_roadmaps"
    __table_args__ = (Index("ix_roadmaps_user_repo", "user_id", "repo_id", "created_at"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    repo_id: Mapped[str] = mapped_column(String(36), ForeignKey("repos.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    target_days: Mapped[int] = mapped_column(Integer, nullable=False, default=7)
    experience_level: Mapped[str] = mapped_column(String(32), nullable=False, default="intermediate")
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    ai_mode: Mapped[str] = mapped_column(String(32), nullable=False, default="static_grounded")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)

    tasks: Mapped[list["RoadmapTask"]] = relationship(
        back_populates="roadmap",
        cascade="all, delete-orphan",
        order_by="RoadmapTask.day_number, RoadmapTask.order_index",
    )


class RoadmapTask(Base):
    __tablename__ = "roadmap_tasks"
    __table_args__ = (Index("ix_roadmap_tasks_roadmap_day", "roadmap_id", "day_number", "order_index"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    roadmap_id: Mapped[str] = mapped_column(String(36), ForeignKey("learning_roadmaps.id", ondelete="CASCADE"), nullable=False, index=True)
    day_number: Mapped[int] = mapped_column(Integer, nullable=False)
    order_index: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    task_type: Mapped[str] = mapped_column(String(32), nullable=False, default="concept")
    estimated_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=30)
    related_files: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    linked_exercise_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    completed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    roadmap: Mapped["LearningRoadmap"] = relationship(back_populates="tasks")


class PlacementPlan(Base):
    __tablename__ = "placement_plans"
    __table_args__ = (UniqueConstraint("repo_id", "user_id", name="uq_placement_repo_user"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    repo_id: Mapped[str] = mapped_column(String(36), ForeignKey("repos.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    target_role: Mapped[str] = mapped_column(String(120), nullable=False, default="Software Engineer")
    readiness_score: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    elevator_pitch_60s: Mapped[str] = mapped_column(Text, nullable=False)
    elevator_pitch_2m: Mapped[str] = mapped_column(Text, nullable=False)
    resume_bullets: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    coding_challenges: Mapped[list[dict]] = mapped_column(JSON, nullable=False, default=list)
    interview_checklist: Mapped[list[dict]] = mapped_column(JSON, nullable=False, default=list)
    weak_areas: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    ai_mode: Mapped[str] = mapped_column(String(32), nullable=False, default="static_grounded")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow)
