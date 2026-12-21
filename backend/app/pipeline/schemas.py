from __future__ import annotations

import json
import re
from typing import Literal, TypeVar

from anthropic import Anthropic
from pydantic import BaseModel, Field, ValidationError

T = TypeVar("T", bound=BaseModel)


class DetectedFeatureSchema(BaseModel):
    feature_key: str = Field(min_length=2, max_length=100)
    title: str = Field(min_length=2, max_length=200)
    description: str = Field(min_length=5, max_length=1000)
    files: list[str] = Field(default_factory=list)
    functions: list[str] = Field(default_factory=list)


class RepoAnalysisSchema(BaseModel):
    summary: str = Field(min_length=10, max_length=3000)
    architecture: str = Field(min_length=3, max_length=1000)
    features: list[DetectedFeatureSchema] = Field(min_length=3, max_length=10)


class GeneratedQuestionSchema(BaseModel):
    feature_key: str | None = None
    type: Literal["conceptual", "trade-off", "debugging", "what-if"]
    difficulty: Literal["easy", "medium", "hard"]
    question: str = Field(min_length=10, max_length=1000)
    answer: str = Field(min_length=10, max_length=2500)
    source_file: str = Field(min_length=1, max_length=512)
    line_start: int | None = Field(default=None, ge=1)
    line_end: int | None = Field(default=None, ge=1)


class QuestionBatchSchema(BaseModel):
    questions: list[GeneratedQuestionSchema] = Field(min_length=1, max_length=20)


class QuestionValidationItemSchema(BaseModel):
    index: int = Field(ge=0)
    approved: bool
    validation_score: float = Field(ge=0.0, le=1.0)
    reason: str = ""


class QuestionValidationBatchSchema(BaseModel):
    results: list[QuestionValidationItemSchema]


class GeneratedStepSchema(BaseModel):
    order: int = Field(ge=1, le=10)
    title: str = Field(min_length=2, max_length=200)
    instructions: str = Field(min_length=5, max_length=2000)
    test_code: str = Field(min_length=10, max_length=15000)
    hints: list[str] = Field(min_length=3, max_length=3)


class GeneratedExerciseSchema(BaseModel):
    title: str = Field(min_length=2, max_length=200)
    language: Literal["python", "javascript"] = "python"
    scaffold_files: dict[str, str] = Field(min_length=1)
    reference_files: dict[str, str] = Field(min_length=1)
    steps: list[GeneratedStepSchema] = Field(min_length=3, max_length=5)


def extract_json_text(raw_text: str) -> str:
    """Strip optional markdown code fences and extract the JSON payload."""
    text = raw_text.strip()
    fence_match = re.search(r"```(?:json)?\s*([\s\S]*?)```", text, re.IGNORECASE)
    if fence_match:
        text = fence_match.group(1).strip()
    first_brace = text.find("{")
    last_brace = text.rfind("}")
    if first_brace != -1 and last_brace != -1 and last_brace > first_brace:
        return text[first_brace : last_brace + 1]
    return text


def parse_and_validate_json(raw_text: str, schema: type[T]) -> T:
    cleaned = extract_json_text(raw_text)
    data = json.loads(cleaned)
    return schema.model_validate(data)


def call_claude_json(
    client: Anthropic,
    model: str,
    system_prompt: str,
    user_prompt: str,
    schema: type[T],
    max_tokens: int = 4096,
) -> T:
    """
    Call Claude and validate strict JSON against a Pydantic v2 schema.
    Retries once if the returned payload is invalid JSON or fails schema validation.
    """
    messages: list[dict[str, str]] = [{"role": "user", "content": user_prompt}]
    last_error: Exception | None = None

    for attempt in range(2):
        response = client.messages.create(
            model=model,
            max_tokens=max_tokens,
            system=system_prompt,
            messages=messages,  # type: ignore[arg-type]
        )
        raw_text = "".join(
            block.text for block in response.content if getattr(block, "type", None) == "text"
        )
        try:
            return parse_and_validate_json(raw_text, schema)
        except (json.JSONDecodeError, ValidationError, ValueError) as exc:
            last_error = exc
            if attempt == 0:
                messages.append({"role": "assistant", "content": raw_text})
                messages.append(
                    {
                        "role": "user",
                        "content": (
                            "Your previous output was not valid JSON matching the required schema. "
                            f"Validation error: {exc}\n"
                            "Respond with ONLY a valid JSON object matching the schema, with no prose or markdown."
                        ),
                    }
                )

    raise ValueError(f"Claude failed to return valid {schema.__name__} JSON after retry: {last_error}")
