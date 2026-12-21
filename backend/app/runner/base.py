from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass(frozen=True)
class StepSpec:
    step_id: str
    order: int
    title: str
    test_code: str


@dataclass(frozen=True)
class StepResult:
    step_id: str
    order: int
    title: str
    passed: bool
    output: str
    error: str | None = None


class RunnerService(ABC):
    """Interface for isolated execution of student exercise code against step tests."""

    @abstractmethod
    def run_steps(
        self,
        language: str,
        files: dict[str, str],
        steps: list[StepSpec],
    ) -> list[StepResult]:
        """Execute student code against each step's test suite and return per-step results."""
        raise NotImplementedError
