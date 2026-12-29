"""Regression tests for P0-06 through P0-10."""
from __future__ import annotations

import json
from pathlib import Path
import warnings

from docx import Document
import matplotlib.pyplot as plt
import numpy as np
from PIL import Image
import pymupdf
import pytest

from paper_figures.builder import build_from_spec
from paper_figures.check_figure import check_figure, classify_figure_content
from paper_figures.check_paper import check_paper
from paper_figures.cli import main as cli_main
from paper_figures.recipes import confusion_heatmap, distribution_panel, line_with_band
from paper_figures.registry import check_registry, read_registry
from paper_figures.style import (
    CJK_FONTS,
    WIDTH_FULL_MM,
    check_figure_glyphs,
    new_figure,
    save_figure,
    use_style,
)


# ---------------------------------------------------------------------------
# P0-06: Paper PDF checks catch bad manuscript & DOCX never hides PDF missing figures
# ---------------------------------------------------------------------------

def _make_bad_pdf(path: Path, tmp_path: Path) -> None:
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    # Standard built-in Helvetica (unembedded!)
    page.insert_text((50, 60), "See Fig. 3 and then Fig. 1.", fontname="helv", fontsize=10)
    page.insert_text((50, 90), "Fig. 1. X.", fontname="helv", fontsize=10)
    page.insert_text((50, 110), "Normal body paragraph one with enough text to inflate naive block.", fontname="helv", fontsize=10)
    page.insert_text((50, 125), "Normal body paragraph two continuing discussion.", fontname="helv", fontsize=10)
    page.insert_text((50, 140), "Fig. 3. Y.", fontname="helv", fontsize=10)
    page.insert_text((50, 160), "More body prose that should not be merged into short caption.", fontname="helv", fontsize=10)

    # Insert low-DPI bitmap (180x140 px drawn at 200x150 pt -> ~65 dpi!)
    img_path = tmp_path / "lowres.png"
    Image.new("RGB", (180, 140), color=(200, 210, 220)).save(img_path)
    page.insert_image(pymupdf.Rect(50, 200, 250, 350), filename=str(img_path))
    doc.save(path)
    doc.close()


def test_p0_06_bad_pdf_caught_and_docx_does_not_mask_pdf(tmp_path: Path):
    bad_pdf = tmp_path / "bad.pdf"
    _make_bad_pdf(bad_pdf, tmp_path)

    checks = check_paper(pdf_path=bad_pdf, min_caption_chars=40)
    by_rule = {c.rule: c for c in checks}
    assert by_rule["paper.pdf.continuity"].status == "WARN" and "Figure 2" in by_rule["paper.pdf.continuity"].detail
    assert by_rule["paper.pdf.global_order"].status == "WARN"
    assert by_rule["paper.pdf.caption_length"].status == "WARN"
    assert by_rule["paper.pdf.raster_images"].status == "WARN"
    assert by_rule["paper.pdf.fonts_embedded"].status == "FAIL"

    # PDF referencing Fig. 9 with NO caption, paired with valid DOCX having Fig. 1
    pdf_fig9 = tmp_path / "fig9.pdf"
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((50, 60), "See Fig. 9.", fontname="helv", fontsize=10)
    doc.save(pdf_fig9)
    doc.close()

    docx_fig1 = tmp_path / "fig1.docx"
    d = Document()
    d.add_paragraph("See Fig. 1 for full synthetic comparison results.")
    p_cap = d.add_paragraph("Fig. 1. Detailed synthetic comparison of all methods across 200 simulated trials with 95% confidence intervals.")
    p_cap.style = "Caption"
    d.save(docx_fig1)

    joint = check_paper(pdf_path=pdf_fig9, docx_path=docx_fig1, min_caption_chars=40)
    joint_by_rule = {c.rule: c for c in joint}
    assert joint_by_rule["paper.pdf.referenced_without_caption"].status == "FAIL"
    assert "Figure 9" in joint_by_rule["paper.pdf.referenced_without_caption"].detail
    assert joint_by_rule["paper.pdf_docx_diff"].status == "WARN"
    assert cli_main(["check", "--paper", str(pdf_fig9), "--docx", str(docx_fig1), "--strict"]) == 1


# ---------------------------------------------------------------------------
# P0-07: True content_kind (vector/mixed/raster), missing/tampered file FAIL, stale SVG cleared
# ---------------------------------------------------------------------------

def test_p0_07_content_kind_and_registry_integrity(tmp_path: Path):
    spec_dir = tmp_path / "spec"
    data_dir = spec_dir / "data"
    data_dir.mkdir(parents=True)
    (data_dir / "mat.csv").write_text("label,A,B\nA,10,2\nB,1,12\n", encoding="utf-8")
    (data_dir / "iv.csv").write_text("label,estimate,low,high\nA,60,55,65\nB,70,65,75\n", encoding="utf-8")

    spec_file = spec_dir / "figures.yaml"
    spec_file.write_text(
        """figures:
  - id: Fig_Vec
    claim: Pure vector interval chart.
    evidence_type: comparison
    chart_type: interval
    builder: builtin:interval
    data: data/iv.csv
    outputs: [pdf, png, svg]
    status: final
    section: "3.1"
    first_reference: "Sec 3.1"
    caption: Pure vector comparison figure.
  - id: Fig_Heat
    claim: Mixed raster heatmap.
    evidence_type: relationship
    chart_type: matrix
    builder: builtin:matrix
    data: data/mat.csv
    outputs: [pdf, png]
    status: final
    section: "3.2"
    first_reference: "Sec 3.2"
    caption: Confusion matrix with embedded imshow image.
""",
        encoding="utf-8",
    )
    out = tmp_path / "out"
    rows, reg_path = build_from_spec(spec_file, out)
    by_id = {r["fig_id"]: r for r in rows}
    assert by_id["Fig_Vec"]["content_kind"] == "vector"
    assert by_id["Fig_Heat"]["content_kind"] == "mixed"
    assert classify_figure_content(out / "Fig_Heat.pdf") == "mixed"

    # Tamper SVG -> registry check MUST FAIL even without --strict!
    orig_svg_bytes = (out / "Fig_Vec.svg").read_bytes()
    (out / "Fig_Vec.svg").write_text("<svg></svg>", encoding="utf-8")
    assert cli_main(["check", "--registry", str(reg_path)]) == 1

    # Rebuilding WITHOUT svg while stale SVG is tampered MUST be refused (P0-04)!
    spec_no_svg = spec_dir / "figures_nosvg.yaml"
    spec_no_svg.write_text(
        spec_file.read_text(encoding="utf-8").replace("[pdf, png, svg]", "[pdf, png]"),
        encoding="utf-8",
    )
    from paper_figures.spec import SpecError
    with pytest.raises(SpecError, match="modified/tampered"):
        build_from_spec(spec_no_svg, out, registry_path=reg_path, only=["Fig_Vec"])
    assert (out / "Fig_Vec.svg").read_text(encoding="utf-8") == "<svg></svg>"

    # Restore unmodified managed SVG -> rebuild Fig_Vec WITHOUT svg clears stale file & columns!
    (out / "Fig_Vec.svg").write_bytes(orig_svg_bytes)
    build_from_spec(spec_no_svg, out, registry_path=reg_path, only=["Fig_Vec"])
    reg_rows = {r["fig_id"]: r for r in read_registry(reg_path)}
    assert reg_rows["Fig_Vec"]["output_svg"] == ""
    assert reg_rows["Fig_Vec"]["sha256_svg"] == ""
    assert not (out / "Fig_Vec.svg").exists()
    assert cli_main(["check", "--registry", str(reg_path), "--strict"]) == 0

    # Delete PDF -> registry check MUST FAIL (exit 1)
    (out / "Fig_Vec.pdf").unlink()
    assert cli_main(["check", "--registry", str(reg_path)]) == 1

    # Forged content_kind (PNG-only claiming vector) -> FAIL (exit 1)
    png_spec = spec_dir / "png_only.yaml"
    png_spec.write_text(
        """figures:
  - id: Fig_Raster
    claim: PNG only.
    evidence_type: comparison
    chart_type: interval
    builder: builtin:interval
    data: data/iv.csv
    outputs: [png]
    status: final
    section: "3.3"
    first_reference: "Sec 3.3"
    caption: PNG-only figure for forged content_kind detection.
""",
        encoding="utf-8",
    )
    out_r = tmp_path / "out_raster"
    rows_r, reg_r = build_from_spec(png_spec, out_r)
    assert rows_r[0]["content_kind"] == "raster"
    from paper_figures.registry import write_registry
    forged = dict(rows_r[0])
    forged["content_kind"] = "vector"
    write_registry(reg_r, [forged])
    checks_forged = check_registry(reg_r)
    assert any(c.rule == "registry.content_kind_verify" and c.status == "FAIL" for c in checks_forged)


# ---------------------------------------------------------------------------
# P0-08: Recipes never silently distort or drop data
# ---------------------------------------------------------------------------

def test_p0_08_distribution_8_groups_trend_bounds_and_confusion_modes():
    with use_style():
        # 8 groups x 2 points = 8 ticks, 16 points rendered
        groups = {f"G{i}": [float(i), float(i + 0.5)] for i in range(1, 9)}
        fig, ax = new_figure(WIDTH_FULL_MM, 65)
        distribution_panel(ax, groups)
        assert len(ax.get_xticks()) == 8
        total_pts = sum(len(col.get_offsets()) for col in ax.collections)
        assert total_pts == 16
        plt.close(fig)

        # Insufficient explicit colors raises ValueError (no silent drop!)
        fig, ax = new_figure(WIDTH_FULL_MM, 65)
        with pytest.raises(ValueError, match="not enough colors"):
            distribution_panel(ax, groups, colors=["#0072B2", "#D55E00"])
        plt.close(fig)

        # Non-finite values rejected by default; disclosed when drop_nonfinite=True
        fig, ax = new_figure(WIDTH_FULL_MM, 65)
        with pytest.raises(ValueError, match="non-finite"):
            distribution_panel(ax, {"A": [1.0, np.inf, 2.0]})
        distribution_panel(ax, {"A": [1.0, np.inf, 2.0]}, drop_nonfinite=True)
        assert ax._paper_figures_dist_stats["A"] == {"raw": 3, "dropped": 1, "valid": 2}
        assert "dropped=1" in ax.get_xticklabels()[0].get_text()
        plt.close(fig)

        # Empty group allowed explicitly with N/A marker, rejected by default
        fig, ax = new_figure(WIDTH_FULL_MM, 65)
        with pytest.raises(ValueError, match="non-finite"):
            distribution_panel(ax, {"A": [1.0, 2.0], "B": [np.nan]})
        distribution_panel(ax, {"A": [1.0, 2.0], "B": [np.nan]}, allow_empty=True, drop_nonfinite=True)
        assert any("N/A" in t.get_text() for t in ax.texts)
        plt.close(fig)

        # Synthetic trend scenario: endpoint interval stays inside ylim!
        fig, ax = new_figure(WIDTH_FULL_MM, 65)
        line_with_band(ax, [16, 64, 256], [0.85, 0.55, 0.28], [0.80, 0.50, 0.24], [0.90, 0.60, 0.32])
        ymin, ymax = ax.get_ylim()
        assert ymin <= 0.24 and ymax >= 0.90
        plt.close(fig)

        # Confusion matrix: floats (including large floats like 100000.4!) rejected in counts mode
        fig, ax = new_figure(75, 70)
        with pytest.raises(ValueError, match="integer"):
            confusion_heatmap(ax, [[0.9, 0.1], [0.3, 0.7]], ["A", "B"], mode="counts")
        with pytest.raises(ValueError, match="integer"):
            confusion_heatmap(ax, [[100000.4, 0], [0, 1]], ["A", "B"], mode="counts")
        with pytest.raises(ValueError, match="negative"):
            confusion_heatmap(ax, [[5, -1], [0, 2]], ["A", "B"], mode="counts")
        confusion_heatmap(ax, [[0.9, 0.1], [0.3, 0.7]], ["A", "B"], mode="proportions")
        texts = [t.get_text() for t in ax.texts]
        assert "90.0%" in texts and "70.0%" in texts and not any(t.startswith("0\n") for t in texts)
        plt.close(fig)

        # Zero-sum row shows em-dash instead of fake percent
        fig, ax = new_figure(75, 70)
        confusion_heatmap(ax, [[5, 1], [0, 0]], ["A", "B"], mode="counts")
        texts = [t.get_text() for t in ax.texts]
        assert any("—" in t for t in texts)
        plt.close(fig)


# ---------------------------------------------------------------------------
# P0-09: Release tree & generated demo have zero personal paths or bytecode
# ---------------------------------------------------------------------------

def test_p0_09_release_tree_clean_of_paths_and_bytecode(repo_root: Path):
    # Dynamically assembled tokens so this test file itself stays clean under zero-skip scans!
    ignored_dirs = {".git", ".venv", "venv", "build", "dist", "__pycache__", ".pytest_cache"}
    forbidden_paths = ["C:" + "\\Users\\", "".join(["\u6570", "\u6a21", "\u6bd4", "\u8d5b"])]
    for path in repo_root.rglob("*"):
        if any(part in ignored_dirs or part.endswith(".egg-info") for part in path.parts):
            continue
        rel = path.relative_to(repo_root).as_posix()
        assert path.suffix.lower() not in {".pyc", ".pyo"}, f"bytecode file in release tree: {rel}"
        if path.is_file() and path.suffix.lower() in {".py", ".md", ".yaml", ".csv", ".toml"}:
            content = path.read_text(encoding="utf-8", errors="ignore")
            for pat in forbidden_paths:
                assert pat not in content, f"forbidden local path {pat!r} found in {rel}"


# ---------------------------------------------------------------------------
# P0-10: CJK font detection is not dead code & missing glyphs fail strict build
# ---------------------------------------------------------------------------

def test_p0_10_cjk_no_dejavu_and_missing_glyph_detection(tmp_path: Path, monkeypatch):
    assert "DejaVu Serif" not in CJK_FONTS

    # Simulate an environment where ONLY DejaVu Serif exists (no CJK fonts)
    orig_find = __import__("paper_figures.style", fromlist=["_find_font_path"])._find_font_path

    def fake_find_only_dejavu(name: str, weight: str = "normal"):
        if name == "DejaVu Serif":
            return orig_find("DejaVu Serif", weight="normal")
        return None

    monkeypatch.setattr("paper_figures.style._find_font_path", fake_find_only_dejavu)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        with use_style(lang="zh") as style:
            assert any("No CJK-capable font found" in str(w.message) for w in caught)
            fig, ax = new_figure(WIDTH_FULL_MM, 50)
            ax.set_title("测试图 \u2212 42")
            missing = check_figure_glyphs(fig)
            assert any("测" in m for m in missing)
            with pytest.raises(RuntimeError, match="missing glyphs"):
                save_figure(fig, tmp_path / "strict_zh", formats=("pdf", "png"), style=style, strict_glyphs=True)
            assert not (tmp_path / "strict_zh.pdf").exists()

    # status: final auto-enforces glyph blocking even without strict_glyphs=True!
    csv_p = tmp_path / "zh.csv"
    csv_p.write_text("label,estimate,low,high\n测试组,60,55,65\n对照,70,65,75\n", encoding="utf-8")
    spec_final = tmp_path / "zh_final.yaml"
    spec_final.write_text(
        """figures:
  - id: Fig_ZhFinal
    claim: Mixed CJK in en final build.
    evidence_type: comparison
    chart_type: interval
    builder: builtin:interval
    data: zh.csv
    outputs: [pdf, png]
    status: final
    section: "1"
    first_reference: "Sec 1"
    caption: Test final auto glyph blocking.
""",
        encoding="utf-8",
    )
    out_zh = tmp_path / "out_zh_final"
    with pytest.raises(RuntimeError, match="missing glyphs|replacement"):
        build_from_spec(spec_final, out_zh, lang="en", strict_glyphs=False)
    assert not (out_zh / "Fig_ZhFinal.pdf").exists()
