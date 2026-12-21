from __future__ import annotations

import os
import shutil

import pytest

from app.runner.base import StepSpec
from app.runner.subprocess_runner import SubprocessRunner
from app.seed import RATE_LIMITER_REFERENCE, RATE_LIMITER_SCAFFOLD, RATE_LIMITER_STEPS


def test_subprocess_runner_executes_python_pytest_and_clears_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SECRET_APP_TOKEN", "do-not-leak-me")
    runner = SubprocessRunner(timeout_seconds=10)

    steps = [
        StepSpec(
            step_id="s1",
            order=1,
            title="Check add and clean env",
            test_code=(
                "import os\n"
                "from solution import add\n"
                "def test_add():\n"
                "    assert add(2, 3) == 5\n"
                "    assert 'SECRET_APP_TOKEN' not in os.environ\n"
            ),
        )
    ]
    results = runner.run_steps("python", {"solution.py": "def add(a, b):\n    return a + b\n"}, steps)
    assert len(results) == 1
    assert results[0].passed is True
    assert results[0].error is None


def test_subprocess_runner_enforces_timeout() -> None:
    runner = SubprocessRunner(timeout_seconds=1)
    steps = [
        StepSpec(
            step_id="s1",
            order=1,
            title="Timeout test",
            test_code="import time\ndef test_slow():\n    time.sleep(3)\n",
        )
    ]
    results = runner.run_steps("python", {"solution.py": "x = 1\n"}, steps)
    assert results[0].passed is False
    assert results[0].error is not None and "timed out" in results[0].error.lower()


def test_subprocess_runner_blocks_path_traversal() -> None:
    runner = SubprocessRunner(timeout_seconds=5)
    steps = [StepSpec(step_id="s1", order=1, title="Test", test_code="def test_ok(): assert True")]
    results = runner.run_steps("python", {"../evil.py": "print('nope')"}, steps)
    assert results[0].passed is False
    assert "Invalid file path" in (results[0].error or "")


@pytest.mark.skipif(shutil.which("node") is None, reason="Node.js not installed")
def test_subprocess_runner_rate_limiter_js_sample() -> None:
    runner = SubprocessRunner(timeout_seconds=10)
    specs = [
        StepSpec(
            step_id=f"step-{s['order']}",
            order=int(s["order"]),
            title=str(s["title"]),
            test_code=str(s["test_code"]),
        )
        for s in RATE_LIMITER_STEPS
    ]

    scaffold_results = runner.run_steps("javascript", {"limiter.js": RATE_LIMITER_SCAFFOLD}, specs)
    assert [r.passed for r in scaffold_results] == [False, False, False]

    ref_results = runner.run_steps("javascript", {"limiter.js": RATE_LIMITER_REFERENCE}, specs)
    assert [r.passed for r in ref_results] == [True, True, True]
