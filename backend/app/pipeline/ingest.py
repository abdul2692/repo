from __future__ import annotations

import os
import re
import subprocess
import tempfile
import zipfile
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlparse

SKIP_DIRS = {
    ".git",
    "node_modules",
    "dist",
    "build",
    ".next",
    ".nuxt",
    "out",
    "target",
    "__pycache__",
    ".venv",
    "venv",
    "env",
    ".mypy_cache",
    ".pytest_cache",
    ".ruff_cache",
    "coverage",
    ".turbo",
    ".cache",
}

SKIP_FILES = {
    "package-lock.json",
    "yarn.lock",
    "pnpm-lock.yaml",
    "bun.lock",
    "bun.lockb",
    "poetry.lock",
    "pipfile.lock",
    "cargo.lock",
    "uv.lock",
    "composer.lock",
    "gemfile.lock",
}

BINARY_EXTENSIONS = {
    ".png", ".jpg", ".jpeg", ".gif", ".webp", ".ico", ".svg", ".bmp",
    ".pdf", ".zip", ".tar", ".gz", ".7z", ".rar", ".woff", ".woff2",
    ".ttf", ".eot", ".otf", ".mp3", ".mp4", ".wav", ".mov", ".avi",
    ".exe", ".dll", ".so", ".dylib", ".pyc", ".pyo", ".class", ".jar",
    ".wasm", ".sqlite", ".db",
}

GITHUB_REPO_RE = re.compile(r"^/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+(?:\.git)?/?$")


@dataclass
class IngestedRepo:
    temp_dir: tempfile.TemporaryDirectory[str]
    root: Path
    source_files: list[Path]
    total_bytes: int


def validate_github_url(url: str) -> str:
    cleaned = url.strip()
    if cleaned == "demo:express-notes-api":
        return cleaned
    parsed = urlparse(cleaned)
    if parsed.scheme != "https" or parsed.netloc.lower() not in {"github.com", "www.github.com"}:
        raise ValueError("Repository URL must be a valid https://github.com/owner/repo URL.")
    if not GITHUB_REPO_RE.match(parsed.path):
        raise ValueError("Repository URL must point to a GitHub repository (https://github.com/owner/repo).")
    return cleaned.rstrip("/")


def repo_title_from_source(source_url: str) -> str:
    if source_url == "demo:express-notes-api":
        return "express-notes-api"
    if source_url.startswith("upload:"):
        name = source_url.removeprefix("upload:")
        return name.removesuffix(".zip") or "uploaded-repo"
    path_part = urlparse(source_url).path.strip("/")
    last = path_part.split("/")[-1] if path_part else "Repository"
    return last.removesuffix(".git") or "Repository"


def _is_binary_file(path: Path) -> bool:
    if path.suffix.lower() in BINARY_EXTENSIONS:
        return True
    try:
        with path.open("rb") as fh:
            chunk = fh.read(2048)
        if b"\x00" in chunk:
            return True
        chunk.decode("utf-8")
        return False
    except (OSError, UnicodeDecodeError):
        return True


def filter_repository_files(
    root: Path,
    max_total_bytes: int = 50 * 1024 * 1024,
    max_files: int = 300,
    max_single_file_bytes: int = 200 * 1024,
) -> tuple[list[Path], int]:
    """
    Walk repository tree, skipping build/vendor/lock/binary/oversized files.
    Rejects repositories over max_total_bytes (50 MB) or max_files (300).
    """
    total_bytes = 0
    kept_files: list[Path] = []

    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS and not d.startswith(".git")]
        for filename in filenames:
            if filename.lower() in SKIP_FILES:
                continue
            full_path = Path(dirpath) / filename
            if full_path.is_symlink():
                continue
            try:
                size = full_path.stat().st_size
            except OSError:
                continue

            total_bytes += size
            if total_bytes > max_total_bytes:
                raise ValueError("Repository exceeds the 50 MB size limit.")
            if size > max_single_file_bytes:
                continue
            if _is_binary_file(full_path):
                continue

            kept_files.append(full_path)
            if len(kept_files) > max_files:
                raise ValueError("Repository exceeds the 300-file limit.")

    if not kept_files:
        raise ValueError("No readable source files were found in the repository.")
    return sorted(kept_files), total_bytes


def clone_github_repo(
    github_url: str,
    max_total_bytes: int = 50 * 1024 * 1024,
    max_files: int = 300,
    max_single_file_bytes: int = 200 * 1024,
) -> IngestedRepo:
    validated = validate_github_url(github_url)
    temp_dir = tempfile.TemporaryDirectory(prefix="repolearn_clone_")
    root = Path(temp_dir.name) / "repo"
    try:
        proc = subprocess.run(
            ["git", "clone", "--depth", "1", "--no-tags", validated, str(root)],
            capture_output=True,
            text=True,
            timeout=60,
            env={"PATH": os.environ.get("PATH", ""), "GIT_TERMINAL_PROMPT": "0"},
        )
        if proc.returncode != 0:
            err = (proc.stderr or proc.stdout or "").strip()
            raise ValueError(f"Could not clone repository: {err[:300]}")
        files, total_bytes = filter_repository_files(root, max_total_bytes, max_files, max_single_file_bytes)
        return IngestedRepo(temp_dir=temp_dir, root=root, source_files=files, total_bytes=total_bytes)
    except Exception:
        temp_dir.cleanup()
        raise


def extract_zip_repo(
    zip_path: Path,
    max_total_bytes: int = 50 * 1024 * 1024,
    max_files: int = 300,
    max_single_file_bytes: int = 200 * 1024,
) -> IngestedRepo:
    temp_dir = tempfile.TemporaryDirectory(prefix="repolearn_zip_")
    root = Path(temp_dir.name) / "repo"
    root.mkdir(parents=True, exist_ok=True)
    root_resolved = root.resolve()

    try:
        if not zipfile.is_zipfile(zip_path):
            raise ValueError("Uploaded file is not a valid ZIP archive.")

        uncompressed_total = 0
        with zipfile.ZipFile(zip_path, "r") as zf:
            for info in zf.infolist():
                if info.is_dir():
                    continue
                uncompressed_total += info.file_size
                if uncompressed_total > max_total_bytes:
                    raise ValueError("Extracted archive exceeds the 50 MB size limit.")

                rel = Path(info.filename)
                if rel.is_absolute() or ".." in rel.parts:
                    raise ValueError("Archive contains unsafe path traversal entries.")

                parts = rel.parts
                if any(part in SKIP_DIRS for part in parts):
                    continue
                if rel.name.lower() in SKIP_FILES:
                    continue

                dest = (root_resolved / rel).resolve()
                if root_resolved not in dest.parents and dest != root_resolved:
                    raise ValueError("Archive entry escapes extraction directory.")
                dest.parent.mkdir(parents=True, exist_ok=True)
                with zf.open(info, "r") as src, dest.open("wb") as dst:
                    dst.write(src.read())

        files, total_bytes = filter_repository_files(root, max_total_bytes, max_files, max_single_file_bytes)
        return IngestedRepo(temp_dir=temp_dir, root=root, source_files=files, total_bytes=total_bytes)
    except Exception:
        temp_dir.cleanup()
        raise
