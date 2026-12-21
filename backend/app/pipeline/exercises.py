from __future__ import annotations

from anthropic import Anthropic

from app.pipeline.parser import CodeChunk
from app.pipeline.schemas import (
    DetectedFeatureSchema,
    GeneratedExerciseSchema,
    call_claude_json,
)

SYSTEM_PROMPT = """You create interactive coding exercises where a student rebuilds a repository feature step by step.
Prefer Python (with self-contained pytest tests). If the feature is purely JavaScript, use JavaScript with Node assert tests.
Return ONLY valid JSON matching:
{
  "title": "Build the <Feature>",
  "language": "python",
  "scaffold_files": {
    "solution.py": "# starter code with clear step TODO comments / stubbed functions"
  },
  "reference_files": {
    "solution.py": "# complete working implementation of the feature"
  },
  "steps": [
    {
      "order": 1,
      "title": "Short step title",
      "instructions": "What the student should implement in this step",
      "test_code": "import pytest\\nfrom solution import ...\\ndef test_step_1():\\n    ...",
      "hints": ["Subtle nudge", "More concrete clue", "Near-exact code hint"]
    }
  ]
}
Requirements:
- 3 to 5 ordered steps.
- Exactly 3 hints per step.
- Self-contained tests (no network, no external database, only stdlib + pytest for Python or node built-ins for JS).
- Every test MUST pass against reference_files."""


def generate_exercise_for_feature(
    client: Anthropic,
    model: str,
    feature: DetectedFeatureSchema,
    chunks: list[CodeChunk],
    preferred_language: str = "python",
) -> GeneratedExerciseSchema:
    relevant = [
        c for c in chunks
        if c.file_path in feature.files or c.symbol_name in feature.functions
    ]
    if not relevant:
        relevant = chunks[:5]
    relevant = relevant[:6]

    code_context = "\n\n".join(
        f"### {c.file_path}:{c.line_start}-{c.line_end}\n```{c.language}\n{c.code[:1800]}\n```"
        for c in relevant
    )
    prompt = (
        f"Feature: {feature.title}\n"
        f"Description: {feature.description}\n"
        f"Preferred language: {preferred_language}\n\n"
        f"Reference code from repo:\n{code_context}"
    )
    return call_claude_json(
        client=client,
        model=model,
        system_prompt=SYSTEM_PROMPT,
        user_prompt=prompt,
        schema=GeneratedExerciseSchema,
        max_tokens=4096,
    )
