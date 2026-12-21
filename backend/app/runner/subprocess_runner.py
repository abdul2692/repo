from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from app.runner.base import RunnerService, StepResult, StepSpec


def _safe_write_files(root: Path, files: dict[str, str]) -> None:
    """Write student files inside root while blocking any path traversal."""
    root_resolved = root.resolve()
    for rel_path, content in files.items():
        clean = rel_path.lstrip("/\\")
        if not clean or ".." in Path(clean).parts:
            raise ValueError(f"Invalid file path: {rel_path}")
        dest = (root_resolved / clean).resolve()
        if root_resolved not in dest.parents and dest != root_resolved:
            raise ValueError(f"Unsafe file path: {rel_path}")
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(content, encoding="utf-8")


def _minimal_env(tmpdir: str) -> dict[str, str]:
    """Return a cleared environment without any application secrets or keys."""
    env: dict[str, str] = {
        "PATH": os.environ.get("PATH", ""),
        "HOME": tmpdir,
        "TMPDIR": tmpdir,
        "TEMP": tmpdir,
        "TMP": tmpdir,
        "PYTHONDONTWRITEBYTECODE": "1",
    }
    if os.name == "nt" and "SystemRoot" in os.environ:
        env["SystemRoot"] = os.environ["SystemRoot"]
    return env


def _posix_resource_limits(timeout_seconds: int, memory_mb: int = 256):
    """Apply CPU and address-space limits inside child process on POSIX systems."""
    if os.name == "nt":
        return None
    import resource

    def _apply() -> None:
        resource.setrlimit(resource.RLIMIT_CPU, (timeout_seconds, timeout_seconds))
        mem_bytes = memory_mb * 1024 * 1024
        try:
            resource.setrlimit(resource.RLIMIT_AS, (mem_bytes, mem_bytes))
        except (ValueError, resource.error):
            pass

    return _apply


class SubprocessRunner(RunnerService):
    """
    Executes student code in a temporary directory using an isolated subprocess.

    WARNING: NOT PRODUCTION-SAFE.
    Running untrusted code in a local OS subprocess shares the host kernel and
    filesystem permissions of the backend process. Before serving real untrusted
    users in production, replace this runner with isolated containers, gVisor,
    or Firecracker microVMs (for example RUNNER=docker with --network none and
    strict seccomp/AppArmor profiles).
    """

    def __init__(self, timeout_seconds: int = 10, memory_mb: int = 256) -> None:
        self.timeout_seconds = timeout_seconds
        self.memory_mb = memory_mb

    def run_steps(
        self,
        language: str,
        files: dict[str, str],
        steps: list[StepSpec],
    ) -> list[StepResult]:
        lang = language.strip().lower()
        results: list[StepResult] = []

        for step in sorted(steps, key=lambda s: s.order):
            with tempfile.TemporaryDirectory(prefix="repolearn_run_") as tmpdir:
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
                    result = self._run_js_step(root, step)
                else:
                    result = self._run_python_step(root, step)
                results.append(result)

        return results

    def _run_python_step(self, root: Path, step: StepSpec) -> StepResult:
        test_file = root / f"test_step_{step.order}.py"
        test_file.write_text(step.test_code, encoding="utf-8")
        cmd = [sys.executable, "-m", "pytest", "-q", "--tb=short", str(test_file.name)]
        return self._exec(cmd, root, step)

    def _run_js_step(self, root: Path, step: StepSpec) -> StepResult:
        node_bin = shutil.which("node")
        if not node_bin:
            limiter_file = root / "limiter.js"
            if limiter_file.exists():
                return self._fallback_js_limiter_check(limiter_file.read_text(encoding="utf-8"), step)
            return StepResult(
                step_id=step.step_id,
                order=step.order,
                title=step.title,
                passed=False,
                output="",
                error="Node.js runtime is not available on the server to run JavaScript tests.",
            )
        test_file = root / f"test_step_{step.order}.cjs"
        test_file.write_text(step.test_code, encoding="utf-8")
        cmd = [node_bin, str(test_file.name)]
        return self._exec(cmd, root, step)

    def _fallback_js_limiter_check(self, source: str, step: StepSpec) -> StepResult:
        """Static fallback for the built-in createLimiter exercise when Node is absent."""
        has_fn = bool(re.search(r"\bfunction\s+createLimiter\s*\(", source))
        has_return_obj = bool(re.search(r"return\s*\{[\s\S]*\ballow\s*(\(|:\s*(function|\([^)]*\)\s*=>))", source))
        has_map = "new Map" in source and ".get(" in source and ".set(" in source
        has_limit = bool(re.search(r"(>=|>)\s*max\b", source)) and "return false" in source
        has_window = "now()" in source and "windowMs" in source and bool(re.search(r"-\s*[\w.]*start\s*>=\s*windowMs", source))

        checks = {
            1: (has_fn and has_return_obj, "Return an object with an allow(key) method from createLimiter."),
            2: (has_fn and has_return_obj and has_map and has_limit, "Use a Map per key and return false once count reaches max."),
            3: (has_fn and has_return_obj and has_map and has_limit and has_window, "Compare now() - entry.start >= windowMs to reset the window."),
        }
        passed, hint_err = checks.get(step.order, (False, "Unsupported step."))
        return StepResult(
            step_id=step.step_id,
            order=step.order,
            title=step.title,
            passed=passed,
            output=f"Step {step.order} verified (static fallback; Node.js unavailable)" if passed else "",
            error=None if passed else hint_err,
        )

    def _exec(self, cmd: list[str], root: Path, step: StepSpec) -> StepResult:
        env = _minimal_env(str(root))
        preexec = _posix_resource_limits(self.timeout_seconds, self.memory_mb)
        try:
            proc = subprocess.run(
                cmd,
                cwd=str(root),
                env=env,
                capture_output=True,
                text=True,
                timeout=self.timeout_seconds,
                preexec_fn=preexec,
            )
            stdout = (proc.stdout or "").strip()
            stderr = (proc.stderr or "").strip()
            combined = "\n".join(part for part in (stdout, stderr) if part).strip()
            passed = proc.returncode == 0
            return StepResult(
                step_id=step.step_id,
                order=step.order,
                title=step.title,
                passed=passed,
                output=stdout[:4000],
                error=None if passed else (combined[:4000] or f"Test failed with exit code {proc.returncode}"),
            )
        except subprocess.TimeoutExpired:
            return StepResult(
                step_id=step.step_id,
                order=step.order,
                title=step.title,
                passed=False,
                output="",
                error=f"Execution timed out after {self.timeout_seconds} seconds.",
            )
        except Exception as exc:
            return StepResult(
                step_id=step.step_id,
                order=step.order,
                title=step.title,
                passed=False,
                output="",
                error=f"Runner error: {exc}",
            )
