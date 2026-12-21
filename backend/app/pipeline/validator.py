from __future__ import annotations

from anthropic import Anthropic

from app.pipeline.parser import CodeChunk
from app.pipeline.schemas import (
    GeneratedQuestionSchema,
    QuestionValidationBatchSchema,
    call_claude_json,
)

SYSTEM_PROMPT = """You are a strict technical quality reviewer validating interview questions.
Reject any question that is:
1. Generic (could apply to any app without reading this code)
2. Not answerable from the provided code chunks
3. A duplicate of another question in the batch
4. Paired with a factually wrong or misleading answer

Return ONLY valid JSON:
{
  "results": [
    {
      "index": 0,
      "approved": true,
      "validation_score": 0.92,
      "reason": "Grounded in specific lines and accurate."
    }
  ]
}
Scores below 0.60 must have approved=false."""


def validate_questions_with_claude(
    client: Anthropic,
    validator_model: str,
    questions: list[GeneratedQuestionSchema],
    chunks: list[CodeChunk],
) -> list[tuple[GeneratedQuestionSchema, float, bool]]:
    if not questions:
        return []

    chunk_by_file: dict[str, list[CodeChunk]] = {}
    for chunk in chunks:
        chunk_by_file.setdefault(chunk.file_path, []).append(chunk)

    items_text = []
    for idx, q in enumerate(questions):
        file_chunks = chunk_by_file.get(q.source_file, [])[:2]
        snippet = "\n".join(
            f"{c.file_path}:{c.line_start}-{c.line_end}\n{c.code[:900]}" for c in file_chunks
        ) or "No direct file chunk found."
        items_text.append(
            f"[{idx}] Type={q.type} Difficulty={q.difficulty} Source={q.source_file}:{q.line_start}-{q.line_end}\n"
            f"Q: {q.question}\nA: {q.answer}\nCode:\n{snippet}"
        )

    batch = call_claude_json(
        client=client,
        model=validator_model,
        system_prompt=SYSTEM_PROMPT,
        user_prompt="Validate these questions:\n\n" + "\n---\n".join(items_text),
        schema=QuestionValidationBatchSchema,
        max_tokens=2500,
    )

    by_idx = {r.index: r for r in batch.results}
    validated: list[tuple[GeneratedQuestionSchema, float, bool]] = []
    for idx, q in enumerate(questions):
        res = by_idx.get(idx)
        if res is None:
            validated.append((q, 0.75, True))
        else:
            approved = bool(res.approved and res.validation_score >= 0.6)
            validated.append((q, float(res.validation_score), approved))
    return validated
