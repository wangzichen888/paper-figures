"""General rectangular / correlation / hyperparameter annotated heatmap recipe."""
from __future__ import annotations

from typing import Sequence

import matplotlib.pyplot as plt
from matplotlib.colors import Normalize, TwoSlopeNorm
import numpy as np

from ..style import WIDTH_FULL_MM, get_theme_spec, layout_metrics, set_title_block


def annotated_heatmap(
    ax,
    matrix,
    row_labels: Sequence[str],
    col_labels: Sequence[str],
    *,
    diverging: bool = False,
    center: float = 0.0,
    cmap: str | None = None,
    vmin: float | None = None,
    vmax: float | None = None,
    fmt: str = "{v:.2f}",
    mask_upper: bool = False,
    sig_matrix=None,
    colorbar: bool = True,
    colorbar_label: str = "",
    xlabel: str = "",
    ylabel: str = "",
    title: str | None = None,
    subtitle: str | None = None,
    rotate_xticks: bool = False,
):
    """Publication-ready annotated heatmap supporting diverging zero-centered & triangular masks."""
    ts = get_theme_spec()
    fig_w = ax.figure.get_size_inches()[0] * 25.4 if ax.figure else WIDTH_FULL_MM
    lm = layout_metrics(fig_w)

    mat = np.asarray(matrix, dtype=float)
    nr, nc = mat.shape
    if nr != len(row_labels) or nc != len(col_labels):
        raise ValueError(f"matrix shape {mat.shape} != ({len(row_labels)}, {len(col_labels)})")

    plot_mat = mat.copy()
    if mask_upper:
        if nr != nc:
            raise ValueError("mask_upper=True requires a square matrix")
        for r in range(nr):
            for c in range(c_start := r + 1, nc):
                plot_mat[r, c] = np.nan

    finite_vals = plot_mat[np.isfinite(plot_mat)]
    if finite_vals.size == 0:
        raise ValueError("heatmap contains no finite values")

    eff_cmap_name = cmap or ("RdBu_r" if diverging else ts["cmap"])
    cm = plt.get_cmap(eff_cmap_name).with_extremes(bad="white")

    if diverging:
        lo = float(np.min(finite_vals)) if vmin is None else float(vmin)
        hi = float(np.max(finite_vals)) if vmax is None else float(vmax)
        span = max(abs(lo - center), abs(hi - center), 1e-6)
        norm = TwoSlopeNorm(vmin=center - span, vcenter=center, vmax=center + span)
    else:
        lo = float(np.min(finite_vals)) if vmin is None else float(vmin)
        hi = float(np.max(finite_vals)) if vmax is None else float(vmax)
        if lo == hi:
            hi = lo + 1.0
        norm = Normalize(vmin=lo, vmax=hi)

    # P1-06: Render small/medium matrices as crisp vector cells (pcolormesh) instead of low-DPI raster imshow
    if nr * nc <= 400:
        x_edges = np.arange(nc + 1, dtype=float) - 0.5
        y_edges = np.arange(nr + 1, dtype=float) - 0.5
        im = ax.pcolormesh(
            x_edges,
            y_edges,
            plot_mat,
            cmap=cm,
            norm=norm,
            edgecolors="white",
            linewidth=1.35,
            shading="flat",
        )
        ax.set_xlim(-0.5, nc - 0.5)
        ax.set_ylim(nr - 0.5, -0.5)
        ax.set_aspect("equal")
    else:
        im = ax.imshow(plot_mat, cmap=cm, norm=norm, aspect="equal", interpolation="nearest")
        ax.set_xticks(np.arange(nc + 1) - 0.5, minor=True)
        ax.set_yticks(np.arange(nr + 1) - 0.5, minor=True)
        ax.grid(which="minor", color="white", linestyle="-", linewidth=1.35)
        ax.tick_params(which="minor", bottom=False, left=False)

    for sp in ax.spines.values():
        sp.set_visible(True)
        sp.set_color(ts["grid"])
        sp.set_linewidth(0.8)

    cell_fs = max(lm["cell_secondary"] if max(nr, nc) >= 6 else lm["cell_primary"] - 0.8, 6.0)
    for r in range(nr):
        for c in range(nc):
            val = plot_mat[r, c]
            if not np.isfinite(val):
                continue
            rgba = cm(norm(val))
            lum = 0.2126 * rgba[0] + 0.7152 * rgba[1] + 0.0722 * rgba[2]
            tcol = "white" if lum < 0.50 else ts["ink"]
            txt = fmt.format(v=val)
            if sig_matrix is not None:
                star = str(sig_matrix[r][c]).strip()
                if star:
                    txt = f"{txt}{star}"
            ax.text(c, r, txt, ha="center", va="center", fontsize=cell_fs, fontweight="bold" if lum < 0.50 else "normal", color=tcol)

    ax.set_xticks(np.arange(nc))
    ax.set_xticklabels(
        col_labels,
        fontsize=max(lm["tick"] - 0.5, 6.0) if rotate_xticks else lm["tick"],
        color=ts["ink"],
        rotation=42 if rotate_xticks else 0,
        ha="right" if rotate_xticks else "center",
        rotation_mode="anchor" if rotate_xticks else "default",
    )
    ax.set_yticks(np.arange(nr))
    ax.set_yticklabels(row_labels, fontsize=lm["tick"], color=ts["ink"])
    ax.tick_params(which="major", length=0, pad=4)
    ax.set_xlabel(xlabel, fontsize=lm["label"], color=ts["ink"])
    ax.set_ylabel(ylabel, fontsize=lm["label"], color=ts["ink"])

    if colorbar:
        cbar = ax.figure.colorbar(im, ax=ax, fraction=0.044, pad=0.025)
        if getattr(cbar, "solids", None) is not None:
            cbar.solids.set_rasterized(False)
            cbar.solids.set_edgecolor("face")
        cbar.ax.tick_params(labelsize=max(lm["tick"] - 0.4, 6.0), colors=ts["axis"], width=0.5, length=2.0)
        cbar.outline.set_edgecolor(ts["grid"])
        cbar.outline.set_linewidth(0.7)
        if colorbar_label:
            cbar.set_label(colorbar_label, fontsize=lm["note"], color=ts["ink"], labelpad=3)
        ax._pf_has_colorbar = True

    if title:
        set_title_block(ax, title, subtitle=subtitle, align="left", pad=10)
    return ax
