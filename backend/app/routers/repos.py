from __future__ import annotations

import os
import tempfile
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Request, Response, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth import get_current_user, get_user_usage
from app.config import get_settings
from app.database import get_db
from app.models import Exercise, Feature, Question, Repo, UsageEvent, User
from app.pipeline.ingest import repo_title_from_source, validate_github_url
from app.pipeline.orchestrator import ANALYSIS_STEPS_CHECKLIST, run_analysis_pipeline
from app.schemas import FeatureOut, QuestionOut, RepoCreateJson, RepoOut, RepoStatusOut

router = APIRouter(prefix="/repos", tags=["repos"])


def _get_owned_repo(db: Session, repo_id: str, user_id: str) -> Repo:
    repo = db.scalar(select(Repo).where(Repo.id == repo_id, Repo.owner_id == user_id))
    if not repo:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Repository not found.")
    return repo


@router.post("", response_model=RepoOut, status_code=status.HTTP_201_CREATED)
async def create_repo(
    request: Request,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> RepoOut:
    settings = get_settings()
    usage = get_user_usage(db, current_user.id)
    if usage.repos_this_month >= usage.repos_limit:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=(
                f"Monthly repository limit reached ({usage.repos_limit} per month on the "
                f"{usage.plan.title()} plan). Upgrade to Pro for {settings.pro_repos_per_month} repositories/month."
            ),
        )

    content_type = request.headers.get("content-type", "").lower()
    source_url: str | None = None
    zip_temp_path: str | None = None

    if "multipart/form-data" in content_type:
        form = await request.form()
        raw_url = form.get("source_url")
        upload = form.get("file")

        if isinstance(upload, UploadFile) and upload.filename:
            filename = upload.filename
            if not filename.lower().endswith(".zip"):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Only .zip archive uploads are supported.",
                )
            data = await upload.read()
            if len(data) == 0:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded ZIP file is empty.")
            if len(data) > settings.max_repo_size_bytes:
                raise HTTPException(
                    status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                    detail="Uploaded ZIP archive exceeds the 50 MB limit.",
                )
            if not data.startswith(b"PK"):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Uploaded file does not appear to be a valid ZIP archive.",
                )
            with tempfile.NamedTemporaryFile(delete=False, suffix=".zip", prefix="repolearn_upload_") as tmp:
                tmp.write(data)
                zip_temp_path = tmp.name
            safe_name = Path(filename).name
            source_url = f"upload:{safe_name}"
        elif isinstance(raw_url, str) and raw_url.strip():
            try:
                source_url = validate_github_url(raw_url)
            except ValueError as exc:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Provide either a GitHub repository URL or a .zip upload.",
            )
    else:
        try:
            body = await request.json()
            parsed = RepoCreateJson.model_validate(body)
            source_url = validate_github_url(parsed.source_url)
        except Exception as exc:
            detail = str(exc) if isinstance(exc, ValueError) else "Invalid repository request payload."
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=detail) from exc

    repo = Repo(
        owner_id=current_user.id,
        title=repo_title_from_source(source_url),
        source_url=source_url,
        status="queued",
        progress_step="Queued",
        languages=[],
        file_count=0,
    )
    db.add(repo)
    db.add(UsageEvent(user_id=current_user.id, event_type="repo_created"))
    db.commit()
    db.refresh(repo)

    if os.environ.get("VERCEL") and (source_url == "demo:express-notes-api" or not settings.has_anthropic_key):
        run_analysis_pipeline(repo.id, zip_temp_path)
        db.refresh(repo)
    else:
        background_tasks.add_task(run_analysis_pipeline, repo.id, zip_temp_path)
    return RepoOut.model_validate(repo)


@router.get("", response_model=list[RepoOut])
def list_repos(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[RepoOut]:
    repos = db.scalars(
        select(Repo).where(Repo.owner_id == current_user.id).order_by(Repo.created_at.desc())
    ).all()
    return [RepoOut.model_validate(r) for r in repos]


@router.get("/{repo_id}", response_model=RepoOut)
def get_repo(
    repo_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> RepoOut:
    repo = _get_owned_repo(db, repo_id, current_user.id)
    return RepoOut.model_validate(repo)


@router.get("/{repo_id}/status", response_model=RepoStatusOut)
def get_repo_status(
    repo_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> RepoStatusOut:
    repo = _get_owned_repo(db, repo_id, current_user.id)
    return RepoStatusOut(
        id=repo.id,
        status=repo.status,
        progress_step=repo.progress_step,
        error_message=repo.error_message,
        steps=ANALYSIS_STEPS_CHECKLIST,
    )


@router.delete("/{repo_id}")
def delete_repo(
    repo_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, bool]:
    repo = _get_owned_repo(db, repo_id, current_user.id)
    db.delete(repo)
    db.commit()
    return {"deleted": True}


@router.get("/{repo_id}/features", response_model=list[FeatureOut])
def get_repo_features(
    repo_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[FeatureOut]:
    repo = _get_owned_repo(db, repo_id, current_user.id)
    features = db.scalars(
        select(Feature).where(Feature.repo_id == repo.id).order_by(Feature.sort_order.asc())
    ).all()

    feature_ids = [f.id for f in features]
    exercise_by_feature: dict[str, str] = {}
    if feature_ids:
        exercises = db.scalars(
            select(Exercise).where(Exercise.feature_id.in_(feature_ids), Exercise.verified.is_(True))
        ).all()
        for ex in exercises:
            exercise_by_feature[ex.feature_id] = ex.id

    out: list[FeatureOut] = []
    for feat in features:
        item = FeatureOut.model_validate(feat)
        item.exercise_id = exercise_by_feature.get(feat.id)
        out.append(item)
    return out


@router.get("/{repo_id}/questions", response_model=list[QuestionOut])
def get_repo_questions(
    repo_id: str,
    response: Response,
    question_type: str | None = Query(default=None, alias="type"),
    difficulty: str | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[QuestionOut]:
    repo = _get_owned_repo(db, repo_id, current_user.id)
    usage = get_user_usage(db, current_user.id)

    stmt = select(Question).where(
        Question.repo_id == repo.id,
        Question.validation_score >= 0.6,
    )
    if question_type and question_type.strip().lower() != "all":
        stmt = stmt.where(Question.type == question_type.strip().lower())
    if difficulty and difficulty.strip().lower() != "all":
        stmt = stmt.where(Question.difficulty == difficulty.strip().lower())
    stmt = stmt.order_by(Question.created_at.asc())

    rows = db.scalars(stmt).all()
    total_count = len(rows)
    limit = usage.questions_limit_per_repo
    plan_limited = limit is not None and total_count > limit
    if limit is not None:
        rows = rows[:limit]

    response.headers["X-Total-Count"] = str(total_count)
    response.headers["X-Question-Limit"] = "" if limit is None else str(limit)
    response.headers["X-Plan-Limited"] = "true" if plan_limited else "false"
    return [QuestionOut.model_validate(q) for q in rows]
