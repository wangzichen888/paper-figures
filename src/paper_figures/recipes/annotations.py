"""Annotation helpers: crossings, anti-overlap label nudging, direct end labels, significance brackets."""
from __future__ import annotations

from typing import Sequence
import warnings

import numpy as np

from ..style import PALETTE, WIDTH_FULL_MM, get_theme_spec, layout_metrics


def annotated_crossing(ax, x, y, text, xytext, color=None):
    ax.annotate(
        text,
        (x, y),
        xytext=xytext,
        fontsize=7.5,
        color=color or PALETTE["ink"],
        ha="left",
        va="top",
        arrowprops=dict(arrowstyle="-", color=PALETTE["grey"], lw=0.6),
    )
    return ax


def nudge_y_positions(
    ys: Sequence[float],
    min_gap: float,
    lo: float | None = None,
    hi: float | None = None,
    max_iter: int = 120,
) -> list[float]:
    """Deterministically spread 1D vertical positions to enforce `min_gap` while preserving order."""
    n = len(ys)
    if n <= 1 or min_gap <= 0:
        return [float(v) for v in ys]

    order = sorted(range(n), key=lambda i: (float(ys[i]), i))
    pos = [float(ys[i]) for i in order]

    # P1-02: detect infeasible space where (n - 1) * min_gap > (hi - lo)
    if lo is not None and hi is not None:
        available = float(hi) - float(lo)
        required = float(min_gap) * (n - 1)
        if available < 0:
            raise ValueError(f"nudge_y_positions: lo ({lo}) must be <= hi ({hi})")
        if required > available + 1e-12:
            warnings.warn(
                f"nudge_y_positions: {n} labels with min_gap={min_gap:g} require span "
                f"{required:.4g} > available [{lo:g}, {hi:g}] ({available:.4g}); "
                "degrading to uniform spacing within bounds",
                RuntimeWarning,
                stacklevel=2,
            )
            spread = np.linspace(float(lo), float(hi), n).tolist()
            out = [0.0] * n
            for rank, orig_i in enumerate(order):
                out[orig_i] = float(spread[rank])
            return out

    for _ in range(max_iter):
        moved = False
        for k in range(1, n):
            gap = pos[k] - pos[k - 1]
            if gap < min_gap:
                shift = 0.5 * (min_gap - gap)
                pos[k - 1] -= shift
                pos[k] += shift
                moved = True
        if lo is not None and pos[0] < lo:
            delta = lo - pos[0]
            pos = [v + delta for v in pos]
        if hi is not None and pos[-1] > hi:
            delta = pos[-1] - hi
            pos = [v - delta for v in pos]
        if not moved:
            break

    # Final forward/backward clamp pass to guarantee separation if space allows
    for k in range(1, n):
        if pos[k] - pos[k - 1] < min_gap:
            pos[k] = pos[k - 1] + min_gap
    if hi is not None and pos[-1] > hi:
        pos[-1] = hi
        for k in range(n - 2, -1, -1):
            if pos[k + 1] - pos[k] < min_gap:
                pos[k] = pos[k + 1] - min_gap
    if lo is not None and pos[0] < lo:
        pos[0] = lo

    out = [0.0] * n
    for rank, orig_i in enumerate(order):
        out[orig_i] = pos[rank]
    return out


def direct_end_labels(
    ax,
    x_end: float,
    items: Sequence[tuple[float, str, str]],
    *,
    min_gap_frac: float = 0.085,
    x_pad_frac: float = 0.24,
    fontsize: float | None = None,
):
    """Place direct series labels at the right end of curves with thin leader lines when nudged.

    `items`: sequence of `(y_value, label_text, color_hex)`.
    """
    if not items:
        return ax
    fig_w = ax.figure.get_size_inches()[0] * 25.4 if ax.figure else WIDTH_FULL_MM
    lm = layout_metrics(fig_w)
    fs = fontsize if fontsize is not None else lm["legend"]

    x0, x1 = ax.get_xlim()
    y0, y1 = ax.get_ylim()
    xspan = max(abs(x1 - x0), 1e-9)
    yspan = max(abs(y1 - y0), 1e-9)

    raw_ys = [float(it[0]) for it in items]
    nudged = nudge_y_positions(
        raw_ys,
        min_gap=min_gap_frac * yspan,
        lo=y0 + 0.04 * yspan,
        hi=y1 - 0.04 * yspan,
    )

    x_text = x_end + 0.035 * xspan
    for (ry, lbl, col), ny in zip(items, nudged):
        if abs(ny - ry) > 0.015 * yspan:
            ax.plot(
                [x_end + 0.008 * xspan, x_text - 0.008 * xspan],
                [ry, ny],
                color=col,
                lw=0.65,
                alpha=0.7,
                clip_on=False,
                zorder=5,
            )
        ax.text(
            x_text,
            ny,
            lbl,
            color=col,
            fontsize=fs,
            fontweight="bold",
            va="center",
            ha="left",
            clip_on=False,
            zorder=6,
        )

    ax.set_xlim(x0, max(x1, x_end + x_pad_frac * xspan))
    return ax


def add_significance_bracket(
    ax,
    x1: float,
    x2: float,
    y: float,
    label: str,
    *,
    dh_frac: float = 0.032,
    lw: float = 0.85,
    color: str | None = None,
    fontsize: float | None = None,
):
    """Draw a clean publication significance bracket between `x1` and `x2` at height `y`."""
    ts = get_theme_spec()
    fig_w = ax.figure.get_size_inches()[0] * 25.4 if ax.figure else WIDTH_FULL_MM
    lm = layout_metrics(fig_w)
    col = color or ts["ink"]
    fs = fontsize if fontsize is not None else lm["note"]

    y0, y1 = ax.get_ylim()
    dh = max(abs(y1 - y0), 1e-6) * dh_frac
    top_y = y + dh
    ax.plot([x1, x1, x2, x2], [y, top_y, top_y, y], color=col, lw=lw, clip_on=False, zorder=6)
    ax.text(
        0.5 * (x1 + x2),
        top_y + 0.25 * dh,
        label,
        ha="center",
        va="bottom",
        fontsize=fs,
        fontweight="bold" if "*" in label else "normal",
        color=col,
        clip_on=False,
        zorder=7,
    )
    if top_y + 1.8 * dh > y1:
        ax.set_ylim(y0, top_y + 2.4 * dh)
    return ax
