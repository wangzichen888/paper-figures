"""Regression tests for P1-01 through P1-06."""
from __future__ import annotations

from pathlib import Path
import shutil

from docx import Document
import matplotlib as mpl
import matplotlib.pyplot as plt
from PIL import Image
import pymupdf
import pytest

from paper_figures.builder import build_from_spec
from paper_figures.check_figure import check_figure
from paper_figures.check_paper import check_paper, check_paper_docx, check_paper_pdf
from paper_figures.cli import main as cli_main
from paper_figures.pdf_utils import body_references, parse_captions, parse_references, roman_to_int
from paper_figures.registry import read_registry, to_portable_relpath
from paper_figures.spec import SpecError, from_dict
from paper_figures.style import WIDTH_FULL_MM, new_figure, use_style


# ---------------------------------------------------------------------------
# P1-01: Portable relative POSIX paths in registry survive directory relocation
# ---------------------------------------------------------------------------

def test_p1_01_portable_registry_relocation_and_no_cwd_decoy(demo_spec: Path, tmp_path: Path, monkeypatch):
    dir_a = tmp_path / "build_a"
    dir_b = tmp_path / "other_cwd"
    moved = tmp_path / "移动 目录"
    dir_b.mkdir()

    build_from_spec(demo_spec, dir_a, svg=True)
    reg = dir_a / "figure_registry.csv"
    rows = read_registry(reg)
    assert rows[0]["output_pdf"] == "Figure_Demo.pdf"
    assert "\\" not in rows[0]["output_pdf"]

    # Check from unrelated CWD B
    monkeypatch.chdir(dir_b)
    assert cli_main(["check", "--registry", str(reg), "--strict"]) == 0

    # Move entire directory (with space & Chinese chars) and re-check
    shutil.copytree(dir_a, moved)
    assert cli_main(["check", "--registry", str(moved / "figure_registry.csv"), "--strict"]) == 0

    # Remove real PDF and plant a decoy Figure_Demo.pdf in CWD -> MUST still FAIL!
    (moved / "Figure_Demo.pdf").unlink()
    shutil.copy2(dir_a / "Figure_Demo.pdf", dir_b / "Figure_Demo.pdf")
    assert cli_main(["check", "--registry", str(moved / "figure_registry.csv")]) == 1


# ---------------------------------------------------------------------------
# P1-02: Strict schema types, enums, outputs subset, caption preserved verbatim
# ---------------------------------------------------------------------------

def test_p1_02_spec_validation_and_exact_outputs(tmp_path: Path):
    base = {
        "id": "Fig_1",
        "claim": "Clear claim.",
        "evidence_type": "workflow",
        "chart_type": "flow",
        "builder": "builtin:flow",
        "caption": "Hello, world\nwith comma and 中文.",
    }
    for bad_patch in (
        {"claim": None},
        {"claim": "   "},
        {"panels": -1},
        {"panels": True},
        {"status": "unknown_status"},
        {"placement": "sidebar"},
        {"builder": "recipe:interval"},
        {"outputs": []},
        {"outputs": ["tiff"]},
    ):
        with pytest.raises(SpecError):
            from_dict({**base, **bad_patch})

    # Final status requires section + first_reference
    with pytest.raises(SpecError, match="final"):
        from_dict({**base, "status": "final"})

    # Draft with optional fields omitted succeeds and preserves caption & separate caption_status
    spec_file = tmp_path / "png_only.yaml"
    spec_file.write_text(
        """figures:
  - id: Fig_PngOnly
    claim: Only PNG requested.
    evidence_type: workflow
    chart_type: flow
    builder: builtin:flow
    data_mode: none
    outputs: [png]
    status: review
    caption_status: draft
    caption: "Exact caption, with comma, and 中文."
""",
        encoding="utf-8",
    )
    out = tmp_path / "out"
    rows, reg_path = build_from_spec(spec_file, out)
    assert (out / "Fig_PngOnly.png").exists()
    assert not (out / "Fig_PngOnly.pdf").exists()
    assert not (out / "Fig_PngOnly.svg").exists()
    reg_rows = read_registry(reg_path)
    assert reg_rows[0]["caption"] == "Exact caption, with comma, and 中文."
    assert reg_rows[0]["status"] == "review"
    assert reg_rows[0]["caption_status"] == "draft"

    # builtin:interval with data_mode: none MUST fail in BOTH check_spec_static and build_from_spec!
    from paper_figures.spec import check_spec_static
    bad_iv = tmp_path / "bad_iv.yaml"
    bad_iv.write_text(
        """figures:
  - id: Demo
    claim: Missing data on interval builder.
    evidence_type: comparison
    chart_type: interval
    builder: builtin:interval
    data_mode: none
    data: ""
    status: final
    section: "1"
    first_reference: "Sec 1"
    caption: Should fail static check and build.
""",
        encoding="utf-8",
    )
    assert any(c.status == "FAIL" for c in check_spec_static(bad_iv))
    with pytest.raises(SpecError, match="data_mode"):
        build_from_spec(bad_iv, tmp_path / "bad_iv_out")


# ---------------------------------------------------------------------------
# P1-03: Accurate EN/ZH/Roman/range/section/external caption & reference parsing
# ---------------------------------------------------------------------------

def test_p1_03_caption_and_reference_parsing():
    # No false positives on normal English sentences!
    prose = "The table is shown below. The figure in this section explains it. Table do not mix."
    assert parse_references(prose) == []

    # Invalid Roman numeral IIII rejected
    assert roman_to_int("IIII") is None
    assert roman_to_int("IV") == 4
    assert roman_to_int("Ⅳ") == 4

    # Basic EN + ZH + Roman
    caps_en = parse_captions("Fig. 1. A caption.\nTABLE I\nTitle")
    assert [(c.kind, c.number) for c in caps_en] == [("figure", "1"), ("table", "1")]

    caps_zh = parse_captions("图 1 标题\n表 1 参数")
    assert [(c.kind, c.number) for c in caps_zh] == [("figure", "1"), ("table", "1")]

    # Styled English unpunctuated caption accepted; body prose rejected
    styled = parse_captions("Figure 1 Results", is_caption_style=True)
    assert len(styled) == 1 and not styled[0].ambiguous

    # Chinese prose vs Chinese noun caption (both with and without space!)
    assert parse_captions("图1展示了误差。") == []
    assert parse_captions("图1中可以看到结果。") == []
    zh_noun = parse_captions("图1 显示器亮度分布")
    assert len(zh_noun) == 1 and zh_noun[0].key == ("figure", "1")
    zh_spaceless = parse_captions("图1显示器亮度分布", is_caption_style=True)
    assert len(zh_spaceless) == 1 and zh_spaceless[0].key == ("figure", "1")

    # Chinese title line followed by newline body reference must NOT swallow "见表1。"
    from paper_figures.pdf_utils import caption_block_span
    zh_nl = "表 1 参数设置\n见表1。"
    caps_nl = parse_captions(zh_nl)
    assert len(caps_nl) == 1
    s_nl, e_nl = caption_block_span(zh_nl, caps_nl[0])
    assert zh_nl[s_nl:e_nl] == "表 1 参数设置"
    assert len(body_references(zh_nl, caps_nl)) == 1

    # Plurals, ranges, lists, section numbers, appendix prefixes
    refs_en = parse_references("See Figs. 1–3 and Tables I and II.")
    assert [(r.kind, r.number) for r in refs_en] == [
        ("figure", "1"), ("figure", "2"), ("figure", "3"),
        ("table", "1"), ("table", "2"),
    ]
    refs_zh = parse_references("见图 1、2 和 3。")
    assert [(r.kind, r.number) for r in refs_zh] == [("figure", "1"), ("figure", "2"), ("figure", "3")]

    refs_sec = parse_references("如图 2-1 和 图 2.1 所示，另见 Figure S1 与 Fig. A1。")
    assert [r.number for r in refs_sec] == ["2-1", "2.1", "S1", "A1"]

    # External references excluded
    assert parse_references("Their Fig. 7 and In [3], Fig. 7 shows data.") == []

    # Multi-line caption cross-ref not counted as body ref
    multi = "Fig. 1. A caption.\ncontinued in Fig. 2.\nFig. 2. Another caption."
    caps = parse_captions(multi)
    brefs = body_references(multi, caps)
    assert brefs == []


# ---------------------------------------------------------------------------
# P1-04: Order checks, DOCX table scanning, and non-swallowing caption length
# ---------------------------------------------------------------------------

def test_p1_04_order_and_docx_caption_length_and_tables(tmp_path: Path):
    # DOCX: short caption followed by long body prose MUST still fail length check!
    docx_p = tmp_path / "short_cap.docx"
    d = Document()
    tbl = d.add_table(rows=1, cols=1)
    tbl.cell(0, 0).text = "See Fig. 1 in the layout table."
    p1 = d.add_paragraph("Fig. 1. X.")
    p1.style = "Caption"
    d.add_paragraph("A" * 300)  # Long unrelated prose!
    # Label-only TABLE I followed by Caption-styled continuation merges cleanly (P1-04)
    p_t = d.add_paragraph("TABLE I")
    p_t.style = "Caption"
    p_t_cont = d.add_paragraph("Summary of synthetic parameters across all 300 evaluation trials with full units.")
    p_t_cont.style = "Caption"
    d.add_paragraph("See Table 1.")
    d.save(docx_p)

    checks, _, _ = check_paper_docx(docx_p, min_caption_chars=50)
    by_rule = {c.rule: c for c in checks}
    # Fig. 1 cited inside table -> NOT uncited!
    assert by_rule["paper.docx.caption_never_referenced"].status == "PASS"
    # Fig. 1 length stays ~10 chars (did NOT swallow 300 'A's!)
    assert by_rule["paper.docx.caption_length"].status == "WARN"
    assert "Figure 1" in by_rule["paper.docx.caption_length"].detail
    assert "Table 1" not in by_rule["paper.docx.caption_length"].detail

    # Same-page PDF tolerance vs strict
    pdf_same = tmp_path / "same_page.pdf"
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((50, 60), "Fig. 1. A sufficiently long caption describing synthetic data and intervals.", fontname="helv", fontsize=10)
    page.insert_text((50, 120), "As shown in Fig. 1, values rise.", fontname="helv", fontsize=10)
    doc.save(pdf_same)
    doc.close()

    c_strict, _, _ = check_paper_pdf(pdf_same, min_caption_chars=40, allow_same_page=False)
    c_tol, _, _ = check_paper_pdf(pdf_same, min_caption_chars=40, allow_same_page=True)
    assert {c.rule: c for c in c_strict}["paper.pdf.reference_before_caption"].status == "WARN"
    assert {c.rule: c for c in c_tol}["paper.pdf.reference_before_caption"].status == "PASS"

    # DOCX with allow_same_page=True returns UNKNOWN (no reliable rendered page numbers)
    c_docx_sp, _, _ = check_paper_docx(docx_p, min_caption_chars=50, allow_same_page=True)
    assert {c.rule: c for c in c_docx_sp}["paper.docx.reference_before_caption"].status == "UNKNOWN"


# ---------------------------------------------------------------------------
# P1-05: PNG two-axis/effective DPI + real alpha, SVG root + CSS font + scale
# ---------------------------------------------------------------------------

def test_p1_05_png_and_svg_strict_checks(tmp_path: Path):
    # Transparent low-DPI PNG
    bad_png = tmp_path / "bad.png"
    Image.new("RGBA", (800, 600), (255, 255, 255, 0)).save(bad_png, dpi=(250, 100))
    c_png = {c.rule: c for c in check_figure(bad_png)}
    assert c_png["figure.png.dpi"].status == "WARN"
    assert c_png["figure.png.background"].status == "WARN"

    # Effective DPI with target_width_mm=100 -> 800 / (100/25.4) = 203.2 dpi
    c_eff = {c.rule: c for c in check_figure(bad_png, target_width_mm=100.0)}
    assert "203.2" in c_eff["figure.png.effective_dpi"].detail

    # Opaque white RGBA PNG is NOT flagged transparent
    opaque_png = tmp_path / "opaque.png"
    Image.new("RGBA", (1200, 900), (255, 255, 255, 255)).save(opaque_png, dpi=(320, 320))
    c_op = {c.rule: c for c in check_figure(opaque_png)}
    assert c_op["figure.png.background"].status == "PASS"
    assert c_op["figure.png.dpi"].status == "PASS"

    # Missing DPI metadata -> UNKNOWN (never fake 96 as measured PASS)
    nodpi_png = tmp_path / "nodpi.png"
    Image.new("RGB", (800, 600), (255, 255, 255)).save(nodpi_png)
    assert {c.rule: c for c in check_figure(nodpi_png)}["figure.png.dpi"].status == "UNKNOWN"

    # Non-SVG XML disguised as .svg -> FAIL
    fake_svg = tmp_path / "fake.svg"
    fake_svg.write_text("<document><text>hi</text></document>", encoding="utf-8")
    assert {c.rule: c for c in check_figure(fake_svg)}["figure.svg.root"].status == "FAIL"

    # CSS shorthand `font: 4px Arial` -> WARN (effective 3.0 pt < 6.0 pt)
    short_svg = tmp_path / "short.svg"
    short_svg.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" width="100mm" height="60mm">'
        '<text style="font: 4px Arial">tiny</text></svg>',
        encoding="utf-8",
    )
    assert {c.rule: c for c in check_figure(short_svg)}["figure.svg.min_font"].status == "WARN"

    # Scaled transform `font-size="8pt" transform="scale(0.2)"` -> 1.6 pt -> WARN!
    scaled_svg = tmp_path / "scaled.svg"
    scaled_svg.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" width="100mm" height="60mm">'
        '<g transform="scale(0.2)"><text font-size="8pt">shrunk</text></g></svg>',
        encoding="utf-8",
    )
    assert {c.rule: c for c in check_figure(scaled_svg)}["figure.svg.min_font"].status == "WARN"

    # Target insertion width 35 mm on opaque black PNG -> width WARN + background_color WARN
    black_png = tmp_path / "black.png"
    Image.new("RGB", (1000, 600), (0, 0, 0)).save(black_png, dpi=(320, 320))
    c_blk = {c.rule: c for c in check_figure(black_png, target_width_mm=35.0)}
    assert c_blk["figure.png.width"].status == "WARN"
    assert c_blk["figure.png.background"].status == "PASS"
    assert c_blk["figure.png.background_color"].status == "WARN"

    # Outlined SVG (0 <text> nodes) -> UNKNOWN for min_font
    outlined_svg = tmp_path / "outlined.svg"
    outlined_svg.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" width="100mm" height="60mm">'
        '<path d="M0 0 L10 10"/></svg>',
        encoding="utf-8",
    )
    assert {c.rule: c for c in check_figure(outlined_svg)}["figure.svg.min_font"].status == "UNKNOWN"


# ---------------------------------------------------------------------------
# P1-06: Config precedence, no silent CWD competition.yaml, exception cleanup
# ---------------------------------------------------------------------------

def test_p1_06_config_precedence_and_context_restore(tmp_path: Path, monkeypatch):
    # Plant decoy competition.yaml in CWD — must be completely ignored!
    (tmp_path / "competition.yaml").write_text(
        "figures:\n  width_full_mm: 200\n  base_size: 14\n  svg: true\n", encoding="utf-8"
    )
    monkeypatch.chdir(tmp_path)

    with use_style() as st:
        assert st.width_full_mm == WIDTH_FULL_MM
        fig, _ = new_figure()
        assert abs(fig.get_size_inches()[0] * 25.4 - WIDTH_FULL_MM) < 0.1
        plt.close(fig)

    # Explicit profile works and flows into new_figure & SVG output
    prof = tmp_path / "custom_profile.yaml"
    prof.write_text(
        "figures:\n  width_full_mm: 180\n  base_size: 11\n  svg: true\n", encoding="utf-8"
    )
    orig_size = mpl.rcParams["font.size"]
    with pytest.raises(RuntimeError):
        with use_style(profile=prof) as st:
            assert st.width_full_mm == 180.0
            assert mpl.rcParams["font.size"] == 11.0
            fig, _ = new_figure()
            assert abs(fig.get_size_inches()[0] * 25.4 - 180.0) < 0.1
            plt.close(fig)
            raise RuntimeError("trigger restore")
    # Global rcParams restored even after exception!
    assert mpl.rcParams["font.size"] == orig_size

    # Missing explicit profile raises ValueError immediately
    with pytest.raises(ValueError, match="not found"):
        with use_style(profile=tmp_path / "nonexistent.yaml"):
            pass

    # Invalid types & non-finite numbers rejected before writes
    for name, body in (
        ("bad_font.yaml", "figures:\n  font_latin: [12]\n"),
        ("nan_w.yaml", "figures:\n  width_full_mm: .nan\n"),
        ("inf_sz.yaml", "figures:\n  base_size: .inf\n"),
        ("bad_wt.yaml", "figures:\n  font_weight: ultra_mega_bold\n"),
        ("bad_svg.yaml", "figures:\n  svg: 'yes'\n"),
    ):
        bp = tmp_path / name
        bp.write_text(body, encoding="utf-8")
        with pytest.raises(ValueError):
            use_style(profile=bp).__enter__()
