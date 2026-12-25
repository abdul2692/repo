from __future__ import annotations

import logging
from pathlib import Path

from sqlalchemy import select

import app.database as db_module
from app.config import get_settings
from app.models import Exercise, Feature, Question, Repo, RepoInsight, Step
from app.pipeline.analyzer import analyze_repository_with_claude
from app.pipeline.exercises import generate_exercise_for_feature
from app.pipeline.ingest import clone_github_repo, extract_zip_repo
from app.pipeline.parser import parse_repository
from app.pipeline.questions import generate_questions_for_feature
from app.pipeline.static_analysis import analyze_static_repository, ensure_repo_insight
from app.pipeline.validator import validate_questions_with_claude
from app.pipeline.verifier import verify_exercise_against_reference
from app.runner.factory import get_runner
from app.seed import populate_sample_repo

logger = logging.getLogger(__name__)

ANALYSIS_STEPS_CHECKLIST = [
    {"status": "cloning", "label": "Cloning repository"},
    {"status": "cloning_filter", "label": "Filtering dependencies and build files"},
    {"status": "parsing", "label": "Parsing functions and classes"},
    {"status": "analysing", "label": "Detecting features"},
    {"status": "generating", "label": "Generating questions and answers"},
    {"status": "validating", "label": "Validating questions"},
    {"status": "ready", "label": "Building exercises and verifying tests"},
]


def _update_repo_stage(repo_id: str, status: str, progress_step: str) -> None:
    with db_module.SessionLocal() as db:
        repo = db.scalar(select(Repo).where(Repo.id == repo_id))
        if not repo:
            return
        repo.status = status
        repo.progress_step = progress_step
        db.commit()


def run_analysis_pipeline(repo_id: str, zip_temp_path: str | None = None) -> None:
    """
    Execute the end-to-end repository analysis pipeline in a background task.
    Always cleans up temporary cloned/extracted files and uploaded zip files.
    """
    settings = get_settings()
    ingested = None

    try:
        with db_module.SessionLocal() as db:
            repo = db.scalar(select(Repo).where(Repo.id == repo_id))
            if not repo:
                return
            source_url = repo.source_url
            title = repo.title

        # Fallback mode when no AI key (Gemini or Anthropic) is set or demo sample requested
        if source_url == "demo:express-notes-api" or not settings.has_ai_key:
            _update_repo_stage(repo_id, "cloning", "Cloning repository")
            _update_repo_stage(repo_id, "parsing", "Parsing functions and classes")
            _update_repo_stage(repo_id, "analysing", "Detecting features")
            _update_repo_stage(repo_id, "generating", "Generating questions and answers")
            _update_repo_stage(repo_id, "validating", "Validating questions")
            with db_module.SessionLocal() as db:
                repo = db.scalar(select(Repo).where(Repo.id == repo_id))
                if repo:
                    override = None if source_url == "demo:express-notes-api" else title
                    populate_sample_repo(db, repo, title_override=override)
                    ensure_repo_insight(db, repo)
            return

        # 1. Ingest (clone or unzip)
        _update_repo_stage(repo_id, "cloning", "Cloning repository")
        if zip_temp_path:
            ingested = extract_zip_repo(
                Path(zip_temp_path),
                max_total_bytes=settings.max_repo_size_bytes,
                max_files=settings.max_repo_files,
                max_single_file_bytes=settings.max_single_file_bytes,
            )
        else:
            ingested = clone_github_repo(
                source_url,
                max_total_bytes=settings.max_repo_size_bytes,
                max_files=settings.max_repo_files,
                max_single_file_bytes=settings.max_single_file_bytes,
            )

        # 2. Parse & chunk + deterministic static analysis (real imports, routes, DB models, deps, audit)
        _update_repo_stage(repo_id, "parsing", "Parsing functions and classes")
        parsed = parse_repository(ingested.root, ingested.source_files)
        static_data = analyze_static_repository(ingested.root, ingested.source_files, parsed.languages)

        with db_module.SessionLocal() as db:
            existing_insight = db.scalar(select(RepoInsight).where(RepoInsight.repo_id == repo_id))
            if existing_insight:
                existing_insight.architecture_graph = static_data["architecture_graph"]
                existing_insight.file_metrics = static_data["file_metrics"]
                existing_insight.api_routes = static_data["api_routes"]
                existing_insight.db_entities = static_data["db_entities"]
                existing_insight.dependencies = static_data["dependencies"]
                existing_insight.audit_snapshot = static_data["audit_snapshot"]
                existing_insight.source_digest = static_data["source_digest"]
            else:
                db.add(RepoInsight(repo_id=repo_id, **static_data))
            db.commit()

        if settings.active_ai_provider == "gemini":
            client = {"provider": "gemini", "api_key": settings.gemini_api_key.strip()}
            primary_model = settings.gemini_model_primary
            validator_model = settings.gemini_model_validator
        else:
            from anthropic import Anthropic
            client = Anthropic(api_key=settings.anthropic_api_key.strip())
            primary_model = settings.anthropic_model_primary
            validator_model = settings.anthropic_model_validator

        # 3. Analyse summary, architecture & features
        _update_repo_stage(repo_id, "analysing", "Detecting features")
        analysis = analyze_repository_with_claude(client, primary_model, parsed)

        with db_module.SessionLocal() as db:
            repo = db.scalar(select(Repo).where(Repo.id == repo_id))
            if not repo:
                return
            repo.summary = analysis.summary
            repo.architecture = analysis.architecture
            repo.languages = parsed.languages
            repo.file_count = parsed.file_count
            db.flush()

            feature_map: dict[str, Feature] = {}
            for idx, feat in enumerate(analysis.features):
                db_feat = Feature(
                    repo_id=repo.id,
                    feature_key=feat.feature_key,
                    title=feat.title,
                    description=feat.description,
                    files_involved=feat.files,
                    sort_order=idx,
                )
                db.add(db_feat)
                db.flush()
                feature_map[feat.feature_key] = db_feat
            db.commit()

        # 4. Generate questions per feature
        _update_repo_stage(repo_id, "generating", "Generating questions and answers")
        all_generated_questions = []
        for feat in analysis.features:
            qs = generate_questions_for_feature(client, primary_model, feat, parsed.chunks)
            all_generated_questions.extend(qs)

        # 5. Validate questions using cheaper model
        _update_repo_stage(repo_id, "validating", "Validating questions")
        validated_questions = validate_questions_with_claude(
            client, validator_model, all_generated_questions, parsed.chunks
        )

        with db_module.SessionLocal() as db:
            for q, score, _approved in validated_questions:
                feat_row = feature_map.get(q.feature_key or "")
                db.add(
                    Question(
                        repo_id=repo_id,
                        feature_id=feat_row.id if feat_row else None,
                        type=q.type,
                        difficulty=q.difficulty,
                        question=q.question,
                        answer=q.answer,
                        source_file=q.source_file,
                        line_start=q.line_start,
                        line_end=q.line_end,
                        validation_score=score,
                    )
                )
            db.commit()

        # 6 & 7. Generate and verify exercises per feature (Python first)
        _update_repo_stage(repo_id, "validating", "Building exercises and verifying tests")
        preferred_lang = "python" if "Python" in parsed.languages else "javascript"
        runner = get_runner()

        for feat in analysis.features[:3]:
            try:
                generated_ex = generate_exercise_for_feature(
                    client,
                    primary_model,
                    feat,
                    parsed.chunks,
                    preferred_language=preferred_lang,
                )
                verified_ex = verify_exercise_against_reference(runner, generated_ex)
                if not verified_ex.verified:
                    continue

                feat_row = feature_map.get(feat.feature_key)
                if not feat_row:
                    continue

                with db_module.SessionLocal() as db:
                    db_ex = Exercise(
                        feature_id=feat_row.id,
                        title=generated_ex.title,
                        language=generated_ex.language,
                        scaffold_files=generated_ex.scaffold_files,
                        reference_files=generated_ex.reference_files,
                        verified=True,
                        pass_rate=verified_ex.pass_rate,
                    )
                    db.add(db_ex)
                    db.flush()

                    for step in verified_ex.kept_steps:
                        db.add(
                            Step(
                                exercise_id=db_ex.id,
                                order=step.order,
                                title=step.title,
                                instructions=step.instructions,
                                test_code=step.test_code,
                                hints=step.hints,
                            )
                        )
                    db.commit()
            except Exception as exc:
                logger.warning("Skipping exercise for feature %s: %s", feat.feature_key, exc)

        _update_repo_stage(repo_id, "ready", "Building exercises and verifying tests")

    except Exception as exc:
        logger.exception("Pipeline failed for repo %s", repo_id)
        with db_module.SessionLocal() as db:
            repo = db.scalar(select(Repo).where(Repo.id == repo_id))
            if repo:
                repo.status = "failed"
                repo.progress_step = "Analysis failed"
                repo.error_message = str(exc)[:1000]
                db.commit()
    finally:
        if ingested is not None:
            ingested.temp_dir.cleanup()
        if zip_temp_path:
            try:
                Path(zip_temp_path).unlink(missing_ok=True)
            except OSError:
                pass
