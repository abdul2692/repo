from __future__ import annotations

import threading
import time
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.models import MockInterviewSession, Subscription, UsageEvent, User
from app.schemas import UsageSummary

bearer_scheme = HTTPBearer(auto_error=False)


class LoginRateLimiter:
    """In-memory sliding-window rate limiter keyed by client IP and email."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._attempts: dict[str, deque[float]] = defaultdict(deque)

    def check_and_record(self, key: str, max_attempts: int, window_seconds: int) -> None:
        now = time.monotonic()
        cutoff = now - window_seconds
        with self._lock:
            q = self._attempts[key]
            while q and q[0] < cutoff:
                q.popleft()
            if len(q) >= max_attempts:
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail="Too many failed login attempts. Please wait a few minutes and try again.",
                )
            q.append(now)

    def clear(self, key: str) -> None:
        with self._lock:
            self._attempts.pop(key, None)


login_rate_limiter = LoginRateLimiter()


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))
    except ValueError:
        return False


def create_access_token(user_id: str, email: str) -> str:
    settings = get_settings()
    now = datetime.now(timezone.utc)
    payload = {
        "sub": user_id,
        "email": email,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=settings.jwt_expire_minutes)).timestamp()),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str) -> dict:
    settings = get_settings()
    try:
        return jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
    except jwt.PyJWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired authentication token.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    payload = decode_access_token(credentials.credentials)
    user_id = payload.get("sub")
    if not user_id:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token subject.")
    user = db.scalar(select(User).where(User.id == user_id))
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found.")
    return user


def get_active_subscription(db: Session, user_id: str) -> Subscription | None:
    now = datetime.now(timezone.utc)
    subs = db.scalars(
        select(Subscription)
        .where(Subscription.user_id == user_id)
        .order_by(Subscription.created_at.desc())
    ).all()
    for sub in subs:
        if sub.plan == "pro" and sub.status in {"active", "pending"}:
            if sub.current_end is None:
                return sub
            end_dt = sub.current_end if sub.current_end.tzinfo else sub.current_end.replace(tzinfo=timezone.utc)
            if end_dt > now:
                return sub
    return None


def get_user_entitlements(plan: str) -> dict[str, bool]:
    is_pro = plan == "pro"
    return {
        "interactive_architecture": is_pro,
        "mock_interviews": is_pro,
        "placement_mode": is_pro,
        "codebase_audit": is_pro,
        "pdf_export": is_pro,
        "full_roadmap": is_pro,
        "advanced_analytics": is_pro,
        "deep_debug": is_pro,
    }


def require_pro_plan(db: Session, user_id: str, feature: str, message: str) -> None:
    """Enforce Pro subscription server-side; raises HTTP 403 with PRO_REQUIRED code."""
    if get_active_subscription(db, user_id) is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "code": "PRO_REQUIRED",
                "feature": feature,
                "message": message,
            },
        )


def get_user_usage(db: Session, user_id: str) -> UsageSummary:
    settings = get_settings()
    now = datetime.now(timezone.utc)
    month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    day_start = now.replace(hour=0, minute=0, second=0, microsecond=0)

    active_sub = get_active_subscription(db, user_id)
    plan = "pro" if active_sub else "free"

    repos_this_month = db.scalar(
        select(func.count(UsageEvent.id)).where(
            UsageEvent.user_id == user_id,
            UsageEvent.event_type == "repo_created",
            UsageEvent.created_at >= month_start,
        )
    ) or 0

    sandbox_runs_today = db.scalar(
        select(func.count(UsageEvent.id)).where(
            UsageEvent.user_id == user_id,
            UsageEvent.event_type == "sandbox_run",
            UsageEvent.created_at >= day_start,
        )
    ) or 0

    debug_runs_today = db.scalar(
        select(func.count(UsageEvent.id)).where(
            UsageEvent.user_id == user_id,
            UsageEvent.event_type == "debug_run",
            UsageEvent.created_at >= day_start,
        )
    ) or 0

    mock_interviews_completed = db.scalar(
        select(func.count(MockInterviewSession.id)).where(
            MockInterviewSession.user_id == user_id,
            MockInterviewSession.status == "completed",
        )
    ) or 0

    return UsageSummary(
        plan=plan,
        repos_this_month=int(repos_this_month),
        repos_limit=settings.pro_repos_per_month if plan == "pro" else settings.free_repos_per_month,
        sandbox_runs_today=int(sandbox_runs_today),
        sandbox_runs_limit=None if plan == "pro" else settings.free_sandbox_runs_per_day,
        debug_runs_today=int(debug_runs_today),
        debug_runs_limit=None if plan == "pro" else settings.free_debug_runs_per_day,
        questions_limit_per_repo=None if plan == "pro" else settings.free_questions_per_repo,
        mock_interviews_completed=int(mock_interviews_completed),
        entitlements=get_user_entitlements(plan),
    )


def client_ip_from_request(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"
