"""Restrained publication-grade polar radar chart recipe (3-10 axes)."""
from __future__ import annotations

from typing import Sequence

import numpy as np

from ..style import WIDTH_FULL_MM, get_theme_spec, layout_metrics, set_title_block


def radar_plot(
    ax,
    metrics: Sequence[str],
    series: dict[str, Sequence[float]],
    *,
    vmin: float = 0.0,
    vmax: float | None = None,
    highlight: str | None = None,
    title: str | None = None,
    subtitle: str | None = None,
    fill_alpha: float = 0.14,
    legend_loc: str = "upper right",
):
    """Polar capability comparison chart with dual encoding (color + linestyle + marker).

    Requires `ax` to be created with `subplot_kw={'projection': 'polar'}` (or `projection='polar'`).
    """
    n_ax = len(metrics)
    if n_ax < 3 or n_ax > 10:
        raise ValueError(f"radar chart expects 3..10 metrics, got {n_ax}")
    if not series:
        raise ValueError("series must not be empty")
    if highlight is not None and highlight not in series:
        raise ValueError(f"highlight series {highlight!r} not found in {list(series)}")

    ts = get_theme_spec()
    fig_w = ax.figure.get_size_inches()[0] * 25.4 if ax.figure else WIDTH_FULL_MM
    lm = layout_metrics(fig_w)

    all_vals = []
    for k, vals in series.items():
        arr = np.asarray(vals, dtype=float)
        if arr.shape != (n_ax,) or not np.all(np.isfinite(arr)):
            raise ValueError(f"radar series {k!r} must have {n_ax} finite values")
        all_vals.append(arr)
    stacked = np.vstack(all_vals)
    hi = float(np.max(stacked)) * 1.08 if vmax is None else float(vmax)
    if hi <= vmin:
        raise ValueError("vmax must be > vmin")

    angles = np.linspace(0, 2 * np.pi, n_ax, endpoint=False).tolist()
    angles_closed = angles + [angles[0]]

    ax.set_theta_offset(np.pi / 2)
    ax.set_theta_direction(-1)
    ax.set_xticks(angles)
    ax.set_xticklabels(metrics, fontsize=lm["tick"], color=ts["ink"])
    ax.tick_params(axis="x", pad=8)

    # Clean concentric radial rings
    ring_vals = np.linspace(vmin, hi, 5)[1:]
    ax.set_ylim(vmin, hi)
    ax.set_yticks(ring_vals)
    ax.set_yticklabels([f"{rv:g}" for rv in ring_vals], fontsize=max(lm["note"] - 0.3, 6.0), color=ts["reference"])
    ax.set_rlabel_position(180 / n_ax)
    ax.grid(True, color=ts["grid"], ls="--", lw=0.65)
    ax.spines["polar"].set_color(ts["grid"])
    ax.spines["polar"].set_linewidth(0.8)

    non_hl_colors = [c for c in ts["series"] if c.lower() != ts["accent"].lower()] or list(ts["series"])
    nh_i = 0
    for idx, (sname, vals) in enumerate(series.items()):
        v_list = list(np.asarray(vals, dtype=float))
        v_closed = v_list + [v_list[0]]
        is_hl = (highlight is not None and sname == highlight)
        if highlight is not None:
            if is_hl:
                col = ts["accent"]
                lw = ts["lw_main"] + 0.35
                f_alpha = fill_alpha + 0.08
            else:
                col = non_hl_colors[nh_i % len(non_hl_colors)]
                nh_i += 1
                lw = ts["lw_secondary"] - 0.05
                f_alpha = fill_alpha * 0.55
        else:
            col = ts["series"][idx % len(ts["series"])]
            lw = ts["lw_main"] if idx == 0 else ts["lw_secondary"]
            f_alpha = fill_alpha
        ls = ts["linestyles"][idx % len(ts["linestyles"])]
        mk = ts["markers"][idx % len(ts["markers"])]

        ax.plot(
            angles_closed, v_closed,
            color=col, lw=lw, ls=ls,
            marker=mk, ms=lm["marker_ms"], mec="white", mew=0.7,
            label=sname, zorder=4 + (2 if is_hl else idx),
        )
        ax.fill(angles_closed, v_closed, color=col, alpha=f_alpha, zorder=2)

    bbox = (1.28, 1.08) if legend_loc == "upper right" else None
    if bbox:
        ax.legend(loc="upper right", bbox_to_anchor=bbox, fontsize=lm["legend"], frameon=False)
    else:
        ax.legend(loc=legend_loc, fontsize=lm["legend"], frameon=False)

    if title:
        set_title_block(ax, title, subtitle=subtitle, align="left", pad=30 if subtitle else 22)
    return ax
