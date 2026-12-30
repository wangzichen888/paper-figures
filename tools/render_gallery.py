"""Standalone single-environment gallery & showcase generator for `paper-figures v0.3.0`.

Generates:
  - F01–F12 (core recipes)
  - F13–F19 (v0.3.0 recipes: grouped bar, Pareto scatter, diverging heatmap,
             radar, 100% stacked bar, ROC/AUC, declarative 2x2 composite)
  - hero-comparison.png (Default Matplotlib vs paper-figures v0.3.0)
  - themes-5.png (5-theme strip: journal / nature / ieee / engineering / competition)

Usage:
    python tools/render_gallery.py --out docs/gallery
    python tools/render_gallery.py --out build/gallery --theme nature
"""
from __future__ import annotations

import argparse
import csv
import importlib.util
from pathlib import Path
import tempfile

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from paper_figures.builtins import build_composite
from paper_figures.recipes import (
    annotated_heatmap,
    cdf_roc_plot,
    grouped_bar_plot,
    interval_plot,
    radar_plot,
    scatter_regression_plot,
    stacked_bar_plot,
)
from paper_figures.spec import load_specs
from paper_figures.style import WIDTH_FULL_MM, new_figure, save_figure, use_style


def _load_render_review():
    here = Path(__file__).resolve().parent
    spec = importlib.util.spec_from_file_location("render_review", here / "render_review.py")
    if spec is None or spec.loader is None:
        raise RuntimeError("Could not load tools/render_review.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _showcase_dir() -> Path:
    return Path(__file__).resolve().parent.parent / "examples" / "paper-showcase"


def _read_dict(p: Path) -> list[dict[str, str]]:
    with p.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def _read_matrix(p: Path):
    with p.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.reader(f))
    cols = rows[0][1:]
    rls = [r[0] for r in rows[1:]]
    mat = np.asarray([[float(v) for v in r[1:]] for r in rows[1:]], dtype=float)
    return rls, cols, mat


def _render_v03_gallery(out_dir: Path, theme: str = "nature") -> None:
    sc = _showcase_dir()
    data = sc / "data"

    # F13: Grouped ablation bar
    rows = _read_dict(data / "ablation.csv")
    cats = list(dict.fromkeys(r["category"] for r in rows))
    sers = list(dict.fromkeys(r["series"] for r in rows))
    vm = {(r["category"], r["series"]): float(r["value"]) for r in rows}
    em = {(r["category"], r["series"]): float(r["err"]) for r in rows}
    with use_style(theme=theme) as st:
        fig, ax = new_figure(WIDTH_FULL_MM, 78)
        grouped_bar_plot(
            ax, cats, {s: [vm[(c, s)] for c in cats] for s in sers},
            errors={s: [em[(c, s)] for c in cats] for s in sers},
            ylabel="Score (%)",
            title="Full pipeline outperforms every ablation across 3 benchmarks",
            subtitle="Synthetic scores (%) with illustrative +/- error bars; n = [TBD]",
            highlight="Proposed (Full)",
            significance_brackets=[(-0.29, 0.29, 87.5, "+17.4 pp"), (0.71, 1.29, 60.5, "+18.9 pp")],
        )
        fig.tight_layout(pad=1.0)
        save_figure(fig, out_dir / "F13", formats=("png",), png_dpi=320, style=st, strict_glyphs=False)

    # F14: Scatter + Pareto frontier
    rows = _read_dict(data / "pareto.csv")
    with use_style(theme=theme) as st:
        fig, ax = new_figure(WIDTH_FULL_MM, 80)
        scatter_regression_plot(
            ax,
            [float(r["x"]) for r in rows],
            [float(r["y"]) for r in rows],
            groups=[r["group"] for r in rows],
            labels=[r["label"] for r in rows],
            xlabel="Latency (ms / query)",
            ylabel="Accuracy (%)",
            title="Proposed models dominate the accuracy-latency Pareto frontier",
            subtitle="Dashed envelope connects non-dominated operating points (synthetic)",
            regression=False,
            pareto="min_x_max_y",
            highlight_label="Ours-7B",
            legend_loc="lower right",
        )
        fig.tight_layout(pad=1.0)
        save_figure(fig, out_dir / "F14", formats=("png",), png_dpi=320, style=st, strict_glyphs=False)

    # F15: Diverging correlation heatmap with masked upper triangle
    rls, cols, mat = _read_matrix(data / "corr.csv")
    with use_style(theme=theme) as st:
        fig, ax = new_figure(118, 86)
        annotated_heatmap(
            ax, mat, rls, cols,
            diverging=True, center=0.0, vmin=-1.0, vmax=1.0, mask_upper=True,
            title="Metric correlation structure (lower triangle)",
            subtitle="Synthetic Pearson r values; RdBu_r centered at 0",
            colorbar_label="Pearson r",
            rotate_xticks=True,
        )
        fig.tight_layout(pad=1.0)
        save_figure(fig, out_dir / "F15", formats=("png",), png_dpi=320, style=st, strict_glyphs=False)

    # F16: Radar 6-axis comparison
    rows = _read_dict(data / "radar.csv")
    m_col = list(rows[0].keys())[0]
    metrics = [r[m_col] for r in rows]
    r_series = {col: [float(r[col]) for r in rows] for col in list(rows[0].keys())[1:]}
    with use_style(theme=theme) as st:
        fig, ax = plt.subplots(figsize=(122 / 25.4, 90 / 25.4), subplot_kw={"projection": "polar"})
        radar_plot(
            ax, metrics, r_series,
            vmin=0, vmax=100, highlight="Proposed",
            title="Balanced gains across six capability axes",
            subtitle="Normalized 0-100 synthetic index (higher = better on all axes)",
        )
        fig.subplots_adjust(left=0.09, right=0.72, top=0.73, bottom=0.10)
        save_figure(fig, out_dir / "F16", formats=("png",), png_dpi=320, style=st, strict_glyphs=False)

    # F17: 100% stacked composition bar
    rows = _read_dict(data / "composition.csv")
    k0 = list(rows[0].keys())[0]
    st_cats = [r[k0] for r in rows]
    st_comps = {col: [float(r[col]) for r in rows] for col in list(rows[0].keys())[1:]}
    with use_style(theme=theme) as st:
        fig, ax = new_figure(WIDTH_FULL_MM, 74)
        stacked_bar_plot(
            ax, st_cats, st_comps, normalize=True,
            ylabel="Latency share (%)",
            title="Verification grows from 8% to 28% of total latency",
            subtitle="100% normalized pipeline stage breakdown (synthetic; Decode remains largest at 34-58%)",
        )
        fig.tight_layout(pad=1.0)
        save_figure(fig, out_dir / "F17", formats=("png",), png_dpi=320, style=st, strict_glyphs=False)

    # F18: ROC / AUC curves with Youden operating point
    rows = _read_dict(data / "roc.csv")
    fpr = [float(r["fpr"]) for r in rows]
    roc_curves = {col: (fpr, [float(r[col]) for r in rows]) for col in list(rows[0].keys())[1:]}
    with use_style(theme=theme) as st:
        fig, ax = new_figure(122, 78)
        cdf_roc_plot(
            ax, roc_curves, mode="roc",
            title="Higher TPR at low FPR across the full ROC curve",
            subtitle="Trapezoidal AUC and max-Youden point computed automatically (synthetic)",
            highlight="Proposed", show_youden=True,
        )
        fig.tight_layout(pad=1.0)
        save_figure(fig, out_dir / "F18", formats=("png",), png_dpi=320, style=st, strict_glyphs=False)

    # F19: Declarative 2x2 composite built directly from examples/paper-showcase/figures.yaml
    spec_p = sc / "figures.yaml"
    comp_spec = next(s for s in load_specs(spec_p) if s.id == "Fig3_Summary_2x2")
    with use_style(venue="nature") as st:
        fig = build_composite(comp_spec, None, spec_path=spec_p)
        save_figure(fig, out_dir / "F19", formats=("png",), png_dpi=320, style=st, strict_glyphs=False)


def _render_hero_comparison(out_path: Path) -> None:
    """Side-by-side comparison: Default Matplotlib (left) vs paper-figures v0.3.0 (right)."""
    sc = _showcase_dir()
    data = sc / "data"
    rows_ab = _read_dict(data / "ablation.csv")
    cats = list(dict.fromkeys(r["category"] for r in rows_ab))
    sers = list(dict.fromkeys(r["series"] for r in rows_ab))
    vm = {(r["category"], r["series"]): float(r["value"]) for r in rows_ab}
    em = {(r["category"], r["series"]): float(r["err"]) for r in rows_ab}
    rows_pa = _read_dict(data / "pareto.csv")

    with tempfile.TemporaryDirectory(prefix="pf-hero-") as td:
        t = Path(td)
        # Left top: raw default Matplotlib bar chart
        with plt.rc_context(plt.rcParamsDefault):
            fig, ax = plt.subplots(figsize=(5.6, 3.0))
            x = np.arange(len(cats))
            w = 0.2
            for i, s in enumerate(sers):
                ax.bar(x + (i - 1.5) * w, [vm[(c, s)] for c in cats], width=w, yerr=[em[(c, s)] for c in cats], label=s)
            ax.set_xticks(x); ax.set_xticklabels(cats)
            ax.set_ylabel("Score (%)"); ax.set_title("Ablation Study")
            ax.legend()
            fig.tight_layout()
            fig.savefig(t / "l1.png", dpi=240, facecolor="white"); plt.close(fig)

            # Left bottom: raw default Matplotlib scatter
            fig, ax = plt.subplots(figsize=(5.6, 3.0))
            for g in dict.fromkeys(r["group"] for r in rows_pa):
                sub = [r for r in rows_pa if r["group"] == g]
                ax.scatter([float(r["x"]) for r in sub], [float(r["y"]) for r in sub], label=g)
            for r in rows_pa:
                ax.text(float(r["x"]), float(r["y"]), r["label"], fontsize=8)
            ax.set_xlabel("Latency (ms)"); ax.set_ylabel("Accuracy (%)"); ax.set_title("Accuracy vs Latency")
            ax.legend()
            fig.tight_layout()
            fig.savefig(t / "l2.png", dpi=240, facecolor="white"); plt.close(fig)

        # Right top & bottom: paper-figures v0.3.0 (nature theme)
        with use_style(theme="nature") as st:
            fig, ax = new_figure(142, 76)
            grouped_bar_plot(
                ax, cats, {s: [vm[(c, s)] for c in cats] for s in sers},
                errors={s: [em[(c, s)] for c in cats] for s in sers},
                ylabel="Score (%)",
                title="Full pipeline leads every benchmark",
                subtitle="Synthetic scores (%) with illustrative +/- error bars; n = [TBD]",
                highlight="Proposed (Full)",
                significance_brackets=[(-0.29, 0.29, 87.5, "+17.4 pp")],
            )
            fig.tight_layout(pad=0.9)
            save_figure(fig, t / "r1", formats=("png",), png_dpi=240, style=st, strict_glyphs=False)

            fig, ax = new_figure(142, 76)
            scatter_regression_plot(
                ax,
                [float(r["x"]) for r in rows_pa],
                [float(r["y"]) for r in rows_pa],
                groups=[r["group"] for r in rows_pa],
                labels=[r["label"] for r in rows_pa],
                xlabel="Latency (ms / query)",
                ylabel="Accuracy (%)",
                title="Proposed models define the Pareto frontier",
                subtitle="Non-overlapping labels + frontier envelope",
                regression=False, pareto="min_x_max_y",
                highlight_label="Ours-7B", legend_loc="lower right",
            )
            fig.tight_layout(pad=0.9)
            save_figure(fig, t / "r2", formats=("png",), png_dpi=240, style=st, strict_glyphs=False)

        # Stitch 2x2 crisp comparison canvas
        l1 = Image.open(t / "l1.png").convert("RGB")
        l2 = Image.open(t / "l2.png").convert("RGB")
        r1 = Image.open(t / "r1.png").convert("RGB")
        r2 = Image.open(t / "r2.png").convert("RGB")
        cw, ch = 1280, 680
        def fit(im):
            im = im.copy(); im.thumbnail((cw, ch), Image.Resampling.LANCZOS)
            bg = Image.new("RGB", (cw, ch), (255, 255, 255))
            bg.paste(im, ((cw - im.width) // 2, (ch - im.height) // 2))
            return bg
        pad, hdr = 28, 74
        canvas = Image.new("RGB", (cw * 2 + pad * 3, ch * 2 + pad * 3 + hdr), (248, 250, 252))
        draw = ImageDraw.Draw(canvas)
        try:
            f_hdr = ImageFont.truetype("arialbd.ttf", 34)
        except OSError:
            f_hdr = ImageFont.load_default()
        draw.text((pad, 20), "Default Matplotlib (out-of-the-box defaults)", fill=(100, 116, 139), font=f_hdr)
        draw.text((cw + pad * 2, 20), "paper-figures v0.3.1  (nature theme + recipe params)", fill=(0, 114, 178), font=f_hdr)
        for col_i, (top_im, bot_im, border) in enumerate([(l1, l2, (203, 213, 225)), (r1, r2, (0, 114, 178))]):
            ox = pad + col_i * (cw + pad)
            for row_i, im in enumerate((top_im, bot_im)):
                oy = hdr + pad + row_i * (ch + pad)
                canvas.paste(fit(im), (ox, oy))
                draw.rectangle([ox, oy, ox + cw, oy + ch], outline=border, width=3 if col_i == 1 else 2)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        canvas.save(out_path)


def _render_themes_5(out_path: Path) -> None:
    """5-column comparison strip of all built-in themes."""
    themes = ["journal", "nature", "ieee", "engineering", "competition"]
    labels = ["Method C", "Method B", "Method A"]
    est, lo, hi = [64.2, 58.5, 54.1], [60.1, 54.8, 50.4], [68.3, 62.2, 57.8]
    imgs = []
    with tempfile.TemporaryDirectory(prefix="pf-t5-") as td:
        t = Path(td)
        for th in themes:
            with use_style(theme=th) as st:
                fig, ax = new_figure(82, 56)
                interval_plot(
                    ax, labels, est, lo, hi,
                    baseline=50.0, baseline_label="base = 50%",
                    xlabel="Score (%)", value_format="{est:.1f}%",
                    highlight="Method C", value_col_label="Est.",
                )
                fig.subplots_adjust(left=0.29, right=0.96, top=0.80, bottom=0.22)
                save_figure(fig, t / th, formats=("png",), png_dpi=220, style=st, strict_glyphs=False)
            imgs.append((th, Image.open(t / f"{th}.png").convert("RGB")))

        cw, ch, pad, hdr = 620, 424, 16, 48
        canvas = Image.new("RGB", (len(imgs) * cw + (len(imgs) + 1) * pad, ch + hdr + pad * 2), (248, 250, 252))
        draw = ImageDraw.Draw(canvas)
        try:
            f_t = ImageFont.truetype("arialbd.ttf", 26)
        except OSError:
            f_t = ImageFont.load_default()
        for i, (th, im) in enumerate(imgs):
            ox = pad + i * (cw + pad)
            draw.text((ox + 8, 12), f"theme: {th}", fill=(30, 41, 59), font=f_t)
            im.thumbnail((cw, ch), Image.Resampling.LANCZOS)
            bg = Image.new("RGB", (cw, ch), (255, 255, 255))
            bg.paste(im, ((cw - im.width) // 2, (ch - im.height) // 2))
            canvas.paste(bg, (ox, hdr + pad))
            draw.rectangle([ox, hdr + pad, ox + cw, hdr + pad + ch], outline=(203, 213, 225), width=2)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        canvas.save(out_path)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Reproduce F01-F19 gallery figures & showcase banners.")
    parser.add_argument("--out", type=Path, default=Path("build/gallery"), help="Output directory")
    parser.add_argument("--theme", choices=["journal", "nature", "ieee", "engineering", "competition"], default="journal")
    parser.add_argument("--only-v03", action="store_true", help="Render only F13-F19, hero-comparison, and themes-5")
    args = parser.parse_args(argv)

    out_dir = args.out.resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    if not args.only_v03:
        rr = _load_render_review()
        with tempfile.TemporaryDirectory(prefix="pf-gallery-") as td:
            t = Path(td)
            inp_dir = t / "inputs"
            rr._freeze_inputs(inp_dir)
            ns: dict = {}
            exec(rr._WORKER_CODE, ns)
            render_case = ns["render_case"]
            for i in range(1, 13):
                cid = f"F{i:02d}"
                fig_dir = t / cid
                render_case(cid, inp_dir, fig_dir, theme=args.theme)
                for ext in ("png", "pdf", "svg"):
                    src = fig_dir / f"figure.{ext}"
                    if src.is_file():
                        (out_dir / f"{cid}.{ext}").write_bytes(src.read_bytes())

    _render_v03_gallery(out_dir, theme="nature" if args.theme == "journal" else args.theme)
    _render_hero_comparison(out_dir / "hero-comparison.png")
    _render_themes_5(out_dir / "themes-5.png")
    print(f"Rendered gallery & showcase assets to {out_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
