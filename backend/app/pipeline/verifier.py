from __future__ import annotations

from dataclasses import dataclass

from app.pipeline.schemas import GeneratedExerciseSchema, GeneratedStepSchema
from app.runner.base import RunnerService, StepSpec


@dataclass
class VerifiedExercise:
    exercise: GeneratedExerciseSchema
    kept_steps: list[GeneratedStepSchema]
    verified: bool
    pass_rate: float


def verify_exercise_against_reference(
    runner: RunnerService,
    generated: GeneratedExerciseSchema,
) -> VerifiedExercise:
    """
    Run every generated step test against the ORIGINAL/reference files.
    Discard tests that fail on the original code.
    Publish the exercise (verified=True) only if >= 80% of its tests pass.
    """
    if not generated.steps:
        return VerifiedExercise(exercise=generated, kept_steps=[], verified=False, pass_rate=0.0)

    specs = [
        StepSpec(
            step_id=f"verify-{s.order}",
            order=s.order,
            title=s.title,
            test_code=s.test_code,
        )
        for s in sorted(generated.steps, key=lambda x: x.order)
    ]
    results = runner.run_steps(
        language=generated.language,
        files=generated.reference_files,
        steps=specs,
    )

    by_order = {r.order: r for r in results}
    kept_steps: list[GeneratedStepSchema] = []
    for step in sorted(generated.steps, key=lambda x: x.order):
        res = by_order.get(step.order)
        if res and res.passed:
            kept_steps.append(step)

    total = len(generated.steps)
    pass_rate = round((len(kept_steps) / total) * 100.0, 2) if total else 0.0
    verified = pass_rate >= 80.0 and len(kept_steps) > 0

    # Re-number kept steps sequentially 1..N
    renumbered: list[GeneratedStepSchema] = []
    for idx, step in enumerate(kept_steps, start=1):
        renumbered.append(step.model_copy(update={"order": idx}))

    return VerifiedExercise(
        exercise=generated,
        kept_steps=renumbered,
        verified=verified,
        pass_rate=pass_rate,
    )
