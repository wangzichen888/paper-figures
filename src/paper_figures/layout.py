"""Small layout helpers for multi-panel figures and aligned notes."""
from __future__ import annotations

from typing import Any

import numpy as np

from .style import WIDTH_FULL_MM, get_theme_spec, layout_metrics, new_figure

_CORNER_ANCHORS: dict[str, tuple[float, float, str, str, int, int]] = {
    "lower right": (0.99, 0.02, "right", "bottom", -2, 1),
    "lower left": (0.01, 0.02, "left", "bottom", 2, 1),
    "upper right": (0.99, 0.98, "right", "top", -2, -1),
    "upper left": (0.01, 0.98, "left", "top", 2, -1),
}


def grid(
    nrows: int = 1,
    ncols: int = 1,
    width_mm: float | None = None,
    height_mm: float = 70.0,
    sharex: bool = False,
    sharey: bool = False,
    squeeze: bool = True,
    **kwargs: Any,
):
    """Create a figure and axes following Matplotlib's `squeeze` semantics."""
    fig, axes = new_figure(
        width_mm=width_mm,
        height_mm=height_mm,
        nrows=nrows,
        ncols=ncols,
        sharex=sharex,
        sharey=sharey,
        squeeze=squeeze,
        **kwargs,
    )
    return fig, axes


def flatten_axes(axes) -> list:
    """Return a flat list of Axes in row-major order."""
    if isinstance(axes, np.ndarray):
        return list(axes.ravel())
    if isinstance(axes, (list, tuple)):
        out: list = []
        for item in axes:
            out.extend(flatten_axes(item))
        return out
    return [axes]


def _corner_note(ax, text: str, loc: str = "lower right", fontsize: float | None = None):
    """Place stacked corner notes without overlapping existing notes in the same corner."""
    if loc not in _CORNER_ANCHORS:
        raise ValueError(f"unsupported corner loc: {loc!r}")
    ts = get_theme_spec()
    fig_w = ax.figure.get_size_inches()[0] * 25.4 if ax.figure else WIDTH_FULL_MM
    lm = layout_metrics(fig_w)
    fs = fontsize if fontsize is not None else lm["note"]
    x, y, ha, va, dx, direction = _CORNER_ANCHORS[loc]
    counts: dict[str, int] = getattr(ax, "_paper_figures_corner_counts", {})
    slot = counts.get(loc, 0)
    counts[loc] = slot + 1
    setattr(ax, "_paper_figures_corner_counts", counts)

    dy = direction * (slot * 10.5 + 2)
    return ax.annotate(
        text,
        xy=(x, y),
        xycoords="axes fraction",
        xytext=(dx, dy),
        textcoords="offset points",
        ha=ha,
        va=va,
        fontsize=fs,
        color=ts["reference"],
    )


def n_label(ax, n: int, unit: str = "", loc: str = "lower right"):
    suffix = f" {unit}" if unit and not unit.startswith(" ") else unit
    return _corner_note(ax, f"n = {n}{suffix}", loc=loc)


def ci_note(ax, text: str = "95% CI", loc: str = "lower right"):
    return _corner_note(ax, text, loc=loc)


def footer_note(fig, text: str, x: float = 0.02, y: float = 0.015, ha: str = "left", fontsize: float | None = None):
    """Add an aligned figure-level caption/interval note outside the plot area."""
    ts = get_theme_spec()
    fig_w = fig.get_size_inches()[0] * 25.4
    lm = layout_metrics(fig_w)
    fs = fontsize if fontsize is not None else lm["note"]
    return fig.text(x, y, text, ha=ha, va="bottom", fontsize=fs, color=ts["reference"])


def legend(ax, **kwargs: Any):
    kwargs.setdefault("frameon", False)
    return ax.legend(**kwargs)
