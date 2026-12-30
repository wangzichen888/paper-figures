"""Grouped bar (with error bars & significance brackets) and stacked bar recipes."""
from __future__ import annotations

from typing import Any, Sequence
import textwrap
import warnings

from matplotlib.colors import to_rgb
import numpy as np

from ..style import WIDTH_FULL_MM, get_theme_spec, layout_metrics, set_title_block
from .annotations import add_significance_bracket


def _char_display_units(text: str) -> float:
    return sum(1.75 if ord(ch) > 0x2E7F else 1.0 for ch in text)


def _wrap_single_label(label: str, max_units: float) -> str:
    """Wrap a category label preserving manual newlines and units/thresholds."""
    if "\n" in label:
        return label
    if _char_display_units(label) <= max_units:
        return label
    # Try whitespace/slash wrapping first (avoid breaking English words mid-word when spaces exist)
    norm = label.replace("/", "/ ")
    width_int = max(int(max_units), 6)
    has_spaces = (" " in norm.strip())
    wrapped = textwrap.wrap(
        norm,
        width=width_int,
        break_long_words=not has_spaces,
        break_on_hyphens=not has_spaces,
    )
    if len(wrapped) <= 4:
        return "\n".join(line.replace("/ ", "/").strip() for line in wrapped)
    # Fallback: limit to 3 lines cleanly without dropping text
    chunks: list[str] = []
    cur = ""
    cur_u = 0.0
    for ch in label:
        cu = 1.75 if ord(ch) > 0x2E7F else 1.0
        if cur and cur_u + cu > max_units and len(chunks) < 2:
            chunks.append(cur.strip())
            cur = ch
            cur_u = cu
        else:
            cur += ch
            cur_u += cu
    if cur:
        chunks.append(cur.strip())
    return "\n".join(chunks)


def _apply_smart_xticklabels(
    ax,
    categories: Sequence[str],
    lm: dict[str, Any],
    ts: dict[str, Any],
    *,
    rotate_xticks: bool | None = None,
) -> None:
    """Adapt x-tick labels to available slot width via wrapping and/or rotation (P1-01c)."""
    n_cat = max(len(categories), 1)
    fig_w_pt = (ax.figure.get_size_inches()[0] * 72.0) if ax.figure else (WIDTH_FULL_MM / 25.4 * 72.0)
    # Estimate axes width fraction (for composites, subplots occupy ~0.38–0.42 of fig width)
    try:
        ax_w_pt = ax.get_position().width * fig_w_pt
    except Exception:
        ax_w_pt = fig_w_pt * 0.80
    slot_pt = max(ax_w_pt / n_cat, 24.0)
    fs = float(lm["tick"])
    # Conservative average character width ~0.60 * fontsize in pt with inter-label margin
    max_units = max((slot_pt * 0.78) / (fs * 0.60), 6.0)

    raw_labels = [str(c) for c in categories]
    max_raw = max((max((_char_display_units(ln) for ln in s.splitlines()), default=0.0) for s in raw_labels), default=0.0)

    if rotate_xticks is True:
        disp = raw_labels
        ax.set_xticklabels(disp, fontsize=fs, color=ts["ink"], rotation=28, ha="right", rotation_mode="anchor")
        ax._pf_xtick_extra_bottom = True
        return

    if max_raw <= max_units:
        ax.set_xticklabels(raw_labels, fontsize=fs, color=ts["ink"])
        return

    wrapped = [_wrap_single_label(s, max_units) for s in raw_labels]
    max_wrapped = max((max((_char_display_units(ln) for ln in s.splitlines()), default=0.0) for s in wrapped), default=0.0)
    max_lines = max((len(s.splitlines()) for s in wrapped), default=1)

    if max_wrapped <= max_units * 1.65 and max_lines <= 4 and rotate_xticks is not True:
        eff_fs = max(fs - (0.5 if max_lines >= 3 else 0.0), 6.2)
        ax.set_xticklabels(wrapped, fontsize=eff_fs, color=ts["ink"])
        if max_lines >= 2:
            ax._pf_xtick_extra_bottom = True
    else:
        ax.set_xticklabels(wrapped if max_lines <= 2 else raw_labels, fontsize=max(fs - 0.4, 6.2), color=ts["ink"], rotation=28, ha="right", rotation_mode="anchor")
        ax._pf_xtick_extra_bottom = True


def _text_on_color(hex_or_rgb: Any) -> str:
    r, g, b = to_rgb(hex_or_rgb)
    lum = 0.2126 * r + 0.7152 * g + 0.0722 * b
    return "white" if lum < 0.52 else "#1F2933"


def grouped_bar_plot(
    ax,
    categories: Sequence[str],
    series: dict[str, Sequence[float]],
    *,
    errors: dict[str, Sequence[float] | tuple[Sequence[float], Sequence[float]]] | None = None,
    xlabel: str = "",
    ylabel: str = "",
    title: str | None = None,
    subtitle: str | None = None,
    highlight: str | None = None,
    value_fmt: str = "{v:.1f}",
    show_values: bool = True,
    horizontal: bool = False,
    significance_brackets: Sequence[tuple[float, float, float, str]] | None = None,
    legend_loc: str = "upper center",
    legend_ncol: int | None = None,
    ylim: tuple[float, float] | None = None,
    rotate_xticks: bool | None = None,
):
    """Publication-grade grouped bar / ablation chart with error bars, highlight, and brackets."""
    if not categories:
        raise ValueError("categories must not be empty")
    if not series:
        raise ValueError("series must not be empty")
    if highlight is not None and highlight not in series:
        raise ValueError(f"highlight series {highlight!r} not found in {list(series)}")

    ts = get_theme_spec()
    fig_w = ax.figure.get_size_inches()[0] * 25.4 if ax.figure else WIDTH_FULL_MM
    lm = layout_metrics(fig_w)

    n_cat = len(categories)
    names = list(series.keys())
    n_ser = len(names)
    x = np.arange(n_cat, dtype=float)
    total_w = 0.78 if n_ser > 1 else 0.58
    bar_w = total_w / n_ser

    ax.grid(axis="x" if horizontal else "y", color=ts["grid"], ls=ts["grid_ls"], lw=0.55, alpha=ts["grid_alpha"], zorder=0)
    ax.set_axisbelow(True)
    ax.spines["left"].set_color(ts["spine_color"])
    ax.spines["bottom"].set_color(ts["spine_color"])

    all_tops: list[float] = [0.0]
    all_mins: list[float] = [0.0]

    pending_labels: list[tuple[float, float, float, float, str, bool]] = []

    for idx, sname in enumerate(names):
        vals = np.asarray(series[sname], dtype=float)
        if vals.shape != (n_cat,):
            raise ValueError(f"series {sname!r} length {len(vals)} != {n_cat}")
        if not np.all(np.isfinite(vals)):
            raise ValueError(f"series {sname!r} contains non-finite values")

        is_hl = (highlight is not None and sname == highlight)
        if highlight is not None:
            if is_hl:
                color = ts["accent"]
            else:
                alt_palette = ["#BAC6D2", "#8FA1B3", "#64748B", "#CBD5E1"]
                color = alt_palette[idx % len(alt_palette)]
            alpha = 0.96 if is_hl else 0.88
            ec = ts["ink"] if is_hl else "white"
            ew = 0.65 if is_hl else 0.55
        else:
            color = ts["series"][idx % len(ts["series"])]
            alpha = 0.92
            ec = "white"
            ew = 0.5

        offset = (idx - 0.5 * (n_ser - 1)) * bar_w
        pos = x + offset

        yerr = None
        if errors and sname in errors:
            raw_e = errors[sname]
            if isinstance(raw_e, tuple) and len(raw_e) == 2:
                lo_e = np.asarray(raw_e[0], dtype=float)
                hi_e = np.asarray(raw_e[1], dtype=float)
                if np.any(lo_e < 0) or np.any(hi_e < 0) or not (np.all(np.isfinite(lo_e)) and np.all(np.isfinite(hi_e))):
                    raise ValueError(f"asymmetric error values for {sname!r} must be finite and >= 0")
                yerr = np.vstack([lo_e, hi_e])
                pos_err = hi_e
                neg_err = lo_e
            else:
                ev = np.asarray(raw_e, dtype=float)
                if np.any(ev < 0) or not np.all(np.isfinite(ev)):
                    raise ValueError(f"error values for {sname!r} must be finite and >= 0")
                yerr = ev
                pos_err = ev
                neg_err = ev
        else:
            pos_err = np.zeros(n_cat)
            neg_err = np.zeros(n_cat)

        err_kw = dict(ecolor=ts["ink"], elinewidth=0.85, capsize=2.0 if n_ser <= 3 else 1.5, capthick=0.85, zorder=5)
        if horizontal:
            ax.barh(pos, vals, height=bar_w * 0.92, color=color, alpha=alpha, edgecolor=ec, linewidth=ew, label=sname, xerr=yerr, error_kw=err_kw, zorder=3)
        else:
            ax.bar(pos, vals, width=bar_w * 0.92, color=color, alpha=alpha, edgecolor=ec, linewidth=ew, label=sname, yerr=yerr, error_kw=err_kw, zorder=3)

        all_tops.extend((vals + pos_err).tolist())
        all_mins.extend((vals - neg_err).tolist())

        if show_values:
            for p_i, v_i, pe_i, ne_i in zip(pos, vals, pos_err, neg_err):
                pending_labels.append((float(p_i), float(v_i), float(pe_i), float(ne_i), value_fmt.format(v=v_i), is_hl))

    v_max = max(all_tops) if all_tops else 0.0
    v_min = min(all_mins) if all_mins else 0.0
    all_zero = (v_max == 0.0 and v_min == 0.0)
    v_span = 1.0 if all_zero else max(v_max - v_min, 1e-6)

    if show_values:
        val_fs = max(lm["value"] - (0.7 if n_ser >= 4 else 0.3), 6.0)
        for p_i, v_i, pe_i, ne_i, txt, is_hl in pending_labels:
            if horizontal:
                if v_i < 0:
                    ax.annotate(
                        txt,
                        xy=(v_i - ne_i, p_i),
                        xytext=(-3.0, 0),
                        textcoords="offset points",
                        va="center",
                        ha="right",
                        fontsize=val_fs,
                        fontweight="bold" if is_hl else "normal",
                        color=ts["accent"] if is_hl else ts["ink"],
                        zorder=6,
                    )
                else:
                    ax.annotate(
                        txt,
                        xy=(v_i + pe_i, p_i),
                        xytext=(3.0, 0),
                        textcoords="offset points",
                        va="center",
                        ha="left",
                        fontsize=val_fs,
                        fontweight="bold" if is_hl else "normal",
                        color=ts["accent"] if is_hl else ts["ink"],
                        zorder=6,
                    )
            else:
                if v_i < 0:
                    ax.annotate(
                        txt,
                        xy=(p_i, v_i - ne_i),
                        xytext=(0, -2.5),
                        textcoords="offset points",
                        va="top",
                        ha="center",
                        fontsize=val_fs,
                        fontweight="bold" if is_hl else "normal",
                        color=ts["accent"] if is_hl else ts["ink"],
                        zorder=6,
                    )
                else:
                    ax.annotate(
                        txt,
                        xy=(p_i, v_i + pe_i),
                        xytext=(0, 2.5),
                        textcoords="offset points",
                        va="bottom",
                        ha="center",
                        fontsize=val_fs,
                        fontweight="bold" if is_hl else "normal",
                        color=ts["accent"] if is_hl else ts["ink"],
                        zorder=6,
                    )

    if horizontal:
        ax.set_yticks(x)
        ax.set_yticklabels(categories, fontsize=lm["tick"], color=ts["ink"])
        ax.invert_yaxis()
        if ylim is not None:
            if float(ylim[0]) > 0.0 or float(ylim[1]) < 0.0:
                warnings.warn(
                    f"grouped_bar_plot: explicit axis limits {ylim} exclude zero baseline (0.0); "
                    "truncated bar axes can distort visual comparisons",
                    UserWarning,
                    stacklevel=2,
                )
            ax.set_xlim(ylim)
        elif all_zero:
            ax.set_xlim(0.0, 1.0)
        else:
            pad_pos = 0.20 if show_values else 0.08
            pad_neg = 0.22 if show_values else 0.10
            x_lo = 0.0 if v_min >= 0.0 else v_min - pad_neg * v_span
            x_hi = (0.06 * v_span if v_min < 0.0 else 1.0) if v_max <= 0.0 else v_max + pad_pos * v_span
            ax.set_xlim(x_lo, x_hi)
        if v_min < 0.0:
            ax.axvline(0.0, color=ts["spine_color"], lw=0.9, zorder=2)
        ax.set_xlabel(xlabel or ylabel, fontsize=lm["label"], color=ts["ink"])
        if ylabel and xlabel:
            ax.set_ylabel(ylabel, fontsize=lm["label"], color=ts["ink"])
    else:
        ax.set_xticks(x)
        _apply_smart_xticklabels(ax, categories, lm, ts, rotate_xticks=rotate_xticks)
        if ylim is not None:
            if float(ylim[0]) > 0.0 or float(ylim[1]) < 0.0:
                warnings.warn(
                    f"grouped_bar_plot: explicit axis limits {ylim} exclude zero baseline (0.0); "
                    "truncated bar axes can distort visual comparisons",
                    UserWarning,
                    stacklevel=2,
                )
            ax.set_ylim(ylim)
        elif all_zero:
            ax.set_ylim(0.0, 1.0)
        else:
            pad_top = 0.24 if (significance_brackets or show_values) else 0.14
            pad_bot = 0.20 if show_values else 0.12
            y_lo = 0.0 if v_min >= 0.0 else v_min - pad_bot * v_span
            y_hi = (0.06 * v_span if v_min < 0.0 else 1.0) if v_max <= 0.0 else v_max + pad_top * v_span
            ax.set_ylim(y_lo, y_hi)
        if v_min < 0.0:
            ax.axhline(0.0, color=ts["spine_color"], lw=0.9, zorder=2)
        ax.set_xlabel(xlabel, fontsize=lm["label"], color=ts["ink"])
        ax.set_ylabel(ylabel, fontsize=lm["label"], color=ts["ink"])

    ax.tick_params(axis="both", labelsize=lm["tick"], colors=ts["axis"])

    if significance_brackets and not horizontal:
        for b in significance_brackets:
            x1, x2, y_b, lbl = b
            add_significance_bracket(ax, float(x1), float(x2), float(y_b), str(lbl))

    if n_ser > 1:
        ncol = legend_ncol if legend_ncol is not None else min(n_ser, 4)
        if legend_loc == "upper center":
            ax.legend(
                loc="lower left",
                bbox_to_anchor=(0.0, 1.01),
                ncol=ncol,
                fontsize=lm["legend"],
                frameon=False,
                columnspacing=1.1,
                handlelength=1.4,
            )
            ax._pf_top_legend = True
        else:
            ax.legend(
                loc=legend_loc,
                ncol=ncol,
                fontsize=max(lm["legend"] - 0.5, 6.0),
                frameon=False,
                columnspacing=0.75,
                handlelength=1.1,
                handletextpad=0.35,
                borderaxespad=0.35,
            )

    if title:
        pad = 22 if (n_ser > 1 and legend_loc == "upper center") else 10
        set_title_block(ax, title, subtitle=subtitle, align="left", pad=pad)
    return ax


def stacked_bar_plot(
    ax,
    categories: Sequence[str],
    components: dict[str, Sequence[float]],
    *,
    normalize: bool = True,
    ylabel: str = "",
    xlabel: str = "",
    title: str | None = None,
    subtitle: str | None = None,
    label_threshold: float = 7.0,
    fmt: str | None = None,
    bar_width: float = 0.62,
    rotate_xticks: bool | None = None,
):
    """Stacked absolute or 100%-normalized composition bar chart with adaptive inside labels."""
    if not categories or not components:
        raise ValueError("categories and components must not be empty")
    ts = get_theme_spec()
    fig_w = ax.figure.get_size_inches()[0] * 25.4 if ax.figure else WIDTH_FULL_MM
    lm = layout_metrics(fig_w)

    n_cat = len(categories)
    x = np.arange(n_cat, dtype=float)
    names = list(components.keys())
    mat = np.vstack([np.asarray(components[k], dtype=float) for k in names])
    if mat.shape[1] != n_cat:
        raise ValueError("all component lengths must match len(categories)")
    if not np.all(np.isfinite(mat)) or np.any(mat < 0):
        raise ValueError("stacked bar values must be finite and >= 0")

    totals = mat.sum(axis=0)
    if normalize:
        if np.any(totals <= 0):
            raise ValueError("category totals must be > 0 when normalize=True")
        plot_mat = (mat / totals[None, :]) * 100.0
        eff_fmt = fmt or "{v:.0f}%"
        eff_ylabel = ylabel or "Share (%)"
    else:
        plot_mat = mat
        eff_fmt = fmt or "{v:.1f}"
        eff_ylabel = ylabel or "Value"

    ax.grid(axis="y", color=ts["grid"], ls=ts["grid_ls"], lw=0.55, alpha=ts["grid_alpha"], zorder=0)
    ax.set_axisbelow(True)

    bottom = np.zeros(n_cat, dtype=float)
    for idx, cname in enumerate(names):
        vals = plot_mat[idx]
        color = ts["series"][idx % len(ts["series"])]
        ax.bar(x, vals, width=bar_width, bottom=bottom, color=color, edgecolor="white", linewidth=0.8, label=cname, zorder=3)
        tcol = _text_on_color(color)
        for xi, bi, vi, tot_i in zip(x, bottom, vals, totals):
            pct_share = vi if normalize else (100.0 * vi / tot_i if tot_i > 0 else 0.0)
            if pct_share >= label_threshold:
                ax.text(
                    xi,
                    bi + 0.5 * vi,
                    eff_fmt.format(v=vi),
                    ha="center",
                    va="center",
                    fontsize=max(lm["value"] - 0.4, 6.0),
                    fontweight="bold",
                    color=tcol,
                    zorder=5,
                )
        bottom += vals

    ax.set_xticks(x)
    _apply_smart_xticklabels(ax, categories, lm, ts, rotate_xticks=rotate_xticks)
    ax.set_ylim(0, 102.0 if normalize else float(bottom.max()) * 1.12)
    ax.set_xlabel(xlabel, fontsize=lm["label"], color=ts["ink"])
    ax.set_ylabel(eff_ylabel, fontsize=lm["label"], color=ts["ink"])
    ax.tick_params(axis="both", labelsize=lm["tick"], colors=ts["axis"])
    ax.legend(
        loc="lower left",
        bbox_to_anchor=(0.0, 1.01),
        ncol=min(len(names), 4),
        fontsize=lm["legend"],
        frameon=False,
        columnspacing=1.1,
        handlelength=1.2,
    )
    ax._pf_top_legend = True
    if title:
        set_title_block(ax, title, subtitle=subtitle, align="left", pad=22)
    return ax
