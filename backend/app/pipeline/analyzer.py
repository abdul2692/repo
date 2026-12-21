from __future__ import annotations

from anthropic import Anthropic

from app.pipeline.parser import CodeChunk, ParsedRepository
from app.pipeline.schemas import RepoAnalysisSchema, call_claude_json

SYSTEM_PROMPT = """You are a senior software architect analyzing a code repository for students.
Return ONLY valid JSON matching this schema:
{
  "summary": "2-4 clear sentences explaining what the app does and how layers interact.",
  "architecture": "Arrow-separated request/data flow, e.g. request -> middleware -> routes -> services -> db",
  "features": [
    {
      "feature_key": "kebab-case-key",
      "title": "Short feature name",
      "description": "Concise 1-sentence description",
      "files": ["relative/path.py"],
      "functions": ["function_or_class_name"]
    }
  ]
}
Detect between 3 and 10 meaningful features grounded strictly in the provided files and code chunks."""


def format_chunks_context(parsed: ParsedRepository, max_chunks: int = 45) -> str:
    file_list = "\n".join(f"- {p}" for p in parsed.file_paths[:120])
    selected = parsed.chunks[:max_chunks]
    chunk_blocks = [
        f"### {c.file_path}:{c.line_start}-{c.line_end} ({c.symbol_name})\n```{c.language}\n{c.code[:1500]}\n```"
        for c in selected
    ]
    return (
        f"Detected languages/frameworks: {', '.join(parsed.languages)}\n"
        f"Total source files: {parsed.file_count}\n\n"
        f"Files:\n{file_list}\n\n"
        f"Code chunks:\n" + "\n\n".join(chunk_blocks)
    )


def analyze_repository_with_claude(
    client: Anthropic,
    model: str,
    parsed: ParsedRepository,
) -> RepoAnalysisSchema:
    context = format_chunks_context(parsed)
    return call_claude_json(
        client=client,
        model=model,
        system_prompt=SYSTEM_PROMPT,
        user_prompt=f"Analyze this repository:\n\n{context}",
        schema=RepoAnalysisSchema,
        max_tokens=3000,
    )
