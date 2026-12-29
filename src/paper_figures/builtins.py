"""Safe built-in figure builders registered under `builtin:<name>` (Round 3 visual upgrade)."""
from __future__ import annotations

import csv
from pathlib import Path
from typing import Any, Callable

import numpy as np

from .layout import ci_note, footer_note, n_label
from .recipes import (
    confusion_heatmap,
    distribution_panel,
    flow_boxes,
    interval_plot,
    line_with_band,
    multi_line_plot,
)
from .spec import FigureSpec, SpecError
from .style import WIDTH_FULL_MM, get_theme_spec, layout_metrics, new_figure


def _read_csv_rows(data_path: Path | None, spec: FigureSpec) -> list[dict[str, str]]:
    if data_path is None or not data_path.exists():
        raise SpecError(f"{spec.id}: builder '{spec.builder}' requires a valid CSV data file")
    with data_path.open(encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))
    if not rows:
        raise SpecError(f"{spec.id}: data file {data_path} has no rows")
    return rows


def build_interval(spec: FigureSpec, data_path: Path | None = None):
    rows = _read_csv_rows(data_path, spec)
    p = spec.params
    sort_by = str(p.get("sort_by", "estimate_desc")).lower()
    if sort_by == "estimate_desc":
        rows = sorted(rows, key=lambda r: float(r["estimate"]), reverse=True)
    elif sort_by == "estimate_asc":
        rows = sorted(rows, key=lambda r: float(r["estimate"]))
    elif sort_by == "span_desc":
        rows = sorted(rows, key=lambda r: float(r["high"]) - float(r["low"]), reverse=True)

    labels = [r["label"] for r in rows]
    estimate = [float(r["estimate"]) for r in rows]
    low = [float(r["low"]) for r in rows]
    high = [float(r["high"]) for r in rows]

    width_mm = p.get("width_mm")
    w_eff = WIDTH_FULL_MM if width_mm is None else float(width_mm)
    narrow = w_eff < 95.0
    default_h = max(62.0 if narrow else 58.0, 26.0 + (14.5 if narrow else 12.5) * len(rows))
    height_mm = float(p.get("height_mm", default_h))
    baseline = p.get("baseline")
    if baseline is not None:
        baseline = float(baseline)
    center = p.get("center")
    if center is not None:
        center = float(center)

    ts = get_theme_spec()
    fig, ax = new_figure(width_mm=width_mm, height_mm=height_mm)
    colors = None
    if p.get("use_series_colors", False):
        colors = [ts["series"][i % len(ts["series"])] for i in range(len(labels))]

    interval_plot(
        ax,
        labels=labels,
        estimate=estimate,
        low=low,
        high=high,
        colors=colors,
        baseline=baseline,
        baseline_label=p.get("baseline_label"),
        xlabel=str(p.get("xlabel", "Estimate")),
        ylabel=str(p.get("ylabel", "")),
        value_format=str(p.get("value_format", "{est:.2f}")),
        title=p.get("title"),
        highlight=p.get("highlight"),
        show_caps=bool(p.get("show_caps", True)),
        align_values=bool(p.get("align_values", True)),
        value_col_label=p.get("value_col_label"),
        center=center,
        wrap_labels=bool(p.get("wrap_labels", narrow or max(len(str(x)) for x in labels) > 16)),
    )

    notes_parts: list[str] = []
    if "n" in p:
        notes_parts.append(f"n = {int(p['n'])}" + (f" {p['n_unit']}" if p.get("n_unit") else ""))
    if "ci_note" in p:
        notes_parts.append(str(p["ci_note"]))

    note_style = str(p.get("note_style", "footer")).lower()
    if notes_parts:
        if note_style == "corner":
            if "n" in p:
                n_label(ax, int(p["n"]), unit=str(p.get("n_unit", "")), loc=str(p.get("note_loc", "lower right")))
            if "ci_note" in p:
                ci_note(ax, str(p["ci_note"]), loc=str(p.get("note_loc", "lower right")))
        else:
            footer_note(fig, "  |  ".join(notes_parts), x=0.03, y=0.02)

    has_long = any(len(str(x)) > 14 or any(ord(c) > 0x2E7F for c in str(x)) for x in labels)
    left = float(p.get("left", (0.36 if narrow else 0.30) if has_long else (0.28 if narrow else 0.21)))
    right = float(p.get("right", 0.96 if narrow else 0.96))
    top = float(p.get("top", 0.80 if (baseline is not None or p.get("title")) else 0.88))
    bottom = float(p.get("bottom", (0.26 if narrow else 0.23) if notes_parts and note_style == "footer" else 0.20))
    fig.subplots_adjust(left=left, right=right, top=top, bottom=bottom)
    return fig


def build_distribution(spec: FigureSpec, data_path: Path | None = None):
    rows = _read_csv_rows(data_path, spec)
    p = spec.params
    groups: dict[str, list[float]] = {}
    for row in rows:
        g = row["group"]
        val_str = (row.get("value") or "").strip()
        groups.setdefault(g, [])
        if val_str:
            groups[g].append(float(val_str))
    fig, ax = new_figure(width_mm=p.get("width_mm"), height_mm=float(p.get("height_mm", 74.0)))
    distribution_panel(
        ax,
        groups,
        ylabel=str(p.get("ylabel", "Value")),
        title=p.get("title"),
        allow_empty=bool(p.get("allow_empty", False)),
        drop_nonfinite=bool(p.get("drop_nonfinite", False)),
        seed=int(p.get("seed", 20261229)),
    )
    if p.get("note"):
        footer_note(fig, str(p["note"]), x=0.03, y=0.015)
        fig.subplots_adjust(left=0.11, right=0.97, top=0.88, bottom=0.22)
    else:
        fig.tight_layout()
    return fig


def build_trend(spec: FigureSpec, data_path: Path | None = None):
    rows = _read_csv_rows(data_path, spec)
    p = spec.params
    x = [float(r["x"]) for r in rows]
    y = [float(r["y"]) for r in rows]
    has_band = ("low" in rows[0] and "high" in rows[0]) and not bool(p.get("no_band", False))
    low = [float(r["low"]) for r in rows] if has_band else None
    high = [float(r["high"]) for r in rows] if has_band else None

    width_mm = p.get("width_mm")
    w_eff = WIDTH_FULL_MM if width_mm is None else float(width_mm)
    narrow = w_eff < 95.0
    fig, ax = new_figure(width_mm=width_mm, height_mm=float(p.get("height_mm", 62.0 if narrow else 68.0)))
    line_with_band(
        ax,
        x,
        y,
        low,
        high,
        label=p.get("label"),
        step=bool(p.get("step", False)),
        allow_gaps=bool(p.get("allow_gaps", False)),
        highlight_peak=bool(p.get("highlight_peak", False)),
        peak_label_fmt=str(p.get("peak_label_fmt", "Peak: {y:.2f} (x={x:g})")),
        show_sparse_markers=bool(p.get("show_sparse_markers", True)),
        discrete_xticks=bool(p.get("discrete_xticks", False)),
    )
    lm = layout_metrics(w_eff)
    ts = get_theme_spec()
    ax.set_xlabel(str(p.get("xlabel", "X")), fontsize=lm["label"], color=ts["ink"])
    ax.set_ylabel(str(p.get("ylabel", "Y")), fontsize=lm["label"], color=ts["ink"])
    if p.get("title"):
        ax.set_title(str(p["title"]), fontsize=lm["title"], fontweight="bold", pad=8, color=ts["ink"])
    if p.get("label"):
        ax.legend(loc=str(p.get("legend_loc", "best")), fontsize=lm["legend"], frameon=False)
    fig.tight_layout(pad=0.9 if narrow else 1.1)
    return fig


def build_multi_trend(spec: FigureSpec, data_path: Path | None = None):
    rows = _read_csv_rows(data_path, spec)
    p = spec.params
    headers = list(rows[0].keys())
    x_col = headers[0]
    x = [float(r[x_col]) for r in rows]
    series = {col: [float(r[col]) for r in rows] for col in headers[1:]}
    width_mm = p.get("width_mm")
    w_eff = WIDTH_FULL_MM if width_mm is None else float(width_mm)
    narrow = w_eff < 95.0
    fig, ax = new_figure(width_mm=width_mm, height_mm=float(p.get("height_mm", 62.0 if narrow else 68.0)))
    crossing_xy = tuple(p["crossing_xy"]) if p.get("crossing_xy") else None
    multi_line_plot(
        ax,
        x,
        series,
        xlabel=str(p.get("xlabel", x_col)),
        ylabel=str(p.get("ylabel", "Value")),
        title=p.get("title"),
        crossing_note=p.get("crossing_note"),
        crossing_xy=crossing_xy,
        legend_loc=str(p.get("legend_loc", "upper left")),
    )
    fig.tight_layout(pad=0.9 if narrow else 1.1)
    return fig


def build_matrix(spec: FigureSpec, data_path: Path | None = None):
    if data_path is None or not data_path.exists():
        raise SpecError(f"{spec.id}: builder '{spec.builder}' requires a valid CSV data file")
    with data_path.open(encoding="utf-8-sig", newline="") as handle:
        raw_rows = list(csv.reader(handle))
    if len(raw_rows) < 2:
        raise SpecError(f"{spec.id}: matrix CSV {data_path} needs a header row and at least one data row")

    headers = [h.strip() for h in raw_rows[0]]
    if len(headers) < 2:
        raise ValueError(f"{spec.id}: matrix CSV must have a label column plus at least one value column")
    col_labels = headers[1:]
    if any(not c for c in col_labels):
        raise ValueError(f"{spec.id}: matrix CSV contains blank column label(s): {col_labels!r}")
    if len(set(col_labels)) != len(col_labels):
        raise ValueError(f"{spec.id}: matrix CSV contains duplicate column label(s): {col_labels!r}")

    row_labels: list[str] = []
    raw_matrix: list[list[float]] = []
    for line_no, raw_row in enumerate(raw_rows[1:], start=2):
        if len(raw_row) != len(headers):
            raise ValueError(
                f"{spec.id}: matrix CSV row {line_no} has {len(raw_row)} column(s), expected {len(headers)}"
            )
        r_label = raw_row[0].strip()
        if not r_label:
            raise ValueError(f"{spec.id}: matrix CSV row {line_no} has blank row label")
        row_labels.append(r_label)
        raw_matrix.append([float(v) for v in raw_row[1:]])

    if len(set(row_labels)) != len(row_labels):
        raise ValueError(f"{spec.id}: matrix CSV contains duplicate row label(s): {row_labels!r}")
    if set(row_labels) != set(col_labels):
        missing_cols = sorted(set(row_labels) - set(col_labels))
        extra_cols = sorted(set(col_labels) - set(row_labels))
        raise ValueError(
            f"{spec.id}: matrix row and column labels do not match "
            f"(missing_cols={missing_cols}, extra_cols={extra_cols})"
        )

    col_index = {c: idx for idx, c in enumerate(col_labels)}
    aligned_matrix = [
        [raw_matrix[r_i][col_index[lbl]] for lbl in row_labels]
        for r_i in range(len(row_labels))
    ]

    p = spec.params
    width_mm = p.get("width_mm", 82.0)
    narrow = float(width_mm) < 95.0
    fig, ax = new_figure(width_mm=width_mm, height_mm=float(p.get("height_mm", 66.0 if narrow else 72.0)))
    confusion_heatmap(
        ax,
        np.asarray(aligned_matrix, dtype=float),
        labels=row_labels,
        col_labels=row_labels,
        mode=str(p.get("mode", "counts")),
        title=p.get("title"),
        subtitle=p.get("subtitle"),
        show_row_totals=bool(p.get("show_row_totals", False)),
        xlabel=str(p.get("xlabel", "Predicted")),
        ylabel=str(p.get("ylabel", "Observed")),
    )
    fig.tight_layout(pad=0.9 if narrow else 1.1)
    return fig


def build_flow(spec: FigureSpec, data_path: Path | None = None):
    p = spec.params
    boxes = p.get("boxes") or [
        {"x": 4, "y": 20, "w": 24, "h": 20, "text": "Input\nManifest", "role": "input"},
        {"x": 38, "y": 20, "w": 24, "h": 20, "text": "Build\nFigures", "role": "process"},
        {"x": 72, "y": 20, "w": 24, "h": 20, "text": "QA Check\n& Registry", "role": "output"},
    ]
    arrows = p.get("arrows") or [
        (28, 30, 38, 30, False),
        (62, 30, 72, 30, False),
    ]
    fig, ax = new_figure(width_mm=p.get("width_mm"), height_mm=float(p.get("height_mm", 56.0)))
    flow_boxes(
        ax,
        boxes=boxes,
        arrows=arrows,
        xlim=tuple(p.get("xlim", (0, 100))),
        ylim=tuple(p.get("ylim", (0, 60))),
        title=p.get("title"),
    )
    fig.tight_layout(pad=0.6)
    return fig


BUILTIN_REGISTRY: dict[str, Callable[[FigureSpec, Path | None], Any]] = {
    "builtin:interval": build_interval,
    "builtin:distribution": build_distribution,
    "builtin:trend": build_trend,
    "builtin:multi_trend": build_multi_trend,
    "builtin:matrix": build_matrix,
    "builtin:flow": build_flow,
}
