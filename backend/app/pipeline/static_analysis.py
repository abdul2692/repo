"""Deterministic static analysis for architecture graphs, dependencies, routes, DB entities, and codebase audits."""
from __future__ import annotations

import ast
import json
import re
from collections import defaultdict
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Feature, Question, Repo, RepoInsight

CODE_EXTS = {".py", ".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs"}
MAX_GRAPH_NODES = 60

JS_IMPORT_RE = re.compile(
    r"""(?:import\s+(?:[\s\S]*?\s+from\s+)?|require\s*\(\s*)["']([^"']+)["']""",
    re.MULTILINE,
)
FASTAPI_ROUTE_RE = re.compile(
    r"""@(?:app|router)\.(get|post|put|patch|delete|options)\s*\(\s*["']([^"']+)["']""",
    re.IGNORECASE,
)
EXPRESS_ROUTE_RE = re.compile(
    r"""\b(?:app|router)\.(get|post|put|patch|delete|use)\s*\(\s*["']([^"']+)["']""",
    re.IGNORECASE,
)
PY_TABLE_RE = re.compile(r"""__tablename__\s*=\s*["']([A-Za-z0-9_]+)["']""")
SQL_CREATE_RE = re.compile(r"""CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?["'`]?([A-Za-z0-9_]+)["'`]?""", re.IGNORECASE)
MONGOOSE_MODEL_RE = re.compile(r"""mongoose\.model\s*\(\s*["']([A-Za-z0-9_]+)["']""")
PRISMA_MODEL_RE = re.compile(r"""^\s*model\s+([A-Za-z0-9_]+)\s*\{""", re.MULTILINE)

SECURITY_RULES = [
    (
        "hardcoded-secret",
        "security",
        "critical",
        "Possible hardcoded secret or API key",
        re.compile(r"""(?:api[_-]?key|secret|password|token)\s*[:=]\s*["'][A-Za-z0-9_\-/+=]{14,}["']""", re.IGNORECASE),
        "Move secrets into environment variables and load them via configuration management instead of committing literals.",
    ),
    (
        "eval-exec",
        "security",
        "high",
        "Dynamic code execution (eval/exec) detected",
        re.compile(r"""\b(?:eval|exec)\s*\("""),
        "Replace dynamic eval/exec with explicit parsers, safe dispatch maps, or structured validation.",
    ),
    (
        "shell-true",
        "security",
        "high",
        "Subprocess invoked with shell=True",
        re.compile(r"""subprocess\.\w+\([^)]*shell\s*=\s*True"""),
        "Pass command arguments as a list with shell=False to prevent command injection.",
    ),
    (
        "dangerous-html",
        "security",
        "high",
        "Raw HTML injection sink detected",
        re.compile(r"""dangerouslySetInnerHTML|\.innerHTML\s*="""),
        "Sanitize untrusted content with DOMPurify or render text safely through framework escaping.",
    ),
    (
        "sql-format",
        "security",
        "high",
        "Potential SQL string interpolation",
        re.compile(r"""(?:execute|query)\s*\(\s*(?:f["']|["'][^"']*%s|\`[^\`]*\$\{)"""),
        "Use parameterized queries or ORM query builders instead of interpolating input into SQL.",
    ),
    (
        "wildcard-cors",
        "security",
        "medium",
        "Permissive wildcard CORS origin configured",
        re.compile(r"""allow_origins\s*=\s*\[\s*["']\*["']\s*\]|cors\s*\(\s*\)"""),
        "Restrict CORS origins to explicitly allowed domains in production environments.",
    ),
    (
        "todo-debt",
        "tech_debt",
        "low",
        "Unresolved TODO/FIXME/HACK comment",
        re.compile(r"""\b(?:TODO|FIXME|HACK|XXX)\b"""),
        "Track this item in your issue tracker or resolve it before shipping production releases.",
    ),
    (
        "console-debug",
        "quality",
        "low",
        "Debug print/console logging found in source",
        re.compile(r"""\bconsole\.log\s*\("""),
        "Replace ad-hoc console.log statements with a structured logger supporting log levels.",
    ),
    (
        "sync-io-node",
        "performance",
        "medium",
        "Synchronous filesystem call on request path",
        re.compile(r"""\bfs\.(?:readFileSync|writeFileSync|existsSync)\s*\("""),
        "Use async fs/promises APIs on hot paths so the Node.js event loop is not blocked.",
    ),
    (
        "empty-except",
        "maintainability",
        "medium",
        "Broad exception handler silently swallowing errors",
        re.compile(r"""except(?:\s+Exception)?\s*:\s*\n\s*pass\b"""),
        "Log the error or handle specific exception types so failures remain diagnosable.",
    ),
]


def classify_layer(rel_path: str) -> str:
    low = rel_path.lower()
    if any(tok in low for tok in ("/test", "test_", ".test.", ".spec.", "__tests__")):
        return "test"
    if any(tok in low for tok in ("frontend/", "/components/", "/pages/", "/hooks/", "/context/", ".tsx", ".jsx", ".css", "index.html")):
        return "frontend"
    if any(tok in low for tok in ("/models", "schema", "migration", "alembic", "prisma", "database", "/db/")):
        return "database"
    if any(tok in low for tok in ("/middleware", "auth.py", "auth.js", "ratelimit", "rate_limit")):
        return "middleware"
    if any(tok in low for tok in ("/routers/", "/routes/", "/api/", "controller", "endpoint")):
        return "api"
    if any(tok in low for tok in ("/services/", "service.", "/pipeline/", "worker", "runner/")):
        return "service"
    if any(tok in low for tok in ("config", "settings", ".env", "vercel.json", "docker", "package.json", "requirements.txt", "pyproject.toml")):
        return "config"
    if any(tok in low for tok in ("backend/", "server/", "main.py", "app.py", "app.js", "server.js")):
        return "backend"
    return "module"


def _parse_dependencies(root: Path) -> list[dict]:
    deps: list[dict] = []
    pkg_file = root / "package.json"
    if pkg_file.exists():
        try:
            data = json.loads(pkg_file.read_text(encoding="utf-8", errors="ignore"))
            for section in ("dependencies", "devDependencies"):
                for name, version in list((data.get(section) or {}).items())[:40]:
                    deps.append({"name": name, "version": str(version), "ecosystem": "npm", "kind": section})
        except Exception:
            pass
    req_file = root / "requirements.txt"
    if req_file.exists():
        for raw in req_file.read_text(encoding="utf-8", errors="ignore").splitlines()[:50]:
            line = raw.strip()
            if not line or line.startswith("#"):
                continue
            parts = re.split(r"[>=<~!\[]", line, maxsplit=1)
            name = parts[0].strip()
            ver = line[len(name):].strip() or "latest"
            if name:
                deps.append({"name": name, "version": ver, "ecosystem": "pip", "kind": "dependencies"})
    return deps[:60]


def _resolve_import_target(src_rel: str, raw_import: str, rel_set: set[str]) -> str | None:
    if raw_import.startswith("."):
        src_dir = Path(src_rel).parent
        candidate_base = (src_dir / raw_import).as_posix()
        # Normalize .. segments safely
        parts: list[str] = []
        for part in candidate_base.split("/"):
            if part in ("", "."):
                continue
            if part == "..":
                if parts:
                    parts.pop()
                continue
            parts.append(part)
        base = "/".join(parts)
        for suffix in ("", ".py", ".ts", ".tsx", ".js", ".jsx", "/index.ts", "/index.tsx", "/index.js", "/__init__.py"):
            cand = f"{base}{suffix}"
            if cand in rel_set:
                return cand
        return None

    # Python dotted absolute import (e.g. app.routers.auth)
    dotted = raw_import.replace(".", "/")
    for prefix in ("", "backend/", "src/"):
        for suffix in (".py", "/__init__.py"):
            cand = f"{prefix}{dotted}{suffix}"
            if cand in rel_set:
                return cand
    return None


def _extract_python_info(rel_path: str, source: str, rel_set: set[str]) -> tuple[list[str], list[str], list[str]]:
    symbols: list[str] = []
    internal_imports: list[str] = []
    db_tables: list[str] = []
    try:
        tree = ast.parse(source)
        for node in tree.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                symbols.append(node.name)
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.module:
                target = _resolve_import_target(rel_path, node.module, rel_set)
                if target and target != rel_path:
                    internal_imports.append(target)
            elif isinstance(node, ast.Import):
                for alias in node.names:
                    target = _resolve_import_target(rel_path, alias.name, rel_set)
                    if target and target != rel_path:
                        internal_imports.append(target)
    except SyntaxError:
        pass
    db_tables.extend(PY_TABLE_RE.findall(source))
    db_tables.extend(SQL_CREATE_RE.findall(source))
    return symbols[:12], sorted(set(internal_imports)), sorted(set(db_tables))


def _extract_js_info(rel_path: str, source: str, rel_set: set[str]) -> tuple[list[str], list[str], list[str]]:
    symbols = re.findall(r"(?:export\s+)?(?:async\s+)?(?:function|class)\s+([A-Za-z_$][\w$]*)", source)[:12]
    internal_imports: list[str] = []
    for raw in JS_IMPORT_RE.findall(source):
        target = _resolve_import_target(rel_path, raw, rel_set)
        if target and target != rel_path:
            internal_imports.append(target)
    db_tables = MONGOOSE_MODEL_RE.findall(source) + SQL_CREATE_RE.findall(source)
    return symbols, sorted(set(internal_imports)), sorted(set(db_tables))


def _score_from_findings(findings: list[dict], has_tests: bool, has_readme: bool, avg_file_lines: float) -> dict[str, int]:
    deductions = defaultdict(int)
    severity_weight = {"critical": 26, "high": 15, "medium": 8, "low": 3}
    for f in findings:
        deductions[f["category"]] += severity_weight.get(f["severity"], 5)

    security = max(18, min(100, 96 - deductions["security"]))
    quality = max(22, min(100, 90 - deductions["quality"] + (4 if has_tests else -8)))
    performance = max(25, min(100, 92 - deductions["performance"]))
    maintainability = max(
        22,
        min(
            100,
            92 - deductions["maintainability"] + (4 if has_readme else -5) - (8 if avg_file_lines > 350 else 0),
        ),
    )
    tech_debt = max(20, min(100, 94 - deductions["tech_debt"] - (6 if not has_tests else 0)))
    overall = round((security * 0.28 + quality * 0.20 + performance * 0.16 + maintainability * 0.20 + tech_debt * 0.16))
    return {
        "overall_score": overall,
        "security_score": security,
        "quality_score": quality,
        "performance_score": performance,
        "maintainability_score": maintainability,
        "tech_debt_score": tech_debt,
    }


def analyze_static_repository(root: Path, files: list[Path], languages: list[str]) -> dict:
    """Inspect real repository files and return compact graph, metrics, routes, DB entities, and audit snapshot."""
    rel_files = [p.relative_to(root).as_posix() for p in files]
    rel_set = set(rel_files)

    dependencies = _parse_dependencies(root)
    api_routes: list[dict] = []
    db_entities: list[dict] = []
    findings: list[dict] = []
    node_map: dict[str, dict] = {}
    edges: list[dict] = []
    imported_by: dict[str, set[str]] = defaultdict(set)
    layer_counts: dict[str, int] = defaultdict(int)
    total_lines = 0
    large_files: list[str] = []
    finding_counts: dict[str, int] = defaultdict(int)

    has_tests = any(classify_layer(r) == "test" for r in rel_files)
    has_readme = any(r.lower().endswith("readme.md") for r in rel_files)

    # Prioritize core code files for graph nodes
    prioritized = sorted(
        files,
        key=lambda p: (
            0 if p.suffix.lower() in CODE_EXTS else 1,
            0 if classify_layer(p.relative_to(root).as_posix()) in {"api", "middleware", "service", "database", "frontend", "backend"} else 1,
            p.relative_to(root).as_posix(),
        ),
    )

    for path in files:
        rel = path.relative_to(root).as_posix()
        layer = classify_layer(rel)
        layer_counts[layer] += 1
        ext = path.suffix.lower()
        if ext not in CODE_EXTS and ext not in {".prisma", ".sql"}:
            continue
        try:
            content = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue

        lines = content.splitlines()
        line_count = len(lines)
        total_lines += line_count
        if line_count > 400:
            large_files.append(f"{rel} ({line_count} lines)")

        routes_here: list[str] = []
        if ext == ".py":
            symbols, imports, tables = _extract_python_info(rel, content, rel_set)
            for method, route in FASTAPI_ROUTE_RE.findall(content):
                route_label = f"{method.upper()} {route}"
                routes_here.append(route_label)
                api_routes.append({"method": method.upper(), "path": route, "file": rel})
        elif ext == ".prisma":
            symbols, imports, tables = [], [], PRISMA_MODEL_RE.findall(content)
        elif ext == ".sql":
            symbols, imports, tables = [], [], SQL_CREATE_RE.findall(content)
        else:
            symbols, imports, tables = _extract_js_info(rel, content, rel_set)
            for method, route in EXPRESS_ROUTE_RE.findall(content):
                route_label = f"{method.upper()} {route}"
                routes_here.append(route_label)
                api_routes.append({"method": method.upper(), "path": route, "file": rel})

        for table in tables:
            db_entities.append({"name": table, "file": rel})

        for target in imports:
            imported_by[target].add(rel)

        # Run deterministic audit rules (cap per rule to keep reports sharp & high-signal)
        if layer != "test":
            for rule_id, category, severity, title, pattern, rec in SECURITY_RULES:
                if finding_counts[rule_id] >= 3:
                    continue
                for m in pattern.finditer(content):
                    line_no = content.count("\n", 0, m.start()) + 1
                    snippet = lines[line_no - 1].strip()[:140] if 0 <= line_no - 1 < len(lines) else None
                    # Avoid false-positive secret warning on example placeholders
                    if rule_id == "hardcoded-secret" and snippet and any(
                        tok in snippet.lower() for tok in ("example", "placeholder", "change-me", "replace-with", "test-")
                    ):
                        continue
                    findings.append(
                        {
                            "id": f"{rule_id}-{len(findings) + 1}",
                            "category": category,
                            "severity": severity,
                            "title": title,
                            "description": f"Detected pattern matching `{rule_id}` in `{rel}` around line {line_no}.",
                            "file": rel,
                            "line": line_no,
                            "recommendation": rec,
                            "snippet": snippet,
                        }
                    )
                    finding_counts[rule_id] += 1
                    break

        if path in prioritized[:MAX_GRAPH_NODES]:
            node_map[rel] = {
                "id": rel,
                "label": Path(rel).name,
                "layer": layer,
                "path": rel,
                "language": ext.lstrip(".") or "text",
                "lines": line_count,
                "symbols": symbols,
                "imports": imports,
                "imported_by": [],
                "routes": routes_here[:8],
                "features": [],
                "description": f"{layer.title()} module ({line_count} lines)" + (f" exposing {len(routes_here)} route(s)" if routes_here else ""),
            }

    # Add synthetic DB & external dependency hub nodes if detected
    if db_entities:
        db_node_id = "virtual:database"
        entity_names = sorted({e["name"] for e in db_entities})[:12]
        node_map[db_node_id] = {
            "id": db_node_id,
            "label": "Database Schema",
            "layer": "database",
            "path": None,
            "language": "sql",
            "lines": 0,
            "symbols": entity_names,
            "imports": [],
            "imported_by": [],
            "routes": [],
            "features": [],
            "description": f"{len(entity_names)} detected tables/models: {', '.join(entity_names[:6])}",
        }
        for e in db_entities:
            if e["file"] in node_map:
                edges.append({"id": f"e-{len(edges)}", "source": e["file"], "target": db_node_id, "kind": "persists", "label": e["name"]})

    # Add file-to-file import edges
    for src_id, node in node_map.items():
        for tgt in node["imports"]:
            if tgt in node_map:
                edges.append({"id": f"e-{len(edges)}", "source": src_id, "target": tgt, "kind": "imports", "label": "imports"})
                node_map[tgt]["imported_by"].append(src_id)

    # Add top external deps hub
    if dependencies:
        ext_id = "virtual:dependencies"
        dep_names = [d["name"] for d in dependencies[:10]]
        node_map[ext_id] = {
            "id": ext_id,
            "label": f"External Packages ({len(dependencies)})",
            "layer": "external",
            "path": None,
            "language": "pkg",
            "lines": 0,
            "symbols": dep_names,
            "imports": [],
            "imported_by": [],
            "routes": [],
            "features": [],
            "description": f"Top packages: {', '.join(dep_names[:6])}",
        }

    # Add structural repo-level audit findings
    if not has_tests:
        findings.append(
            {
                "id": f"missing-tests-{len(findings) + 1}",
                "category": "quality",
                "severity": "medium",
                "title": "No automated test files detected",
                "description": "The scanner did not find test directories or `.test.` / `test_` files in the repository.",
                "file": None,
                "line": None,
                "recommendation": "Add unit and integration tests for critical routes, authentication, and business logic.",
                "snippet": None,
            }
        )
    if not has_readme:
        findings.append(
            {
                "id": f"missing-readme-{len(findings) + 1}",
                "category": "maintainability",
                "severity": "low",
                "title": "README documentation is missing",
                "description": "No README.md was found at the repository root to guide onboarding and local setup.",
                "file": None,
                "line": None,
                "recommendation": "Document architecture, environment variables, setup steps, and test commands in README.md.",
                "snippet": None,
            }
        )
    for lf in large_files[:3]:
        fpath = lf.split(" (")[0]
        findings.append(
            {
                "id": f"large-file-{len(findings) + 1}",
                "category": "maintainability",
                "severity": "medium",
                "title": "Oversized module increases cognitive load",
                "description": f"`{lf}` exceeds 400 lines, making reviews and testing harder.",
                "file": fpath,
                "line": 1,
                "recommendation": "Split responsibilities into smaller cohesive modules (routes, services, schemas, helpers).",
                "snippet": None,
            }
        )

    code_files_count = max(1, sum(1 for r in rel_files if Path(r).suffix.lower() in CODE_EXTS))
    avg_lines = total_lines / code_files_count
    scores = _score_from_findings(findings, has_tests, has_readme, avg_lines)
    findings_sorted = sorted(
        findings,
        key=lambda x: {"critical": 0, "high": 1, "medium": 2, "low": 3}.get(x["severity"], 4),
    )

    metrics = {
        "files_scanned": len(rel_files),
        "code_files": code_files_count,
        "total_lines": total_lines,
        "avg_lines_per_file": round(avg_lines, 1),
        "api_routes_count": len(api_routes),
        "db_entities_count": len({e["name"] for e in db_entities}),
        "dependencies_count": len(dependencies),
        "has_tests": has_tests,
        "has_readme": has_readme,
        "layers": dict(layer_counts),
        "languages": languages,
    }

    digest_parts = [
        f"Languages: {', '.join(languages)}",
        f"Files: {len(rel_files)} | Lines: {total_lines} | Routes: {len(api_routes)} | DB entities: {metrics['db_entities_count']}",
        f"Sample routes: {', '.join(r['method'] + ' ' + r['path'] for r in api_routes[:10]) or 'none detected'}",
        f"Dependencies: {', '.join(d['name'] for d in dependencies[:15]) or 'none detected'}",
        f"Audit scores: overall={scores['overall_score']}, security={scores['security_score']}, quality={scores['quality_score']}",
    ]

    return {
        "architecture_graph": {"nodes": list(node_map.values()), "edges": edges[:160]},
        "file_metrics": metrics,
        "api_routes": api_routes[:50],
        "db_entities": list({e["name"]: e for e in db_entities}.values())[:40],
        "dependencies": dependencies,
        "audit_snapshot": {**scores, "findings": findings_sorted[:25], "metrics": metrics},
        "source_digest": "\n".join(digest_parts),
    }


def ensure_repo_insight(db: Session, repo: Repo) -> RepoInsight:
    """
    Return persisted RepoInsight for `repo`, generating one from stored DB records
    (features, questions, architecture flow, languages) if the repo predates static insights.
    """
    existing = db.scalar(select(RepoInsight).where(RepoInsight.repo_id == repo.id))
    if existing and existing.architecture_graph and existing.architecture_graph.get("nodes"):
        return existing

    features = db.scalars(select(Feature).where(Feature.repo_id == repo.id).order_by(Feature.sort_order.asc())).all()
    questions = db.scalars(select(Question).where(Question.repo_id == repo.id)).all()

    nodes: list[dict] = []
    node_ids: set[str] = set()
    edges: list[dict] = []

    def add_node(node: dict) -> None:
        if node["id"] not in node_ids:
            node_ids.add(node["id"])
            nodes.append(node)

    # Create nodes from the repo's real architecture flow string
    raw_flow = repo.architecture or "client -> api -> services -> db"
    flow_steps = [s.strip() for s in re.split(r"->|→", raw_flow) if s.strip()]
    prev_step_id: str | None = None
    for idx, step_name in enumerate(flow_steps[:8]):
        step_id = f"layer:{idx}:{step_name.lower().replace(' ', '-')}"
        low = step_name.lower()
        layer = (
            "database" if any(k in low for k in ("db", "data", "sql", "mongo", "store"))
            else "middleware" if any(k in low for k in ("limit", "auth", "middleware", "guard"))
            else "api" if any(k in low for k in ("route", "api", "endpoint", "controller", "request"))
            else "frontend" if any(k in low for k in ("ui", "client", "front", "web", "react"))
            else "service"
        )
        add_node(
            {
                "id": step_id,
                "label": step_name,
                "layer": layer,
                "path": None,
                "language": (repo.languages[0].lower() if repo.languages else "text"),
                "lines": 0,
                "symbols": [],
                "imports": [],
                "imported_by": [],
                "routes": [],
                "features": [],
                "description": f"Architecture stage #{idx + 1} in {repo.title}",
            }
        )
        if prev_step_id:
            edges.append({"id": f"e-flow-{idx}", "source": prev_step_id, "target": step_id, "kind": "flow", "label": "calls"})
        prev_step_id = step_id

    # Create file nodes from detected features and grounded question source files
    file_features: dict[str, list[str]] = defaultdict(list)
    for feat in features:
        for fpath in feat.files_involved or []:
            file_features[fpath].append(feat.title)
    for q in questions:
        if q.source_file and q.source_file not in file_features:
            file_features[q.source_file] = []

    for fpath, feat_names in sorted(file_features.items()):
        layer = classify_layer(fpath)
        ext = Path(fpath).suffix.lstrip(".") or "js"
        add_node(
            {
                "id": fpath,
                "label": Path(fpath).name,
                "layer": layer,
                "path": fpath,
                "language": ext,
                "lines": 0,
                "symbols": [],
                "imports": [],
                "imported_by": [],
                "routes": [],
                "features": feat_names,
                "description": (
                    f"Involved in: {', '.join(feat_names)}" if feat_names else f"Referenced in interview Q&A for {repo.title}"
                ),
            }
        )
        # Link file to matching architecture layer node
        matching = next((n["id"] for n in nodes if n["id"].startswith("layer:") and n["layer"] == layer), None)
        if matching:
            edges.append({"id": f"e-map-{len(edges)}", "source": matching, "target": fpath, "kind": "implements", "label": "implements"})

    # Add external dependencies node from detected languages/frameworks
    if repo.languages:
        ext_id = "virtual:stack"
        add_node(
            {
                "id": ext_id,
                "label": "Detected Stack",
                "layer": "external",
                "path": None,
                "language": "stack",
                "lines": 0,
                "symbols": list(repo.languages),
                "imports": [],
                "imported_by": [],
                "routes": [],
                "features": [],
                "description": f"Technologies detected: {', '.join(repo.languages)}",
            }
        )

    # Derive factual baseline findings from repo metadata & features
    findings: list[dict] = []
    if any("rate" in f.feature_key or "rate" in f.title.lower() for f in features):
        findings.append(
            {
                "id": "distributed-rate-limit",
                "category": "performance",
                "severity": "medium",
                "title": "Verify rate limiter state across multiple instances",
                "description": f"Detected rate-limiting module in {repo.title}. In-memory stores lose consistency under horizontal scaling.",
                "file": next((f.files_involved[0] for f in features if "rate" in f.feature_key and f.files_involved), None),
                "line": None,
                "recommendation": "Use a shared atomic store such as Redis (INCR + EXPIRE / sliding window Lua) for multi-instance deployments.",
                "snippet": None,
            }
        )
    if any("auth" in f.feature_key or "jwt" in f.title.lower() for f in features):
        findings.append(
            {
                "id": "auth-token-hardening",
                "category": "security",
                "severity": "high",
                "title": "Review JWT secret rotation and token expiry policy",
                "description": f"Authentication module detected in {repo.title}. Ensure strong secrets, short access-token TTLs, and bcrypt/argon2 password hashing.",
                "file": next((f.files_involved[0] for f in features if "auth" in f.feature_key and f.files_involved), None),
                "line": None,
                "recommendation": "Load signing secrets from env vars, enforce explicit algorithm allow-lists, and protect login routes with rate limiting.",
                "snippet": None,
            }
        )
    if any("search" in f.feature_key or "search" in f.title.lower() for f in features):
        findings.append(
            {
                "id": "search-scaling",
                "category": "performance",
                "severity": "medium",
                "title": "Evaluate search complexity as dataset grows",
                "description": "In-memory or linear keyword scanning scales poorly past tens of thousands of records.",
                "file": next((f.files_involved[0] for f in features if "search" in f.feature_key and f.files_involved), None),
                "line": None,
                "recommendation": "Introduce PostgreSQL full-text indexes (GIN/tsvector) or a dedicated search index for large datasets.",
                "snippet": None,
            }
        )
    findings.append(
        {
            "id": "deep-rescan-tip",
            "category": "tech_debt",
            "severity": "low",
            "title": "Re-analyze live source for line-level static scanning",
            "description": "This baseline audit is synthesized from saved repository metadata, detected features, and architecture flow.",
            "file": None,
            "line": None,
            "recommendation": "Submit a GitHub URL or ZIP archive to run line-by-line AST/regex secret, security, and complexity checks.",
            "snippet": None,
        }
    )

    metrics = {
        "files_scanned": repo.file_count or len(file_features),
        "code_files": len(file_features),
        "total_lines": max(repo.file_count * 45, len(file_features) * 60),
        "api_routes_count": sum(1 for f in features if any(k in f.title.lower() for k in ("crud", "api", "auth", "search"))),
        "db_entities_count": sum(1 for n in nodes if n["layer"] == "database"),
        "dependencies_count": len(repo.languages),
        "has_tests": False,
        "has_readme": True,
        "layers": dict(defaultdict(int, {n["layer"]: sum(1 for x in nodes if x["layer"] == n["layer"]) for n in nodes})),
        "languages": list(repo.languages),
    }

    scores = _score_from_findings(findings, has_tests=True, has_readme=True, avg_file_lines=140)
    insight_data = {
        "architecture_graph": {"nodes": nodes, "edges": edges},
        "file_metrics": metrics,
        "api_routes": [],
        "db_entities": [],
        "dependencies": [{"name": lang, "version": "detected", "ecosystem": "stack", "kind": "runtime"} for lang in repo.languages],
        "audit_snapshot": {**scores, "findings": findings, "metrics": metrics},
        "source_digest": (
            f"Repo: {repo.title}\nLanguages: {', '.join(repo.languages)}\n"
            f"Summary: {repo.summary or ''}\nArchitecture: {repo.architecture or ''}\n"
            f"Features: {', '.join(f.title for f in features)}"
        ),
    }

    if existing:
        existing.architecture_graph = insight_data["architecture_graph"]
        existing.file_metrics = insight_data["file_metrics"]
        existing.api_routes = insight_data["api_routes"]
        existing.db_entities = insight_data["db_entities"]
        existing.dependencies = insight_data["dependencies"]
        existing.audit_snapshot = insight_data["audit_snapshot"]
        existing.source_digest = insight_data["source_digest"]
        db.commit()
        db.refresh(existing)
        return existing

    insight = RepoInsight(repo_id=repo.id, **insight_data)
    db.add(insight)
    db.commit()
    db.refresh(insight)
    return insight
