"""ROC (with trapezoidal AUC & Youden point) and Empirical CDF (with quantile callouts) recipes."""
from __future__ import annotations

from typing import Any, Sequence

import numpy as np

from ..style import WIDTH_FULL_MM, get_theme_spec, layout_metrics, set_title_block


def _trapz(y: np.ndarray, x: np.ndarray) -> float:
    """NumPy 1.24–2.6+ compatible trapezoidal integration."""
    fn = getattr(np, "trapezoid", None) or getattr(np, "trapz")
    return float(fn(y, x))


def cdf_roc_plot(
    ax,
    curves: dict[str, Any],
    *,
    mode: str = "roc",
    xlabel: str = "",
    ylabel: str = "",
    title: str | None = None,
    subtitle: str | None = None,
    show_youden: bool = True,
    quantiles: Sequence[float] | None = (0.5, 0.95),
    highlight: str | None = None,
    legend_loc: str | None = None,
):
    """Plot ROC curves with auto-computed AUC or Empirical CDF curves with quantile callouts.

    - `mode='roc'`: `curves` maps `model_name -> (fpr_array, tpr_array)`.
    - `mode='ecdf'`: `curves` maps `group_name -> values_array`.
    """
    mode_l = mode.strip().lower()
    if mode_l not in {"roc", "ecdf"}:
        raise ValueError(f"mode must be 'roc' or 'ecdf', got {mode!r}")
    if not curves:
        raise ValueError("curves must not be empty")
    if highlight is not None and highlight not in curves:
        raise ValueError(f"highlight {highlight!r} not found in {list(curves)}")

    ts = get_theme_spec()
    fig_w = ax.figure.get_size_inches()[0] * 25.4 if ax.figure else WIDTH_FULL_MM
    lm = layout_metrics(fig_w)

    ax.grid(True, color=ts["grid"], ls=ts["grid_ls"], lw=0.55, alpha=ts["grid_alpha"], zorder=0)
    ax.set_axisbelow(True)
    ax.spines["left"].set_color(ts["spine_color"])
    ax.spines["bottom"].set_color(ts["spine_color"])

    non_hl_colors = [c for c in ts["series"] if c.lower() != ts["accent"].lower()] or list(ts["series"])
    nh_i = 0
    if mode_l == "roc":
        ax.plot([0, 1], [0, 1], color=ts["reference"], ls="--", lw=ts["lw_ref"], label="Random (AUC = 0.50)", zorder=1)
        for idx, (name, pair) in enumerate(curves.items()):
            fpr = np.asarray(pair[0], dtype=float)
            tpr = np.asarray(pair[1], dtype=float)
            if fpr.shape != tpr.shape or len(fpr) < 2:
                raise ValueError(f"ROC curve {name!r} requires matching fpr/tpr arrays (len >= 2)")
            order = np.argsort(fpr)
            fpr, tpr = fpr[order], tpr[order]
            auc = _trapz(tpr, fpr)
            is_hl = (highlight is not None and name == highlight)
            if highlight is not None and not is_hl:
                col = non_hl_colors[nh_i % len(non_hl_colors)]
                nh_i += 1
            else:
                col = ts["accent"] if is_hl else ts["series"][idx % len(ts["series"])]
            ls = ts["linestyles"][idx % len(ts["linestyles"])]
            lw = ts["lw_main"] + 0.3 if is_hl else ts["lw_secondary"] + 0.1
            ax.plot(fpr, tpr, color=col, ls=ls, lw=lw, label=f"{name} (AUC = {auc:.3f})", zorder=4 + idx)
            if show_youden and (is_hl or (highlight is None and idx == 0)):
                j_idx = int(np.argmax(tpr - fpr))
                ax.plot(fpr[j_idx], tpr[j_idx], marker="o", ms=lm["marker_highlight_ms"], color=col, mec="white", mew=0.9, zorder=6)
                ax.annotate(
                    f"Youden ({fpr[j_idx]:.2f}, {tpr[j_idx]:.2f})",
                    xy=(fpr[j_idx], tpr[j_idx]),
                    xytext=(4, 12),
                    textcoords="offset points",
                    ha="left",
                    va="bottom",
                    fontsize=lm["note"],
                    color=col,
                    fontweight="bold",
                    bbox=dict(facecolor="white", edgecolor="none", alpha=0.88, pad=0.14),
                    zorder=7,
                )
        ax.set_xlim(-0.02, 1.02)
        ax.set_ylim(-0.02, 1.06)
        ax.set_xlabel(xlabel or "False Positive Rate", fontsize=lm["label"], color=ts["ink"])
        ax.set_ylabel(ylabel or "True Positive Rate", fontsize=lm["label"], color=ts["ink"])
        eff_loc = legend_loc or "lower right"
    else:
        for idx, (name, raw_vals) in enumerate(curves.items()):
            vals = np.sort(np.asarray(raw_vals, dtype=float))
            if vals.size < 1 or not np.all(np.isfinite(vals)):
                raise ValueError(f"ECDF group {name!r} must have finite values")
            y_cdf = np.arange(1, len(vals) + 1, dtype=float) / len(vals)
            is_hl = (highlight is not None and name == highlight)
            if highlight is not None and not is_hl:
                col = non_hl_colors[nh_i % len(non_hl_colors)]
                nh_i += 1
            else:
                col = ts["accent"] if is_hl else ts["series"][idx % len(ts["series"])]
            ls = ts["linestyles"][idx % len(ts["linestyles"])]
            lw = ts["lw_main"] + 0.3 if is_hl else ts["lw_secondary"] + 0.1
            ax.step(vals, y_cdf, where="post", color=col, ls=ls, lw=lw, label=f"{name} (n={len(vals)})", zorder=4 + idx)
            if quantiles and (is_hl or (highlight is None and idx == 0)):
                for q in quantiles:
                    qv = float(np.quantile(vals, q))
                    ax.plot([qv, qv], [0, q], color=col, ls=":", lw=0.85, alpha=0.8, zorder=2)
                    ax.annotate(
                        f"P{int(round(q * 100))}: {qv:g}",
                        xy=(qv, q),
                        xytext=(4, -6),
                        textcoords="offset points",
                        fontsize=lm["note"],
                        color=col,
                        va="top",
                        zorder=6,
                    )
        ax.set_ylim(-0.02, 1.04)
        ax.set_xlabel(xlabel or "Value", fontsize=lm["label"], color=ts["ink"])
        ax.set_ylabel(ylabel or "Cumulative Probability", fontsize=lm["label"], color=ts["ink"])
        eff_loc = legend_loc or "lower right"

    ax.tick_params(axis="both", labelsize=lm["tick"], colors=ts["axis"])
    ax.legend(loc=eff_loc, fontsize=lm["legend"], frameon=True, facecolor="white", edgecolor="none", framealpha=0.88)
    if title:
        set_title_block(ax, title, subtitle=subtitle, align="left", pad=10)
    return ax
