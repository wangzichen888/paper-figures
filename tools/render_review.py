"""Reproducible side-by-side visual review generator for `paper-figures` (Round 3).

Generates frozen synthetic inputs once (`default_rng(20261229)`), invokes
`--before-python` and `--after-python` in separate isolated subprocesses,
verifies identical plotting library versions, renders all native PDF/PNG/SVG +
rasterized PDF pages, color & grayscale side-by-side comparisons, 3 themes × 3
scenarios, bilingual EN/ZH samples, A4 manuscript proof PDF, width-shrink proof
PDF, contact sheet, comparison PDF, and CSV/JSON measurements.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import importlib.metadata
import json
from pathlib import Path
import subprocess
import sys
import tempfile

import numpy as np
from PIL import Image, ImageDraw, ImageFont
import pymupdf
import yaml

FULL_W = 146.4
HALF_W = 71.0
GUTTER = 4.4
A4_W_MM = 210.0
A4_H_MM = 297.0
DPI = 320

ALL_CASES = [
    "F01", "F02", "F03", "F04", "F05", "F06",
    "F07", "F08", "F09", "F10", "F11", "F12",
    "F01-H", "F02-H", "F03-H",
]

# Worker script executed inside either --before-python or --after-python
_WORKER_CODE = r'''
import csv, hashlib, importlib.metadata, json, sys, yaml
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pymupdf

import paper_figures
from paper_figures.style import WIDTH_FULL_MM, WIDTH_HALF_MM, use_style, new_figure, save_figure, panel_label
from paper_figures.recipes import interval_plot, confusion_heatmap, distribution_panel, line_with_band, flow_boxes

IS_NEW = hasattr(paper_figures.style, "THEMES")
if IS_NEW:
    from paper_figures.recipes import multi_line_plot
    from paper_figures.layout import footer_note
    from paper_figures.style import get_theme_spec, layout_metrics

def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()

def _read_csv(p: Path):
    with p.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.reader(f))

def _read_dict(p: Path):
    with p.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))

def _save_all(fig, out_dir: Path, st, dpi=320):
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = out_dir / "figure"
    save_figure(fig, stem, png_dpi=dpi, formats=("pdf", "png", "svg"), style=st, strict_glyphs=False)
    pdf_p = out_dir / "figure.pdf"
    with pymupdf.open(pdf_p) as doc:
        page = doc[0]
        pix = page.get_pixmap(dpi=dpi)
        pix.save(out_dir / "page.png")
        w_mm = round(page.rect.width * 25.4 / 72.0, 3)
        h_mm = round(page.rect.height * 25.4 / 72.0, 3)
        sizes = []
        for blk in page.get_text("dict")["blocks"]:
            if blk.get("type") != 0:
                continue
            for ln in blk.get("lines", []):
                for sp in ln.get("spans", []):
                    if sp.get("text", "").strip():
                        sizes.append(round(float(sp["size"]), 2))
        imgs = len(page.get_image_info(xrefs=True))
        drawings = len(page.get_drawings())
        kind = "vector" if imgs == 0 else ("mixed" if drawings > 0 else "raster")
        fonts = sorted({f[3] for f in page.get_fonts(full=True)})
        unemb = sorted({f[3] for f in page.get_fonts(full=True) if f[1] in ("n/a", "")})
    return {
        "width_mm": w_mm,
        "height_mm": h_mm,
        "min_pt": min(sizes) if sizes else None,
        "max_pt": max(sizes) if sizes else None,
        "content_kind": kind,
        "fonts": fonts,
        "unembedded_fonts": unemb,
        "sha256_pdf": _sha(pdf_p),
        "sha256_png": _sha(out_dir / "figure.png"),
        "sha256_svg": _sha(out_dir / "figure.svg"),
        "sha256_page": _sha(out_dir / "page.png"),
    }

def _style_ctx(lang="en", theme="journal"):
    if IS_NEW:
        return use_style(lang=lang, theme=theme)
    return use_style(lang=lang)

def render_case(case_id: str, inp: Path, out_dir: Path, theme: str = "journal", lang: str | None = None, variant: str = "default"):
    is_half = case_id.endswith("-H")
    w_mm = WIDTH_HALF_MM if is_half else WIDTH_FULL_MM
    base_id = case_id[:-2] if is_half else case_id
    use_lang = lang or ("zh" if base_id in ("F09", "F10") else "en")

    with _style_ctx(lang=use_lang, theme=theme) as st:
        if base_id == "F01":
            rows = sorted(_read_dict(inp / "F01_demo.csv"), key=lambda r: float(r["estimate"]), reverse=True)
            if variant == "reversed":
                rows = list(reversed(rows))
            labels = [r["label"] for r in rows]
            est = [float(r["estimate"]) for r in rows]
            lo = [float(r["low"]) for r in rows]
            hi = [float(r["high"]) for r in rows]
            h_mm = 62.0 if is_half else 58.0
            fig, ax = new_figure(w_mm, h_mm)
            if IS_NEW:
                hi_lbl = None if variant == "no_highlight" else "Method C"
                interval_plot(ax, labels, est, lo, hi, baseline=50.0, baseline_label="baseline = 50%",
                              xlabel="Score (%)", value_format="{est:.2f}%", highlight=hi_lbl,
                              value_col_label="Estimate" if not is_half else "Est.")
                footer_note(fig, "Illustrative interval (synthetic); not a 95% CI", x=0.03, y=0.025)
                fig.subplots_adjust(left=0.28 if is_half else 0.17, right=0.96, top=0.80, bottom=0.27 if is_half else 0.24)
            else:
                from paper_figures.style import SERIES_COLORS
                from paper_figures.layout import ci_note
                interval_plot(ax, labels, est, lo, hi, colors=SERIES_COLORS[:3], baseline=50.0,
                              baseline_label="baseline = 50%", xlabel="Score (%)", value_format="{est:.2f}%")
                ci_note(ax, "Illustrative interval (synthetic)", loc="lower right")
                fig.subplots_adjust(left=0.24 if is_half else 0.22, right=0.95, top=0.86, bottom=0.22)
            return _save_all(fig, out_dir, st)

        if base_id == "F02":
            raw = _read_csv(inp / "F02_matrix.csv")
            col_lbls = raw[0][1:]
            row_lbls = [r[0] for r in raw[1:]]
            col_idx = {c: i for i, c in enumerate(col_lbls)}
            mat = [[float(r[1 + col_idx[lbl]]) for lbl in row_lbls] for r in raw[1:]]
            h_mm = 66.0 if is_half else 74.0
            fig_w = w_mm if is_half else 92.0
            fig, ax = new_figure(fig_w, h_mm)
            if IS_NEW:
                confusion_heatmap(ax, mat, row_lbls, mode="counts",
                                  title="2-Class Confusion Matrix",
                                  subtitle="Color: count | Cell: count / row %")
            else:
                confusion_heatmap(ax, mat, row_lbls, mode="counts", title="2-Class Confusion Matrix")
            fig.tight_layout(pad=0.9 if is_half else 1.1)
            return _save_all(fig, out_dir, st)

        if base_id == "F03":
            rows = _read_dict(inp / "F03_three_pt.csv")
            xs = [float(r["x"]) for r in rows]
            ys = [float(r["y"]) for r in rows]
            h_mm = 60.0 if is_half else 66.0
            fig, ax = new_figure(w_mm, h_mm)
            zh = (use_lang == "zh")
            if IS_NEW:
                line_with_band(ax, xs, ys, None, None, highlight_peak=True, discrete_xticks=True,
                               peak_label_fmt="峰值: {y:.2f} (步骤 {x:g})" if zh else "Peak: {y:.2f} (step {x:g})")
                ax.set_xlabel("步骤" if zh else "Step")
                ax.set_ylabel("归一化得分" if zh else "Normalized score")
                ax.set_title("三点观测趋势" if zh else "Three-Point Observed Trend", pad=8)
            else:
                # Minimal Round 2 composition (old API requires low/high so zero-width band)
                ax.plot(xs, ys, marker="o", ms=4, color="#0072B2", lw=1.4)
                ax.set_xlabel("步骤" if zh else "Step")
                ax.set_ylabel("归一化得分" if zh else "Normalized score")
                ax.set_title("三点观测趋势" if zh else "Three-Point Observed Trend", fontweight="bold", pad=8)
            fig.tight_layout(pad=0.9 if is_half else 1.1)
            return _save_all(fig, out_dir, st)

        if base_id == "F04":
            rows = _read_dict(inp / "F04_gap_trend.csv")
            xs = [float(r["x"]) for r in rows]
            ys = [float(r["y"]) if r["y"] != "" else np.nan for r in rows]
            lo = [float(r["low"]) if r["low"] != "" else np.nan for r in rows]
            hi = [float(r["high"]) if r["high"] != "" else np.nan for r in rows]
            fig, ax = new_figure(w_mm, 68.0)
            line_with_band(ax, xs, ys, lo, hi, allow_gaps=True, label="Trend + band")
            ax.set_xlabel("Index (i)")
            ax.set_ylabel("Observed value")
            ax.set_title("256-Point Trend with Explicit NaN Gap (i=110..129)", fontweight="bold", pad=8)
            if IS_NEW:
                ax.axvspan(110, 129, color="#F3F4F6", zorder=0.2, lw=0)
                ax.text(119.5, ax.get_ylim()[0] + 0.08 * (ax.get_ylim()[1] - ax.get_ylim()[0]),
                        "Gap\n(20 NaN)", ha="center", va="bottom", fontsize=6.8, color="#6B7280")
            ax.legend(loc="upper left", frameon=False)
            fig.tight_layout(pad=1.0)
            return _save_all(fig, out_dir, st)

        if base_id == "F05":
            rows = _read_dict(inp / "F05_step.csv")
            xs = [float(r["x"]) for r in rows]
            ys = [float(r["y"]) for r in rows]
            lo = [float(r["low"]) for r in rows]
            hi = [float(r["high"]) for r in rows]
            is_lin = (variant == "linear")
            fig, ax = new_figure(w_mm, 66.0)
            line_with_band(ax, xs, ys, lo, hi, step=not is_lin, label=("Linear" if is_lin else "Step (post)"))
            ax.set_xlabel("x")
            ax.set_ylabel("y")
            ax.set_title("Linear Trend Control" if is_lin else "Post-Step Trend with Matched Band", fontweight="bold", pad=8)
            ax.legend(loc="upper left", frameon=False)
            fig.tight_layout(pad=1.0)
            return _save_all(fig, out_dir, st)

        if base_id == "F06":
            rows = _read_dict(inp / "F06_dist.csv")
            groups = {}
            for r in rows:
                groups.setdefault(r["group"], []).append(float(r["value"]))
            fig, ax = new_figure(w_mm, 74.0)
            distribution_panel(ax, groups, ylabel="Observed value", title="8-Group Synthetic Distribution (n=133, G8 outlier=10)")
            if IS_NEW:
                footer_note(fig, "Violin: density | Box: IQR | White dot: median | Markers: raw obs (synthetic)", x=0.03, y=0.015)
                fig.subplots_adjust(left=0.09, right=0.98, top=0.88, bottom=0.22)
            else:
                fig.tight_layout()
            return _save_all(fig, out_dir, st)

        if base_id == "F07":
            rows = sorted(_read_dict(inp / "F07_sensitivity.csv"), key=lambda r: float(r["high"]) - float(r["low"]), reverse=True)
            labels = [r["label"] for r in rows]
            est = [float(r["estimate"]) for r in rows]
            lo = [float(r["low"]) for r in rows]
            hi = [float(r["high"]) for r in rows]
            fig, ax = new_figure(w_mm, 68.0)
            if IS_NEW:
                interval_plot(ax, labels, est, lo, hi, baseline=0.0, baseline_label="base = 0 pp",
                              xlabel="Change vs. baseline (percentage points)", center=0.0,
                              highlight=labels[0], value_format="span", value_col_label="Range (pp)")
                ax.set_title("One-Way Sensitivity Tornado (Synthetic)", fontsize=9.0, fontweight="bold", pad=14)
                footer_note(fig, "Perturbation range around 0 pp baseline (not a statistical 95% CI)", x=0.03, y=0.02)
                fig.subplots_adjust(left=0.14, right=0.96, top=0.80, bottom=0.24)
            else:
                interval_plot(ax, labels, est, lo, hi, baseline=0.0, baseline_label="0", xlabel="Delta (pp)", value_format="{est:+.1f}")
                fig.subplots_adjust(left=0.16, right=0.94, top=0.86, bottom=0.20)
            return _save_all(fig, out_dir, st)

        if base_id == "F08":
            raw = _read_csv(inp / "F08_matrix3.csv")
            lbls = raw[0][1:]
            mat = [[float(v) for v in r[1:]] for r in raw[1:]]
            fig, ax = new_figure(108.0, 80.0)
            if IS_NEW:
                confusion_heatmap(ax, mat, lbls, mode="counts", show_row_totals=True,
                                  title="3-Class Confusion Matrix (Unequal Denominators)",
                                  subtitle="Color: count | Cell: count / row % | n: row total")
            else:
                confusion_heatmap(ax, mat, lbls, mode="counts", title="3-Class Confusion Matrix")
            fig.tight_layout(pad=1.0)
            return _save_all(fig, out_dir, st)

        if base_id == "F09":
            zh = (use_lang == "zh")
            fname = "F09_long_zh.csv" if zh else "F09_long_en.csv"
            rows = sorted(_read_dict(inp / fname), key=lambda r: float(r["estimate"]), reverse=True)
            labels = [r["label"] for r in rows]
            est = [float(r["estimate"]) for r in rows]
            lo = [float(r["low"]) for r in rows]
            hi = [float(r["high"]) for r in rows]
            fig, ax = new_figure(w_mm, 66.0)
            if IS_NEW:
                interval_plot(ax, labels, est, lo, hi, baseline=50.0,
                              baseline_label="基线 = 50%" if zh else "baseline = 50%",
                              xlabel="得分 (%)" if zh else "Score (%)",
                              value_format="{est:.2f}%", highlight=labels[0], wrap_labels=True,
                              value_col_label="估计值" if zh else "Estimate")
                footer_note(fig, "示意区间（合成数据），非真实 95% 置信区间" if zh else "Illustrative interval (synthetic); not a 95% CI", x=0.03, y=0.02)
                fig.subplots_adjust(left=0.33 if zh else 0.34, right=0.96, top=0.81, bottom=0.24)
            else:
                interval_plot(ax, labels, est, lo, hi, baseline=50.0, xlabel="得分 (%)" if zh else "Score (%)", value_format="{est:.2f}%")
                fig.subplots_adjust(left=0.36, right=0.94, top=0.86, bottom=0.20)
            return _save_all(fig, out_dir, st)

        if base_id == "F10":
            zh = (use_lang == "zh")
            boxes = [
                {"x": 2, "y": 21, "w": 17, "h": 18, "text": "输入数据\nInput" if zh else "Input\nData", "role": "input"},
                {"x": 24, "y": 21, "w": 17, "h": 18, "text": "数据清洗\nClean" if zh else "Data\nCleaning", "role": "process"},
                {"x": 49, "y": 35, "w": 20, "h": 17, "text": "模型拟合\nFit" if zh else "Model\nFitting", "role": "branch"},
                {"x": 49, "y": 8, "w": 20, "h": 17, "text": "独立验证\nValidate" if zh else "Validation\nCheck", "role": "branch"},
                {"x": 77, "y": 21, "w": 20, "h": 18, "text": "结果汇总\nSummary" if zh else "Result\nSummary", "role": "output"},
            ]
            arrows = [
                (19, 30, 24, 30, False),
                (41, 33, 49, 43.5, False),
                (41, 27, 49, 16.5, False),
                (69, 43.5, 77, 33, False),
                (69, 16.5, 77, 27, False),
            ]
            fig, ax = new_figure(w_mm, 62.0)
            if IS_NEW:
                flow_boxes(ax, boxes, arrows, title="五节点分析流程（合成）" if zh else "Five-Node Analysis Workflow (Synthetic)")
            else:
                flow_boxes(ax, boxes, arrows)
                ax.set_title("五节点分析流程（合成）" if zh else "Five-Node Analysis Workflow (Synthetic)", fontweight="bold", pad=6)
            fig.tight_layout(pad=0.6)
            return _save_all(fig, out_dir, st)

        if base_id == "F11":
            fig, axes = plt.subplots(2, 2, figsize=(w_mm / 25.4, 118.0 / 25.4))
            # (a) F01
            r1 = sorted(_read_dict(inp / "F01_demo.csv"), key=lambda r: float(r["estimate"]), reverse=True)
            if IS_NEW:
                interval_plot(axes[0, 0], [r["label"] for r in r1], [float(r["estimate"]) for r in r1],
                              [float(r["low"]) for r in r1], [float(r["high"]) for r in r1],
                              baseline=50.0, baseline_label="", xlabel="Score (%)", value_format="{est:.1f}%",
                              highlight="Method C")
                panel_label(axes[0, 0], "(a)", "Method Comparison (vs 50%)")
            else:
                interval_plot(axes[0, 0], [r["label"] for r in r1], [float(r["estimate"]) for r in r1],
                              [float(r["low"]) for r in r1], [float(r["high"]) for r in r1],
                              baseline=50.0, xlabel="Score (%)", value_format="{est:.1f}%")
                panel_label(axes[0, 0], "(a)", "Method Comparison")
            # (b) F02
            raw2 = _read_csv(inp / "F02_matrix.csv")
            c_idx = {c: i for i, c in enumerate(raw2[0][1:])}
            rl2 = [r[0] for r in raw2[1:]]
            mat2 = [[float(r[1 + c_idx[lbl]]) for lbl in rl2] for r in raw2[1:]]
            confusion_heatmap(axes[0, 1], mat2, rl2, mode="counts")
            panel_label(axes[0, 1], "(b)", "Confusion Matrix")
            # (c) F05
            r5 = _read_dict(inp / "F05_step.csv")
            line_with_band(axes[1, 0], [float(r["x"]) for r in r5], [float(r["y"]) for r in r5],
                           [float(r["low"]) for r in r5], [float(r["high"]) for r in r5], step=True)
            axes[1, 0].set_xlabel("x"); axes[1, 0].set_ylabel("y")
            panel_label(axes[1, 0], "(c)", "Step Trend + Band")
            # (d) F03
            r3 = _read_dict(inp / "F03_three_pt.csv")
            if IS_NEW:
                line_with_band(axes[1, 1], [float(r["x"]) for r in r3], [float(r["y"]) for r in r3], None, None,
                               highlight_peak=True, discrete_xticks=True)
            else:
                axes[1, 1].plot([float(r["x"]) for r in r3], [float(r["y"]) for r in r3], marker="o", color="#0072B2")
            axes[1, 1].set_xlabel("Step"); axes[1, 1].set_ylabel("Score")
            panel_label(axes[1, 1], "(d)", "3-Point Trend")
            fig.subplots_adjust(left=0.12, right=0.97, top=0.90, bottom=0.10, wspace=0.38, hspace=0.46)
            return _save_all(fig, out_dir, st)

        if base_id == "F12":
            rows = _read_dict(inp / "F12_cross.csv")
            xs = [float(r["x"]) for r in rows]
            ya = [float(r["A"]) for r in rows]
            yb = [float(r["B"]) for r in rows]
            fig, ax = new_figure(w_mm, 66.0)
            if IS_NEW:
                multi_line_plot(ax, xs, {"Series A": ya, "Series B": yb},
                                xlabel="Step", ylabel="Value",
                                title="Crossing Series with Dual Encoding (Color + Style + Marker)",
                                crossing_xy=(2.0, 3.0), crossing_note="Crossing (2, 3)", legend_loc="lower center")
            else:
                ax.plot(xs, ya, marker="o", color="#0072B2", label="Series A")
                ax.plot(xs, yb, marker="s", color="#D55E00", label="Series B")
                ax.set_xlabel("Step"); ax.set_ylabel("Value")
                ax.set_title("Crossing Series", fontweight="bold", pad=8)
                ax.legend(frameon=False)
            fig.tight_layout(pad=1.0)
            return _save_all(fig, out_dir, st)

    raise ValueError(f"unknown case {case_id}")

def main():
    job = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    inp = Path(job["inputs"])
    out_meta = {}
    meta_info = {
        "python": sys.version.split()[0],
        "paper_figures_file": paper_figures.__file__,
        "is_new_api": IS_NEW,
        "versions": {p: importlib.metadata.version(p) for p in ("matplotlib", "numpy", "pymupdf", "Pillow", "PyYAML")},
    }
    for task in job["tasks"]:
        cid = task["case_id"]
        od = Path(task["out_dir"])
        out_meta[task["key"]] = render_case(
            cid, inp, od,
            theme=task.get("theme", "journal"),
            lang=task.get("lang"),
            variant=task.get("variant", "default"),
        )
    Path(job["out_meta"]).write_text(json.dumps({"info": meta_info, "results": out_meta}, ensure_ascii=False, indent=2), encoding="utf-8")

if __name__ == "__main__":
    main()
'''


def _freeze_inputs(inp_dir: Path) -> dict[str, str]:
    inp_dir.mkdir(parents=True, exist_ok=True)
    hashes: dict[str, str] = {}

    def _w(name: str, text: str) -> None:
        p = inp_dir / name
        p.write_text(text, encoding="utf-8")
        hashes[name] = hashlib.sha256(p.read_bytes()).hexdigest()

    _w("F01_demo.csv", "label,estimate,low,high\nMethod C,64.20,60.10,68.30\nMethod B,58.50,54.80,62.20\nMethod A,54.10,50.40,57.80\n")
    _w("F02_matrix.csv", "obs,B,A\nA,1,9\nB,8,2\n")
    _w("F03_three_pt.csv", "x,y\n0,1.0\n1,2.0\n2,1.5\n")

    # F04: 256 points, NaN gap i=110..129
    lines4 = ["x,y,low,high"]
    for i in range(256):
        if 110 <= i <= 129:
            lines4.append(f"{i},,,")
        else:
            y = 2.0 + np.sin(i / 20.0) + i / 200.0
            lines4.append(f"{i},{y:.6f},{y - 0.3:.6f},{y + 0.3:.6f}")
    _w("F04_gap_trend.csv", "\n".join(lines4) + "\n")

    _w("F05_step.csv", "x,y,low,high\n0,1,0,2\n1,3,2,4\n2,2,1,3\n3,4,3,5\n")

    # F06: frozen RNG default_rng(20261229)
    rng = np.random.default_rng(20261229)
    lines6 = ["group,value"]
    for j in range(1, 9):
        vals = rng.normal(loc=j / 2.0, scale=1.0, size=12 + j)
        for v in vals:
            lines6.append(f"G{j},{v:.6f}")
        if j == 8:
            lines6.append("G8,10.000000")
    _w("F06_dist.csv", "\n".join(lines6) + "\n")

    _w("F07_sensitivity.csv", "label,estimate,low,high\nS1,0,-8,12\nS2,0,-4,9\nS3,0,-7,3\nS4,0,-2,5\nS5,0,-1,2\n")
    _w("F08_matrix3.csv", "obs,A,B,C\nA,90,8,2\nB,1,8,1\nC,0,5,15\n")
    _w("F09_long_zh.csv", "label,estimate,low,high\n考虑季节波动的组合预测模型,64.20,60.10,68.30\n仅使用历史观测的基准模型,58.50,54.80,62.20\n固定参数的对照模型,54.10,50.40,57.80\n")
    _w("F09_long_en.csv", "label,estimate,low,high\nCombined Seasonal Forecast Model,64.20,60.10,68.30\nHistory-Only Baseline Model,58.50,54.80,62.20\nFixed-Parameter Control Model,54.10,50.40,57.80\n")
    _w("F12_cross.csv", "x,A,B\n0,1,5\n1,2,4\n2,3,3\n3,4,2\n4,5,1\n")
    (inp_dir / "hashes.json").write_text(json.dumps({"seed": 20261229, "files": hashes}, indent=2) + "\n", encoding="utf-8")
    return hashes


def _load_label_font(size: int = 28):
    for fp in (r"C:\Windows\Fonts\msyh.ttc", r"C:\Windows\Fonts\arial.ttf"):
        if Path(fp).exists():
            return ImageFont.truetype(fp, size)
    return ImageFont.load_default()


def _compose_compare(before_png: Path, after_png: Path, out_color: Path, out_gray: Path, title: str, width_mm: float) -> None:
    im_b = Image.open(before_png).convert("RGB")
    im_a = Image.open(after_png).convert("RGB")
    pad = 24
    header_h = 86
    canvas_w = im_b.width + im_a.width + pad * 3
    canvas_h = max(im_b.height, im_a.height) + header_h + pad * 2
    canvas = Image.new("RGB", (canvas_w, canvas_h), (248, 250, 252))
    draw = ImageDraw.Draw(canvas)
    f_title = _load_label_font(28)
    f_sub = _load_label_font(22)
    draw.text((pad, 14), f"{title}  |  native width = {width_mm:.1f} mm  |  320 dpi PDF raster", fill=(15, 23, 42), font=f_title)
    draw.text((pad, 52), "BEFORE (Round 2)", fill=(100, 116, 139), font=f_sub)
    draw.text((pad * 2 + im_b.width, 52), "AFTER (Round 3)", fill=(11, 93, 138), font=f_sub)
    canvas.paste(im_b, (pad, header_h))
    canvas.paste(im_a, (pad * 2 + im_b.width, header_h))
    draw.rectangle([pad - 1, header_h - 1, pad + im_b.width, header_h + im_b.height], outline=(203, 213, 225), width=2)
    draw.rectangle([pad * 2 + im_b.width - 1, header_h - 1, pad * 2 + im_b.width + im_a.width, header_h + im_a.height], outline=(11, 93, 138), width=2)
    out_color.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_color)
    canvas.convert("L").save(out_gray)


def _build_contact_sheet(pairs_dir: Path, case_ids: list[str], out_path: Path) -> None:
    cols = 3
    tw, th = 620, 320
    pad = 16
    rows = (len(case_ids) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * tw + (cols + 1) * pad, rows * th + (rows + 1) * pad + 56), (255, 255, 255))
    draw = ImageDraw.Draw(sheet)
    f = _load_label_font(26)
    draw.text((pad, 14), "paper-figures Round 3 Visual Comparison Contact Sheet (Left: R2 Before | Right: R3 After)", fill=(15, 23, 42), font=f)
    for i, cid in enumerate(case_ids):
        p = pairs_dir / cid / "compare.png"
        if not p.exists():
            continue
        im = Image.open(p).convert("RGB")
        im.thumbnail((tw - 4, th - 4), Image.Resampling.LANCZOS)
        r, c = divmod(i, cols)
        x = pad + c * (tw + pad)
        y = 56 + pad + r * (th + pad)
        sheet.paste(im, (x + (tw - im.width) // 2, y + (th - im.height) // 2))
        draw.rectangle([x, y, x + tw, y + th], outline=(203, 213, 225), width=1)
    sheet.save(out_path)


def _build_comparison_pdf(pairs_dir: Path, case_ids: list[str], out_pdf: Path) -> None:
    doc = pymupdf.open()
    for cid in case_ids:
        cp = pairs_dir / cid / "compare.png"
        gp = pairs_dir / cid / "compare-gray.png"
        if not cp.exists():
            continue
        pg = doc.new_page(width=842, height=595)  # A4 landscape
        pg.insert_text((28, 28), f"{cid} — Color (top) & Grayscale Simulation (bottom)", fontname="helv", fontsize=12)
        pg.insert_image(pymupdf.Rect(28, 42, 814, 310), filename=str(cp), keep_proportion=True)
        if gp.exists():
            pg.insert_image(pymupdf.Rect(28, 320, 814, 575), filename=str(gp), keep_proportion=True)
    doc.save(out_pdf)
    doc.close()


def _build_theme_sheet(themes_dir: Path, out_color: Path, out_gray: Path) -> None:
    themes = ["journal", "engineering", "competition"]
    cases = ["F01", "F02", "F12"]
    cw, ch, pad = 520, 300, 14
    sheet = Image.new("RGB", (len(themes) * cw + (len(themes) + 1) * pad, len(cases) * ch + (len(cases) + 1) * pad + 60), (255, 255, 255))
    draw = ImageDraw.Draw(sheet)
    f = _load_label_font(24)
    for j, th in enumerate(themes):
        draw.text((pad + j * (cw + pad) + 16, 16), f"Theme: {th}", fill=(15, 23, 42), font=f)
    for i, cid in enumerate(cases):
        for j, th in enumerate(themes):
            p = themes_dir / th / cid / "page.png"
            if not p.exists():
                continue
            im = Image.open(p).convert("RGB")
            im.thumbnail((cw - 8, ch - 8), Image.Resampling.LANCZOS)
            x = pad + j * (cw + pad)
            y = 60 + pad + i * (ch + pad)
            sheet.paste(im, (x + (cw - im.width) // 2, y + (ch - im.height) // 2))
            draw.rectangle([x, y, x + cw, y + ch], outline=(203, 213, 225), width=1)
    sheet.save(out_color)
    sheet.convert("L").save(out_gray)


def _build_proofs(out_dir: Path, pairs_dir: Path) -> None:
    pages_dir = out_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    pt = 72.0 / 25.4
    margin_x = (A4_W_MM - FULL_W) / 2.0  # 31.8 mm -> body exactly 146.4 mm!

    # 1. Width-shrink proof PDF (VIS-02): old full shrunk to 71mm vs old native 71mm vs new native 71mm + 90mm shrunk to 71mm
    wp = pymupdf.open()
    pg = wp.new_page(width=A4_W_MM * pt, height=A4_H_MM * pt)
    pg.insert_text((margin_x * pt, 42), "VIS-02 Width-Shrink Proof (placed identically at 71.0 mm column width)", fontname="helv", fontsize=11)

    meas_rows = [["label", "source_width_mm", "placed_width_mm", "scale_factor", "source_min_pt", "effective_min_pt"]]
    specs = [
        ("1. Old 146.4mm shrunk to 71mm (FAIL < 6pt)", pairs_dir / "F01" / "before" / "figure.pdf", 146.4, 71.0, 62),
        ("2. Old native 71mm (Round 2 F01-H)", pairs_dir / "F01-H" / "before" / "figure.pdf", 71.0, 71.0, 210),
        ("3. New native 71mm (Round 3 F01-H, >= 6pt)", pairs_dir / "F01-H" / "after" / "figure.pdf", 71.0, 71.0, 395),
        ("4. Old 92mm matrix shrunk to 71mm", pairs_dir / "F02" / "before" / "figure.pdf", 92.0, 71.0, 600),
    ]
    for label, src_pdf, src_w, dst_w, top_y in specs:
        if not src_pdf.exists():
            continue
        with pymupdf.open(src_pdf) as sdoc:
            sr = sdoc[0].rect
            aspect = sr.height / sr.width
            dst_h_pt = dst_w * pt * aspect
            dst_rect = pymupdf.Rect(margin_x * pt, top_y + 14, (margin_x + dst_w) * pt, top_y + 14 + dst_h_pt)
            pg.show_pdf_page(dst_rect, sdoc, 0)
            spans = [sp["size"] for b in sdoc[0].get_text("dict")["blocks"] if b.get("type") == 0 for ln in b["lines"] for sp in ln["spans"] if sp["text"].strip()]
            smin = min(spans) if spans else 0.0
            scale = dst_w / src_w
            eff = smin * scale
            pg.insert_text((margin_x * pt, top_y + 8), f"{label}  [src={smin:.2f}pt x {scale:.3f} = {eff:.2f}pt]", fontname="helv", fontsize=8.5)
            meas_rows.append([label, f"{src_w:.1f}", f"{dst_w:.1f}", f"{scale:.4f}", f"{smin:.2f}", f"{eff:.2f}"])
    wp_path = pages_dir / "width-proof.pdf"
    wp.save(wp_path)
    wp[0].get_pixmap(dpi=160).save(pages_dir / "width-proof.png")
    wp.close()
    with (pages_dir / "measurements.csv").open("w", encoding="utf-8", newline="") as f:
        csv.writer(f).writerows(meas_rows)

    # 2. A4 Manuscript Proof PDF (body=146.4mm, dual columns=71.0mm, gutter=4.4mm)
    mp = pymupdf.open()
    # Page 1: Title + full-width F01 + dual-column text with F01-H, F02-H
    p1 = mp.new_page(width=A4_W_MM * pt, height=A4_H_MM * pt)
    p1.insert_text((margin_x * pt, 48), "paper-figures Round 3 — A4 Manuscript Layout Proof (Synthetic)", fontname="helv", fontsize=13)
    p1.insert_text((margin_x * pt, 64), "Body width: 146.4 mm | Dual columns: 71.0 mm each | Gutter: 4.4 mm", fontname="helv", fontsize=8.5)
    body1 = (
        "Section 1. Experimental Summary (Synthetic). As shown in Fig. 1, all three synthetic methods exceed the "
        "50% reference baseline, with Method C achieving the highest estimate (64.20%). Half-column layouts in "
        "Fig. 2 and Fig. 3 demonstrate native 71.0 mm typography keeping every readable character >= 6.0 pt."
    )
    p1.insert_textbox(pymupdf.Rect(margin_x * pt, 78, (margin_x + FULL_W) * pt, 130), body1, fontname="helv", fontsize=9)
    f01_p = pairs_dir / "F01" / "after" / "figure.pdf"
    if f01_p.exists():
        with pymupdf.open(f01_p) as sdoc:
            h_pt = FULL_W * pt * (sdoc[0].rect.height / sdoc[0].rect.width)
            p1.show_pdf_page(pymupdf.Rect(margin_x * pt, 135, (margin_x + FULL_W) * pt, 135 + h_pt), sdoc, 0)
            p1.insert_textbox(pymupdf.Rect(margin_x * pt, 140 + h_pt, (margin_x + FULL_W) * pt, 180 + h_pt),
                              "Fig. 1. Synthetic benchmark comparison (full width, 146.4 mm). Method C is emphasized; bars show illustrative synthetic intervals.",
                              fontname="helv", fontsize=8)
    col_y = 365
    col1_x = margin_x * pt
    col2_x = (margin_x + HALF_W + GUTTER) * pt
    for cx, cid, cap in (
        (col1_x, "F01-H", "Fig. 2. Native half-column F01-H (71.0 mm)."),
        (col2_x, "F02-H", "Fig. 3. Native half-column F02-H (71.0 mm)."),
    ):
        fp = pairs_dir / cid / "after" / "figure.pdf"
        if fp.exists():
            with pymupdf.open(fp) as sdoc:
                hp = HALF_W * pt * (sdoc[0].rect.height / sdoc[0].rect.width)
                p1.show_pdf_page(pymupdf.Rect(cx, col_y, cx + HALF_W * pt, col_y + hp), sdoc, 0)
                p1.insert_textbox(pymupdf.Rect(cx, col_y + hp + 4, cx + HALF_W * pt, col_y + hp + 36), cap, fontname="helv", fontsize=7.5)
    # Page 2: Full-width F11 2x2 composite + half-column F03-H
    p2 = mp.new_page(width=A4_W_MM * pt, height=A4_H_MM * pt)
    f11_p = pairs_dir / "F11" / "after" / "figure.pdf"
    if f11_p.exists():
        with pymupdf.open(f11_p) as sdoc:
            hp = FULL_W * pt * (sdoc[0].rect.height / sdoc[0].rect.width)
            p2.show_pdf_page(pymupdf.Rect(margin_x * pt, 48, (margin_x + FULL_W) * pt, 48 + hp), sdoc, 0)
            p2.insert_textbox(pymupdf.Rect(margin_x * pt, 54 + hp, (margin_x + FULL_W) * pt, 94 + hp),
                              "Fig. 4. Four-panel 2x2 composite F11 (146.4 mm): (a) interval, (b) matrix, (c) post-step trend, (d) 3-point trend.",
                              fontname="helv", fontsize=8)
    f03h_p = pairs_dir / "F03-H" / "after" / "figure.pdf"
    if f03h_p.exists():
        with pymupdf.open(f03h_p) as sdoc:
            hp = HALF_W * pt * (sdoc[0].rect.height / sdoc[0].rect.width)
            p2.show_pdf_page(pymupdf.Rect(col1_x, 455, col1_x + HALF_W * pt, 455 + hp), sdoc, 0)
            p2.insert_textbox(pymupdf.Rect(col1_x, 460 + hp, col1_x + HALF_W * pt, 492 + hp),
                              "Fig. 5. Native half-column F03-H (71.0 mm).", fontname="helv", fontsize=7.5)
    f09_p = pairs_dir / "F09" / "after" / "figure.pdf"
    if f09_p.exists():
        with pymupdf.open(f09_p) as sdoc:
            hp = HALF_W * pt * (sdoc[0].rect.height / sdoc[0].rect.width)
            p2.show_pdf_page(pymupdf.Rect(col2_x, 455, col2_x + HALF_W * pt, 455 + hp), sdoc, 0)
            p2.insert_textbox(pymupdf.Rect(col2_x, 460 + hp, col2_x + HALF_W * pt, 496 + hp),
                              "Fig. 6. Long-label Chinese model comparison F09.", fontname="helv", fontsize=7.5)
    mp_path = pages_dir / "paper-proof.pdf"
    mp.save(mp_path)
    for idx, page in enumerate(mp, start=1):
        page.get_pixmap(dpi=150).save(pages_dir / f"paper-proof-p{idx}.png")
    mp.close()


def _write_roles_csv(style_dir: Path) -> None:
    style_dir.mkdir(parents=True, exist_ok=True)
    rows = [
        ["role", "journal", "engineering", "competition", "full_pt", "half_pt", "notes"],
        ["primary_data", "#0B5D8A", "#111827", "#0072B2", "lw=1.8", "lw=1.8", "Main trend or default series"],
        ["accent_highlight", "#C85A17", "#374151", "#D55E00", "lw=2.0", "lw=2.0", "Single emphasized focus item"],
        ["muted_comparator", "#7A8A99", "#6B7280", "#7B8A97", "lw=1.25", "lw=1.25", "Non-emphasized comparator rows"],
        ["reference_line", "#6B7280", "#4B5563", "#5A6B7A", "lw=0.90", "lw=0.90", "Dashed vertical/horizontal baseline"],
        ["grid", "#E5E9F0", "#D1D5DB", "#E6ECEF", "lw=0.55", "lw=0.55", "Behind data (zorder=0)"],
        ["axis_label", "#1F2933", "#111827", "#1B2430", "8.0 pt", "7.0 pt", "X/Y titles"],
        ["tick_label", "#4B5563", "#1F2937", "#374151", "7.3 pt", "6.4 pt", "Never below 6.0 pt"],
        ["value_annotation", "#1F2933", "#111827", "#1B2430", "7.4 pt", "6.4 pt", "Tabular right-aligned"],
        ["cell_primary_count", "white/ink", "white/ink", "white/ink", "8.8 pt", "7.4 pt", "Bold count on luminance contrast"],
        ["cell_secondary_pct", "muted", "muted", "muted", "6.7 pt", "6.2 pt", "Row percentage below count"],
        ["footer_note", "#6B7280", "#4B5563", "#5A6B7A", "6.8 pt", "6.2 pt", "Aligned note below axes"],
    ]
    with (style_dir / "roles.csv").open("w", encoding="utf-8", newline="") as f:
        csv.writer(f).writerows(rows)


def main() -> int:
    parser = argparse.ArgumentParser(description="Render Round 3 before/after visual review suite.")
    parser.add_argument("--before-python", type=Path, required=True)
    parser.add_argument("--after-python", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--subset", default="", help="Comma-separated subset (e.g. F01,F02,F03,F01-H)")
    args = parser.parse_args()

    out_dir = args.out.resolve()
    inp_dir = out_dir / "inputs"
    pairs_dir = out_dir / "pairs"
    themes_dir = out_dir / "themes"
    out_dir.mkdir(parents=True, exist_ok=True)
    hashes = _freeze_inputs(inp_dir)

    case_ids = [c.strip() for c in args.subset.split(",") if c.strip()] if args.subset else list(ALL_CASES)
    is_full = not bool(args.subset)

    before_tasks = [{"key": f"{cid}:before", "case_id": cid, "out_dir": str(pairs_dir / cid / "before")} for cid in case_ids]
    after_tasks = [{"key": f"{cid}:after", "case_id": cid, "out_dir": str(pairs_dir / cid / "after")} for cid in case_ids]

    if is_full:
        for th in ("journal", "engineering", "competition"):
            for cid in ("F01", "F02", "F12"):
                after_tasks.append({"key": f"theme:{th}:{cid}", "case_id": cid, "theme": th, "out_dir": str(themes_dir / th / cid)})
        # Bilingual & controls
        after_tasks.extend([
            {"key": "ctrl:F01:no_highlight", "case_id": "F01", "variant": "no_highlight", "out_dir": str(out_dir / "controls" / "F01_no_highlight")},
            {"key": "ctrl:F01:reversed", "case_id": "F01", "variant": "reversed", "out_dir": str(out_dir / "controls" / "F01_reversed")},
            {"key": "ctrl:F05:linear", "case_id": "F05", "variant": "linear", "out_dir": str(out_dir / "controls" / "F05_linear")},
            {"key": "bilingual:F03:zh", "case_id": "F03", "lang": "zh", "out_dir": str(out_dir / "bilingual" / "F03_zh")},
            {"key": "bilingual:F09:en", "case_id": "F09", "lang": "en", "out_dir": str(out_dir / "bilingual" / "F09_en")},
            {"key": "bilingual:F10:en", "case_id": "F10", "lang": "en", "out_dir": str(out_dir / "bilingual" / "F10_en")},
        ])

    with tempfile.TemporaryDirectory(prefix="pf-render-") as td:
        t = Path(td)
        worker_p = t / "worker.py"
        worker_p.write_text(_WORKER_CODE, encoding="utf-8")

        def run_worker(py: Path, tasks: list[dict], tag: str) -> dict:
            job_p = t / f"job_{tag}.json"
            meta_p = t / f"meta_{tag}.json"
            job_p.write_text(json.dumps({"inputs": str(inp_dir), "tasks": tasks, "out_meta": str(meta_p)}), encoding="utf-8")
            proc = subprocess.run([str(py), "-B", str(worker_p), str(job_p)], capture_output=True, text=True, encoding="utf-8", errors="replace")
            if proc.returncode != 0:
                raise RuntimeError(f"worker {tag} failed (exit {proc.returncode}):\n{proc.stderr}\n{proc.stdout}")
            return json.loads(meta_p.read_text(encoding="utf-8"))

        b_data = run_worker(args.before_python, before_tasks, "before")
        a_data = run_worker(args.after_python, after_tasks, "after")

    # Verify identical plotting dependency versions
    if b_data["info"]["versions"] != a_data["info"]["versions"]:
        raise RuntimeError(f"Plotting dependency mismatch: before={b_data['info']['versions']} after={a_data['info']['versions']}")

    idx_rows = [[
        "case_id", "variant", "theme", "lang", "width_mm", "height_mm", "min_pt", "dpi",
        "content_kind", "input_sha256", "path", "sha256", "status",
    ]]
    for cid in case_ids:
        bm = b_data["results"][f"{cid}:before"]
        am = a_data["results"][f"{cid}:after"]
        _compose_compare(
            pairs_dir / cid / "before" / "page.png",
            pairs_dir / cid / "after" / "page.png",
            pairs_dir / cid / "compare.png",
            pairs_dir / cid / "compare-gray.png",
            cid,
            am["width_mm"],
        )
        metrics = {"case_id": cid, "before": bm, "after": am, "versions": a_data["info"]["versions"]}
        (pairs_dir / cid / "metrics.json").write_text(json.dumps(metrics, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        base_prefix = cid[:-2] if cid.endswith("-H") else cid
        inp_key = next((k for k in hashes if k.startswith(base_prefix + "_")), "")
        inp_h = hashes.get(inp_key, "")
        for var, m in (("before", bm), ("after", am)):
            rel = f"pairs/{cid}/{var}/figure.pdf"
            st_ok = "PASS" if (m["min_pt"] is None or m["min_pt"] >= 6.0) else "WARN_LOW_PT"
            idx_rows.append([cid, var, "journal", "zh" if base_prefix in ("F09", "F10") else "en",
                             m["width_mm"], m["height_mm"], m["min_pt"], DPI, m["content_kind"],
                             inp_h, rel, m["sha256_pdf"], st_ok])

    _write_roles_csv(out_dir / "style")
    if is_full:
        _build_contact_sheet(pairs_dir, case_ids, out_dir / "contact-sheet.png")
        _build_comparison_pdf(pairs_dir, case_ids, out_dir / "comparison.pdf")
        _build_theme_sheet(themes_dir, themes_dir / "themes-compare.png", themes_dir / "themes-compare-gray.png")
        _build_proofs(out_dir, pairs_dir)
    with (out_dir / "visual-index.csv").open("w", encoding="utf-8", newline="") as f:
        csv.writer(f).writerows(idx_rows)

    print(json.dumps({"rendered_pairs": len(case_ids), "is_full": is_full, "before_module": b_data["info"]["paper_figures_file"], "after_module": a_data["info"]["paper_figures_file"]}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
