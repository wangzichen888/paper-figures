"""Matrix and confusion-matrix heatmaps with two-tier numeric hierarchy (P0-08, VIS-05)."""
from __future__ import annotations

import matplotlib as mpl
import numpy as np

from ..style import WIDTH_FULL_MM, get_theme_spec, layout_metrics


def _luminance(rgba) -> float:
    r, g, b = float(rgba[0]), float(rgba[1]), float(rgba[2])
    return 0.299 * r + 0.587 * g + 0.114 * b


def confusion_heatmap(
    ax,
    matrix,
    labels,
    cmap: str | None = None,
    title: str | None = None,
    letter: str | None = None,
    mode: str = "counts",
    col_labels=None,
    show_row_totals: bool = False,
    subtitle: str | None = None,
    xlabel: str = "Predicted",
    ylabel: str = "Observed",
):
    """Plot a square confusion matrix with softened borders, crisp white dividers,
    luminance-aware ink contrast, and two-tier typography (count bold / row % lighter).
    """
    if mode not in {"counts", "proportions"}:
        raise ValueError(f"mode must be 'counts' or 'proportions', got {mode!r}")

    arr = np.asarray(matrix, dtype=float)
    if arr.ndim != 2 or arr.shape[0] != arr.shape[1] or arr.shape[0] == 0:
        raise ValueError("matrix must be a non-empty square 2D array")
    row_labels = [str(x) for x in labels]
    x_labels = row_labels if col_labels is None else [str(x) for x in col_labels]
    if len(row_labels) != arr.shape[0]:
        raise ValueError(f"labels length ({len(row_labels)}) must match matrix rows ({arr.shape[0]})")
    if len(x_labels) != arr.shape[1]:
        raise ValueError(f"col_labels length ({len(x_labels)}) must match matrix cols ({arr.shape[1]})")
    if not np.all(np.isfinite(arr)):
        raise ValueError("matrix contains NaN or inf")
    if np.any(arr < 0):
        raise ValueError("matrix must not contain negative values")

    if mode == "counts":
        if not np.all(np.abs(arr - np.round(arr)) <= 1e-9):
            raise ValueError(
                "counts mode requires integer entries; pass mode='proportions' for fractional matrices"
            )
    else:
        if np.any(arr > 1.0 + 1e-9):
            raise ValueError("proportions mode expects values in [0, 1]")

    maximum = float(arr.max())
    if maximum <= 0:
        raise ValueError("matrix must contain at least one positive value")

    ts = get_theme_spec()
    fig_w = ax.figure.get_size_inches()[0] * 25.4 if ax.figure else WIDTH_FULL_MM
    lm = layout_metrics(fig_w)
    use_cmap_name = cmap or ts["cmap"]
    cmap_obj = mpl.colormaps[use_cmap_name]

    # Mild headroom so max cell stays rich without crushing contrast
    vmax = 1.0 if mode == "proportions" else maximum * 1.06
    image = ax.imshow(arr, cmap=cmap_obj, vmin=0.0, vmax=vmax, aspect="equal")
    row_sums = arr.sum(axis=1)

    norm = mpl.colors.Normalize(vmin=0.0, vmax=vmax)
    for i in range(arr.shape[0]):
        for j in range(arr.shape[1]):
            val = float(arr[i, j])
            rgba = cmap_obj(norm(val))
            is_dark = _luminance(rgba) < 0.56
            primary_color = "white" if is_dark else ts["ink"]
            secondary_color = "#E5EBF0" if is_dark else "#4B5563"

            if mode == "counts":
                count_int = int(round(val))
                if row_sums[i] > 0:
                    share = 100.0 * val / float(row_sums[i])
                    sec_text = f"{share:.1f}%"
                else:
                    sec_text = "—"
                # Two-tier layered text locked visually together inside any cell size
                ax.text(
                    j,
                    i - 0.03,
                    f"{count_int}",
                    ha="center",
                    va="bottom",
                    fontsize=lm["cell_primary"],
                    fontweight="bold",
                    color=primary_color,
                    zorder=4,
                )
                ax.text(
                    j,
                    i + 0.05,
                    sec_text,
                    ha="center",
                    va="top",
                    fontsize=lm["cell_secondary"],
                    fontweight="normal",
                    color=secondary_color,
                    zorder=4,
                )
            else:
                ax.text(
                    j,
                    i,
                    f"{100.0 * val:.1f}%",
                    ha="center",
                    va="center",
                    fontsize=lm["cell_primary"],
                    fontweight="bold",
                    color=primary_color,
                    zorder=4,
                )

    # Crisp white internal dividers & softened outer frame
    ax.set_xticks(np.arange(arr.shape[1] + 1) - 0.5, minor=True)
    ax.set_yticks(np.arange(arr.shape[0] + 1) - 0.5, minor=True)
    ax.grid(which="minor", color="white", linestyle="-", linewidth=1.6, zorder=3)
    ax.tick_params(which="minor", bottom=False, left=False)

    for spine in ax.spines.values():
        spine.set_visible(True)
        spine.set_color("#CBD5E1")
        spine.set_linewidth(0.75)

    ax.set_xticks(range(len(x_labels)))
    ax.set_yticks(range(len(row_labels)))
    ax.set_xticklabels(x_labels, fontsize=lm["tick"], color=ts["ink"])
    if show_row_totals and mode == "counts":
        y_disp = [f"{lbl}\n(n={int(round(row_sums[i]))})" for i, lbl in enumerate(row_labels)]
    else:
        y_disp = row_labels
    ax.set_yticklabels(y_disp, fontsize=lm["tick"], color=ts["ink"])
    ax.set_xlabel(xlabel, fontsize=lm["label"], color=ts["ink"], labelpad=4)
    ax.set_ylabel(ylabel, fontsize=lm["label"], color=ts["ink"], labelpad=4)
    ax.tick_params(axis="both", which="major", length=0, pad=5)

    if title:
        ax.set_title(title, fontsize=lm["title"], fontweight="bold", pad=12 if subtitle else 7, color=ts["ink"])
    if subtitle:
        ax.text(0.5, 1.015, subtitle, transform=ax.transAxes, ha="center", va="bottom", fontsize=lm["note"], color=ts["reference"])
    if letter:
        ax.text(0, 1.04, letter, transform=ax.transAxes, va="bottom", fontsize=lm["panel"], fontweight="bold", color=ts["ink"])
    return image
