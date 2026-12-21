from __future__ import annotations

from anthropic import Anthropic

from app.pipeline.parser import CodeChunk
from app.pipeline.schemas import (
    DetectedFeatureSchema,
    GeneratedQuestionSchema,
    QuestionBatchSchema,
    call_claude_json,
)

SYSTEM_PROMPT = """You are a senior engineering interviewer creating repository-specific questions.
Return ONLY valid JSON matching:
{
  "questions": [
    {
      "feature_key": "matching-feature-key",
      "type": "conceptual|trade-off|debugging|what-if",
      "difficulty": "easy|medium|hard",
      "question": "Specific interview question grounded in the code shown",
      "answer": "Clear, accurate answer referencing the actual implementation",
      "source_file": "relative/path.py",
      "line_start": 10,
      "line_end": 28
    }
  ]
}
Every question MUST be directly answerable from the provided code chunks and cite the exact file and line numbers."""


def generate_questions_for_feature(
    client: Anthropic,
    model: str,
    feature: DetectedFeatureSchema,
    chunks: list[CodeChunk],
) -> list[GeneratedQuestionSchema]:
    relevant = [
        c for c in chunks
        if c.file_path in feature.files or c.symbol_name in feature.functions
    ]
    if not relevant:
        relevant = chunks[:6]
    relevant = relevant[:8]

    code_context = "\n\n".join(
        f"### {c.file_path}:{c.line_start}-{c.line_end} ({c.symbol_name})\n```{c.language}\n{c.code[:1600]}\n```"
        for c in relevant
    )
    prompt = (
        f"Feature: {feature.title} ({feature.feature_key})\n"
        f"Description: {feature.description}\n\n"
        f"Generate 2 to 4 distinct questions across types (conceptual, trade-off, debugging, what-if).\n\n"
        f"Code:\n{code_context}"
    )
    batch = call_claude_json(
        client=client,
        model=model,
        system_prompt=SYSTEM_PROMPT,
        user_prompt=prompt,
        schema=QuestionBatchSchema,
        max_tokens=2500,
    )
    for q in batch.questions:
        if not q.feature_key:
            q.feature_key = feature.feature_key
    return batch.questions
