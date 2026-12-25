"""Dependency-free pure-Python PDF generator for Codebase Audit reports."""
from __future__ import annotations

import textwrap
from datetime import datetime, timezone


def _pdf_escape(value: str) -> str:
    safe = (
        value.replace("\u2014", "-")
        .replace("\u2013", "-")
        .replace("\u2192", "->")
        .replace("\u2022", "*")
        .replace("\u20b9", "Rs.")
        .replace("\u2018", "'")
        .replace("\u2019", "'")
        .replace("\u201c", '"')
        .replace("\u201d", '"')
    )
    ascii_text = safe.encode("latin-1", errors="replace").decode("latin-1")
    return ascii_text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


class _PageWriter:
    def __init__(self, width: int = 612, height: int = 792, margin: int = 44) -> None:
        self.width = width
        self.height = height
        self.margin = margin
        self.y = height - margin
        self.pages: list[list[str]] = [[]]

    def new_page(self) -> None:
        self.pages.append([])
        self.y = self.height - self.margin

    def ensure_space(self, needed: float) -> None:
        if self.y - needed < self.margin + 24:
            self.new_page()

    def _cmd(self, cmd: str) -> None:
        self.pages[-1].append(cmd)

    def rect_fill(self, x: float, y: float, w: float, h: float, r: float, g: float, b: float) -> None:
        self._cmd(f"{r:.3f} {g:.3f} {b:.3f} rg {x:.1f} {y:.1f} {w:.1f} {h:.1f} re f")

    def text(
        self,
        content: str,
        x: float,
        y: float,
        size: int = 10,
        bold: bool = False,
        rgb: tuple[float, float, float] = (0.12, 0.16, 0.23),
    ) -> None:
        font = "/F2" if bold else "/F1"
        r, g, b = rgb
        self._cmd(
            f"BT {font} {size} Tf {r:.3f} {g:.3f} {b:.3f} rg 1 0 0 1 {x:.1f} {y:.1f} Tm "
            f"({_pdf_escape(content)}) Tj ET"
        )

    def wrapped_text(
        self,
        content: str,
        x: float | None = None,
        size: int = 10,
        bold: bool = False,
        rgb: tuple[float, float, float] = (0.2, 0.25, 0.33),
        max_chars: int = 88,
        line_height: float = 14.0,
    ) -> None:
        pos_x = self.margin if x is None else x
        for paragraph in (content or "").splitlines() or [""]:
            wrapped = textwrap.wrap(paragraph, width=max_chars) or [""]
            for line in wrapped:
                self.ensure_space(line_height)
                self.text(line, pos_x, self.y, size=size, bold=bold, rgb=rgb)
                self.y -= line_height

    def build_bytes(self) -> bytes:
        # Add footers on every page
        total = len(self.pages)
        for idx, page_cmds in enumerate(self.pages, start=1):
            page_cmds.append(
                f"0.850 0.870 0.900 rg {self.margin:.1f} 32.0 {self.width - 2 * self.margin:.1f} 0.6 re f"
            )
            page_cmds.append(
                f"BT /F1 8 Tf 0.400 0.450 0.520 rg 1 0 0 1 {self.margin:.1f} 20.0 Tm "
                f"({_pdf_escape('RepoLearn Codebase Audit Report')}) Tj ET"
            )
            label = f"Page {idx} of {total}"
            page_cmds.append(
                f"BT /F1 8 Tf 0.400 0.450 0.520 rg 1 0 0 1 {self.width - self.margin - 58:.1f} 20.0 Tm "
                f"({_pdf_escape(label)}) Tj ET"
            )

        objects: list[bytes] = []

        def add_obj(body: bytes) -> int:
            objects.append(body)
            return len(objects)

        catalog_id = add_obj(b"")  # placeholder
        pages_id = add_obj(b"")    # placeholder
        font_reg_id = add_obj(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
        font_bold_id = add_obj(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold >>")

        page_ids: list[int] = []
        for page_cmds in self.pages:
            stream_data = "\n".join(page_cmds).encode("latin-1", errors="replace")
            content_id = add_obj(
                f"<< /Length {len(stream_data)} >>\nstream\n".encode("ascii")
                + stream_data
                + b"\nendstream"
            )
            page_id = add_obj(
                (
                    f"<< /Type /Page /Parent {pages_id} 0 R "
                    f"/MediaBox [0 0 {self.width} {self.height}] "
                    f"/Resources << /Font << /F1 {font_reg_id} 0 R /F2 {font_bold_id} 0 R >> >> "
                    f"/Contents {content_id} 0 R >>"
                ).encode("ascii")
            )
            page_ids.append(page_id)

        kids = " ".join(f"{pid} 0 R" for pid in page_ids)
        objects[pages_id - 1] = f"<< /Type /Pages /Kids [{kids}] /Count {len(page_ids)} >>".encode("ascii")
        objects[catalog_id - 1] = f"<< /Type /Catalog /Pages {pages_id} 0 R >>".encode("ascii")

        out = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
        offsets: list[int] = [0]
        for idx, obj in enumerate(objects, start=1):
            offsets.append(len(out))
            out.extend(f"{idx} 0 obj\n".encode("ascii"))
            out.extend(obj)
            out.extend(b"\nendobj\n")

        xref_pos = len(out)
        out.extend(f"xref\n0 {len(objects) + 1}\n".encode("ascii"))
        out.extend(b"0000000000 65535 f \n")
        for off in offsets[1:]:
            out.extend(f"{off:010d} 00000 n \n".encode("ascii"))
        out.extend(
            (
                f"trailer\n<< /Size {len(objects) + 1} /Root {catalog_id} 0 R >>\n"
                f"startxref\n{xref_pos}\n%%EOF\n"
            ).encode("ascii")
        )
        return bytes(out)


def _score_color(score: int) -> tuple[float, float, float]:
    if score >= 80:
        return (0.04, 0.50, 0.32)
    if score >= 60:
        return (0.72, 0.43, 0.04)
    return (0.75, 0.14, 0.18)


def _severity_color(severity: str) -> tuple[float, float, float]:
    sev = severity.lower()
    if sev == "critical":
        return (0.70, 0.09, 0.12)
    if sev == "high":
        return (0.80, 0.25, 0.08)
    if sev == "medium":
        return (0.72, 0.45, 0.03)
    return (0.25, 0.35, 0.52)


def generate_audit_pdf(
    repo_title: str,
    source_url: str,
    overall_score: int,
    security_score: int,
    quality_score: int,
    performance_score: int,
    maintainability_score: int,
    tech_debt_score: int,
    summary: str,
    findings: list[dict],
    metrics: dict,
    ai_mode: str,
) -> bytes:
    w = _PageWriter()

    # Header banner
    w.rect_fill(0, w.height - 96, w.width, 96, 0.310, 0.275, 0.898)
    w.text("REPOLEARN  |  CODEBASE AUDIT REPORT", w.margin, w.height - 34, size=9, bold=True, rgb=(0.88, 0.90, 1.0))
    w.text(repo_title[:54], w.margin, w.height - 58, size=20, bold=True, rgb=(1.0, 1.0, 1.0))
    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    w.text(f"{source_url[:72]}   |   Generated {generated_at}", w.margin, w.height - 78, size=8, rgb=(0.90, 0.92, 1.0))
    w.y = w.height - 122

    # Score cards row
    score_cards = [
        ("Overall", overall_score),
        ("Security", security_score),
        ("Quality", quality_score),
        ("Perf.", performance_score),
        ("Maint.", maintainability_score),
        ("Tech Debt", tech_debt_score),
    ]
    gap = 8
    card_w = (w.width - 2 * w.margin - gap * (len(score_cards) - 1)) / len(score_cards)
    card_h = 54
    for idx, (label, val) in enumerate(score_cards):
        cx = w.margin + idx * (card_w + gap)
        cy = w.y - card_h
        w.rect_fill(cx, cy, card_w, card_h, 0.955, 0.965, 0.985)
        w.text(label.upper(), cx + 8, cy + 36, size=7, bold=True, rgb=(0.39, 0.45, 0.54))
        w.text(f"{val}/100", cx + 8, cy + 14, size=14, bold=True, rgb=_score_color(int(val)))
    w.y -= card_h + 22

    # Executive Summary
    w.text("EXECUTIVE SUMMARY", w.margin, w.y, size=11, bold=True, rgb=(0.12, 0.16, 0.23))
    w.y -= 16
    w.wrapped_text(summary, size=9, max_chars=96, line_height=13)
    w.y -= 8

    # Compact Metrics
    metric_line = (
        f"Files analyzed: {metrics.get('files_scanned', metrics.get('file_count', 'N/A'))}  |  "
        f"Total lines: {metrics.get('total_lines', 'N/A')}  |  "
        f"API routes: {metrics.get('api_routes_count', 0)}  |  "
        f"DB entities: {metrics.get('db_entities_count', 0)}  |  "
        f"Dependencies: {metrics.get('dependencies_count', 0)}  |  "
        f"Mode: {'Claude AI + Static' if ai_mode == 'claude' else 'Static Repo Analysis'}"
    )
    w.rect_fill(w.margin, w.y - 22, w.width - 2 * w.margin, 24, 0.965, 0.972, 0.988)
    w.text(metric_line, w.margin + 8, w.y - 13, size=8, bold=False, rgb=(0.25, 0.30, 0.38))
    w.y -= 42

    # Findings
    w.text(f"DETAILED FINDINGS ({len(findings)})", w.margin, w.y, size=11, bold=True, rgb=(0.12, 0.16, 0.23))
    w.y -= 18

    if not findings:
        w.wrapped_text("No significant risks were flagged in the scanned files.", size=9)
    else:
        for idx, item in enumerate(findings, start=1):
            w.ensure_space(82)
            sev = str(item.get("severity", "medium")).upper()
            cat = str(item.get("category", "quality")).replace("_", " ").title()
            title = str(item.get("title", "Finding"))
            loc = str(item.get("file") or "repository")
            if item.get("line"):
                loc = f"{loc}:{item['line']}"

            w.rect_fill(w.margin, w.y - 14, w.width - 2 * w.margin, 18, 0.955, 0.965, 0.985)
            w.text(f"[{sev}]", w.margin + 6, w.y - 8, size=8, bold=True, rgb=_severity_color(sev))
            w.text(f"{idx}. {title[:64]}", w.margin + 62, w.y - 8, size=9, bold=True, rgb=(0.10, 0.14, 0.22))
            w.text(f"{cat}", w.width - w.margin - 78, w.y - 8, size=8, bold=False, rgb=(0.35, 0.42, 0.52))
            w.y -= 26

            w.text(f"Location: {loc}", w.margin + 8, w.y, size=8, bold=True, rgb=(0.35, 0.42, 0.52))
            w.y -= 12
            w.wrapped_text(str(item.get("description", "")), x=w.margin + 8, size=9, max_chars=92, line_height=12.5)
            w.wrapped_text(
                f"Recommendation: {item.get('recommendation', '')}",
                x=w.margin + 8,
                size=9,
                bold=False,
                rgb=(0.08, 0.35, 0.25),
                max_chars=92,
                line_height=12.5,
            )
            w.y -= 10

    return w.build_bytes()
