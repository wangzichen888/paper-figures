"""Directory QA audit and Markdown report generator (`paper-figures check --dir --report`)."""
from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Iterable

from .check_figure import check_figure
from .checks import Check
from .registry import check_registry, read_registry

_FIX_HINTS: dict[str, str] = {
    "figure.pdf.min_font": "Build natively at target column width (e.g. --venue ieee or width_mm=71.0) instead of shrinking a full-width figure.",
    "figure.svg.min_font": "Remove downscaling transforms or increase font sizes so effective size >= 6.0 pt.",
    "figure.pdf.fonts_embedded": "Ensure pdf.fonttype=42 and use installed embeddable TrueType/OpenType fonts.",
    "figure.pdf.raster_dpi": "Use vector rendering (pcolormesh) for small matrices or export embedded rasters at >= 300 effective DPI.",
    "figure.png.dpi": "Re-export PNG with dpi=320 (or pass --target-width-mm for effective DPI).",
    "figure.png.background": "Save PNG with opaque white facecolor ('white') rather than transparent alpha.",
    "figure.png.grayscale_contrast": "Low global luminance spread detected; also manually verify per-series separability (linestyle/marker/hatch) in grayscale print.",
    "figure.pdf.width": "Set width_mm >= 70.0 mm or use a standard --venue preset.",
    "figure.layout.preflight": "Inspect overlapping labels/legends or clipped elements reported during build-time Matplotlib layout audit.",
}


def audit_directory(
    directory: str | Path,
    *,
    min_width_mm: float = 70.0,
    min_font_pt: float = 6.0,
    min_dpi: float = 300.0,
    target_width_mm: float | None = None,
) -> tuple[list[Check], dict[str, dict[str, str]]]:
    """Audit all PDF/PNG/SVG artifacts and any `figure_registry.csv` inside `directory`."""
    root = Path(directory)
    if not root.exists() or not root.is_dir():
        return [Check("FAIL", "audit dir", f"directory not found: {root}", file=str(root), rule="dir.missing")], {}

    checks: list[Check] = []
    file_summary: dict[str, dict[str, str]] = {}
    figs = sorted(p for p in root.rglob("*") if p.is_file() and p.suffix.lower() in {".pdf", ".png", ".svg"})

    for fp in figs:
        rel = fp.relative_to(root).as_posix()
        f_checks = check_figure(
            fp,
            min_width_mm=min_width_mm,
            min_font_pt=min_font_pt,
            min_dpi=min_dpi,
            target_width_mm=target_width_mm,
        )
        checks.extend(f_checks)

        info: dict[str, str] = {"fmt": fp.suffix.lstrip(".").upper(), "status": "PASS", "size": "-", "font_dpi": "-", "kind_gray": "-"}
        for c in f_checks:
            if c.status == "FAIL":
                info["status"] = "FAIL"
            elif c.status == "WARN" and info["status"] != "FAIL":
                info["status"] = "WARN"
            elif c.status == "UNKNOWN" and info["status"] == "PASS":
                info["status"] = "UNKNOWN"
            if c.rule.endswith(".width"):
                info["size"] = c.detail.split(" (")[0]
            elif c.rule.endswith(".min_font"):
                info["font_dpi"] = c.detail
            elif c.rule == "figure.png.dpi":
                info["font_dpi"] = c.detail.split(" (")[0]
            elif c.rule == "figure.pdf.vector":
                info["kind_gray"] = c.detail
            elif c.rule == "figure.png.grayscale_contrast":
                info["kind_gray"] = c.detail.split(" (")[0]
        file_summary[rel] = info

    regs = sorted(root.rglob("figure_registry.csv"))
    for rp in regs:
        checks.extend(check_registry(rp))
        # P1-02: Surface build-time Matplotlib layout audit recorded in registry
        try:
            reg_rows = read_registry(rp)
        except Exception:
            reg_rows = []
        for row in reg_rows:
            fid = (row.get("fig_id") or "").strip()
            l_status = (row.get("layout_status") or "").strip()
            if not fid or not l_status:
                continue
            if l_status == "verified_clean":
                checks.append(Check(
                    "PASS", f"{fid} layout preflight",
                    "build-time Matplotlib artist layout verified clean (0 overlaps/clips)",
                    file=str(rp), location=fid, rule="figure.layout.preflight",
                ))
            elif l_status.startswith("warnings:"):
                raw_issues = (row.get("layout_issues") or "[]").strip()
                try:
                    parsed = json.loads(raw_issues)
                    summary = "; ".join(it.get("detail", str(it)) for it in parsed[:3])
                except Exception:
                    summary = raw_issues[:160]
                checks.append(Check(
                    "WARN", f"{fid} layout preflight",
                    f"{l_status} ({summary})",
                    file=str(rp), location=fid, rule="figure.layout.preflight",
                ))
            else:
                checks.append(Check(
                    "UNKNOWN", f"{fid} layout preflight",
                    f"build-time layout preflight status: {l_status} (no artist-level evidence)",
                    file=str(rp), location=fid, rule="figure.layout.preflight", coverage="unverified",
                ))

    if not figs and not regs:
        checks.append(Check("WARN", "audit dir", f"no figures or figure_registry.csv found in {root}", file=str(root), rule="dir.empty"))

    return checks, file_summary


def write_qa_report(
    report_path: str | Path,
    directory: str | Path | None,
    checks: Iterable[Check],
    file_summary: dict[str, dict[str, str]],
) -> Path:
    """Write a crisp Markdown QA report with metrics, actionable fixes, and PNG previews."""
    rp = Path(report_path)
    rp.parent.mkdir(parents=True, exist_ok=True)
    root = Path(directory).resolve() if directory is not None else None
    check_list = list(checks)

    n_pass = sum(c.status == "PASS" for c in check_list)
    n_warn = sum(c.status == "WARN" for c in check_list)
    n_fail = sum(c.status == "FAIL" for c in check_list)
    n_unk = sum(c.status == "UNKNOWN" for c in check_list)
    overall = "FAIL" if n_fail else ("WARN / UNKNOWN" if (n_warn or n_unk) else "PASS")

    target_label = root.name if root is not None else "CLI check run"
    lines = [
        "# paper-figures QA Audit Report",
        "",
        f"- **Target**: `{target_label}`",
        f"- **Generated (UTC)**: `{datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S')}`",
        f"- **Overall**: **{overall}** (`{n_pass}` PASS · `{n_warn}` WARN · `{n_fail}` FAIL · `{n_unk}` UNKNOWN; total `{len(check_list)}`)",
        "",
    ]
    if file_summary:
        lines.extend([
            "## Per-File Summary",
            "",
            "| File | Format | Dimensions | Font / DPI | Vector / Grayscale | Status |",
            "| :--- | :--- | :--- | :--- | :--- | :--- |",
        ])
        for rel, info in sorted(file_summary.items()):
            lines.append(
                f"| `{rel}` | {info['fmt']} | {info['size']} | {info['font_dpi']} | {info['kind_gray']} | **{info['status']}** |"
            )

    issues = [c for c in check_list if c.status in {"FAIL", "WARN", "UNKNOWN"}]
    if issues:
        grouped: dict[str, list[Check]] = defaultdict(list)
        for c in issues:
            grouped[c.rule or "other"].append(c)
        lines.extend(["", "## Findings & Recommended Fixes", ""])
        for rule, grp in sorted(grouped.items()):
            hint = _FIX_HINTS.get(rule, "Inspect the cited file and rebuild with explicit parameters.")
            lines.append(f"### `{rule}` ({len(grp)} item(s))")
            for c in grp[:12]:
                fname = Path(c.file).name if c.file else ""
                lines.append(f"- **[{c.status}]** `{fname}`: {c.detail}")
            if len(grp) > 12:
                lines.append(f"- *... and {len(grp) - 12} more item(s) omitted; see JSON output for full list.*")
            lines.append(f"- *Fix*: {hint}")
            lines.append("")
    else:
        lines.extend(["", "## Findings", "", "All automated checks passed with zero warnings or errors.", ""])

    png_rels = [rel for rel in sorted(file_summary) if rel.lower().endswith(".png")]
    if png_rels and root is not None:
        lines.extend(["## PNG Previews", ""])
        for rel in png_rels:
            abs_png = root / rel
            try:
                rel_from_report = abs_png.relative_to(rp.resolve().parent).as_posix()
            except ValueError:
                rel_from_report = rel
            lines.append(f"### `{rel}`")
            lines.append(f"![{rel}]({rel_from_report})")
            lines.append("")

    rp.write_text("\n".join(lines), encoding="utf-8")
    return rp
