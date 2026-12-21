from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth import get_current_user, get_user_usage
from app.database import get_db
from app.models import Attempt, Exercise, Feature, Repo, Step, UsageEvent, User
from app.runner.base import StepSpec
from app.runner.factory import get_runner
from app.schemas import (
    ExerciseOut,
    HintRequest,
    HintResponse,
    ReferenceResponse,
    RunExerciseRequest,
    RunExerciseResponse,
    StepOut,
    StepRunResult,
)

router = APIRouter(prefix="/exercises", tags=["exercises"])


def _get_owned_exercise(db: Session, exercise_id: str, user_id: str) -> tuple[Exercise, Repo]:
    row = db.execute(
        select(Exercise, Repo)
        .join(Feature, Feature.id == Exercise.feature_id)
        .join(Repo, Repo.id == Feature.repo_id)
        .where(Exercise.id == exercise_id, Repo.owner_id == user_id)
    ).first()
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Exercise not found.")
    return row[0], row[1]


def _get_latest_attempt(db: Session, user_id: str, exercise_id: str) -> Attempt | None:
    return db.scalar(
        select(Attempt)
        .where(Attempt.user_id == user_id, Attempt.exercise_id == exercise_id)
        .order_by(Attempt.created_at.desc())
    )


@router.get("/{exercise_id}", response_model=ExerciseOut)
def get_exercise(
    exercise_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ExerciseOut:
    exercise, repo = _get_owned_exercise(db, exercise_id, current_user.id)
    steps = db.scalars(
        select(Step).where(Step.exercise_id == exercise.id).order_by(Step.order.asc())
    ).all()
    latest = _get_latest_attempt(db, current_user.id, exercise.id)
    hints_map: dict[str, int] = dict(latest.hints_used) if latest and isinstance(latest.hints_used, dict) else {}
    completed = bool(
        db.scalar(
            select(Attempt.id).where(
                Attempt.user_id == current_user.id,
                Attempt.exercise_id == exercise.id,
                Attempt.status == "complete",
            )
        )
    )

    step_outs: list[StepOut] = []
    for step in steps:
        unlocked_level = int(hints_map.get(step.id, 0))
        unlocked = list(step.hints[:unlocked_level]) if unlocked_level > 0 else []
        step_outs.append(
            StepOut(
                id=step.id,
                order=step.order,
                title=step.title,
                instructions=step.instructions,
                hint_count=len(step.hints),
                unlocked_hints=unlocked,
            )
        )

    return ExerciseOut(
        id=exercise.id,
        feature_id=exercise.feature_id,
        repo_id=repo.id,
        repo_title=repo.title,
        title=exercise.title,
        language=exercise.language,
        scaffold_files=dict(exercise.scaffold_files),
        verified=exercise.verified,
        pass_rate=exercise.pass_rate,
        steps=step_outs,
        latest_code=dict(latest.code_snapshot) if latest and isinstance(latest.code_snapshot, dict) else None,
        latest_steps_passed=list(latest.steps_passed) if latest and isinstance(latest.steps_passed, list) else [],
        completed=completed,
    )


@router.post("/{exercise_id}/run", response_model=RunExerciseResponse)
def run_exercise(
    exercise_id: str,
    payload: RunExerciseRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> RunExerciseResponse:
    exercise, _repo = _get_owned_exercise(db, exercise_id, current_user.id)

    usage = get_user_usage(db, current_user.id)
    if usage.sandbox_runs_limit is not None and usage.sandbox_runs_today >= usage.sandbox_runs_limit:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=(
                f"Daily sandbox limit reached ({usage.sandbox_runs_limit} runs/day on the Free plan). "
                "Upgrade to Pro for unlimited sandbox runs."
            ),
        )

    for rel_path, content in payload.files.items():
        if not rel_path or rel_path.startswith(("/", "\\")) or ".." in Path(rel_path).parts:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Invalid file path: {rel_path}")
        if len(content) > 100_000:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="File size exceeds 100 KB limit.")

    steps = db.scalars(
        select(Step).where(Step.exercise_id == exercise.id).order_by(Step.order.asc())
    ).all()
    if not steps:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Exercise has no test steps.")

    db.add(UsageEvent(user_id=current_user.id, event_type="sandbox_run"))
    db.flush()

    runner = get_runner()
    specs = [
        StepSpec(step_id=s.id, order=s.order, title=s.title, test_code=s.test_code)
        for s in steps
    ]
    run_results = runner.run_steps(language=exercise.language, files=payload.files, steps=specs)

    steps_passed = [r.passed for r in run_results]
    all_passed = bool(steps_passed) and all(steps_passed)

    latest = _get_latest_attempt(db, current_user.id, exercise.id)
    hints_used = dict(latest.hints_used) if latest and isinstance(latest.hints_used, dict) else {}

    attempt = Attempt(
        user_id=current_user.id,
        exercise_id=exercise.id,
        code_snapshot=payload.files,
        steps_passed=steps_passed,
        hints_used=hints_used,
        status="complete" if all_passed else "in_progress",
    )
    db.add(attempt)
    db.commit()
    db.refresh(attempt)

    updated_usage = get_user_usage(db, current_user.id)
    return RunExerciseResponse(
        attempt_id=attempt.id,
        results=[
            StepRunResult(
                step_id=r.step_id,
                order=r.order,
                title=r.title,
                passed=r.passed,
                output=r.output,
                error=r.error,
            )
            for r in run_results
        ],
        all_passed=all_passed,
        runs_used_today=updated_usage.sandbox_runs_today,
        daily_limit=updated_usage.sandbox_runs_limit,
    )


@router.post("/{exercise_id}/hint", response_model=HintResponse)
def unlock_hint(
    exercise_id: str,
    payload: HintRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> HintResponse:
    exercise, _repo = _get_owned_exercise(db, exercise_id, current_user.id)
    step = db.scalar(
        select(Step).where(Step.id == payload.step_id, Step.exercise_id == exercise.id)
    )
    if not step:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Step not found.")
    if payload.level > len(step.hints):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Requested hint level does not exist.")

    latest = _get_latest_attempt(db, current_user.id, exercise.id)
    if latest:
        hints_used = dict(latest.hints_used) if isinstance(latest.hints_used, dict) else {}
        hints_used[step.id] = max(int(hints_used.get(step.id, 0)), payload.level)
        latest.hints_used = hints_used
    else:
        db.add(
            Attempt(
                user_id=current_user.id,
                exercise_id=exercise.id,
                code_snapshot=dict(exercise.scaffold_files),
                steps_passed=[],
                hints_used={step.id: payload.level},
                status="in_progress",
            )
        )
    db.commit()

    return HintResponse(step_id=step.id, level=payload.level, hint=step.hints[payload.level - 1])


@router.get("/{exercise_id}/reference", response_model=ReferenceResponse)
def get_reference_solution(
    exercise_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ReferenceResponse:
    exercise, _repo = _get_owned_exercise(db, exercise_id, current_user.id)

    completed_attempt = db.scalar(
        select(Attempt).where(
            Attempt.user_id == current_user.id,
            Attempt.exercise_id == exercise.id,
            Attempt.status == "complete",
        )
    )
    if not completed_attempt or not completed_attempt.steps_passed or not all(completed_attempt.steps_passed):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Pass all exercise steps before viewing the reference solution.",
        )

    return ReferenceResponse(
        exercise_id=exercise.id,
        reference_files=dict(exercise.reference_files),
    )
