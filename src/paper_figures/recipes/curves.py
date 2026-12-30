"""ROC (with trapezoidal AUC & Youden point) and Empirical CDF (with quantile callouts) recipes."""
from __future__ import annotations

from typing import Any, Sequence

import numpy as np

from ..style import WIDTH_FULL_MM, get_theme_spec, layout_metrics, set_title_block


def _trapz(y: np.ndarray, x: np.ndarray) -> float:
    """NumPy 1.24–2.6+ compatible trapezoidal integration."""
    fn = getattr(np, "trapezoid", None) or getattr(np, "trapz")
    return float(fn(y, x))


def validate_roc_curve(name: str, fpr_raw: Any, tpr_raw: Any) -> tuple[np.ndarray, np.ndarray, float, bool]:
    """Validate an ROC curve and return ``(fpr, tpr, auc, is_full_range)``.

    Enforces finite values, ``[0, 1]`` bounds, length >= 2, and monotonic ROC order
    (allowing descending threshold order by reversing once, and preserving legal
    vertical segments with duplicate FPR). Never clips out-of-range values.
    """
    fpr = np.asarray(fpr_raw, dtype=float)
    tpr = np.asarray(tpr_raw, dtype=float)
    if fpr.ndim != 1 or tpr.ndim != 1 or fpr.shape != tpr.shape or len(fpr) < 2:
        raise ValueError(f"ROC curve {name!r} requires 1D matching fpr/tpr arrays with len >= 2")
    if not (np.all(np.isfinite(fpr)) and np.all(np.isfinite(tpr))):
        raise ValueError(f"ROC curve {name!r} contains non-finite (NaN/inf) fpr or tpr values")
    if np.any((fpr < 0.0) | (fpr > 1.0)):
        raise ValueError(
            f"ROC curve {name!r} has fpr outside [0, 1] (min={float(fpr.min()):g}, max={float(fpr.max()):g})"
        )
    if np.any((tpr < 0.0) | (tpr > 1.0)):
        raise ValueError(
            f"ROC curve {name!r} has tpr outside [0, 1] (min={float(tpr.min()):g}, max={float(tpr.max()):g})"
        )

    tol = 1e-12
    # Accept descending-threshold order (high FPR -> low FPR) by reversing both arrays together
    if fpr[0] > fpr[-1] and np.all(np.diff(fpr) <= tol) and np.all(np.diff(tpr) <= tol):
        fpr = fpr[::-1].copy()
        tpr = tpr[::-1].copy()

    if np.any(np.diff(fpr) < -tol):
        raise ValueError(f"ROC curve {name!r} has non-monotonic fpr order")
    if np.any(np.diff(tpr) < -tol):
        raise ValueError(f"ROC curve {name!r} has non-monotonic tpr order")

    if float(fpr[-1] - fpr[0]) <= tol:
        raise ValueError(
            f"ROC curve {name!r} has zero FPR span [{float(fpr[0]):g}, {float(fpr[-1]):g}]"
        )

    auc = _trapz(tpr, fpr)
    is_full = abs(float(fpr[0]) - 0.0) <= 1e-9 and abs(float(fpr[-1]) - 1.0) <= 1e-9
    return fpr, tpr, auc, is_full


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
            fpr, tpr, auc, is_full = validate_roc_curve(str(name), pair[0], pair[1])
            is_hl = (highlight is not None and name == highlight)
            if highlight is not None and not is_hl:
                col = non_hl_colors[nh_i % len(non_hl_colors)]
                nh_i += 1
            else:
                col = ts["accent"] if is_hl else ts["series"][idx % len(ts["series"])]
            ls = ts["linestyles"][idx % len(ts["linestyles"])]
            lw = ts["lw_main"] + 0.3 if is_hl else ts["lw_secondary"] + 0.1
            auc_lbl = (
                f"{name} (AUC = {auc:.3f})"
                if is_full
                else f"{name} (pAUC[{fpr[0]:.2f}–{fpr[-1]:.2f}] = {auc:.3f})"
            )
            ax.plot(fpr, tpr, color=col, ls=ls, lw=lw, label=auc_lbl, zorder=4 + idx)
            if show_youden and (is_hl or (highlight is None and idx == 0)):
                j_idx = int(np.argmax(tpr - fpr))
                ax.plot(fpr[j_idx], tpr[j_idx], marker="o", ms=lm["marker_highlight_ms"], color=col, mec="white", mew=0.9, zorder=6)
                # Place Youden label inside the curve area when near the top so it does not cover the curve (P1-09)
                y_high = float(tpr[j_idx]) > 0.78
                ax.annotate(
                    f"Youden ({fpr[j_idx]:.2f}, {tpr[j_idx]:.2f})",
                    xy=(fpr[j_idx], tpr[j_idx]),
                    xytext=(8, -14) if y_high else (6, 10),
                    textcoords="offset points",
                    ha="left",
                    va="top" if y_high else "bottom",
                    fontsize=lm["note"],
                    color=col,
                    fontweight="bold",
                    bbox=dict(facecolor="white", edgecolor="none", alpha=0.90, pad=0.14),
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
