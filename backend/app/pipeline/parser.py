from __future__ import annotations

import ast
import json
import re
from dataclasses import dataclass
from pathlib import Path

PYTHON_EXTS = {".py"}
JS_TS_EXTS = {".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs"}

JS_DECL_RE = re.compile(
    r"^(?:export\s+(?:default\s+)?)?(?:async\s+)?(?:function\s+([A-Za-z_$][\w$]*)|class\s+([A-Za-z_$][\w$]*)|(?:const|let|var)\s+([A-Za-z_$][\w$]*)\s*=\s*(?:async\s*)?(?:\([^)]*\)|[A-Za-z_$][\w$]*)\s*=>)"
)


@dataclass
class CodeChunk:
    file_path: str
    symbol_name: str
    language: str
    line_start: int
    line_end: int
    code: str


@dataclass
class ParsedRepository:
    languages: list[str]
    file_count: int
    chunks: list[CodeChunk]
    file_paths: list[str]


def detect_languages_and_frameworks(root: Path, files: list[Path]) -> list[str]:
    detected: list[str] = []
    exts = {p.suffix.lower() for p in files}

    if exts & PYTHON_EXTS:
        detected.append("Python")
    if ".ts" in exts or ".tsx" in exts:
        detected.append("TypeScript")
    elif exts & JS_TS_EXTS:
        detected.append("JavaScript")

    pkg_file = root / "package.json"
    if pkg_file.exists():
        try:
            pkg = json.loads(pkg_file.read_text(encoding="utf-8", errors="ignore"))
            deps = {**pkg.get("dependencies", {}), **pkg.get("devDependencies", {})}
            for dep, label in [
                ("express", "Express"),
                ("fastify", "Fastify"),
                ("react", "React"),
                ("next", "Next.js"),
                ("vue", "Vue"),
            ]:
                if dep in deps and label not in detected:
                    detected.append(label)
        except Exception:
            pass

    for req_name in ("requirements.txt", "pyproject.toml"):
        req_file = root / req_name
        if req_file.exists():
            text = req_file.read_text(encoding="utf-8", errors="ignore").lower()
            for pkg_name, label in [
                ("fastapi", "FastAPI"),
                ("django", "Django"),
                ("flask", "Flask"),
                ("sqlalchemy", "SQLAlchemy"),
            ]:
                if pkg_name in text and label not in detected:
                    detected.append(label)

    if not detected:
        detected.append("Text")
    return detected


def chunk_python_file(rel_path: str, source: str) -> list[CodeChunk]:
    lines = source.splitlines()
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return [
            CodeChunk(
                file_path=rel_path,
                symbol_name=Path(rel_path).stem,
                language="python",
                line_start=1,
                line_end=max(1, len(lines)),
                code=source[:4000],
            )
        ]

    chunks: list[CodeChunk] = []
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            start = getattr(node, "lineno", 1)
            end = getattr(node, "end_lineno", start)
            snippet = "\n".join(lines[start - 1 : end])
            chunks.append(
                CodeChunk(
                    file_path=rel_path,
                    symbol_name=node.name,
                    language="python",
                    line_start=start,
                    line_end=end,
                    code=snippet[:4000],
                )
            )

    if not chunks and source.strip():
        chunks.append(
            CodeChunk(
                file_path=rel_path,
                symbol_name=Path(rel_path).stem,
                language="python",
                line_start=1,
                line_end=max(1, len(lines)),
                code=source[:4000],
            )
        )
    return chunks


def chunk_js_file(rel_path: str, source: str) -> list[CodeChunk]:
    lines = source.splitlines()
    chunks: list[CodeChunk] = []
    n = len(lines)
    i = 0
    while i < n:
        stripped = lines[i].lstrip()
        match = JS_DECL_RE.match(stripped)
        if not match:
            i += 1
            continue

        symbol = match.group(1) or match.group(2) or match.group(3) or "anonymous"
        start = i + 1
        brace_depth = 0
        seen_brace = False
        j = i
        while j < n:
            line = lines[j]
            brace_depth += line.count("{") - line.count("}")
            if "{" in line:
                seen_brace = True
            if seen_brace and brace_depth <= 0:
                break
            j += 1
        end = min(n, j + 1)
        snippet = "\n".join(lines[i:end])
        chunks.append(
            CodeChunk(
                file_path=rel_path,
                symbol_name=symbol,
                language="javascript",
                line_start=start,
                line_end=end,
                code=snippet[:4000],
            )
        )
        i = max(i + 1, end)

    if not chunks and source.strip():
        chunks.append(
            CodeChunk(
                file_path=rel_path,
                symbol_name=Path(rel_path).stem,
                language="javascript",
                line_start=1,
                line_end=max(1, len(lines)),
                code=source[:4000],
            )
        )
    return chunks


def parse_repository(root: Path, files: list[Path]) -> ParsedRepository:
    languages = detect_languages_and_frameworks(root, files)
    chunks: list[CodeChunk] = []
    file_paths: list[str] = []

    for path in files:
        rel = path.relative_to(root).as_posix()
        file_paths.append(rel)
        ext = path.suffix.lower()
        if ext not in PYTHON_EXTS and ext not in JS_TS_EXTS:
            continue
        try:
            content = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        if ext in PYTHON_EXTS:
            chunks.extend(chunk_python_file(rel, content))
        else:
            chunks.extend(chunk_js_file(rel, content))

    return ParsedRepository(
        languages=languages,
        file_count=len(files),
        chunks=chunks,
        file_paths=file_paths,
    )
