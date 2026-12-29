"""Annotation helpers for crossings and key points."""
from __future__ import annotations

from ..style import PALETTE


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
