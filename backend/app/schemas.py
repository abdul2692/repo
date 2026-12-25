from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class SignupRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    display_name: str = Field(default="Student", min_length=1, max_length=120)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    email: EmailStr
    display_name: str
    created_at: datetime


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class UsageSummary(BaseModel):
    plan: Literal["free", "pro"]
    repos_this_month: int
    repos_limit: int
    sandbox_runs_today: int
    sandbox_runs_limit: int | None
    debug_runs_today: int = 0
    debug_runs_limit: int | None = 3
    questions_limit_per_repo: int | None = 5
    mock_interviews_completed: int = 0
    entitlements: dict[str, bool] = Field(default_factory=dict)


class MeResponse(BaseModel):
    user: UserOut
    usage: UsageSummary


class RepoCreateJson(BaseModel):
    source_url: str = Field(min_length=1, max_length=1024)


class RepoOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    owner_id: str
    title: str
    source_url: str
    status: str
    progress_step: str
    summary: str | None
    architecture: str | None
    languages: list[str]
    file_count: int
    error_message: str | None
    created_at: datetime


class RepoStatusOut(BaseModel):
    id: str
    status: str
    progress_step: str
    error_message: str | None
    steps: list[dict[str, str]]


class FeatureOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    repo_id: str
    feature_key: str
    title: str
    description: str
    files_involved: list[str]
    sort_order: int
    exercise_id: str | None = None
    created_at: datetime


class QuestionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    repo_id: str
    feature_id: str | None
    type: str
    difficulty: str
    question: str
    answer: str
    source_file: str
    line_start: int | None
    line_end: int | None
    validation_score: float
    created_at: datetime


class StepOut(BaseModel):
    id: str
    order: int
    title: str
    instructions: str
    hint_count: int
    unlocked_hints: list[str] = Field(default_factory=list)


class ExerciseOut(BaseModel):
    id: str
    feature_id: str
    repo_id: str
    repo_title: str
    title: str
    language: str
    scaffold_files: dict[str, str]
    verified: bool
    pass_rate: float
    steps: list[StepOut]
    latest_code: dict[str, str] | None = None
    latest_steps_passed: list[bool] = Field(default_factory=list)
    completed: bool = False


class RunExerciseRequest(BaseModel):
    files: dict[str, str] = Field(min_length=1)


class StepRunResult(BaseModel):
    step_id: str
    order: int
    title: str
    passed: bool
    output: str
    error: str | None = None


class RunExerciseResponse(BaseModel):
    attempt_id: str
    results: list[StepRunResult]
    all_passed: bool
    runs_used_today: int
    daily_limit: int | None


class HintRequest(BaseModel):
    step_id: str
    level: int = Field(ge=1, le=3)


class HintResponse(BaseModel):
    step_id: str
    level: int
    hint: str


class ReferenceResponse(BaseModel):
    exercise_id: str
    reference_files: dict[str, str]


class SubscribeRequest(BaseModel):
    checkout_type: Literal["order", "subscription"] = "order"
    billing_interval: Literal["monthly", "yearly"] = "monthly"


class SubscribeResponse(BaseModel):
    mode: Literal["razorpay", "mock"]
    checkout_type: Literal["order", "subscription"] = "order"
    billing_interval: Literal["monthly", "yearly"] = "monthly"
    already_active: bool = False
    subscription_id: str
    razorpay_order_id: str | None = None
    razorpay_subscription_id: str | None = None
    razorpay_key_id: str | None = None
    plan_id: str
    amount_paise: int = 14900
    currency: str = "INR"


class MockConfirmRequest(BaseModel):
    subscription_id: str


class RazorpayVerifyRequest(BaseModel):
    razorpay_payment_id: str = Field(min_length=1, max_length=128)
    razorpay_order_id: str | None = Field(default=None, max_length=128)
    razorpay_subscription_id: str | None = Field(default=None, max_length=128)
    razorpay_signature: str = Field(min_length=1, max_length=256)


class PlanPricingItem(BaseModel):
    id: Literal["free", "pro_monthly", "pro_yearly"]
    name: str
    price_inr: int
    amount_paise: int
    interval: Literal["month", "year"]
    repos_per_month: int
    description: str
    badge: str | None = None


class BillingMeResponse(BaseModel):
    plan: Literal["free", "pro"]
    billing_interval: str = "free"
    subscription_status: str
    current_end: datetime | None
    is_mock: bool
    razorpay_configured: bool
    payments_enabled: bool = False
    mock_billing_enabled: bool = False
    plans: list[PlanPricingItem] = Field(default_factory=list)
    usage: UsageSummary


# ── Interactive Architecture Map ─────────────────────────────────────────────

class ArchNodeOut(BaseModel):
    id: str
    label: str
    layer: Literal["frontend", "backend", "api", "database", "middleware", "service", "config", "test", "external", "module"]
    path: str | None = None
    language: str | None = None
    lines: int = 0
    symbols: list[str] = Field(default_factory=list)
    imports: list[str] = Field(default_factory=list)
    imported_by: list[str] = Field(default_factory=list)
    routes: list[str] = Field(default_factory=list)
    features: list[str] = Field(default_factory=list)
    description: str = ""


class ArchEdgeOut(BaseModel):
    id: str
    source: str
    target: str
    kind: str = "imports"
    label: str | None = None


class ArchitectureMapResponse(BaseModel):
    repo_id: str
    repo_title: str
    is_locked: bool
    summary_flow: str
    nodes: list[ArchNodeOut]
    edges: list[ArchEdgeOut]
    api_routes: list[dict] = Field(default_factory=list)
    db_entities: list[dict] = Field(default_factory=list)
    dependencies: list[dict] = Field(default_factory=list)
    metrics: dict = Field(default_factory=dict)


# ── AI Mock Interviewer ──────────────────────────────────────────────────────

class StartMockInterviewRequest(BaseModel):
    difficulty: Literal["easy", "medium", "hard"] = "medium"
    focus: Literal["mixed", "architecture", "features", "debugging", "system_design"] = "mixed"
    question_count: int = Field(default=5, ge=3, le=8)


class SubmitMockAnswerRequest(BaseModel):
    turn_id: str
    answer: str = Field(min_length=5, max_length=6000)
    is_follow_up: bool = False


class MockTurnOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    order: int
    topic: str
    source_file: str | None = None
    question: str
    follow_up_question: str | None = None
    user_answer: str | None = None
    follow_up_answer: str | None = None
    score: float | None = None
    rubric: dict = Field(default_factory=dict)
    feedback: str | None = None
    model_answer: str | None = None
    answered_at: datetime | None = None


class MockInterviewOut(BaseModel):
    id: str
    repo_id: str
    repo_title: str
    difficulty: str
    focus: str
    total_questions: int
    current_index: int
    status: str
    overall_score: float | None = None
    strengths: list[str] = Field(default_factory=list)
    weak_areas: list[str] = Field(default_factory=list)
    summary_feedback: str | None = None
    ai_mode: str = "static_grounded"
    created_at: datetime
    completed_at: datetime | None = None
    turns: list[MockTurnOut] = Field(default_factory=list)


class MockInterviewListItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    repo_id: str
    difficulty: str
    focus: str
    total_questions: int
    status: str
    overall_score: float | None = None
    ai_mode: str
    created_at: datetime
    completed_at: datetime | None = None


# ── AI Debugging Mentor ──────────────────────────────────────────────────────

class DebugAnalyzeRequest(BaseModel):
    error_message: str = Field(min_length=3, max_length=8000)
    code_snippet: str = Field(default="", max_length=16000)
    language: str = Field(default="javascript", min_length=1, max_length=32)
    repo_id: str | None = None


class DebugSessionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    repo_id: str | None = None
    language: str
    error_message: str
    code_snippet: str
    root_cause: str
    explanation: str
    suggested_code: str
    prevention_tips: list[str] = Field(default_factory=list)
    severity: str
    ai_mode: str
    created_at: datetime
    runs_used_today: int | None = None
    daily_limit: int | None = None


# ── Codebase Audit ───────────────────────────────────────────────────────────

class AuditFindingOut(BaseModel):
    id: str
    category: Literal["security", "quality", "performance", "maintainability", "tech_debt"]
    severity: Literal["critical", "high", "medium", "low"]
    title: str
    description: str
    file: str | None = None
    line: int | None = None
    recommendation: str
    snippet: str | None = None


class CodebaseAuditOut(BaseModel):
    id: str
    repo_id: str
    repo_title: str
    overall_score: int
    security_score: int
    quality_score: int
    performance_score: int
    maintainability_score: int
    tech_debt_score: int
    summary: str
    findings: list[AuditFindingOut] = Field(default_factory=list)
    metrics: dict = Field(default_factory=dict)
    ai_mode: str
    created_at: datetime


# ── Personalized Learning Roadmap ────────────────────────────────────────────

class RoadmapGenerateRequest(BaseModel):
    target_days: int = Field(default=7, ge=3, le=30)
    experience_level: Literal["beginner", "intermediate", "advanced"] = "intermediate"


class RoadmapTaskOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    day_number: int
    order_index: int
    title: str
    description: str
    task_type: str
    estimated_minutes: int
    related_files: list[str] = Field(default_factory=list)
    linked_exercise_id: str | None = None
    completed: bool
    completed_at: datetime | None = None


class RoadmapTaskUpdateRequest(BaseModel):
    completed: bool


class LearningRoadmapOut(BaseModel):
    id: str
    repo_id: str
    repo_title: str
    target_days: int
    experience_level: str
    title: str
    summary: str
    is_locked: bool = False
    total_tasks: int = 0
    completed_tasks: int = 0
    progress_percent: int = 0
    ai_mode: str
    created_at: datetime
    tasks: list[RoadmapTaskOut] = Field(default_factory=list)


# ── Project-to-Placement Mode ────────────────────────────────────────────────

class PlacementGenerateRequest(BaseModel):
    target_role: str = Field(default="Full-Stack Software Engineer", min_length=2, max_length=120)


class PlacementPlanOut(BaseModel):
    id: str
    repo_id: str
    repo_title: str
    target_role: str
    readiness_score: int
    readiness_breakdown: dict = Field(default_factory=dict)
    elevator_pitch_60s: str
    elevator_pitch_2m: str
    resume_bullets: list[str] = Field(default_factory=list)
    coding_challenges: list[dict] = Field(default_factory=list)
    interview_checklist: list[dict] = Field(default_factory=list)
    weak_areas: list[str] = Field(default_factory=list)
    ai_mode: str
    updated_at: datetime


# ── Developer Analytics ──────────────────────────────────────────────────────

class AnalyticsOverviewOut(BaseModel):
    plan: Literal["free", "pro"]
    is_locked: bool
    total_repos: int
    ready_repos: int
    completed_exercises: int
    total_exercises: int
    sandbox_attempts: int
    sandbox_pass_rate: int
    debug_sessions_count: int
    roadmap_tasks_completed: int
    roadmap_tasks_total: int
    mock_interviews_completed: int
    average_interview_score: float | None = None
    latest_interview_score: float | None = None
    overall_readiness_score: int = 0
    interview_history: list[dict] = Field(default_factory=list)
    topic_mastery: list[dict] = Field(default_factory=list)
    weak_areas: list[dict] = Field(default_factory=list)
    repo_readiness: list[dict] = Field(default_factory=list)
    recommendations: list[str] = Field(default_factory=list)
