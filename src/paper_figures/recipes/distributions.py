"""Distribution panels: violin + box + median + color/marker jittered raw points (P0-08, VIS-05)."""
from __future__ import annotations

import numpy as np

from ..style import WIDTH_FULL_MM, get_theme_spec, layout_metrics


def distribution_panel(
    ax,
    groups,
    colors=None,
    title: str | None = None,
    letter: str | None = None,
    ylabel: str = "",
    seed: int = 20261130,
    allow_empty: bool = False,
    drop_nonfinite: bool = False,
):
    """Violin + IQR box + white-ringed median + color/marker-encoded jitter for 1-8 groups."""
    names = list(groups)
    if not names:
        raise ValueError("groups is empty")
    raw_values = [np.asarray(groups[name], dtype=float).ravel() for name in names]
    dropped_counts = [int(np.sum(~np.isfinite(v))) for v in raw_values]
    if not drop_nonfinite and any(cnt > 0 for cnt in dropped_counts):
        bad = [
            f"{name} ({cnt} non-finite)"
            for name, cnt in zip(names, dropped_counts)
            if cnt > 0
        ]
        raise ValueError(
            "groups contain non-finite value(s) (NaN/Inf): "
            + ", ".join(bad)
            + "; clean data or pass drop_nonfinite=True to disclose and drop them"
        )
    values = [v[np.isfinite(v)] for v in raw_values]
    ax._paper_figures_dist_stats = {
        name: {"raw": int(len(raw)), "dropped": cnt, "valid": int(len(val))}
        for name, raw, cnt, val in zip(names, raw_values, dropped_counts, values)
    }

    if not allow_empty and any(len(v) == 0 for v in values):
        empty_names = [name for name, v in zip(names, values) if len(v) == 0]
        raise ValueError(f"every group needs at least one finite value; empty: {empty_names}")

    ts = get_theme_spec()
    fig_w = ax.figure.get_size_inches()[0] * 25.4 if ax.figure else WIDTH_FULL_MM
    lm = layout_metrics(fig_w)
    series_colors = ts["series"]

    positions = np.arange(len(names), dtype=float)
    if colors is None:
        if len(names) > len(series_colors):
            raise ValueError(
                f"default palette supports up to {len(series_colors)} groups (got {len(names)}); "
                "split into facets or pass explicit colors"
            )
        colors_list = series_colors[: len(names)]
    else:
        colors_list = list(colors)
        if len(colors_list) < len(names):
            raise ValueError(f"not enough colors ({len(colors_list)}) for {len(names)} groups")

    ax.grid(axis="y", color=ts["grid"], ls=ts["grid_ls"], lw=0.55, alpha=ts["grid_alpha"], zorder=0)
    ax.set_axisbelow(True)

    non_empty = [v for v in values if len(v) > 0]
    y_mid = float(np.median(np.concatenate(non_empty))) if non_empty else 0.0

    for idx, (pos, data, color) in enumerate(zip(positions, values, colors_list)):
        marker = ts["markers"][idx % len(ts["markers"])]
        if len(data) == 0:
            ax.text(pos, y_mid, "N/A", ha="center", va="center", fontsize=lm["tick"], color=ts["reference"])
            continue

        if len(data) >= 5:
            parts = ax.violinplot(
                [data],
                positions=[pos],
                widths=0.66,
                showmeans=False,
                showmedians=False,
                showextrema=False,
            )
            for body in parts["bodies"]:
                body.set_facecolor(color)
                body.set_edgecolor(color)
                body.set_linewidth(0.4)
                body.set_alpha(0.20)

        ax.boxplot(
            [data],
            positions=[pos],
            widths=0.20,
            patch_artist=True,
            showfliers=False,
            whis=1.5,
            medianprops=dict(color=ts["ink"], lw=1.2),
            boxprops=dict(facecolor="white", edgecolor=ts["axis"], lw=0.75, alpha=0.92),
            whiskerprops=dict(color=ts["axis"], lw=0.75),
            capprops=dict(color=ts["axis"], lw=0.75),
        )
        rng = np.random.default_rng(seed + idx)
        jitter = rng.normal(0, 0.04, size=len(data))
        ax.scatter(
            pos + jitter,
            data,
            s=14,
            marker=marker,
            color=color,
            edgecolors="white",
            linewidths=0.35,
            alpha=0.78,
            zorder=3,
        )
        # Clear high-contrast median dot
        ax.plot(pos, float(np.median(data)), marker="o", ms=3.8, color="white", mec=ts["ink"], mew=0.9, zorder=4)

    ax.set_xticks(positions)
    tick_labels = []
    for name, v, dropped in zip(names, values, dropped_counts):
        if len(v) > 0:
            if dropped > 0:
                tick_labels.append(f"{name}\n(n={len(v)}, dropped={dropped})")
            else:
                tick_labels.append(f"{name}\n(n={len(v)})")
        else:
            if dropped > 0:
                tick_labels.append(f"{name}\n(n=0, dropped={dropped}, N/A)")
            else:
                tick_labels.append(f"{name}\n(n=0, N/A)")
    ax.set_xticklabels(tick_labels, fontsize=lm["tick"])
    ax.tick_params(axis="y", labelsize=lm["tick"], colors=ts["axis"])
    ax.set_xlim(-0.58, len(names) - 0.42)
    ax.set_ylabel(ylabel, fontsize=lm["label"], color=ts["ink"])
    if title:
        ax.set_title(title, fontsize=lm["title"], fontweight="bold", pad=7, color=ts["ink"])
    if letter:
        ax.text(0, 1.04, letter, transform=ax.transAxes, va="bottom", fontsize=lm["panel"], fontweight="bold", color=ts["ink"])
    return ax
