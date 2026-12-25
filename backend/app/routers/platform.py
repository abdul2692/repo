"""Premium platform API router: Architecture Map, AI Mock Interviewer, Placement Mode, Debug Mentor, Audit + PDF, Roadmaps, Analytics."""
from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.auth import get_active_subscription, get_current_user, get_user_usage, require_pro_plan
from app.database import get_db
from app.models import (
    Attempt,
    CodebaseAudit,
    DebugSession,
    Exercise,
    Feature,
    LearningRoadmap,
    MockInterviewSession,
    MockInterviewTurn,
    PlacementPlan,
    Question,
    Repo,
    RoadmapTask,
    UsageEvent,
    User,
)
from app.pipeline.static_analysis import ensure_repo_insight
from app.schemas import (
    AnalyticsOverviewOut,
    ArchEdgeOut,
    ArchitectureMapResponse,
    ArchNodeOut,
    AuditFindingOut,
    CodebaseAuditOut,
    DebugAnalyzeRequest,
    DebugSessionOut,
    LearningRoadmapOut,
    MockInterviewListItem,
    MockInterviewOut,
    MockTurnOut,
    PlacementGenerateRequest,
    PlacementPlanOut,
    RoadmapGenerateRequest,
    RoadmapTaskOut,
    RoadmapTaskUpdateRequest,
    StartMockInterviewRequest,
    SubmitMockAnswerRequest,
)
from app.services.ai_platform import (
    analyze_debug_issue,
    evaluate_mock_answer,
    generate_learning_roadmap,
    generate_mock_interview_questions,
    generate_placement_plan,
)
from app.services.pdf_export import generate_audit_pdf

router = APIRouter(tags=["platform"])


def _owned_repo(db: Session, repo_id: str, user_id: str) -> Repo:
    repo = db.scalar(select(Repo).where(Repo.id == repo_id, Repo.owner_id == user_id))
    if not repo:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Repository not found.")
    return repo


def _is_pro(db: Session, user_id: str) -> bool:
    return get_active_subscription(db, user_id) is not None


def _compute_readiness(
    db: Session,
    user_id: str,
    repo_id: str,
) -> tuple[int, dict[str, int], list[str]]:
    # 1. Mock interview average
    interviews = db.scalars(
        select(MockInterviewSession).where(
            MockInterviewSession.user_id == user_id,
            MockInterviewSession.repo_id == repo_id,
            MockInterviewSession.status == "completed",
        )
    ).all()
    interview_scores = [s.overall_score for s in interviews if s.overall_score is not None]
    interview_avg = round(sum(interview_scores) / len(interview_scores)) if interview_scores else 0

    # 2. Exercises completion
    feature_ids = [
        fid for (fid,) in db.execute(select(Feature.id).where(Feature.repo_id == repo_id)).all()
    ]
    ex_ids = (
        [eid for (eid,) in db.execute(select(Exercise.id).where(Exercise.feature_id.in_(feature_ids))).all()]
        if feature_ids
        else []
    )
    completed_ex = 0
    if ex_ids:
        completed_ex = db.scalar(
            select(func.count(func.distinct(Attempt.exercise_id))).where(
                Attempt.user_id == user_id,
                Attempt.exercise_id.in_(ex_ids),
                Attempt.status == "complete",
            )
        ) or 0
    exercise_pct = round((completed_ex / len(ex_ids)) * 100) if ex_ids else 50

    # 3. Roadmap progress
    roadmap = db.scalar(
        select(LearningRoadmap)
        .where(LearningRoadmap.user_id == user_id, LearningRoadmap.repo_id == repo_id)
        .order_by(LearningRoadmap.created_at.desc())
    )
    roadmap_pct = 0
    if roadmap:
        tasks = db.scalars(select(RoadmapTask).where(RoadmapTask.roadmap_id == roadmap.id)).all()
        if tasks:
            roadmap_pct = round((sum(1 for t in tasks if t.completed) / len(tasks)) * 100)

    # 4. Latest audit score
    audit = db.scalar(
        select(CodebaseAudit)
        .where(CodebaseAudit.repo_id == repo_id)
        .order_by(CodebaseAudit.created_at.desc())
    )
    audit_score = audit.overall_score if audit else 70

    # Weighted readiness
    readiness = round(interview_avg * 0.35 + exercise_pct * 0.25 + roadmap_pct * 0.20 + audit_score * 0.20)

    weak_areas: list[str] = []
    for s in interviews:
        for w in s.weak_areas or []:
            if w not in weak_areas:
                weak_areas.append(w)
    if audit and audit.security_score < 70:
        weak_areas.append("Security hardening")
    if ex_ids and completed_ex < len(ex_ids):
        weak_areas.append("Hands-on sandbox rebuild exercises")
    if interview_avg < 60:
        weak_areas.append("Mock interview articulation & trade-offs")

    return (
        min(100, max(0, readiness)),
        {
            "mock_interviews": interview_avg,
            "coding_exercises": exercise_pct,
            "roadmap_progress": roadmap_pct,
            "codebase_health": audit_score,
        },
        weak_areas[:6],
    )


def _serialize_mock_interview(db: Session, session: MockInterviewSession, repo_title: str) -> MockInterviewOut:
    turns = db.scalars(
        select(MockInterviewTurn)
        .where(MockInterviewTurn.session_id == session.id)
        .order_by(MockInterviewTurn.order.asc())
    ).all()
    return MockInterviewOut(
        id=session.id,
        repo_id=session.repo_id,
        repo_title=repo_title,
        difficulty=session.difficulty,
        focus=session.focus,
        total_questions=session.total_questions,
        current_index=session.current_index,
        status=session.status,
        overall_score=session.overall_score,
        strengths=list(session.strengths or []),
        weak_areas=list(session.weak_areas or []),
        summary_feedback=session.summary_feedback,
        ai_mode=session.ai_mode,
        created_at=session.created_at,
        completed_at=session.completed_at,
        turns=[MockTurnOut.model_validate(t) for t in turns],
    )


def _serialize_roadmap(db: Session, roadmap: LearningRoadmap, repo_title: str, is_locked: bool) -> LearningRoadmapOut:
    all_tasks = db.scalars(
        select(RoadmapTask)
        .where(RoadmapTask.roadmap_id == roadmap.id)
        .order_by(RoadmapTask.day_number.asc(), RoadmapTask.order_index.asc())
    ).all()
    total_tasks = len(all_tasks)
    completed_tasks = sum(1 for t in all_tasks if t.completed)
    pct = round((completed_tasks / total_tasks) * 100) if total_tasks else 0

    visible_tasks = [t for t in all_tasks if t.day_number == 1] if is_locked else all_tasks
    return LearningRoadmapOut(
        id=roadmap.id,
        repo_id=roadmap.repo_id,
        repo_title=repo_title,
        target_days=roadmap.target_days,
        experience_level=roadmap.experience_level,
        title=roadmap.title,
        summary=roadmap.summary,
        is_locked=is_locked,
        total_tasks=total_tasks,
        completed_tasks=completed_tasks,
        progress_percent=pct,
        ai_mode=roadmap.ai_mode,
        created_at=roadmap.created_at,
        tasks=[RoadmapTaskOut.model_validate(t) for t in visible_tasks],
    )


# ── 1. Interactive Architecture Map ──────────────────────────────────────────

@router.get("/repos/{repo_id}/architecture-map", response_model=ArchitectureMapResponse)
def get_architecture_map(
    repo_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ArchitectureMapResponse:
    repo = _owned_repo(db, repo_id, current_user.id)
    insight = ensure_repo_insight(db, repo)
    pro = _is_pro(db, current_user.id)

    raw_graph = insight.architecture_graph or {"nodes": [], "edges": []}
    all_nodes = raw_graph.get("nodes", [])
    all_edges = raw_graph.get("edges", [])

    if pro:
        return ArchitectureMapResponse(
            repo_id=repo.id,
            repo_title=repo.title,
            is_locked=False,
            summary_flow=repo.architecture or "client -> api -> services -> db",
            nodes=[ArchNodeOut.model_validate(n) for n in all_nodes],
            edges=[ArchEdgeOut.model_validate(e) for e in all_edges],
            api_routes=list(insight.api_routes or []),
            db_entities=list(insight.db_entities or []),
            dependencies=list(insight.dependencies or []),
            metrics=dict(insight.file_metrics or {}),
        )

    # Free tier: basic architecture preview (max 6 top-level nodes, no internal dependency details)
    preview_nodes = [n for n in all_nodes if n.get("id", "").startswith("layer:")][:6]
    if not preview_nodes:
        preview_nodes = all_nodes[:5]
    preview_ids = {n["id"] for n in preview_nodes}
    preview_edges = [e for e in all_edges if e["source"] in preview_ids and e["target"] in preview_ids]

    return ArchitectureMapResponse(
        repo_id=repo.id,
        repo_title=repo.title,
        is_locked=True,
        summary_flow=repo.architecture or "client -> api -> services -> db",
        nodes=[
            ArchNodeOut(
                id=n["id"],
                label=n["label"],
                layer=n["layer"],
                description="Upgrade to Pro to inspect full file links, imports, routes & dependencies.",
            )
            for n in preview_nodes
        ],
        edges=[ArchEdgeOut.model_validate(e) for e in preview_edges],
        api_routes=[],
        db_entities=[],
        dependencies=[],
        metrics={"total_nodes": len(all_nodes), "total_edges": len(all_edges)},
    )


# ── 2. AI Mock Interviewer (Pro only) ────────────────────────────────────────

@router.post("/repos/{repo_id}/mock-interviews", response_model=MockInterviewOut, status_code=status.HTTP_201_CREATED)
def start_mock_interview(
    repo_id: str,
    payload: StartMockInterviewRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MockInterviewOut:
    require_pro_plan(
        db,
        current_user.id,
        "mock_interviews",
        "AI Mock Interviewer is a Pro feature. Upgrade to ₹149/month or ₹999/year to unlock unlimited repo-specific mock interviews.",
    )
    repo = _owned_repo(db, repo_id, current_user.id)
    features = db.scalars(select(Feature).where(Feature.repo_id == repo.id).order_by(Feature.sort_order.asc())).all()
    questions = db.scalars(select(Question).where(Question.repo_id == repo.id)).all()
    insight = ensure_repo_insight(db, repo)

    generated, ai_mode = generate_mock_interview_questions(
        repo=repo,
        features=list(features),
        questions=list(questions),
        insight=insight,
        difficulty=payload.difficulty,
        focus=payload.focus,
        count=payload.question_count,
    )

    session = MockInterviewSession(
        user_id=current_user.id,
        repo_id=repo.id,
        difficulty=payload.difficulty,
        focus=payload.focus,
        total_questions=len(generated),
        current_index=0,
        status="in_progress",
        ai_mode=ai_mode,
    )
    db.add(session)
    db.flush()

    for idx, q in enumerate(generated, start=1):
        db.add(
            MockInterviewTurn(
                session_id=session.id,
                order=idx,
                topic=q["topic"],
                source_file=q.get("source_file"),
                question=q["question"],
                model_answer=q["model_answer"],
            )
        )

    db.add(UsageEvent(user_id=current_user.id, event_type="mock_interview"))
    db.commit()
    db.refresh(session)
    return _serialize_mock_interview(db, session, repo.title)


@router.get("/repos/{repo_id}/mock-interviews", response_model=list[MockInterviewListItem])
def list_mock_interviews(
    repo_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[MockInterviewListItem]:
    require_pro_plan(
        db,
        current_user.id,
        "mock_interviews",
        "AI Mock Interviewer is a Pro feature.",
    )
    repo = _owned_repo(db, repo_id, current_user.id)
    rows = db.scalars(
        select(MockInterviewSession)
        .where(MockInterviewSession.repo_id == repo.id, MockInterviewSession.user_id == current_user.id)
        .order_by(MockInterviewSession.created_at.desc())
    ).all()
    return [MockInterviewListItem.model_validate(r) for r in rows]


@router.get("/mock-interviews/{session_id}", response_model=MockInterviewOut)
def get_mock_interview(
    session_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MockInterviewOut:
    require_pro_plan(db, current_user.id, "mock_interviews", "AI Mock Interviewer is a Pro feature.")
    session = db.scalar(
        select(MockInterviewSession).where(
            MockInterviewSession.id == session_id,
            MockInterviewSession.user_id == current_user.id,
        )
    )
    if not session:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Mock interview session not found.")
    repo = _owned_repo(db, session.repo_id, current_user.id)
    return _serialize_mock_interview(db, session, repo.title)


@router.post("/mock-interviews/{session_id}/answer", response_model=MockInterviewOut)
def submit_mock_answer(
    session_id: str,
    payload: SubmitMockAnswerRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MockInterviewOut:
    require_pro_plan(db, current_user.id, "mock_interviews", "AI Mock Interviewer is a Pro feature.")
    session = db.scalar(
        select(MockInterviewSession).where(
            MockInterviewSession.id == session_id,
            MockInterviewSession.user_id == current_user.id,
        )
    )
    if not session:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Mock interview session not found.")
    repo = _owned_repo(db, session.repo_id, current_user.id)

    turn = db.scalar(
        select(MockInterviewTurn).where(
            MockInterviewTurn.id == payload.turn_id,
            MockInterviewTurn.session_id == session.id,
        )
    )
    if not turn:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Interview question turn not found.")

    eval_data, _mode = evaluate_mock_answer(
        repo=repo,
        question=turn.follow_up_question if (payload.is_follow_up and turn.follow_up_question) else turn.question,
        model_answer=turn.model_answer or "",
        user_answer=payload.answer.strip(),
        topic=turn.topic,
        difficulty=session.difficulty,
        is_follow_up=payload.is_follow_up,
    )

    if payload.is_follow_up:
        turn.follow_up_answer = payload.answer.strip()
        # Blend follow-up score slightly upward if stronger
        prev = turn.score or eval_data["score"]
        turn.score = round(prev * 0.65 + eval_data["score"] * 0.35, 1)
        turn.feedback = f"{turn.feedback or ''}\n\nFollow-up feedback: {eval_data['feedback']}".strip()
    else:
        turn.user_answer = payload.answer.strip()
        turn.score = eval_data["score"]
        turn.rubric = eval_data["rubric"]
        turn.feedback = eval_data["feedback"]
        turn.follow_up_question = eval_data.get("follow_up_question")
        turn.model_answer = eval_data.get("model_answer") or turn.model_answer
    turn.answered_at = datetime.now(timezone.utc)
    db.flush()

    # Recompute session progress & completion
    all_turns = db.scalars(
        select(MockInterviewTurn)
        .where(MockInterviewTurn.session_id == session.id)
        .order_by(MockInterviewTurn.order.asc())
    ).all()
    answered_turns = [t for t in all_turns if t.user_answer]
    session.current_index = min(len(all_turns) - 1, len(answered_turns))

    if len(answered_turns) == len(all_turns):
        scores = [t.score for t in answered_turns if t.score is not None]
        avg_score = round(sum(scores) / len(scores), 1) if scores else 0.0
        session.overall_score = avg_score
        session.status = "completed"
        session.completed_at = datetime.now(timezone.utc)

        strengths = sorted(
            {t.topic for t in answered_turns if (t.score or 0) >= 72}
        )
        weak_areas = sorted(
            {t.topic for t in answered_turns if (t.score or 0) < 65}
        )
        session.strengths = strengths[:4]
        session.weak_areas = weak_areas[:4]
        session.summary_feedback = (
            f"Completed {len(all_turns)} questions on {repo.title} with an average score of {avg_score}/100. "
            + (f"Strongest areas: {', '.join(strengths[:3])}. " if strengths else "")
            + (f"Focus next on: {', '.join(weak_areas[:3])}." if weak_areas else "Solid consistency across every topic!")
        )

    db.commit()
    db.refresh(session)
    return _serialize_mock_interview(db, session, repo.title)


# ── 3. AI Debugging Mentor (Free limited 3/day, Pro unlimited) ───────────────

@router.post("/debug/analyze", response_model=DebugSessionOut, status_code=status.HTTP_201_CREATED)
def debug_analyze(
    payload: DebugAnalyzeRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DebugSessionOut:
    usage = get_user_usage(db, current_user.id)
    if usage.debug_runs_limit is not None and usage.debug_runs_today >= usage.debug_runs_limit:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "code": "PRO_REQUIRED",
                "feature": "deep_debug",
                "message": (
                    f"Daily Free limit reached ({usage.debug_runs_limit} debugging analyses/day). "
                    "Upgrade to Pro for unlimited advanced AI Debugging Mentor sessions."
                ),
            },
        )

    repo = None
    insight = None
    if payload.repo_id:
        repo = _owned_repo(db, payload.repo_id, current_user.id)
        insight = ensure_repo_insight(db, repo)

    is_pro = usage.plan == "pro"
    analysis, ai_mode = analyze_debug_issue(
        error_message=payload.error_message.strip(),
        code_snippet=payload.code_snippet.strip(),
        language=payload.language.strip().lower(),
        repo=repo,
        insight=insight,
        deep_mode=is_pro,
    )

    session = DebugSession(
        user_id=current_user.id,
        repo_id=repo.id if repo else None,
        language=payload.language.strip().lower(),
        error_message=payload.error_message.strip(),
        code_snippet=payload.code_snippet.strip(),
        root_cause=analysis["root_cause"],
        explanation=analysis["explanation"],
        suggested_code=analysis.get("suggested_code", ""),
        prevention_tips=list(analysis.get("prevention_tips", [])),
        severity=analysis.get("severity", "medium"),
        ai_mode=ai_mode,
    )
    db.add(session)
    db.add(UsageEvent(user_id=current_user.id, event_type="debug_run"))
    db.commit()
    db.refresh(session)

    updated = get_user_usage(db, current_user.id)
    out = DebugSessionOut.model_validate(session)
    out.runs_used_today = updated.debug_runs_today
    out.daily_limit = updated.debug_runs_limit
    return out


@router.get("/debug/history", response_model=list[DebugSessionOut])
def debug_history(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[DebugSessionOut]:
    rows = db.scalars(
        select(DebugSession)
        .where(DebugSession.user_id == current_user.id)
        .order_by(DebugSession.created_at.desc())
        .limit(25)
    ).all()
    return [DebugSessionOut.model_validate(r) for r in rows]


# ── 4. Codebase Audit + PDF Export (Pro only) ────────────────────────────────

def _create_audit_from_insight(db: Session, repo: Repo, user_id: str) -> CodebaseAudit:
    insight = ensure_repo_insight(db, repo)
    snap = insight.audit_snapshot or {}
    findings = list(snap.get("findings") or [])
    metrics = dict(snap.get("metrics") or insight.file_metrics or {})
    overall = int(snap.get("overall_score", 76))
    security = int(snap.get("security_score", 78))
    quality = int(snap.get("quality_score", 75))
    perf = int(snap.get("performance_score", 78))
    maint = int(snap.get("maintainability_score", 76))
    debt = int(snap.get("tech_debt_score", 74))

    sev_counts = defaultdict(int)
    for f in findings:
        sev_counts[f.get("severity", "low")] += 1

    summary = (
        f"Audited {repo.title} ({', '.join(repo.languages) or 'source code'}) with an overall health score of {overall}/100. "
        f"Detected {len(findings)} findings: {sev_counts['critical']} critical, {sev_counts['high']} high, "
        f"{sev_counts['medium']} medium, and {sev_counts['low']} low severity."
    )

    audit = CodebaseAudit(
        repo_id=repo.id,
        user_id=user_id,
        overall_score=overall,
        security_score=security,
        quality_score=quality,
        performance_score=perf,
        maintainability_score=maint,
        tech_debt_score=debt,
        summary=summary,
        findings=findings,
        metrics=metrics,
        ai_mode="static_grounded",
    )
    db.add(audit)
    db.commit()
    db.refresh(audit)
    return audit


def _serialize_audit(audit: CodebaseAudit, repo_title: str) -> CodebaseAuditOut:
    return CodebaseAuditOut(
        id=audit.id,
        repo_id=audit.repo_id,
        repo_title=repo_title,
        overall_score=audit.overall_score,
        security_score=audit.security_score,
        quality_score=audit.quality_score,
        performance_score=audit.performance_score,
        maintainability_score=audit.maintainability_score,
        tech_debt_score=audit.tech_debt_score,
        summary=audit.summary,
        findings=[AuditFindingOut.model_validate(f) for f in (audit.findings or [])],
        metrics=dict(audit.metrics or {}),
        ai_mode=audit.ai_mode,
        created_at=audit.created_at,
    )


@router.get("/repos/{repo_id}/audit", response_model=CodebaseAuditOut)
def get_codebase_audit(
    repo_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CodebaseAuditOut:
    require_pro_plan(
        db,
        current_user.id,
        "codebase_audit",
        "Full Codebase Audits and PDF exports are Pro features. Upgrade to unlock.",
    )
    repo = _owned_repo(db, repo_id, current_user.id)
    audit = db.scalar(
        select(CodebaseAudit)
        .where(CodebaseAudit.repo_id == repo.id, CodebaseAudit.user_id == current_user.id)
        .order_by(CodebaseAudit.created_at.desc())
    )
    if not audit:
        audit = _create_audit_from_insight(db, repo, current_user.id)
    return _serialize_audit(audit, repo.title)


@router.post("/repos/{repo_id}/audit", response_model=CodebaseAuditOut)
def rerun_codebase_audit(
    repo_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CodebaseAuditOut:
    require_pro_plan(db, current_user.id, "codebase_audit", "Full Codebase Audits are a Pro feature.")
    repo = _owned_repo(db, repo_id, current_user.id)
    audit = _create_audit_from_insight(db, repo, current_user.id)
    return _serialize_audit(audit, repo.title)


@router.get("/repos/{repo_id}/audit/pdf")
def export_audit_pdf(
    repo_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    require_pro_plan(
        db,
        current_user.id,
        "pdf_export",
        "PDF Audit Report export is a Pro feature. Upgrade to download reports.",
    )
    repo = _owned_repo(db, repo_id, current_user.id)
    audit = db.scalar(
        select(CodebaseAudit)
        .where(CodebaseAudit.repo_id == repo.id, CodebaseAudit.user_id == current_user.id)
        .order_by(CodebaseAudit.created_at.desc())
    )
    if not audit:
        audit = _create_audit_from_insight(db, repo, current_user.id)

    pdf_bytes = generate_audit_pdf(
        repo_title=repo.title,
        source_url=repo.source_url,
        overall_score=audit.overall_score,
        security_score=audit.security_score,
        quality_score=audit.quality_score,
        performance_score=audit.performance_score,
        maintainability_score=audit.maintainability_score,
        tech_debt_score=audit.tech_debt_score,
        summary=audit.summary,
        findings=list(audit.findings or []),
        metrics=dict(audit.metrics or {}),
        ai_mode=audit.ai_mode,
    )
    safe_name = "".join(c if c.isalnum() or c in "-_" else "_" for c in repo.title)[:48] or "repolearn"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{safe_name}_audit_report.pdf"'},
    )


# ── 5. Personalized Learning Roadmap ─────────────────────────────────────────

def _create_roadmap(
    db: Session,
    repo: Repo,
    user_id: str,
    target_days: int,
    experience_level: str,
) -> LearningRoadmap:
    features = db.scalars(select(Feature).where(Feature.repo_id == repo.id).order_by(Feature.sort_order.asc())).all()
    feature_ids = [f.id for f in features]
    exercises_by_feature: dict[str, str] = {}
    if feature_ids:
        for ex in db.scalars(select(Exercise).where(Exercise.feature_id.in_(feature_ids), Exercise.verified.is_(True))).all():
            exercises_by_feature[ex.feature_id] = ex.id
    insight = ensure_repo_insight(db, repo)

    plan_data, ai_mode = generate_learning_roadmap(
        repo=repo,
        features=list(features),
        exercises_by_feature=exercises_by_feature,
        insight=insight,
        target_days=target_days,
        experience_level=experience_level,
    )

    roadmap = LearningRoadmap(
        repo_id=repo.id,
        user_id=user_id,
        target_days=target_days,
        experience_level=experience_level,
        title=plan_data["title"],
        summary=plan_data["summary"],
        ai_mode=ai_mode,
    )
    db.add(roadmap)
    db.flush()

    for idx, t in enumerate(plan_data["tasks"]):
        db.add(
            RoadmapTask(
                roadmap_id=roadmap.id,
                day_number=int(t["day_number"]),
                order_index=idx,
                title=t["title"],
                description=t["description"],
                task_type=t.get("task_type", "concept"),
                estimated_minutes=int(t.get("estimated_minutes", 30)),
                related_files=list(t.get("related_files") or []),
                linked_exercise_id=t.get("linked_exercise_id"),
            )
        )
    db.commit()
    db.refresh(roadmap)
    return roadmap


@router.get("/repos/{repo_id}/roadmap", response_model=LearningRoadmapOut)
def get_roadmap(
    repo_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> LearningRoadmapOut:
    repo = _owned_repo(db, repo_id, current_user.id)
    pro = _is_pro(db, current_user.id)
    roadmap = db.scalar(
        select(LearningRoadmap)
        .where(LearningRoadmap.repo_id == repo.id, LearningRoadmap.user_id == current_user.id)
        .order_by(LearningRoadmap.created_at.desc())
    )
    if not roadmap:
        roadmap = _create_roadmap(db, repo, current_user.id, target_days=7, experience_level="intermediate")
    return _serialize_roadmap(db, roadmap, repo.title, is_locked=not pro)


@router.post("/repos/{repo_id}/roadmap", response_model=LearningRoadmapOut)
def regenerate_roadmap(
    repo_id: str,
    payload: RoadmapGenerateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> LearningRoadmapOut:
    require_pro_plan(
        db,
        current_user.id,
        "full_roadmap",
        "Customizing and regenerating full Learning Roadmaps is a Pro feature.",
    )
    repo = _owned_repo(db, repo_id, current_user.id)
    roadmap = _create_roadmap(db, repo, current_user.id, payload.target_days, payload.experience_level)
    return _serialize_roadmap(db, roadmap, repo.title, is_locked=False)


@router.patch("/roadmap/tasks/{task_id}", response_model=RoadmapTaskOut)
def update_roadmap_task(
    task_id: str,
    payload: RoadmapTaskUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> RoadmapTaskOut:
    row = db.execute(
        select(RoadmapTask, LearningRoadmap)
        .join(LearningRoadmap, LearningRoadmap.id == RoadmapTask.roadmap_id)
        .where(RoadmapTask.id == task_id, LearningRoadmap.user_id == current_user.id)
    ).first()
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Roadmap task not found.")
    task, _roadmap = row
    if task.day_number > 1:
        require_pro_plan(
            db,
            current_user.id,
            "full_roadmap",
            "Full Learning Roadmap progress tracking is a Pro feature.",
        )
    task.completed = payload.completed
    task.completed_at = datetime.now(timezone.utc) if payload.completed else None
    db.commit()
    db.refresh(task)
    return RoadmapTaskOut.model_validate(task)


# ── 6. Project-to-Placement Mode (Pro only) ──────────────────────────────────

def _build_or_update_placement(
    db: Session,
    repo: Repo,
    user_id: str,
    target_role: str,
    regenerate: bool = False,
) -> PlacementPlanOut:
    readiness, breakdown, weak_areas = _compute_readiness(db, user_id, repo.id)
    plan = db.scalar(
        select(PlacementPlan).where(PlacementPlan.repo_id == repo.id, PlacementPlan.user_id == user_id)
    )
    if not plan or regenerate or plan.target_role != target_role:
        features = db.scalars(select(Feature).where(Feature.repo_id == repo.id).order_by(Feature.sort_order.asc())).all()
        insight = ensure_repo_insight(db, repo)
        generated, ai_mode = generate_placement_plan(
            repo=repo,
            features=list(features),
            insight=insight,
            target_role=target_role,
            weak_areas=weak_areas,
        )
        if plan:
            plan.target_role = target_role
            plan.readiness_score = readiness
            plan.elevator_pitch_60s = generated["elevator_pitch_60s"]
            plan.elevator_pitch_2m = generated["elevator_pitch_2m"]
            plan.resume_bullets = generated["resume_bullets"]
            plan.coding_challenges = generated["coding_challenges"]
            plan.interview_checklist = generated["interview_checklist"]
            plan.weak_areas = weak_areas
            plan.ai_mode = ai_mode
        else:
            plan = PlacementPlan(
                repo_id=repo.id,
                user_id=user_id,
                target_role=target_role,
                readiness_score=readiness,
                elevator_pitch_60s=generated["elevator_pitch_60s"],
                elevator_pitch_2m=generated["elevator_pitch_2m"],
                resume_bullets=generated["resume_bullets"],
                coding_challenges=generated["coding_challenges"],
                interview_checklist=generated["interview_checklist"],
                weak_areas=weak_areas,
                ai_mode=ai_mode,
            )
            db.add(plan)
    else:
        plan.readiness_score = readiness
        plan.weak_areas = weak_areas

    db.commit()
    db.refresh(plan)
    return PlacementPlanOut(
        id=plan.id,
        repo_id=repo.id,
        repo_title=repo.title,
        target_role=plan.target_role,
        readiness_score=plan.readiness_score,
        readiness_breakdown=breakdown,
        elevator_pitch_60s=plan.elevator_pitch_60s,
        elevator_pitch_2m=plan.elevator_pitch_2m,
        resume_bullets=list(plan.resume_bullets or []),
        coding_challenges=list(plan.coding_challenges or []),
        interview_checklist=list(plan.interview_checklist or []),
        weak_areas=list(plan.weak_areas or []),
        ai_mode=plan.ai_mode,
        updated_at=plan.updated_at,
    )


@router.get("/repos/{repo_id}/placement", response_model=PlacementPlanOut)
def get_placement_plan(
    repo_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PlacementPlanOut:
    require_pro_plan(
        db,
        current_user.id,
        "placement_mode",
        "Project-to-Placement Mode is a Pro feature. Upgrade to turn repositories into interview-ready stories, pitches, and readiness reports.",
    )
    repo = _owned_repo(db, repo_id, current_user.id)
    return _build_or_update_placement(db, repo, current_user.id, "Full-Stack Software Engineer", regenerate=False)


@router.post("/repos/{repo_id}/placement", response_model=PlacementPlanOut)
def generate_placement_endpoint(
    repo_id: str,
    payload: PlacementGenerateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PlacementPlanOut:
    require_pro_plan(
        db,
        current_user.id,
        "placement_mode",
        "Project-to-Placement Mode is a Pro feature.",
    )
    repo = _owned_repo(db, repo_id, current_user.id)
    return _build_or_update_placement(db, repo, current_user.id, payload.target_role.strip(), regenerate=True)


# ── 7. Developer Analytics ───────────────────────────────────────────────────

@router.get("/analytics/overview", response_model=AnalyticsOverviewOut)
def get_analytics_overview(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AnalyticsOverviewOut:
    pro = _is_pro(db, current_user.id)
    repos = db.scalars(select(Repo).where(Repo.owner_id == current_user.id)).all()
    repo_ids = [r.id for r in repos]
    repo_title_by_id = {r.id: r.title for r in repos}

    total_exercises = 0
    if repo_ids:
        feat_ids = [fid for (fid,) in db.execute(select(Feature.id).where(Feature.repo_id.in_(repo_ids))).all()]
        if feat_ids:
            total_exercises = int(
                db.scalar(select(func.count(Exercise.id)).where(Exercise.feature_id.in_(feat_ids), Exercise.verified.is_(True))) or 0
            )

    attempts = db.scalars(select(Attempt).where(Attempt.user_id == current_user.id)).all()
    completed_ex_ids = {a.exercise_id for a in attempts if a.status == "complete"}
    pass_rate = (
        round((sum(1 for a in attempts if a.status == "complete") / len(attempts)) * 100)
        if attempts
        else 0
    )

    debug_count = int(
        db.scalar(select(func.count(DebugSession.id)).where(DebugSession.user_id == current_user.id)) or 0
    )

    roadmaps = db.scalars(select(LearningRoadmap).where(LearningRoadmap.user_id == current_user.id)).all()
    rm_ids = [r.id for r in roadmaps]
    rm_tasks = db.scalars(select(RoadmapTask).where(RoadmapTask.roadmap_id.in_(rm_ids))).all() if rm_ids else []
    rm_completed = sum(1 for t in rm_tasks if t.completed)

    interviews = db.scalars(
        select(MockInterviewSession)
        .where(MockInterviewSession.user_id == current_user.id, MockInterviewSession.status == "completed")
        .order_by(MockInterviewSession.completed_at.asc())
    ).all()
    scores = [s.overall_score for s in interviews if s.overall_score is not None]
    avg_interview = round(sum(scores) / len(scores), 1) if scores else None
    latest_interview = round(scores[-1], 1) if scores else None

    if not pro:
        return AnalyticsOverviewOut(
            plan="free",
            is_locked=True,
            total_repos=len(repos),
            ready_repos=sum(1 for r in repos if r.status == "ready"),
            completed_exercises=len(completed_ex_ids),
            total_exercises=total_exercises,
            sandbox_attempts=len(attempts),
            sandbox_pass_rate=pass_rate,
            debug_sessions_count=debug_count,
            roadmap_tasks_completed=rm_completed,
            roadmap_tasks_total=len(rm_tasks),
            mock_interviews_completed=len(interviews),
            average_interview_score=None,
            latest_interview_score=None,
            overall_readiness_score=min(100, round(pass_rate * 0.4 + (len(completed_ex_ids) * 15))),
            recommendations=[
                "Upgrade to Pro to unlock interview score trends, topic mastery breakdowns, weak-area detection, and repo readiness reports."
            ],
        )

    # Full Pro analytics
    interview_history = [
        {
            "id": s.id,
            "repo_id": s.repo_id,
            "repo_title": repo_title_by_id.get(s.repo_id, "Repository"),
            "difficulty": s.difficulty,
            "score": s.overall_score,
            "date": (s.completed_at or s.created_at).strftime("%Y-%m-%d"),
        }
        for s in interviews[-12:]
    ]

    topic_scores: dict[str, list[float]] = defaultdict(list)
    if interviews:
        s_ids = [s.id for s in interviews]
        turns = db.scalars(select(MockInterviewTurn).where(MockInterviewTurn.session_id.in_(s_ids))).all()
        for t in turns:
            if t.score is not None:
                topic_scores[t.topic].append(float(t.score))

    topic_mastery = [
        {"topic": topic, "average_score": round(sum(vals) / len(vals), 1), "attempts": len(vals)}
        for topic, vals in sorted(topic_scores.items(), key=lambda kv: sum(kv[1]) / len(kv[1]), reverse=True)
    ]

    weak_areas = [
        {"topic": item["topic"], "score": item["average_score"], "action": "Practice in AI Mock Interviewer"}
        for item in topic_mastery
        if item["average_score"] < 70
    ][:5]

    repo_readiness = []
    readiness_values = []
    for r in [x for x in repos if x.status == "ready"][:10]:
        score, breakdown, _w = _compute_readiness(db, current_user.id, r.id)
        readiness_values.append(score)
        repo_readiness.append(
            {
                "repo_id": r.id,
                "repo_title": r.title,
                "readiness_score": score,
                "breakdown": breakdown,
            }
        )
    overall_readiness = round(sum(readiness_values) / len(readiness_values)) if readiness_values else 0

    recommendations: list[str] = []
    if not interviews:
        recommendations.append("Complete your first AI Mock Interview on a ready repository to unlock topic mastery tracking.")
    if weak_areas:
        recommendations.append(f"Focus your next session on '{weak_areas[0]['topic']}' (avg {weak_areas[0]['score']}/100).")
    if total_exercises > len(completed_ex_ids):
        recommendations.append(f"Finish the remaining {total_exercises - len(completed_ex_ids)} sandbox rebuild exercise(s) to boost readiness.")
    if rm_tasks and rm_completed < len(rm_tasks):
        recommendations.append(f"You have {len(rm_tasks) - rm_completed} roadmap task(s) left across your active learning plans.")
    if not recommendations:
        recommendations.append("Strong momentum! Try a Hard-difficulty Mock Interview or audit a new GitHub repository.")

    return AnalyticsOverviewOut(
        plan="pro",
        is_locked=False,
        total_repos=len(repos),
        ready_repos=sum(1 for r in repos if r.status == "ready"),
        completed_exercises=len(completed_ex_ids),
        total_exercises=total_exercises,
        sandbox_attempts=len(attempts),
        sandbox_pass_rate=pass_rate,
        debug_sessions_count=debug_count,
        roadmap_tasks_completed=rm_completed,
        roadmap_tasks_total=len(rm_tasks),
        mock_interviews_completed=len(interviews),
        average_interview_score=avg_interview,
        latest_interview_score=latest_interview,
        overall_readiness_score=overall_readiness,
        interview_history=interview_history,
        topic_mastery=topic_mastery,
        weak_areas=weak_areas,
        repo_readiness=repo_readiness,
        recommendations=recommendations,
    )
