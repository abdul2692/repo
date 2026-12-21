from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.pipeline.ingest import filter_repository_files
from app.pipeline.schemas import (
    GeneratedExerciseSchema,
    GeneratedStepSchema,
    RepoAnalysisSchema,
    call_claude_json,
)
from app.pipeline.verifier import verify_exercise_against_reference
from app.runner.subprocess_runner import SubprocessRunner


class _FakeMessagesAPI:
    def __init__(self, responses: list[str]) -> None:
        self._responses = list(responses)
        self.calls = 0

    def create(self, **_kwargs):
        text = self._responses[self.calls]
        self.calls += 1
        return SimpleNamespace(content=[SimpleNamespace(type="text", text=text)])


class _FakeAnthropicClient:
    def __init__(self, responses: list[str]) -> None:
        self.messages = _FakeMessagesAPI(responses)


def test_claude_json_validation_retries_once_on_invalid_json() -> None:
    valid_payload = json.dumps(
        {
            "summary": "A compact FastAPI service with JWT auth and notes CRUD.",
            "architecture": "request -> auth -> routes -> service -> db",
            "features": [
                {
                    "feature_key": "jwt-auth",
                    "title": "JWT Auth",
                    "description": "Verifies bearer tokens",
                    "files": ["app/auth.py"],
                    "functions": ["verify_token"],
                },
                {
                    "feature_key": "notes-crud",
                    "title": "Notes CRUD",
                    "description": "Creates and reads notes",
                    "files": ["app/notes.py"],
                    "functions": ["create_note"],
                },
                {
                    "feature_key": "search",
                    "title": "Note Search",
                    "description": "Searches notes by keyword",
                    "files": ["app/search.py"],
                    "functions": ["search_notes"],
                },
            ],
        }
    )
    client = _FakeAnthropicClient(["not valid json at all {{{", valid_payload])

    parsed = call_claude_json(
        client=client,  # type: ignore[arg-type]
        model="test-model",
        system_prompt="Return JSON",
        user_prompt="Analyze",
        schema=RepoAnalysisSchema,
    )
    assert client.messages.calls == 2
    assert len(parsed.features) == 3
    assert parsed.features[0].feature_key == "jwt-auth"


def test_claude_json_validation_fails_after_second_invalid_response() -> None:
    client = _FakeAnthropicClient(["{}", "{still broken"])
    with pytest.raises(ValueError, match="after retry"):
        call_claude_json(
            client=client,  # type: ignore[arg-type]
            model="test-model",
            system_prompt="Return JSON",
            user_prompt="Analyze",
            schema=RepoAnalysisSchema,
        )
    assert client.messages.calls == 2


def test_exercise_verifier_discards_failing_step_and_checks_80_percent_threshold() -> None:
    exercise = GeneratedExerciseSchema(
        title="Build add",
        language="python",
        scaffold_files={"calc.py": "def add(a, b):\n    pass\n"},
        reference_files={"calc.py": "def add(a, b):\n    return a + b\n"},
        steps=[
            GeneratedStepSchema(
                order=1,
                title="Positive numbers",
                instructions="Add positive numbers",
                test_code="from calc import add\ndef test_pos(): assert add(2, 3) == 5\n",
                hints=["h1", "h2", "h3"],
            ),
            GeneratedStepSchema(
                order=2,
                title="Zero",
                instructions="Add zero",
                test_code="from calc import add\ndef test_zero(): assert add(0, 5) == 5\n",
                hints=["h1", "h2", "h3"],
            ),
            GeneratedStepSchema(
                order=3,
                title="Negatives",
                instructions="Add negatives",
                test_code="from calc import add\ndef test_neg(): assert add(-2, 3) == 1\n",
                hints=["h1", "h2", "h3"],
            ),
            GeneratedStepSchema(
                order=4,
                title="Floats",
                instructions="Add floats",
                test_code="from calc import add\ndef test_float(): assert add(1.5, 2.5) == 4.0\n",
                hints=["h1", "h2", "h3"],
            ),
            GeneratedStepSchema(
                order=5,
                title="Broken reference test",
                instructions="This test is intentionally wrong",
                test_code="from calc import add\ndef test_broken(): assert add(1, 1) == 999\n",
                hints=["h1", "h2", "h3"],
            ),
        ],
    )

    verified = verify_exercise_against_reference(SubprocessRunner(timeout_seconds=10), exercise)
    assert verified.pass_rate == 80.0
    assert verified.verified is True
    assert len(verified.kept_steps) == 4


def test_repo_filter_skips_ignored_dirs_and_enforces_file_limit(tmp_path: Path) -> None:
    (tmp_path / "node_modules").mkdir()
    (tmp_path / "node_modules" / "dep.js").write_text("console.log(1)", encoding="utf-8")
    (tmp_path / "package-lock.json").write_text("{}", encoding="utf-8")
    (tmp_path / "app.py").write_text("def hello():\n    return 'hi'\n", encoding="utf-8")

    files, _ = filter_repository_files(tmp_path, max_files=300)
    names = [f.name for f in files]
    assert names == ["app.py"]

    # Exceeding max_files rejects repo
    for i in range(5):
        (tmp_path / f"f{i}.py").write_text("x = 1\n", encoding="utf-8")
    with pytest.raises(ValueError, match="300-file limit"):
        filter_repository_files(tmp_path, max_files=3)
