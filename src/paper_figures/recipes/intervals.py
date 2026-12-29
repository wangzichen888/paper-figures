"""Horizontal point + interval & sensitivity tornado plots (P0-01, VIS-01, VIS-02, VIS-03, VIS-06)."""
from __future__ import annotations

import numpy as np

from ..style import WIDTH_FULL_MM, get_theme_spec, layout_metrics, threshold
from ._validate import check_ci, same_length


def _wrap_cjk_label(text: str, max_units: float = 16.0) -> str:
    """Wrap long English or Chinese category labels without truncating or omitting text."""
    s = str(text)
    if "\n" in s:
        return s
    def _width(ch: str) -> float:
        return 1.75 if ord(ch) > 0x2E7F else 1.0
    total = sum(_width(ch) for ch in s)
    if total <= max_units:
        return s
    if " " in s:
        words = s.split()
        lines: list[str] = []
        cur = ""
        for w in words:
            cand = f"{cur} {w}".strip()
            if cur and sum(_width(c) for c in cand) > max_units:
                lines.append(cur)
                cur = w
            else:
                cur = cand
        if cur:
            lines.append(cur)
        return "\n".join(lines)
    # CJK / unspaced wrap balanced near midpoint
    mid = total / 2.0
    acc = 0.0
    split_idx = len(s) // 2
    for i, ch in enumerate(s, start=1):
        acc += _width(ch)
        if acc >= mid:
            split_idx = i
            break
    return s[:split_idx] + "\n" + s[split_idx:]


def interval_plot(
    ax,
    labels,
    estimate,
    low,
    high,
    colors=None,
    baseline: float | None = None,
    baseline_label: str | None = None,
    ylabel: str = "",
    xlabel: str = "",
    value_format: str = "{est:g}",
    title: str | None = None,
    highlight: str | None = None,
    show_caps: bool = True,
    align_values: bool = True,
    value_col_label: str | None = None,
    center: float | None = None,
    wrap_labels: bool = False,
):
    """Horizontal point + interval plot with publication hierarchy, optional emphasis,
    tabular aligned value column, and vertical reference baseline (`ax.axvline`).
    """
    ts = get_theme_spec()
    fig_w = ax.figure.get_size_inches()[0] * 25.4 if ax.figure else WIDTH_FULL_MM
    lm = layout_metrics(fig_w)

    labels_list = [str(x) for x in labels]
    est, lo, hi = check_ci(estimate, low, high, require_inside=(center is None))
    same_length(labels=labels_list, estimate=est, low=lo, high=hi)

    if highlight is not None and highlight not in labels_list:
        raise ValueError(
            f"highlight label {highlight!r} not found in plotted labels {labels_list!r}"
        )

    n = len(labels_list)
    y = np.arange(n, dtype=float)[::-1]

    if colors is not None:
        colors_list = list(colors)
        if len(colors_list) != n:
            raise ValueError(f"colors length ({len(colors_list)}) must match labels ({n})")
    elif highlight is not None:
        colors_list = [ts["accent"] if lbl == highlight else ts["muted"] for lbl in labels_list]
    else:
        colors_list = [ts["primary"]] * n

    x_candidates = [float(np.min(lo)), float(np.max(hi))]
    if baseline is not None:
        x_candidates.append(float(baseline))
    if center is not None:
        x_candidates.append(float(center))
    x_min, x_max = min(x_candidates), max(x_candidates)
    span = max(x_max - x_min, 1.0)
    right_pad = 0.44 if (lm["narrow"] and align_values) else (0.36 if align_values else 0.24)
    val_x = x_max + 0.11 * span

    ax.grid(axis="x", color=ts["grid"], ls=ts["grid_ls"], lw=0.55, alpha=ts["grid_alpha"], zorder=0)
    ax.set_axisbelow(True)
    ax.spines["left"].set_color(ts["spine_color"])
    ax.spines["bottom"].set_color(ts["spine_color"])
    ax.spines["left"].set_linewidth(ts["lw_axis"])
    ax.spines["bottom"].set_linewidth(ts["lw_axis"])

    cap_h = 0.09 if show_caps else 0.0
    for idx, (yi, lbl, e_val, lo_val, hi_val, color) in enumerate(zip(y, labels_list, est, lo, hi, colors_list)):
        is_hi = (highlight is not None and lbl == highlight)
        if is_hi:
            ax.axhspan(yi - 0.38, yi + 0.38, color=ts["highlight_bg"], zorder=0.5, lw=0)

        lw_bar = 2.0 if is_hi else (1.5 if highlight is None else 1.25)
        ms = lm["marker_highlight_ms"] if is_hi else lm["marker_ms"]
        marker = ts["markers"][idx % len(ts["markers"])] if (highlight is not None and ts["family"] == "sans-serif" and ts["cmap"] == "Greys") else "o"

        if center is not None:
            # Sensitivity tornado bar extending around common reference center (no fake CI point!)
            bar_color = ts["accent"] if is_hi else color
            ax.barh(
                yi,
                hi_val - lo_val,
                left=lo_val,
                height=0.46,
                color=bar_color,
                alpha=0.82 if is_hi else 0.72,
                edgecolor=ts["ink"],
                linewidth=0.55,
                zorder=2.5,
            )
            txt = f"{lo_val:+.0f} to {hi_val:+.0f}" if value_format == "span" else value_format.format(est=e_val, lo=lo_val, hi=hi_val, span=hi_val - lo_val)
        else:
            ax.plot([lo_val, hi_val], [yi, yi], color=color, lw=lw_bar, solid_capstyle="round", zorder=2.5)
            if show_caps:
                ax.plot([lo_val, lo_val], [yi - cap_h, yi + cap_h], color=color, lw=lw_bar * 0.8, zorder=2.5)
                ax.plot([hi_val, hi_val], [yi - cap_h, yi + cap_h], color=color, lw=lw_bar * 0.8, zorder=2.5)
            ax.plot(
                e_val,
                yi,
                marker=marker,
                ms=ms,
                color=color,
                mec="white",
                mew=0.9,
                zorder=3.5,
            )
            txt = value_format.format(est=e_val)

        if align_values:
            ax.text(
                val_x,
                yi,
                txt,
                ha="left",
                va="center",
                fontsize=lm["value"],
                fontweight="bold" if is_hi else "normal",
                color=color if is_hi else ts["ink"],
                bbox=dict(
                    facecolor=ts["highlight_bg"] if is_hi else "white",
                    edgecolor="none",
                    pad=1.0,
                ),
                zorder=4,
            )
        else:
            ax.annotate(
                txt,
                (hi_val, yi),
                textcoords="offset points",
                xytext=(5, 0),
                ha="left",
                va="center",
                fontsize=lm["value"],
                fontweight="bold" if is_hi else "normal",
                color=color if is_hi else ts["ink"],
            )

    if value_col_label and align_values:
        ax.annotate(
            value_col_label,
            xy=(val_x, 1.0),
            xycoords=("data", "axes fraction"),
            xytext=(0, 3),
            textcoords="offset points",
            ha="left",
            va="bottom",
            fontsize=lm["ref_label"],
            color=ts["reference"],
            annotation_clip=False,
        )

    ax.set_ylim(-0.6, n - 0.4)
    ax.set_yticks(y)
    display_labels = [
        _wrap_cjk_label(lbl, max_units=13.0 if lm["narrow"] else 18.0) if wrap_labels else lbl
        for lbl in labels_list
    ]
    ax.set_yticklabels(display_labels, fontsize=lm["tick"])
    if highlight is not None:
        for tick_txt, lbl in zip(ax.get_yticklabels(), labels_list):
            if lbl == highlight:
                tick_txt.set_fontweight("bold")
                tick_txt.set_color(ts["ink"])
            else:
                tick_txt.set_color(ts["axis"])

    ax.set_xlim(x_min - 0.08 * span, x_max + right_pad * span)

    if baseline is not None:
        bl_text = baseline_label if baseline_label is not None else f"baseline = {baseline:g}"
        threshold(ax, float(baseline), label=bl_text, orientation="v", label_pos="above")

    ax.set_xlabel(xlabel, fontsize=lm["label"], color=ts["ink"], labelpad=4)
    ax.set_ylabel(ylabel, fontsize=lm["label"], color=ts["ink"])
    ax.tick_params(axis="x", labelsize=lm["tick"], colors=ts["axis"])
    ax.tick_params(axis="y", length=0, pad=5)
    if title:
        ax.set_title(title, fontsize=lm["title"], fontweight="bold", pad=13 if baseline is not None else 8, color=ts["ink"])
    return ax
