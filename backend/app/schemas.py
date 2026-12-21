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


class SubscribeResponse(BaseModel):
    mode: Literal["razorpay", "mock"]
    checkout_type: Literal["order", "subscription"] = "order"
    already_active: bool = False
    subscription_id: str
    razorpay_order_id: str | None = None
    razorpay_subscription_id: str | None = None
    razorpay_key_id: str | None = None
    plan_id: str
    amount_paise: int = 9900
    currency: str = "INR"


class MockConfirmRequest(BaseModel):
    subscription_id: str


class RazorpayVerifyRequest(BaseModel):
    razorpay_payment_id: str = Field(min_length=1, max_length=128)
    razorpay_order_id: str | None = Field(default=None, max_length=128)
    razorpay_subscription_id: str | None = Field(default=None, max_length=128)
    razorpay_signature: str = Field(min_length=1, max_length=256)


class BillingMeResponse(BaseModel):
    plan: Literal["free", "pro"]
    subscription_status: str
    current_end: datetime | None
    is_mock: bool
    razorpay_configured: bool
    usage: UsageSummary
