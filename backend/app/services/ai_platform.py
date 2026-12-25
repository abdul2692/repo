"""Token-optimized AI services for mock interviews, debugging, audits, roadmaps, and placement prep."""
from __future__ import annotations

import logging
import re
from typing import Any, Literal

from pydantic import BaseModel, Field

from app.config import get_settings
from app.models import Feature, Question, Repo, RepoInsight
from app.pipeline.schemas import call_provider_json

logger = logging.getLogger(__name__)


# ── Pydantic schemas for structured Claude outputs ───────────────────────────

class _InterviewQItem(BaseModel):
    topic: str = Field(min_length=2, max_length=120)
    source_file: str | None = None
    question: str = Field(min_length=10, max_length=1000)
    model_answer: str = Field(min_length=10, max_length=2000)


class _InterviewPlanSchema(BaseModel):
    questions: list[_InterviewQItem] = Field(min_length=1, max_length=8)


class _AnswerEvalSchema(BaseModel):
    score: float = Field(ge=0.0, le=100.0)
    rubric: dict[str, int]
    feedback: str = Field(min_length=10, max_length=2000)
    follow_up_question: str | None = None
    model_answer: str = Field(min_length=10, max_length=2000)


class _DebugAnalysisSchema(BaseModel):
    root_cause: str = Field(min_length=10, max_length=1500)
    explanation: str = Field(min_length=10, max_length=3000)
    suggested_code: str = Field(default="", max_length=8000)
    prevention_tips: list[str] = Field(min_length=1, max_length=6)
    severity: Literal["critical", "high", "medium", "low"] = "medium"


class _RoadmapTaskItem(BaseModel):
    day_number: int = Field(ge=1, le=30)
    title: str = Field(min_length=3, max_length=200)
    description: str = Field(min_length=5, max_length=1000)
    task_type: Literal["concept", "code", "interview", "debug", "checkpoint"] = "concept"
    estimated_minutes: int = Field(default=30, ge=10, le=240)
    related_files: list[str] = Field(default_factory=list)


class _RoadmapSchema(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    summary: str = Field(min_length=10, max_length=1000)
    tasks: list[_RoadmapTaskItem] = Field(min_length=3, max_length=30)


class _PlacementSchema(BaseModel):
    elevator_pitch_60s: str = Field(min_length=20, max_length=1800)
    elevator_pitch_2m: str = Field(min_length=40, max_length=3200)
    resume_bullets: list[str] = Field(min_length=3, max_length=6)
    coding_challenges: list[dict] = Field(min_length=2, max_length=6)
    interview_checklist: list[dict] = Field(min_length=3, max_length=8)


def _get_llm_client() -> tuple[Any | None, str, str, str]:
    """Return (client_or_config, primary_model, validator_model, ai_mode_label)."""
    settings = get_settings()
    provider = settings.active_ai_provider
    if provider == "gemini":
        return (
            {"provider": "gemini", "api_key": settings.gemini_api_key.strip()},
            settings.gemini_model_primary,
            settings.gemini_model_validator,
            "gemini",
        )
    if provider == "anthropic":
        from anthropic import Anthropic
        return (
            Anthropic(api_key=settings.anthropic_api_key.strip()),
            settings.anthropic_model_primary,
            settings.anthropic_model_validator,
            "claude",
        )
    return None, "", "", "static_grounded"


def _compact_repo_context(repo: Repo, features: list[Feature], insight: RepoInsight | None) -> str:
    feat_lines = [
        f"- {f.title}: {f.description} [files: {', '.join((f.files_involved or [])[:3])}]"
        for f in features[:8]
    ]
    digest = insight.source_digest if insight and insight.source_digest else ""
    return (
        f"Repository: {repo.title}\n"
        f"Languages: {', '.join(repo.languages or [])}\n"
        f"Summary: {repo.summary or 'No summary yet.'}\n"
        f"Architecture: {repo.architecture or 'Not mapped yet.'}\n"
        f"Features:\n" + ("\n".join(feat_lines) or "- None detected") + "\n"
        f"{digest}"
    )[:3500]


# ── 1. AI Mock Interviewer ───────────────────────────────────────────────────

def generate_mock_interview_questions(
    repo: Repo,
    features: list[Feature],
    questions: list[Question],
    insight: RepoInsight | None,
    difficulty: str,
    focus: str,
    count: int,
) -> tuple[list[dict], str]:
    client, primary_model, _validator_model, ai_mode_label = _get_llm_client()
    if client:
        try:
            ctx = _compact_repo_context(repo, features, insight)
            res = call_provider_json(
                client=client,
                model=primary_model,
                system_prompt=(
                    "You are a senior engineering interviewer conducting a technical interview grounded in the candidate's actual repository. "
                    "Return ONLY valid JSON: {\"questions\": [{\"topic\": str, \"source_file\": str|null, \"question\": str, \"model_answer\": str}]}"
                ),
                user_prompt=(
                    f"Generate {count} {difficulty}-difficulty interview questions focusing on '{focus}' "
                    f"for this repository:\n\n{ctx}\n\n"
                    "Make questions specific to the real files, architecture flow, trade-offs, and failure modes."
                ),
                schema=_InterviewPlanSchema,
                max_tokens=2200,
            )
            return [q.model_dump() for q in res.questions[:count]], ai_mode_label
        except Exception as exc:
            logger.warning("%s interview generation failed, falling back to repo-grounded generator: %s", ai_mode_label, exc)

    # Repo-grounded deterministic fallback using real stored questions, features & architecture
    items: list[dict] = []
    filtered_qs = [
        q for q in questions
        if focus == "mixed"
        or (focus == "debugging" and q.type == "debugging")
        or (focus == "system_design" and q.type in {"trade-off", "what-if"})
        or (focus == "architecture" and q.type in {"conceptual", "trade-off"})
        or (focus == "features")
    ] or list(questions)

    for q in filtered_qs:
        if len(items) >= count:
            break
        items.append(
            {
                "topic": q.type.replace("-", " ").title(),
                "source_file": q.source_file,
                "question": q.question,
                "model_answer": q.answer,
            }
        )

    # Fill remaining slots from actual detected features & architecture
    for feat in features:
        if len(items) >= count:
            break
        primary_file = feat.files_involved[0] if feat.files_involved else None
        prompt = (
            f"Walk me through how '{feat.title}' works in {repo.title} "
            f"({feat.description}), and describe one bottleneck or failure mode under high traffic."
        )
        if difficulty == "hard":
            prompt += " How would you redesign it to scale horizontally with zero downtime?"
        items.append(
            {
                "topic": feat.title,
                "source_file": primary_file,
                "question": prompt,
                "model_answer": (
                    f"Trace the request through {repo.architecture or 'the application layers'} into "
                    f"{', '.join(feat.files_involved[:3]) or feat.title}. Cover input validation, error handling, "
                    "state management/persistence, concurrency concerns, and measurable observability metrics."
                ),
            }
        )

    while len(items) < count:
        idx = len(items) + 1
        items.append(
            {
                "topic": "System Design & Trade-offs",
                "source_file": None,
                "question": (
                    f"Looking at {repo.title}'s architecture ({repo.architecture or 'end-to-end flow'}), "
                    f"what production risk (#{idx}) would you prioritize fixing first and why?"
                ),
                "model_answer": (
                    "Identify a single concrete failure mode (shared state, missing retries/timeouts, auth hardening, "
                    "or database indexing), explain how it manifests in production, and compare two fixes with trade-offs."
                ),
            }
        )

    return items[:count], "static_grounded"


def evaluate_mock_answer(
    repo: Repo,
    question: str,
    model_answer: str,
    user_answer: str,
    topic: str,
    difficulty: str,
    is_follow_up: bool = False,
) -> tuple[dict, str]:
    client, _primary_model, validator_model, ai_mode_label = _get_llm_client()
    if client:
        try:
            res = call_provider_json(
                client=client,
                model=validator_model,  # cheaper/faster model for evaluation
                system_prompt=(
                    "You are an expert technical interviewer grading a candidate's repository-specific answer. "
                    "Return ONLY valid JSON: {\"score\": 0-100, \"rubric\": {\"technical_accuracy\": 0-100, "
                    "\"code_grounding\": 0-100, \"tradeoffs\": 0-100, \"clarity\": 0-100}, "
                    "\"feedback\": str, \"follow_up_question\": str|null, \"model_answer\": str}."
                ),
                user_prompt=(
                    f"Repository: {repo.title} | Topic: {topic} | Difficulty: {difficulty}\n"
                    f"Question: {question}\n"
                    f"Reference answer: {model_answer}\n"
                    f"Candidate answer: {user_answer}\n"
                    f"Already a follow-up turn: {is_follow_up}\n"
                    "Score fairly and specifically. Only provide follow_up_question when is_follow_up is false."
                ),
                schema=_AnswerEvalSchema,
                max_tokens=900,
            )
            data = res.model_dump()
            if is_follow_up:
                data["follow_up_question"] = None
            return data, ai_mode_label
        except Exception as exc:
            logger.warning("%s answer eval failed, using grounded rubric evaluator: %s", ai_mode_label, exc)

    # Honest lexical & concept-coverage rubric fallback (not random!)
    stop = {"the", "and", "for", "that", "this", "with", "from", "have", "your", "into", "would", "could", "should", "when", "what", "which", "about", "there", "their", "them"}
    ref_tokens = {t for t in re.findall(r"[a-zA-Z0-9_]{4,}", model_answer.lower()) if t not in stop}
    ans_tokens = {t for t in re.findall(r"[a-zA-Z0-9_]{4,}", user_answer.lower()) if t not in stop}
    word_count = len(user_answer.split())

    overlap = len(ref_tokens & ans_tokens) / max(1, len(ref_tokens))
    depth_score = min(1.0, word_count / 45.0)
    tradeoff_hits = sum(
        1 for kw in ("tradeoff", "trade-off", "scale", "latency", "memory", "redis", "index", "atomic", "race", "cache", "error", "timeout", "security", "cost")
        if kw in user_answer.lower()
    )
    accuracy = round(min(96, max(28, 35 + overlap * 55 + depth_score * 15)))
    grounding = round(min(95, max(25, 30 + overlap * 60)))
    tradeoffs = round(min(95, max(25, 32 + tradeoff_hits * 16 + depth_score * 12)))
    clarity = round(min(95, max(30, 40 + depth_score * 40 + (12 if word_count >= 25 else 0))))
    score = round(accuracy * 0.35 + grounding * 0.25 + tradeoffs * 0.20 + clarity * 0.20, 1)

    missing_concepts = sorted(ref_tokens - ans_tokens)[:4]
    feedback_parts = [f"Evaluated {word_count} words on {topic} ({difficulty})."]
    if overlap >= 0.4:
        feedback_parts.append("Good coverage of the key repository concepts.")
    else:
        feedback_parts.append("Try connecting your explanation more tightly to the specific files and mechanisms in this repo.")
    if missing_concepts:
        feedback_parts.append(f"Consider explicitly addressing: {', '.join(missing_concepts)}.")
    if tradeoff_hits == 0:
        feedback_parts.append("Adding scaling, failure-mode, or latency trade-offs will noticeably strengthen your interview answer.")

    follow_up = None
    if not is_follow_up:
        follow_up = (
            f"Follow-up on {topic}: If traffic spiked 10x tomorrow, which exact failure mode would hit {repo.title} first "
            "and how would you monitor and mitigate it?"
        )

    return (
        {
            "score": score,
            "rubric": {
                "technical_accuracy": accuracy,
                "code_grounding": grounding,
                "tradeoffs": tradeoffs,
                "clarity": clarity,
            },
            "feedback": " ".join(feedback_parts),
            "follow_up_question": follow_up,
            "model_answer": model_answer,
        },
        "static_grounded",
    )


# ── 2. AI Debugging Mentor ───────────────────────────────────────────────────

_DEBUG_PATTERNS = [
    (
        re.compile(r"TypeError:.*(?:undefined|null)", re.IGNORECASE),
        "high",
        "Null or undefined property access at runtime.",
        "JavaScript tried to read a property or invoke a method on `undefined` or `null` before the value was initialized or checked.",
        "Use optional chaining (`?.`), default values (`??`), and validate incoming API/props payloads before dereferencing.",
        ["Validate required inputs at function/route boundaries.", "Use TypeScript strictNullChecks.", "Guard async loading states before reading nested fields."],
    ),
    (
        re.compile(r"CORS|Access-Control-Allow-Origin", re.IGNORECASE),
        "medium",
        "Cross-origin request blocked by browser CORS policy.",
        "The backend response did not include the requesting origin in `Access-Control-Allow-Origin` or rejected a preflight OPTIONS request.",
        "Ensure CORSMiddleware allows your frontend origin explicitly (without mixing wildcard `*` and `allow_credentials=True`).",
        ["Proxy `/api` on the same origin in production where possible.", "Include `OPTIONS` and custom headers like `Authorization`.", "Verify trailing slashes don't differ between origin configs."],
    ),
    (
        re.compile(r"\b404\b|Not Found", re.IGNORECASE),
        "medium",
        "Endpoint or client-side route mismatch (HTTP 404).",
        "Either a SPA route hit the server without an `index.html` fallback rewrite, or the API base URL/prefix doesn't match the backend router.",
        "Confirm `/api` prefix consistency between `VITE_API_BASE_URL` and FastAPI routers, and configure SPA fallback rewrites to `/index.html`.",
        ["Verify `/api/health` responds 200 after deployment.", "Avoid empty string `VITE_API_BASE_URL=''` when using nullish coalescing.", "Add integration tests for core routes."],
    ),
    (
        re.compile(r"ModuleNotFoundError|Cannot find module|ImportError", re.IGNORECASE),
        "high",
        "Missing dependency or broken module import path.",
        "The runtime cannot locate an installed package or relative file path matching the import specifier.",
        "Install missing packages (`pip install -r requirements.txt` or `npm install`), verify exact casing of paths (Linux is case-sensitive!), and check virtual environment activation.",
        ["Pin dependencies in lockfiles.", "Run builds in clean CI environments to catch missing imports.", "Match exact file casing for Linux deployments."],
    ),
    (
        re.compile(r"KeyError|AttributeError|NameError", re.IGNORECASE),
        "medium",
        "Missing dictionary key, object attribute, or undefined symbol in Python.",
        "Code referenced a key, attribute, or variable name that was not present on the object or in scope on this execution path.",
        "Use `dict.get(key, default)` for optional keys, verify attribute initialization in `__init__`, and check variable names/imports.",
        ["Validate external JSON with Pydantic models.", "Add type annotations and run mypy/ruff.", "Write unit tests for missing/empty field cases."],
    ),
    (
        re.compile(r"SyntaxError|IndentationError|Unexpected token", re.IGNORECASE),
        "high",
        "Language syntax or parsing error preventing execution.",
        "The parser encountered malformed syntax (unclosed bracket/quote, invalid token, or inconsistent indentation) before running the code.",
        "Inspect the exact reported line AND the line immediately above it for unclosed parentheses, quotes, commas, or mixed tabs/spaces.",
        ["Enable format-on-save (Prettier / Ruff).", "Use ESLint/TSC checks before committing.", "Keep functions small and clearly indented."],
    ),
]


def analyze_debug_issue(
    error_message: str,
    code_snippet: str,
    language: str,
    repo: Repo | None,
    insight: RepoInsight | None,
    deep_mode: bool = True,
) -> tuple[dict, str]:
    client, primary_model, validator_model, ai_mode_label = _get_llm_client()
    if client:
        try:
            repo_ctx = ""
            if repo:
                repo_ctx = f"\nRepository context ({repo.title}): {repo.summary or ''} | Arch: {repo.architecture or ''}"
                if insight and insight.source_digest:
                    repo_ctx += f"\n{insight.source_digest[:800]}"
            model = primary_model if deep_mode else validator_model
            res = call_provider_json(
                client=client,
                model=model,
                system_prompt=(
                    "You are a senior debugging mentor. Diagnose the error, identify the root cause, explain clearly, "
                    "suggest corrected code, and list prevention tips. Return ONLY valid JSON: "
                    "{\"root_cause\": str, \"explanation\": str, \"suggested_code\": str, "
                    "\"prevention_tips\": [str], \"severity\": \"critical\"|\"high\"|\"medium\"|\"low\"}."
                ),
                user_prompt=(
                    f"Language: {language}\n"
                    f"Error / traceback:\n{error_message[:3500]}\n\n"
                    f"Code snippet:\n```{language}\n{code_snippet[:6000]}\n```"
                    f"{repo_ctx}"
                ),
                schema=_DebugAnalysisSchema,
                max_tokens=1800 if deep_mode else 900,
            )
            return res.model_dump(), ai_mode_label
        except Exception as exc:
            logger.warning("%s debug analysis failed, using diagnostic fallback: %s", ai_mode_label, exc)

    # Pattern-grounded diagnostic fallback
    for regex, severity, root_cause, explanation, fix_hint, tips in _DEBUG_PATTERNS:
        if regex.search(error_message) or regex.search(code_snippet):
            suggested = (
                f"// Diagnostic fix guideline ({language})\n"
                f"// {fix_hint}\n"
                + (f"// Review snippet around the failing line:\n{code_snippet[:1000]}" if code_snippet else "")
            )
            if repo:
                explanation += f" In the context of {repo.title}, double-check interactions across: {repo.architecture or 'your request layers'}."
            return (
                {
                    "root_cause": root_cause,
                    "explanation": f"{explanation}\n\nRecommended fix: {fix_hint}",
                    "suggested_code": suggested,
                    "prevention_tips": tips,
                    "severity": severity,
                },
                "static_grounded",
            )

    return (
        {
            "root_cause": "Runtime or logic failure identified from the submitted error trace.",
            "explanation": (
                f"Start by isolating the first frame in your stack trace that belongs to your own code ({language}). "
                "Verify assumptions about input types, null/empty values, async resolution, and environment configuration. "
                "Add `ANTHROPIC_API_KEY` on the server to enable deep line-by-line Claude code patches."
            ),
            "suggested_code": (
                f"// Guard inputs & surface actionable context ({language})\n"
                + (code_snippet[:800] if code_snippet else "// Paste the failing function here for targeted remediation.")
            ),
            "prevention_tips": [
                "Reproduce the error with a minimal failing unit test.",
                "Validate external inputs and environment variables at startup.",
                "Inspect full stack traces rather than swallowing exceptions.",
            ],
            "severity": "medium",
        },
        "static_grounded",
    )


# ── 3. Personalized Learning Roadmap ─────────────────────────────────────────

def generate_learning_roadmap(
    repo: Repo,
    features: list[Feature],
    exercises_by_feature: dict[str, str],
    insight: RepoInsight | None,
    target_days: int,
    experience_level: str,
) -> tuple[dict, str]:
    client, primary_model, _, ai_mode_label = _get_llm_client()
    if client:
        try:
            ctx = _compact_repo_context(repo, features, insight)
            res = call_provider_json(
                client=client,
                model=primary_model,
                system_prompt=(
                    "You are an engineering mentor creating a day-by-day repository mastery roadmap. "
                    "Return ONLY valid JSON: {\"title\": str, \"summary\": str, \"tasks\": ["
                    "{\"day_number\": int, \"title\": str, \"description\": str, "
                    "\"task_type\": \"concept\"|\"code\"|\"interview\"|\"debug\"|\"checkpoint\", "
                    "\"estimated_minutes\": int, \"related_files\": [str]}]}."
                ),
                user_prompt=(
                    f"Create a {target_days}-day {experience_level}-level learning roadmap for this repo:\n\n{ctx}\n"
                    "Include hands-on coding tasks, architecture exploration, interview practice, debugging drills, and checkpoints."
                ),
                schema=_RoadmapSchema,
                max_tokens=2600,
            )
            data = res.model_dump()
            # Attach real linked exercise IDs where files/titles match
            for t in data["tasks"]:
                for feat in features:
                    if feat.id in exercises_by_feature and (
                        feat.title.lower() in t["title"].lower()
                        or any(f in (t.get("related_files") or []) for f in (feat.files_involved or []))
                    ):
                        t["linked_exercise_id"] = exercises_by_feature[feat.id]
                        break
            return data, ai_mode_label
        except Exception as exc:
            logger.warning("%s roadmap generation failed, using grounded plan: %s", ai_mode_label, exc)

    tasks: list[dict] = []
    # Day 1: Architecture orientation
    tasks.append(
        {
            "day_number": 1,
            "title": f"Map {repo.title}'s request & data flow",
            "description": f"Trace the architecture ({repo.architecture or 'entry -> layers -> storage'}) in the Interactive Architecture Map and list core responsibilities.",
            "task_type": "concept",
            "estimated_minutes": 30,
            "related_files": [f.files_involved[0] for f in features[:2] if f.files_involved],
            "linked_exercise_id": None,
        }
    )
    tasks.append(
        {
            "day_number": 1,
            "title": "Run a baseline Codebase Audit",
            "description": "Review security, performance, and maintainability findings and note the top 3 improvements you would make in production.",
            "task_type": "checkpoint",
            "estimated_minutes": 25,
            "related_files": [],
            "linked_exercise_id": None,
        }
    )

    # Spread detected features cleanly across remaining days
    for idx, feat in enumerate(features):
        day = min(target_days, 2 + (idx * max(1, target_days - 2)) // max(1, len(features)))
        tasks.append(
            {
                "day_number": day,
                "title": f"Deep-dive: {feat.title}",
                "description": f"Read {', '.join((feat.files_involved or [])[:3]) or 'the module files'} and explain how it implements: {feat.description}",
                "task_type": "concept",
                "estimated_minutes": 35,
                "related_files": list(feat.files_involved or [])[:3],
                "linked_exercise_id": exercises_by_feature.get(feat.id),
            }
        )
        if feat.id in exercises_by_feature:
            tasks.append(
                {
                    "day_number": min(target_days, day + (1 if target_days >= 5 else 0)),
                    "title": f"Rebuild exercise: {feat.title}",
                    "description": "Complete all automated test steps in the Monaco Sandbox without peeking at the reference solution.",
                    "task_type": "code",
                    "estimated_minutes": 45,
                    "related_files": list(feat.files_involved or [])[:2],
                    "linked_exercise_id": exercises_by_feature[feat.id],
                }
            )

    # Debugging & Mock Interview closing days
    tasks.append(
        {
            "day_number": max(2, target_days - 1),
            "title": "Practice debugging failure scenarios",
            "description": "Use the AI Debugging Mentor to analyze a real edge case or exception from this repo's core flow and write a defensive fix.",
            "task_type": "debug",
            "estimated_minutes": 30,
            "related_files": [f.files_involved[0] for f in features[-1:] if f.files_involved],
            "linked_exercise_id": None,
        }
    )
    tasks.append(
        {
            "day_number": target_days,
            "title": "Complete a full AI Mock Interview",
            "description": f"Run a {experience_level}-to-hard mock interview on {repo.title}, target >= 75/100, and finalize your Project-to-Placement pitch.",
            "task_type": "interview",
            "estimated_minutes": 45,
            "related_files": [],
            "linked_exercise_id": None,
        }
    )

    return (
        {
            "title": f"{target_days}-Day Mastery Roadmap: {repo.title}",
            "summary": (
                f"A structured {experience_level} study plan built directly from {repo.title}'s "
                f"{len(features)} detected features, architecture layers, and sandbox exercises."
            ),
            "tasks": tasks,
        },
        "static_grounded",
    )


# ── 4. Project-to-Placement Mode ─────────────────────────────────────────────

def generate_placement_plan(
    repo: Repo,
    features: list[Feature],
    insight: RepoInsight | None,
    target_role: str,
    weak_areas: list[str],
) -> tuple[dict, str]:
    client, primary_model, _, ai_mode_label = _get_llm_client()
    if client:
        try:
            ctx = _compact_repo_context(repo, features, insight)
            res = call_provider_json(
                client=client,
                model=primary_model,
                system_prompt=(
                    "You are a career coach and staff engineer turning a student's real repository into placement-ready material. "
                    "Return ONLY valid JSON: {\"elevator_pitch_60s\": str, \"elevator_pitch_2m\": str, "
                    "\"resume_bullets\": [str], \"coding_challenges\": [{\"title\": str, \"difficulty\": str, \"prompt\": str, \"skills\": [str]}], "
                    "\"interview_checklist\": [{\"item\": str, \"category\": str, \"priority\": \"high\"|\"medium\"}]}."
                ),
                user_prompt=(
                    f"Target role: {target_role}\nWeak areas to address: {', '.join(weak_areas) or 'none recorded yet'}\n\n"
                    f"Repository:\n{ctx}\n"
                    "Generate crisp STAR-style resume bullets grounded strictly in the repo's actual stack and features (no fabricated user metrics!)."
                ),
                schema=_PlacementSchema,
                max_tokens=2200,
            )
            return res.model_dump(), ai_mode_label
        except Exception as exc:
            logger.warning("%s placement generation failed, using repo-grounded plan: %s", ai_mode_label, exc)

    stack = ", ".join(repo.languages or ["modern web technologies"])
    feat_titles = [f.title for f in features[:4]] or ["core application modules"]
    bullets = [
        f"Engineered {repo.title} using {stack}, implementing {len(features)} core modules including {', '.join(feat_titles[:3])}.",
        f"Structured the system around a clear layered flow ({repo.architecture or 'API -> services -> persistence'}) across {repo.file_count or 'multiple'} source files for maintainability.",
    ]
    for feat in features[:3]:
        bullets.append(
            f"Built {feat.title} ({', '.join((feat.files_involved or [])[:2]) or 'core layer'}): {feat.description}"
        )

    challenges = [
        {
            "title": f"Extend {feat.title} for concurrency & edge cases",
            "difficulty": "medium" if idx == 0 else "hard",
            "prompt": f"Using {', '.join((feat.files_involved or [])[:2]) or feat.title}, design and implement validation, error handling, and unit tests for concurrent requests.",
            "skills": list(repo.languages[:2]) + ["System Design"],
        }
        for idx, feat in enumerate(features[:3])
    ] or [
        {
            "title": f"Refactor core request path in {repo.title}",
            "difficulty": "medium",
            "prompt": "Add structured error handling, request logging, and automated tests to the primary API flow.",
            "skills": list(repo.languages[:2]) or ["Backend"],
        }
    ]

    checklist = [
        {"item": f"Explain the end-to-end architecture ({repo.architecture or 'layered flow'}) in under 90 seconds", "category": "Architecture", "priority": "high"},
        {"item": "Justify 2 major trade-offs made in this codebase vs alternatives", "category": "Trade-offs", "priority": "high"},
        {"item": "Walk through authentication, authorization, and secret handling", "category": "Security", "priority": "high"},
        {"item": "Describe how you would scale the top bottleneck to 10x traffic", "category": "Scalability", "priority": "medium"},
        {"item": "Complete all sandbox rebuild exercises with passing tests", "category": "Implementation", "priority": "medium"},
        {"item": "Score 75+ on a Hard repository-specific AI Mock Interview", "category": "Interview Readiness", "priority": "high"},
    ]

    pitch_60 = (
        f"I built {repo.title} using {stack} to solve a practical engineering workflow with "
        f"{', '.join(feat_titles[:3])}. The architecture follows {repo.architecture or 'a clean layered design'}. "
        f"I can walk you through the hardest trade-off I handled and how I would scale it for {target_role} production traffic."
    )
    pitch_2m = (
        f"{pitch_60} Diving deeper, I separated responsibilities across dedicated modules "
        f"({', '.join(f.files_involved[0] for f in features[:3] if f.files_involved) or 'core services and routes'}), "
        "which simplified debugging, testing, and future feature additions. In my next iteration, I am focusing on "
        + (f"strengthening {', '.join(weak_areas[:2])}, " if weak_areas else "automated integration testing and horizontal scaling, ")
        + "observability, and strict production security hardening."
    )

    return (
        {
            "elevator_pitch_60s": pitch_60,
            "elevator_pitch_2m": pitch_2m,
            "resume_bullets": bullets[:6],
            "coding_challenges": challenges,
            "interview_checklist": checklist,
        },
        "static_grounded",
    )
