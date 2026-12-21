from __future__ import annotations

import shutil
import subprocess
import tempfile
from pathlib import Path

from app.runner.base import RunnerService, StepResult, StepSpec
from app.runner.subprocess_runner import _safe_write_files


class DockerRunner(RunnerService):
    """
    Runs student code inside a throwaway Docker container with --network none,
    read-only root filesystem, memory/CPU caps, and a hard timeout.
    """

    def __init__(
        self,
        image: str = "repolearn-sandbox:latest",
        timeout_seconds: int = 10,
        memory_limit: str = "256m",
        cpus: str = "0.5",
    ) -> None:
        self.image = image
        self.timeout_seconds = timeout_seconds
        self.memory_limit = memory_limit
        self.cpus = cpus

    def run_steps(
        self,
        language: str,
        files: dict[str, str],
        steps: list[StepSpec],
    ) -> list[StepResult]:
        docker_bin = shutil.which("docker")
        if not docker_bin:
            return [
                StepResult(
                    step_id=step.step_id,
                    order=step.order,
                    title=step.title,
                    passed=False,
                    output="",
                    error="RUNNER=docker is enabled, but the docker CLI is not installed.",
                )
                for step in sorted(steps, key=lambda s: s.order)
            ]

        lang = language.strip().lower()
        results: list[StepResult] = []
        for step in sorted(steps, key=lambda s: s.order):
            with tempfile.TemporaryDirectory(prefix="repolearn_docker_") as tmpdir:
                root = Path(tmpdir)
                try:
                    _safe_write_files(root, files)
                except ValueError as exc:
                    results.append(
                        StepResult(
                            step_id=step.step_id,
                            order=step.order,
                            title=step.title,
                            passed=False,
                            output="",
                            error=str(exc),
                        )
                    )
                    continue

                if lang in {"javascript", "js", "node", "typescript"}:
                    test_name = f"test_step_{step.order}.cjs"
                    inner_cmd = ["node", test_name]
                else:
                    test_name = f"test_step_{step.order}.py"
                    inner_cmd = ["python", "-m", "pytest", "-q", "--tb=short", test_name]

                (root / test_name).write_text(step.test_code, encoding="utf-8")

                docker_cmd = [
                    docker_bin,
                    "run",
                    "--rm",
                    "--network",
                    "none",
                    "--memory",
                    self.memory_limit,
                    "--cpus",
                    self.cpus,
                    "--pids-limit",
                    "64",
                    "--read-only",
                    "--tmpfs",
                    "/tmp:rw,noexec,nosuid,size=64m",
                    "-v",
                    f"{root.resolve()}:/workspace:ro",
                    "-w",
                    "/workspace",
                    self.image,
                    *inner_cmd,
                ]

                try:
                    proc = subprocess.run(
                        docker_cmd,
                        capture_output=True,
                        text=True,
                        timeout=self.timeout_seconds + 2,
                    )
                    stdout = (proc.stdout or "").strip()
                    stderr = (proc.stderr or "").strip()
                    combined = "\n".join(part for part in (stdout, stderr) if part).strip()
                    passed = proc.returncode == 0
                    results.append(
                        StepResult(
                            step_id=step.step_id,
                            order=step.order,
                            title=step.title,
                            passed=passed,
                            output=stdout[:4000],
                            error=None if passed else (combined[:4000] or f"Container exited with {proc.returncode}"),
                        )
                    )
                except subprocess.TimeoutExpired:
                    results.append(
                        StepResult(
                            step_id=step.step_id,
                            order=step.order,
                            title=step.title,
                            passed=False,
                            output="",
                            error=f"Execution timed out after {self.timeout_seconds} seconds.",
                        )
                    )
                except Exception as exc:
                    results.append(
                        StepResult(
                            step_id=step.step_id,
                            order=step.order,
                            title=step.title,
                            passed=False,
                            output="",
                            error=f"Docker runner error: {exc}",
                        )
                    )

        return results
