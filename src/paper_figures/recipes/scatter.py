"""Scatter + OLS regression CI band + Pareto frontier recipe (pure NumPy, zero SciPy)."""
from __future__ import annotations

from typing import Sequence

import numpy as np

from ..style import WIDTH_FULL_MM, get_theme_spec, layout_metrics, set_title_block
from .annotations import nudge_y_positions


def _pareto_frontier(xs: np.ndarray, ys: np.ndarray, mode: str) -> list[int]:
    """Return indices lying on the Pareto frontier sorted by increasing x."""
    if mode not in {"min_x_max_y", "max_x_max_y", "min_x_min_y", "max_x_min_y"}:
        raise ValueError(f"unsupported pareto mode {mode!r}")
    min_x = mode.startswith("min_x")
    max_y = mode.endswith("max_y")

    order = np.argsort(xs if min_x else -xs)
    frontier: list[int] = []
    best_y = -np.inf if max_y else np.inf
    for idx in order:
        yi = float(ys[idx])
        better = (yi > best_y) if max_y else (yi < best_y)
        if better:
            frontier.append(int(idx))
            best_y = yi
    frontier.sort(key=lambda i: float(xs[i]))
    return frontier


def scatter_regression_plot(
    ax,
    x,
    y,
    *,
    groups: Sequence[str] | None = None,
    labels: Sequence[str] | None = None,
    xlabel: str = "X",
    ylabel: str = "Y",
    title: str | None = None,
    subtitle: str | None = None,
    regression: bool = True,
    show_stats: bool = True,
    pareto: str | None = None,
    highlight_label: str | None = None,
    legend_loc: str = "best",
):
    """Multi-group scatter with optional OLS regression + 95% normal-approx band & Pareto frontier."""
    ts = get_theme_spec()
    fig_w = ax.figure.get_size_inches()[0] * 25.4 if ax.figure else WIDTH_FULL_MM
    lm = layout_metrics(fig_w)

    xa = np.asarray(x, dtype=float)
    ya = np.asarray(y, dtype=float)
    if xa.ndim != 1 or ya.shape != xa.shape or len(xa) < 2:
        raise ValueError("x and y must be 1D arrays of equal length >= 2")
    if not (np.all(np.isfinite(xa)) and np.all(np.isfinite(ya))):
        raise ValueError("x and y must contain only finite values")

    ax.grid(True, color=ts["grid"], ls=ts["grid_ls"], lw=0.55, alpha=ts["grid_alpha"], zorder=0)
    ax.set_axisbelow(True)
    ax.spines["left"].set_color(ts["spine_color"])
    ax.spines["bottom"].set_color(ts["spine_color"])

    if groups is not None:
        g_list = [str(g) for g in groups]
        if len(g_list) != len(xa):
            raise ValueError("groups length must match x")
        uniq_g = list(dict.fromkeys(g_list))
        for gi, gname in enumerate(uniq_g):
            mask = np.array([g == gname for g in g_list])
            col = ts["series"][gi % len(ts["series"])]
            mk = ts["markers"][gi % len(ts["markers"])]
            ax.scatter(
                xa[mask], ya[mask],
                s=34 if not lm["narrow"] else 24,
                color=col, marker=mk,
                edgecolors="white", linewidths=0.65,
                alpha=0.92, label=gname, zorder=4,
            )
    else:
        ax.scatter(
            xa, ya,
            s=36 if not lm["narrow"] else 24,
            color=ts["primary"], marker="o",
            edgecolors="white", linewidths=0.65,
            alpha=0.90, zorder=4,
        )

    # Pure NumPy OLS regression + 95% confidence band (normal z=1.96 approx, explicitly labeled)
    if regression and len(xa) >= 3 and np.std(xa) > 0:
        slope, intercept = np.polyfit(xa, ya, 1)
        x_line = np.linspace(float(xa.min()), float(xa.max()), 120)
        y_line = slope * x_line + intercept
        y_hat = slope * xa + intercept
        resid = ya - y_hat
        ss_res = float(np.sum(resid ** 2))
        ss_tot = float(np.sum((ya - np.mean(ya)) ** 2))
        r2 = 1.0 - ss_res / ss_tot if ss_tot > 0 else 1.0
        r_corr = float(np.corrcoef(xa, ya)[0, 1])

        ax.plot(x_line, y_line, color=ts["accent"], lw=ts["lw_main"], ls="-", zorder=3, label="OLS fit")
        n = len(xa)
        s_xx = float(np.sum((xa - np.mean(xa)) ** 2))
        if n > 2 and s_xx > 0:
            se_fit = np.sqrt(ss_res / (n - 2)) * np.sqrt(1.0 / n + ((x_line - np.mean(xa)) ** 2) / s_xx)
            z_95 = 1.96
            ax.fill_between(
                x_line, y_line - z_95 * se_fit, y_line + z_95 * se_fit,
                color=ts["accent"], alpha=0.14, lw=0, zorder=2,
            )
        if show_stats:
            ax.text(
                0.03, 0.96,
                f"$R^2$ = {r2:.2f}  |  $r$ = {r_corr:.2f}  |  n = {n}\n"
                f"y = {slope:.2f}x + {intercept:.2f} (approx. 95% CI)",
                transform=ax.transAxes,
                ha="left", va="top",
                fontsize=lm["note"],
                color=ts["ink"],
                bbox=dict(boxstyle="round,pad=0.32", facecolor="white", edgecolor=ts["grid"], alpha=0.92, lw=0.7),
                zorder=7,
            )

    # Optional Pareto frontier
    if pareto is not None:
        f_idx = _pareto_frontier(xa, ya, pareto)
        fx, fy = xa[f_idx], ya[f_idx]
        ax.plot(fx, fy, color=ts["accent"], lw=1.45, ls="--", zorder=3, label="Pareto frontier")
        ax.scatter(
            fx, fy,
            s=72 if not lm["narrow"] else 50,
            facecolors="none", edgecolors=ts["accent"], linewidths=1.35, zorder=5,
        )

    x_lo, x_hi = float(xa.min()), float(xa.max())
    y_lo, y_hi = float(ya.min()), float(ya.max())
    xspan = max(x_hi - x_lo, 1.0)
    yspan = max(y_hi - y_lo, 1.0)
    ax.set_xlim(x_lo - 0.10 * xspan, x_hi + (0.24 if labels else 0.12) * xspan)
    ax.set_ylim(y_lo - 0.14 * yspan, y_hi + (0.20 if (regression and show_stats) else 0.15) * yspan)

    # Non-overlapping point labels
    if labels is not None:
        lbl_list = [str(l) for l in labels]
        if len(lbl_list) != len(xa):
            raise ValueError("labels length must match x")
        nudged_y = nudge_y_positions(ya, min_gap=0.075 * yspan, lo=y_lo - 0.04 * yspan, hi=y_hi + 0.06 * yspan)
        for xi, yi, ny, lbl in zip(xa, ya, nudged_y, lbl_list):
            if not lbl:
                continue
            is_hl = (highlight_label is not None and lbl == highlight_label)
            tx = xi + 0.025 * xspan
            if abs(ny - yi) > 0.02 * yspan:
                ax.plot([xi + 0.008 * xspan, tx - 0.005 * xspan], [yi, ny], color=ts["muted"], lw=0.6, alpha=0.75, zorder=5)
            ax.text(
                tx, ny, lbl,
                fontsize=lm["note"] if not is_hl else lm["value"],
                fontweight="bold" if is_hl else "normal",
                color=ts["accent"] if is_hl else ts["ink"],
                va="center", ha="left", zorder=7,
                bbox=dict(facecolor="white", edgecolor="none", alpha=0.84, pad=0.14),
            )

    ax.set_xlabel(xlabel, fontsize=lm["label"], color=ts["ink"])
    ax.set_ylabel(ylabel, fontsize=lm["label"], color=ts["ink"])
    ax.tick_params(axis="both", labelsize=lm["tick"], colors=ts["axis"])
    if groups is not None or regression or pareto is not None:
        ax.legend(loc=legend_loc, fontsize=lm["legend"], frameon=True, facecolor="white", edgecolor="none", framealpha=0.88)
    if title:
        set_title_block(ax, title, subtitle=subtitle, align="left", pad=10)
    return ax
