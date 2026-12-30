"""Trend, uncertainty band, and multi-series plots (P1-07, P0-08, VIS-03, VIS-06)."""
from __future__ import annotations

from typing import Any

import numpy as np

from ..style import WIDTH_FULL_MM, get_theme_spec, layout_metrics, set_title_block
from ._validate import as_float, same_length
from .annotations import direct_end_labels


def _contiguous_runs(mask: np.ndarray) -> list[slice]:
    runs: list[slice] = []
    start: int | None = None
    for idx, valid in enumerate(mask):
        if valid and start is None:
            start = idx
        elif not valid and start is not None:
            runs.append(slice(start, idx))
            start = None
    if start is not None:
        runs.append(slice(start, len(mask)))
    return runs


def line_with_band(
    ax,
    x,
    y,
    low=None,
    high=None,
    label: str | None = None,
    color: str | None = None,
    step: bool = False,
    allow_gaps: bool = False,
    require_y_in_band: bool = True,
    marker: str | None = None,
    linestyle: str = "-",
    highlight_peak: bool = False,
    peak_label_fmt: str = "Peak: {y:.2f} (x={x:g})",
    show_sparse_markers: bool = True,
    discrete_xticks: bool = False,
    log_x: bool = False,
    log_y: bool = False,
):
    """Plot a central trend line with optional uncertainty band.

    When `low` and `high` are both `None`, plots only the central observed line
    (no fabricated confidence band — e.g. F03). Preserves exact `step='post'`
    alignment and NaN gap splitting (`P1-07`).
    """
    ts = get_theme_spec()
    fig_w = ax.figure.get_size_inches()[0] * 25.4 if ax.figure else WIDTH_FULL_MM
    lm = layout_metrics(fig_w)
    line_color = color or ts["primary"]

    x_arr = as_float(x, "x", allow_nan=False)
    y_arr = as_float(y, "y", allow_nan=allow_gaps)
    has_band = (low is not None) or (high is not None)
    if (low is None) != (high is None):
        raise ValueError("low and high must either both be provided or both be None")

    if has_band:
        lo_arr = as_float(low, "low", allow_nan=allow_gaps)
        hi_arr = as_float(high, "high", allow_nan=allow_gaps)
        same_length(x=x_arr, y=y_arr, low=lo_arr, high=hi_arr)
    else:
        same_length(x=x_arr, y=y_arr)
        lo_arr = None
        hi_arr = None

    if len(x_arr) > 1 and np.any(np.diff(x_arr) <= 0):
        raise ValueError("x must be strictly increasing (no reversals or duplicates)")

    if has_band:
        valid_mask = np.isfinite(y_arr) & np.isfinite(lo_arr) & np.isfinite(hi_arr)
    else:
        valid_mask = np.isfinite(y_arr)
    if not np.any(valid_mask):
        raise ValueError("no finite observations to plot")

    if has_band:
        if np.any(lo_arr[valid_mask] > hi_arr[valid_mask]):
            raise ValueError("low must not exceed high")
        if require_y_in_band and (
            np.any(y_arr[valid_mask] < lo_arr[valid_mask])
            or np.any(y_arr[valid_mask] > hi_arr[valid_mask])
        ):
            raise ValueError("y must lie inside [low, high]")

    if log_x and np.any(x_arr <= 0):
        raise ValueError("log_x=True requires all x values to be strictly positive (> 0)")
    if log_y:
        if np.any(y_arr[valid_mask] <= 0):
            raise ValueError("log_y=True requires all y values to be strictly positive (> 0)")
        if has_band and (np.any(lo_arr[valid_mask] <= 0) or np.any(hi_arr[valid_mask] <= 0)):
            raise ValueError("log_y=True requires band low and high values to be strictly positive (> 0)")

    ax.grid(axis="y", color=ts["grid"], ls=ts["grid_ls"], lw=0.55, alpha=ts["grid_alpha"], zorder=0)
    ax.set_axisbelow(True)
    ax.spines["left"].set_color(ts["spine_color"])
    ax.spines["bottom"].set_color(ts["spine_color"])

    use_marker = marker
    if use_marker is None and show_sparse_markers and len(x_arr) <= 12:
        use_marker = "o"

    runs = _contiguous_runs(valid_mask)
    first_label = label
    for seg in runs:
        sx, sy = x_arr[seg], y_arr[seg]
        if len(sx) == 1:
            if has_band:
                ax.plot([sx[0], sx[0]], [lo_arr[seg][0], hi_arr[seg][0]], color=line_color, lw=1.2, alpha=0.6)
            ax.plot(sx, sy, marker=use_marker or "o", ms=lm["marker_ms"], color=line_color, mec="white", mew=0.8, label=first_label, zorder=4)
        else:
            if has_band:
                ax.fill_between(
                    sx,
                    lo_arr[seg],
                    hi_arr[seg],
                    step="post" if step else None,
                    color=line_color,
                    alpha=0.14,
                    lw=0,
                    zorder=2,
                )
            plot_kw = dict(
                color=line_color,
                lw=ts["lw_main"],
                ls=linestyle,
                marker=use_marker,
                ms=lm["marker_ms"] if use_marker else 0,
                mec="white" if use_marker else line_color,
                mew=0.85 if use_marker else 0,
                label=first_label,
                zorder=4,
            )
            if step:
                ax.step(sx, sy, where="post", **plot_kw)
            else:
                ax.plot(sx, sy, **plot_kw)
        first_label = None

    if log_x:
        ax.set_xscale("log")
        if len(x_arr) > 1:
            ax.set_xlim(float(x_arr[0]) / 1.12, float(x_arr[-1]) * 1.12)
    elif discrete_xticks or (len(x_arr) <= 8 and np.allclose(x_arr, np.round(x_arr))):
        ax.set_xticks(x_arr)
        ax.set_xticklabels([f"{val:g}" for val in x_arr], fontsize=lm["tick"])
        if len(x_arr) > 1:
            xspan = float(x_arr[-1] - x_arr[0])
            ax.set_xlim(float(x_arr[0]) - 0.06 * xspan, float(x_arr[-1]) + 0.06 * xspan)
    ax.tick_params(axis="both", labelsize=lm["tick"], colors=ts["axis"])

    # Gentle y headroom when plotting without band or with peak annotation
    y_vals = y_arr[valid_mask]
    if has_band:
        y_lo = float(np.min(lo_arr[valid_mask]))
        y_hi = float(np.max(hi_arr[valid_mask]))
    else:
        y_lo = float(np.min(y_vals))
        y_hi = float(np.max(y_vals))
    if log_y:
        ax.set_yscale("log")
        ax.set_ylim(y_lo / 1.18, y_hi * (1.45 if highlight_peak else 1.22))
    else:
        yspan = max(y_hi - y_lo, 0.5)
        ax.set_ylim(y_lo - 0.14 * yspan, y_hi + (0.30 if highlight_peak else 0.16) * yspan)

    if highlight_peak:
        valid_indices = np.where(valid_mask)[0]
        peak_idx = valid_indices[int(np.argmax(y_arr[valid_indices]))]
        px, py = float(x_arr[peak_idx]), float(y_arr[peak_idx])
        ax.plot(px, py, marker="o", ms=lm["marker_highlight_ms"] + 0.6, color=ts["accent"], mec="white", mew=1.0, zorder=5)
        ax.annotate(
            peak_label_fmt.format(x=px, y=py),
            xy=(px, py),
            xytext=(0, 9),
            textcoords="offset points",
            ha="center",
            va="bottom",
            fontsize=lm["value"],
            fontweight="bold",
            color=ts["accent"],
            zorder=6,
        )
    return ax


def multi_line_plot(
    ax,
    x,
    series: dict[str, Any],
    *,
    xlabel: str = "",
    ylabel: str = "",
    title: str | None = None,
    subtitle: str | None = None,
    crossing_note: str | None = None,
    crossing_xy: tuple[float, float] | None = None,
    legend_loc: str = "upper left",
    direct_labels: bool = False,
    log_x: bool = False,
    log_y: bool = False,
):
    """Multi-series line chart with redundant color + linestyle + marker encoding (VIS-06, F12)."""
    ts = get_theme_spec()
    fig_w = ax.figure.get_size_inches()[0] * 25.4 if ax.figure else WIDTH_FULL_MM
    lm = layout_metrics(fig_w)
    x_arr = as_float(x, "x", allow_nan=False)
    if log_x and np.any(x_arr <= 0):
        raise ValueError("log_x=True requires all x values to be strictly positive (> 0)")

    ax.grid(axis="y", color=ts["grid"], ls=ts["grid_ls"], lw=0.55, alpha=ts["grid_alpha"], zorder=0)
    ax.set_axisbelow(True)

    end_items: list[tuple[float, str, str]] = []
    for idx, (name, ys) in enumerate(series.items()):
        y_arr = as_float(ys, name, allow_nan=True)
        same_length(x=x_arr, y=y_arr)
        valid_i = np.where(np.isfinite(y_arr))[0]
        if log_y and valid_i.size > 0 and np.any(y_arr[valid_i] <= 0):
            raise ValueError(f"log_y=True requires all finite y values in series {name!r} to be > 0")
        color = ts["series"][idx % len(ts["series"])]
        ls = ts["linestyles"][idx % len(ts["linestyles"])]
        mk = ts["markers"][idx % len(ts["markers"])]
        ax.plot(
            x_arr,
            y_arr,
            color=color,
            ls=ls,
            lw=ts["lw_main"] if idx == 0 else ts["lw_secondary"] + 0.15,
            marker=mk,
            ms=lm["marker_ms"],
            mec="white",
            mew=0.85,
            label=name,
            zorder=4 + idx,
        )
        valid_i = np.where(np.isfinite(y_arr))[0]
        if valid_i.size > 0:
            end_items.append((float(y_arr[valid_i[-1]]), name, color))

    if crossing_xy is not None:
        cx, cy = crossing_xy
        ax.plot(cx, cy, marker="o", ms=lm["marker_highlight_ms"] + 1.5, mfc="none", mec=ts["accent"], mew=1.2, zorder=8)
        if crossing_note:
            ax.annotate(
                crossing_note,
                xy=(cx, cy),
                xytext=(0, 22),
                textcoords="offset points",
                ha="center",
                va="bottom",
                fontsize=lm["note"],
                color=ts["accent"],
                fontweight="bold",
                arrowprops=dict(arrowstyle="->", color=ts["accent"], lw=0.8),
                zorder=9,
            )

    if log_x:
        ax.set_xscale("log")
    elif len(x_arr) <= 8 and np.allclose(x_arr, np.round(x_arr)):
        ax.set_xticks(x_arr)
        ax.set_xticklabels([f"{v:g}" for v in x_arr], fontsize=lm["tick"])
    if log_y:
        ax.set_yscale("log")
    ax.tick_params(axis="both", labelsize=lm["tick"], colors=ts["axis"])
    ax.set_xlabel(xlabel, fontsize=lm["label"], color=ts["ink"])
    ax.set_ylabel(ylabel, fontsize=lm["label"], color=ts["ink"])
    if title:
        if subtitle:
            set_title_block(ax, title, subtitle=subtitle, align="left", pad=8)
        else:
            ax.set_title(title, fontsize=lm["title"], fontweight="bold", pad=8, color=ts["ink"])
    if direct_labels and end_items:
        direct_end_labels(ax, float(x_arr[-1]), end_items)
    else:
        ncol_leg = len(series) if legend_loc in ("lower center", "upper center") and len(series) <= 4 else 1
        ax.legend(loc=legend_loc, ncol=ncol_leg, fontsize=lm["legend"], frameon=False, handlelength=2.2)
    return ax
