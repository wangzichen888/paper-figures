"""Flow / architecture diagrams with role-tinted boxes and clean edge arrows (VIS-07)."""
from __future__ import annotations

from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

from ..style import WIDTH_FULL_MM, get_theme_spec, layout_metrics


def flow_boxes(ax, boxes, arrows=(), xlim=(0, 100), ylim=(0, 60), title: str | None = None):
    """boxes: dicts with x, y, w, h, text, role/fill/edge/weight. arrows: (x1,y1,x2,y2,dashed)."""
    if not boxes:
        raise ValueError("boxes is empty")
    ts = get_theme_spec()
    fig_w = ax.figure.get_size_inches()[0] * 25.4 if ax.figure else WIDTH_FULL_MM
    lm = layout_metrics(fig_w)

    ax.set_xlim(*xlim)
    ax.set_ylim(*ylim)
    ax.set_axis_off()

    role_fills = ts["flow_fills"]
    role_edges = ts["flow_edges"]

    for box in boxes:
        role = str(box.get("role", "process"))
        fill = box.get("fill", role_fills.get(role, "#F4F8F6"))
        edge = box.get("edge", role_edges.get(role, ts["spine_color"]))
        weight = box.get("weight", "bold" if role in {"input", "output"} else "normal")
        fs = float(box.get("fontsize", lm["label"] if not lm["narrow"] else lm["tick"]))

        ax.add_patch(
            FancyBboxPatch(
                (box["x"], box["y"]),
                box["w"],
                box["h"],
                boxstyle="round,pad=0,rounding_size=1.8",
                facecolor=fill,
                edgecolor=edge,
                lw=1.0,
                zorder=2,
            )
        )
        ax.text(
            box["x"] + box["w"] / 2,
            box["y"] + box["h"] / 2,
            box["text"],
            ha="center",
            va="center",
            fontsize=fs,
            color=ts["ink"],
            zorder=4,
            linespacing=1.28,
            fontweight=weight,
        )

    for arrow in arrows:
        x1, y1, x2, y2 = arrow[:4]
        dashed = bool(arrow[4]) if len(arrow) > 4 else False
        ax.add_patch(
            FancyArrowPatch(
                (x1, y1),
                (x2, y2),
                arrowstyle="-|>,head_length=4.5,head_width=2.8",
                color=ts["axis"],
                lw=1.05,
                ls=(0, (3.0, 2.0)) if dashed else "-",
                shrinkA=0.5,
                shrinkB=0.5,
                zorder=3,
            )
        )

    if title:
        ax.set_title(title, fontsize=lm["title"], fontweight="bold", pad=6, color=ts["ink"])
    return ax
