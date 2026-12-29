"""Safe built-in figure builders registered under `builtin:<name>` (v0.3.0: 12 recipes + composite)."""
from __future__ import annotations

import csv
from pathlib import Path
from typing import Any, Callable

import matplotlib.pyplot as plt
import numpy as np

from .layout import ci_note, footer_note, n_label
from .recipes import (
    annotated_heatmap,
    cdf_roc_plot,
    confusion_heatmap,
    distribution_panel,
    flow_boxes,
    grouped_bar_plot,
    interval_plot,
    line_with_band,
    multi_line_plot,
    radar_plot,
    scatter_regression_plot,
    stacked_bar_plot,
)
from .spec import FigureSpec, SpecError, resolve_composite_panel_data
from .style import get_theme_spec, layout_metrics, new_figure, panel_label


def _read_csv_rows(data_path: Path | None, spec_id: str, builder_name: str = "") -> list[dict[str, str]]:
    if data_path is None or not data_path.exists():
        raise SpecError(f"{spec_id}: builder '{builder_name}' requires a valid CSV data file")
    with data_path.open(encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))
    if not rows:
        raise SpecError(f"{spec_id}: data file {data_path} has no rows")
    return rows


def _read_matrix_csv(data_path: Path | None, spec_id: str, *, require_square_match: bool = False):
    if data_path is None or not data_path.exists():
        raise SpecError(f"{spec_id}: matrix builder requires a valid CSV data file")
    with data_path.open(encoding="utf-8-sig", newline="") as handle:
        raw_rows = list(csv.reader(handle))
    if len(raw_rows) < 2:
        raise SpecError(f"{spec_id}: matrix CSV {data_path} needs a header row and at least one data row")

    headers = [h.strip() for h in raw_rows[0]]
    if len(headers) < 2:
        raise ValueError(f"{spec_id}: matrix CSV must have a label column plus at least one value column")
    col_labels = headers[1:]
    if any(not c for c in col_labels):
        raise ValueError(f"{spec_id}: matrix CSV contains blank column label(s): {col_labels!r}")
    if len(set(col_labels)) != len(col_labels):
        raise ValueError(f"{spec_id}: matrix CSV contains duplicate column label(s): {col_labels!r}")

    row_labels: list[str] = []
    raw_matrix: list[list[float]] = []
    for line_no, raw_row in enumerate(raw_rows[1:], start=2):
        if len(raw_row) != len(headers):
            raise ValueError(
                f"{spec_id}: matrix CSV row {line_no} has {len(raw_row)} column(s), expected {len(headers)}"
            )
        r_label = raw_row[0].strip()
        if not r_label:
            raise ValueError(f"{spec_id}: matrix CSV row {line_no} has blank row label")
        row_labels.append(r_label)
        raw_matrix.append([float(v) for v in raw_row[1:]])

    if len(set(row_labels)) != len(row_labels):
        raise ValueError(f"{spec_id}: matrix CSV contains duplicate row label(s): {row_labels!r}")

    if require_square_match:
        if set(row_labels) != set(col_labels):
            missing_cols = sorted(set(row_labels) - set(col_labels))
            extra_cols = sorted(set(col_labels) - set(row_labels))
            raise ValueError(
                f"{spec_id}: matrix row and column labels do not match "
                f"(missing_cols={missing_cols}, extra_cols={extra_cols})"
            )
        col_index = {c: idx for idx, c in enumerate(col_labels)}
        aligned = [[raw_matrix[ri][col_index[lbl]] for lbl in row_labels] for ri in range(len(row_labels))]
        return row_labels, row_labels, np.asarray(aligned, dtype=float)
    return row_labels, col_labels, np.asarray(raw_matrix, dtype=float)


def _eff_width(p: dict[str, Any]) -> float:
    from .style import current_style

    w = p.get("width_mm")
    return float(current_style().width_full_mm if w is None else w)


# ---------------------------------------------------------------------------
# Per-axes renderers (shared by standalone builders AND `builtin:composite`)
# ---------------------------------------------------------------------------
def _render_interval_on_ax(ax, p: dict[str, Any], data_path: Path | None, spec_id: str, *, narrow: bool = False):
    rows = _read_csv_rows(data_path, spec_id, "builtin:interval")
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
    baseline = float(p["baseline"]) if p.get("baseline") is not None else None
    center = float(p["center"]) if p.get("center") is not None else None
    ts = get_theme_spec()
    colors = [ts["series"][i % len(ts["series"])] for i in range(len(labels))] if p.get("use_series_colors", False) else None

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
    return labels, baseline


def _render_distribution_on_ax(ax, p: dict[str, Any], data_path: Path | None, spec_id: str):
    rows = _read_csv_rows(data_path, spec_id, "builtin:distribution")
    groups: dict[str, list[float]] = {}
    for row in rows:
        g = row["group"]
        val_str = (row.get("value") or "").strip()
        groups.setdefault(g, [])
        if val_str:
            groups[g].append(float(val_str))
    distribution_panel(
        ax,
        groups,
        ylabel=str(p.get("ylabel", "Value")),
        title=p.get("title"),
        allow_empty=bool(p.get("allow_empty", False)),
        drop_nonfinite=bool(p.get("drop_nonfinite", False)),
        seed=int(p.get("seed", 20261229)),
    )


def _render_trend_on_ax(ax, p: dict[str, Any], data_path: Path | None, spec_id: str, *, w_eff: float):
    rows = _read_csv_rows(data_path, spec_id, "builtin:trend")
    x = [float(r["x"]) for r in rows]
    y = [float(r["y"]) for r in rows]
    has_band = ("low" in rows[0] and "high" in rows[0]) and not bool(p.get("no_band", False))
    low = [float(r["low"]) for r in rows] if has_band else None
    high = [float(r["high"]) for r in rows] if has_band else None
    line_with_band(
        ax,
        x, y, low, high,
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


def _render_multi_trend_on_ax(ax, p: dict[str, Any], data_path: Path | None, spec_id: str):
    rows = _read_csv_rows(data_path, spec_id, "builtin:multi_trend")
    headers = list(rows[0].keys())
    x_col = headers[0]
    x = [float(r[x_col]) for r in rows]
    series = {col: [float(r[col]) for r in rows] for col in headers[1:]}
    crossing_xy = tuple(p["crossing_xy"]) if p.get("crossing_xy") else None
    multi_line_plot(
        ax, x, series,
        xlabel=str(p.get("xlabel", x_col)),
        ylabel=str(p.get("ylabel", "Value")),
        title=p.get("title"),
        subtitle=p.get("subtitle"),
        crossing_note=p.get("crossing_note"),
        crossing_xy=crossing_xy,
        legend_loc=str(p.get("legend_loc", "upper left")),
        direct_labels=bool(p.get("direct_labels", False)),
    )


def _render_matrix_on_ax(ax, p: dict[str, Any], data_path: Path | None, spec_id: str):
    row_labels, _, mat = _read_matrix_csv(data_path, spec_id, require_square_match=True)
    confusion_heatmap(
        ax, mat,
        labels=row_labels,
        col_labels=row_labels,
        mode=str(p.get("mode", "counts")),
        title=p.get("title"),
        subtitle=p.get("subtitle"),
        show_row_totals=bool(p.get("show_row_totals", False)),
        xlabel=str(p.get("xlabel", "Predicted")),
        ylabel=str(p.get("ylabel", "Observed")),
    )


def _render_flow_on_ax(ax, p: dict[str, Any]):
    boxes = p.get("boxes") or [
        {"x": 4, "y": 20, "w": 24, "h": 20, "text": "Input\nManifest", "role": "input"},
        {"x": 38, "y": 20, "w": 24, "h": 20, "text": "Build\nFigures", "role": "process"},
        {"x": 72, "y": 20, "w": 24, "h": 20, "text": "QA Check\n& Registry", "role": "output"},
    ]
    arrows = p.get("arrows") or [
        (28, 30, 38, 30, False),
        (62, 30, 72, 30, False),
    ]
    flow_boxes(
        ax, boxes=boxes, arrows=arrows,
        xlim=tuple(p.get("xlim", (0, 100))),
        ylim=tuple(p.get("ylim", (0, 60))),
        title=p.get("title"),
    )


def _render_bar_grouped_on_ax(ax, p: dict[str, Any], data_path: Path | None, spec_id: str):
    rows = _read_csv_rows(data_path, spec_id, "builtin:bar_grouped")
    keys = list(rows[0].keys())
    if {"category", "series", "value"}.issubset(keys):
        cats = list(dict.fromkeys(r["category"] for r in rows))
        sers = list(dict.fromkeys(r["series"] for r in rows))
        val_map = {(r["category"], r["series"]): float(r["value"]) for r in rows}
        series = {s: [val_map[(c, s)] for c in cats] for s in sers}
        errors = None
        if "err" in keys:
            err_map = {(r["category"], r["series"]): float(r["err"]) for r in rows}
            errors = {s: [err_map[(c, s)] for c in cats] for s in sers}
        elif {"low", "high"}.issubset(keys):
            lo_map = {(r["category"], r["series"]): float(r["value"]) - float(r["low"]) for r in rows}
            hi_map = {(r["category"], r["series"]): float(r["high"]) - float(r["value"]) for r in rows}
            errors = {s: ([lo_map[(c, s)] for c in cats], [hi_map[(c, s)] for c in cats]) for s in sers}
    else:
        cat_col = keys[0]
        cats = [r[cat_col] for r in rows]
        series = {col: [float(r[col]) for r in rows] for col in keys[1:]}
        errors = None

    brackets = p.get("significance_brackets")
    if brackets:
        brackets = [(float(b[0]), float(b[1]), float(b[2]), str(b[3])) for b in brackets]
    grouped_bar_plot(
        ax, cats, series,
        errors=errors,
        xlabel=str(p.get("xlabel", "")),
        ylabel=str(p.get("ylabel", "Score")),
        title=p.get("title"),
        subtitle=p.get("subtitle"),
        highlight=p.get("highlight"),
        value_fmt=str(p.get("value_fmt", "{v:.1f}")),
        show_values=bool(p.get("show_values", True)),
        horizontal=bool(p.get("horizontal", False)),
        significance_brackets=brackets,
        legend_loc=str(p.get("legend_loc", "upper center")),
        legend_ncol=p.get("legend_ncol"),
        ylim=tuple(float(v) for v in p["ylim"]) if p.get("ylim") else None,
    )


def _render_stacked_bar_on_ax(ax, p: dict[str, Any], data_path: Path | None, spec_id: str):
    rows = _read_csv_rows(data_path, spec_id, "builtin:stacked_bar")
    keys = list(rows[0].keys())
    cat_col = keys[0]
    cats = [r[cat_col] for r in rows]
    comps = {col: [float(r[col]) for r in rows] for col in keys[1:]}
    stacked_bar_plot(
        ax, cats, comps,
        normalize=bool(p.get("normalize", True)),
        xlabel=str(p.get("xlabel", "")),
        ylabel=str(p.get("ylabel", "")),
        title=p.get("title"),
        subtitle=p.get("subtitle"),
        label_threshold=float(p.get("label_threshold", 7.0)),
        fmt=p.get("fmt"),
    )


def _render_scatter_reg_on_ax(ax, p: dict[str, Any], data_path: Path | None, spec_id: str):
    rows = _read_csv_rows(data_path, spec_id, "builtin:scatter_reg")
    keys = list(rows[0].keys())
    x_col = str(p.get("x_col", "x" if "x" in keys else keys[0]))
    y_col = str(p.get("y_col", "y" if "y" in keys else keys[1]))
    xs = [float(r[x_col]) for r in rows]
    ys = [float(r[y_col]) for r in rows]
    groups = [r["group"] for r in rows] if "group" in keys else None
    labels = [r["label"] for r in rows] if "label" in keys else None
    scatter_regression_plot(
        ax, xs, ys,
        groups=groups,
        labels=labels,
        xlabel=str(p.get("xlabel", x_col)),
        ylabel=str(p.get("ylabel", y_col)),
        title=p.get("title"),
        subtitle=p.get("subtitle"),
        regression=bool(p.get("regression", True)),
        show_stats=bool(p.get("show_stats", True)),
        pareto=p.get("pareto"),
        highlight_label=p.get("highlight_label"),
        legend_loc=str(p.get("legend_loc", "best")),
    )


def _render_heatmap_on_ax(ax, p: dict[str, Any], data_path: Path | None, spec_id: str):
    row_labels, col_labels, mat = _read_matrix_csv(data_path, spec_id, require_square_match=False)
    annotated_heatmap(
        ax, mat, row_labels, col_labels,
        diverging=bool(p.get("diverging", False)),
        center=float(p.get("center", 0.0)),
        cmap=p.get("cmap"),
        vmin=float(p["vmin"]) if p.get("vmin") is not None else None,
        vmax=float(p["vmax"]) if p.get("vmax") is not None else None,
        fmt=str(p.get("fmt", "{v:.2f}")),
        mask_upper=bool(p.get("mask_upper", False)),
        colorbar=bool(p.get("colorbar", True)),
        colorbar_label=str(p.get("colorbar_label", "")),
        xlabel=str(p.get("xlabel", "")),
        ylabel=str(p.get("ylabel", "")),
        title=p.get("title"),
        subtitle=p.get("subtitle"),
        rotate_xticks=bool(p.get("rotate_xticks", False)),
    )


def _render_radar_on_ax(ax, p: dict[str, Any], data_path: Path | None, spec_id: str):
    rows = _read_csv_rows(data_path, spec_id, "builtin:radar")
    keys = list(rows[0].keys())
    m_col = keys[0]
    metrics = [r[m_col] for r in rows]
    series = {col: [float(r[col]) for r in rows] for col in keys[1:]}
    radar_plot(
        ax, metrics, series,
        vmin=float(p.get("vmin", 0.0)),
        vmax=float(p["vmax"]) if p.get("vmax") is not None else None,
        highlight=p.get("highlight"),
        title=p.get("title"),
        subtitle=p.get("subtitle"),
        legend_loc=str(p.get("legend_loc", "upper right")),
    )


def _render_cdf_roc_on_ax(ax, p: dict[str, Any], data_path: Path | None, spec_id: str):
    rows = _read_csv_rows(data_path, spec_id, "builtin:cdf_roc")
    keys = list(rows[0].keys())
    mode = str(p.get("mode", "roc")).lower()
    curves: dict[str, Any] = {}
    if mode == "roc":
        if {"fpr", "tpr", "model"}.issubset(keys):
            for r in rows:
                curves.setdefault(r["model"], ([], []))
                curves[r["model"]][0].append(float(r["fpr"]))
                curves[r["model"]][1].append(float(r["tpr"]))
        elif "fpr" in keys:
            fpr_vals = [float(r["fpr"]) for r in rows]
            for col in keys[1:]:
                curves[col] = (fpr_vals, [float(r[col]) for r in rows])
        else:
            raise ValueError(f"{spec_id}: ROC CSV needs 'fpr,tpr,model' or 'fpr,<model1>,...' columns")
    else:
        if {"value", "group"}.issubset(keys):
            for r in rows:
                curves.setdefault(r["group"], []).append(float(r["value"]))
        else:
            val_col = "value" if "value" in keys else keys[0]
            curves[val_col] = [float(r[val_col]) for r in rows]

    q_raw = p.get("quantiles", [0.5, 0.95])
    quantiles = [float(q) for q in q_raw] if q_raw else None
    cdf_roc_plot(
        ax, curves,
        mode=mode,
        xlabel=str(p.get("xlabel", "")),
        ylabel=str(p.get("ylabel", "")),
        title=p.get("title"),
        subtitle=p.get("subtitle"),
        show_youden=bool(p.get("show_youden", True)),
        quantiles=quantiles,
        highlight=p.get("highlight"),
        legend_loc=p.get("legend_loc"),
    )


# ---------------------------------------------------------------------------
# Standalone built-in builders
# ---------------------------------------------------------------------------
def build_interval(spec: FigureSpec, data_path: Path | None = None):
    p = spec.params
    w_eff = _eff_width(p)
    narrow = w_eff < 95.0
    rows = _read_csv_rows(data_path, spec.id, spec.builder)
    default_h = max(62.0 if narrow else 58.0, 26.0 + (14.5 if narrow else 12.5) * len(rows))
    fig, ax = new_figure(width_mm=p.get("width_mm"), height_mm=float(p.get("height_mm", default_h)))
    labels, baseline = _render_interval_on_ax(ax, p, data_path, spec.id, narrow=narrow)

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
    right = float(p.get("right", 0.96))
    top = float(p.get("top", 0.80 if (baseline is not None or p.get("title")) else 0.88))
    bottom = float(p.get("bottom", (0.26 if narrow else 0.23) if notes_parts and note_style == "footer" else 0.20))
    fig.subplots_adjust(left=left, right=right, top=top, bottom=bottom)
    return fig


def build_distribution(spec: FigureSpec, data_path: Path | None = None):
    p = spec.params
    fig, ax = new_figure(width_mm=p.get("width_mm"), height_mm=float(p.get("height_mm", 74.0)))
    _render_distribution_on_ax(ax, p, data_path, spec.id)
    if p.get("note"):
        footer_note(fig, str(p["note"]), x=0.03, y=0.015)
        fig.subplots_adjust(left=0.11, right=0.97, top=0.88, bottom=0.22)
    else:
        fig.tight_layout()
    return fig


def build_trend(spec: FigureSpec, data_path: Path | None = None):
    p = spec.params
    w_eff = _eff_width(p)
    narrow = w_eff < 95.0
    fig, ax = new_figure(width_mm=p.get("width_mm"), height_mm=float(p.get("height_mm", 62.0 if narrow else 68.0)))
    _render_trend_on_ax(ax, p, data_path, spec.id, w_eff=w_eff)
    fig.tight_layout(pad=0.9 if narrow else 1.1)
    return fig


def build_multi_trend(spec: FigureSpec, data_path: Path | None = None):
    p = spec.params
    w_eff = _eff_width(p)
    narrow = w_eff < 95.0
    fig, ax = new_figure(width_mm=p.get("width_mm"), height_mm=float(p.get("height_mm", 62.0 if narrow else 68.0)))
    _render_multi_trend_on_ax(ax, p, data_path, spec.id)
    fig.tight_layout(pad=0.9 if narrow else 1.1)
    return fig


def build_matrix(spec: FigureSpec, data_path: Path | None = None):
    p = spec.params
    width_mm = p.get("width_mm", 82.0)
    narrow = float(width_mm) < 95.0
    fig, ax = new_figure(width_mm=width_mm, height_mm=float(p.get("height_mm", 66.0 if narrow else 72.0)))
    _render_matrix_on_ax(ax, p, data_path, spec.id)
    fig.tight_layout(pad=0.9 if narrow else 1.1)
    return fig


def build_flow(spec: FigureSpec, data_path: Path | None = None):
    p = spec.params
    fig, ax = new_figure(width_mm=p.get("width_mm"), height_mm=float(p.get("height_mm", 56.0)))
    _render_flow_on_ax(ax, p)
    fig.tight_layout(pad=0.6)
    return fig


def build_bar_grouped(spec: FigureSpec, data_path: Path | None = None):
    p = spec.params
    w_eff = _eff_width(p)
    fig, ax = new_figure(width_mm=p.get("width_mm"), height_mm=float(p.get("height_mm", 74.0 if w_eff >= 95 else 66.0)))
    _render_bar_grouped_on_ax(ax, p, data_path, spec.id)
    fig.tight_layout(pad=1.0)
    return fig


def build_stacked_bar(spec: FigureSpec, data_path: Path | None = None):
    p = spec.params
    fig, ax = new_figure(width_mm=p.get("width_mm"), height_mm=float(p.get("height_mm", 74.0)))
    _render_stacked_bar_on_ax(ax, p, data_path, spec.id)
    fig.tight_layout(pad=1.0)
    return fig


def build_scatter_reg(spec: FigureSpec, data_path: Path | None = None):
    p = spec.params
    fig, ax = new_figure(width_mm=p.get("width_mm"), height_mm=float(p.get("height_mm", 78.0)))
    _render_scatter_reg_on_ax(ax, p, data_path, spec.id)
    fig.tight_layout(pad=1.0)
    return fig


def build_heatmap(spec: FigureSpec, data_path: Path | None = None):
    p = spec.params
    fig, ax = new_figure(width_mm=p.get("width_mm"), height_mm=float(p.get("height_mm", 82.0)))
    _render_heatmap_on_ax(ax, p, data_path, spec.id)
    fig.tight_layout(pad=1.0)
    return fig


def build_radar(spec: FigureSpec, data_path: Path | None = None):
    p = spec.params
    width_mm = p.get("width_mm", 118.0)
    fig, ax = plt.subplots(
        figsize=(float(width_mm) / 25.4, float(p.get("height_mm", 88.0)) / 25.4),
        subplot_kw={"projection": "polar"},
    )
    _render_radar_on_ax(ax, p, data_path, spec.id)
    fig.subplots_adjust(left=0.10, right=0.74, top=0.80, bottom=0.12)
    return fig


def build_cdf_roc(spec: FigureSpec, data_path: Path | None = None):
    p = spec.params
    fig, ax = new_figure(width_mm=p.get("width_mm"), height_mm=float(p.get("height_mm", 74.0)))
    _render_cdf_roc_on_ax(ax, p, data_path, spec.id)
    fig.tight_layout(pad=1.0)
    return fig


def build_composite(spec: FigureSpec, data_path: Path | None = None, *, spec_path: Path | None = None):
    """Declarative multi-panel figure composed from any combination of built-in sub-recipes."""
    p = spec.params
    panels = list(p.get("panels") or [])
    if not panels:
        raise SpecError(f"{spec.id}: builtin:composite requires 'params.panels'")
    nrows = int(p.get("nrows", 1 if len(panels) <= 2 else 2))
    ncols = int(p.get("ncols", (len(panels) + nrows - 1) // nrows))
    if nrows * ncols < len(panels):
        raise SpecError(f"{spec.id}: grid {nrows}x{ncols} cannot fit {len(panels)} panel(s)")

    w_eff = _eff_width(p)
    h_mm = float(p.get("height_mm", 68.0 * nrows + 6.0))
    fig = plt.figure(figsize=(w_eff / 25.4, h_mm / 25.4))
    gs = fig.add_gridspec(nrows, ncols)

    for pi, pdef in enumerate(panels):
        sub_b = str(pdef["builder"])
        sub_params = dict(pdef.get("params") or {})
        letter = str(pdef.get("label", f"({chr(97 + pi)})"))
        sub_title = pdef.get("title") or sub_params.get("title")
        if sub_b == "builtin:radar":
            ax = fig.add_subplot(gs[pi // ncols, pi % ncols], projection="polar")
        else:
            ax = fig.add_subplot(gs[pi // ncols, pi % ncols])

        if spec_path is not None:
            sub_data = resolve_composite_panel_data(pdef, spec_path, spec.id, pi)
        else:
            sub_data = Path(pdef["data"]) if pdef.get("data") else None

        # Render without duplicating subplot title (panel_label puts it cleanly)
        sub_p_clean = {k: v for k, v in sub_params.items() if k not in {"title", "subtitle"}}
        sub_w = w_eff / ncols
        if sub_b == "builtin:interval":
            _render_interval_on_ax(ax, sub_p_clean, sub_data, f"{spec.id}.panels[{pi}]", narrow=sub_w < 95.0)
        elif sub_b == "builtin:distribution":
            _render_distribution_on_ax(ax, sub_p_clean, sub_data, f"{spec.id}.panels[{pi}]")
        elif sub_b == "builtin:trend":
            _render_trend_on_ax(ax, sub_p_clean, sub_data, f"{spec.id}.panels[{pi}]", w_eff=sub_w)
        elif sub_b == "builtin:multi_trend":
            _render_multi_trend_on_ax(ax, sub_p_clean, sub_data, f"{spec.id}.panels[{pi}]")
        elif sub_b == "builtin:matrix":
            _render_matrix_on_ax(ax, sub_p_clean, sub_data, f"{spec.id}.panels[{pi}]")
        elif sub_b == "builtin:flow":
            _render_flow_on_ax(ax, sub_p_clean)
        elif sub_b == "builtin:bar_grouped":
            _render_bar_grouped_on_ax(ax, sub_p_clean, sub_data, f"{spec.id}.panels[{pi}]")
        elif sub_b == "builtin:stacked_bar":
            _render_stacked_bar_on_ax(ax, sub_p_clean, sub_data, f"{spec.id}.panels[{pi}]")
        elif sub_b == "builtin:scatter_reg":
            _render_scatter_reg_on_ax(ax, sub_p_clean, sub_data, f"{spec.id}.panels[{pi}]")
        elif sub_b == "builtin:heatmap":
            _render_heatmap_on_ax(ax, sub_p_clean, sub_data, f"{spec.id}.panels[{pi}]")
        elif sub_b == "builtin:radar":
            _render_radar_on_ax(ax, sub_p_clean, sub_data, f"{spec.id}.panels[{pi}]")
        elif sub_b == "builtin:cdf_roc":
            _render_cdf_roc_on_ax(ax, sub_p_clean, sub_data, f"{spec.id}.panels[{pi}]")
        else:
            raise SpecError(f"{spec.id}.panels[{pi}]: unsupported sub-builder {sub_b!r}")

        panel_label(ax, letter, sub_title)

    if p.get("title"):
        ts = get_theme_spec()
        lm = layout_metrics(w_eff)
        fig.suptitle(str(p["title"]), fontsize=lm["title"] + 1.0, fontweight="bold", color=ts["ink"], y=0.985)

    fig.subplots_adjust(
        left=float(p.get("left", 0.09)),
        right=float(p.get("right", 0.96)),
        top=float(p.get("top", 0.87 if p.get("title") else 0.91)),
        bottom=float(p.get("bottom", 0.10)),
        wspace=float(p.get("wspace", 0.36)),
        hspace=float(p.get("hspace", 0.44)),
    )
    if p.get("note"):
        footer_note(fig, str(p["note"]), x=0.02, y=0.01)
    return fig


BUILTIN_REGISTRY: dict[str, Callable[..., Any]] = {
    "builtin:interval": build_interval,
    "builtin:distribution": build_distribution,
    "builtin:trend": build_trend,
    "builtin:multi_trend": build_multi_trend,
    "builtin:matrix": build_matrix,
    "builtin:flow": build_flow,
    "builtin:bar_grouped": build_bar_grouped,
    "builtin:stacked_bar": build_stacked_bar,
    "builtin:scatter_reg": build_scatter_reg,
    "builtin:heatmap": build_heatmap,
    "builtin:radar": build_radar,
    "builtin:cdf_roc": build_cdf_roc,
    "builtin:composite": build_composite,
}
