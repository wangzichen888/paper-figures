"""Comprehensive v0.3.1 remediation regression tests (P0-01..P0-05, P1-01..P1-10)."""
from __future__ import annotations

import itertools
import json
from pathlib import Path
import shutil
import typing
import warnings

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pytest

from paper_figures.builder import build_from_spec
from paper_figures.check_figure import check_figure, classify_figure_content
from paper_figures.check_paper import check_paper
from paper_figures.cli import main as cli_main
from paper_figures.pdf_utils import body_references, parse_captions, parse_references
from paper_figures.recipes.annotations import nudge_y_positions
from paper_figures.recipes.bars import grouped_bar_plot, stacked_bar_plot
from paper_figures.recipes.curves import cdf_roc_plot, validate_roc_curve
from paper_figures.recipes.heatmap import annotated_heatmap
from paper_figures.recipes.scatter import _pareto_frontier, scatter_regression_plot
from paper_figures.recipes.trends import line_with_band, multi_line_plot
from paper_figures.registry import check_registry, read_registry
from paper_figures.spec import SpecError, check_spec_static, load_specs
from paper_figures.style import check_layout_issues, new_figure, save_figure, use_style


def _write_yaml(path: Path, body: str) -> Path:
    path.write_text(body, encoding="utf-8")
    return path


# ---------------------------------------------------------------------------
# P0-01: Invalid ROC rejected; exact AUC values & partial AUC labeling
# ---------------------------------------------------------------------------
def test_p0_01_roc_validation_and_exact_auc(tmp_path: Path):
    # Invalid ROC (tpr > 1) rejected by validator, static check, and build
    with pytest.raises(ValueError, match=r"tpr outside \[0, 1\]"):
        validate_roc_curve("M", [0.0, 0.5, 1.0], [0.0, 2.0, 1.0])
    with pytest.raises(ValueError, match="non-finite"):
        validate_roc_curve("M", [0.0, np.nan, 1.0], [0.0, 0.5, 1.0])
    with pytest.raises(ValueError, match="non-monotonic"):
        validate_roc_curve("M", [0.0, 0.8, 0.2, 1.0], [0.0, 0.7, 0.9, 1.0])
    with pytest.raises(ValueError, match="zero FPR span"):
        validate_roc_curve("M", [0.5, 0.5], [0.2, 0.8])

    (tmp_path / "ROC.csv").write_text("fpr,tpr,model\n0,0,M\n0.5,2,M\n1,1,M\n", encoding="utf-8")
    spec = _write_yaml(
        tmp_path / "roc.yaml",
        """figures:
  - id: ROC
    claim: Invalid ROC test.
    evidence_type: comparison
    chart_type: cdf_roc
    builder: builtin:cdf_roc
    data: ROC.csv
    caption: Synthetic invalid ROC curve.
    status: final
    section: "1"
    first_reference: "Sec 1"
    outputs: [png, pdf]
""",
    )
    static_checks = check_spec_static(spec)
    assert any(c.status == "FAIL" and "tpr outside" in c.detail for c in static_checks)
    out_dir = tmp_path / "roc_out"
    assert cli_main(["build", "--spec", str(spec), "--out", str(out_dir)]) == 1
    assert not out_dir.exists()

    # Exact numeric AUCs & legend text (including legal duplicate-FPR vertical segment)
    with use_style(theme="nature"):
        fig, ax = new_figure(120, 76)
        cdf_roc_plot(
            ax,
            {
                "Diag": ([0.0, 1.0], [0.0, 1.0]),
                "Perfect": ([0.0, 0.0, 1.0], [0.0, 1.0, 1.0]),
                "Mid": ([0.0, 0.5, 1.0], [0.0, 0.8, 1.0]),
                "Partial": ([0.1, 0.8], [0.2, 0.9]),
            },
            mode="roc",
            show_youden=False,
        )
        leg_texts = [t.get_text() for t in ax.get_legend().get_texts()]
        assert any("Diag (AUC = 0.500)" in t for t in leg_texts), leg_texts
        assert any("Perfect (AUC = 1.000)" in t for t in leg_texts), leg_texts
        assert any("Mid (AUC = 0.650)" in t for t in leg_texts), leg_texts
        assert any("Partial (pAUC[0.10–0.80] = 0.385)" in t for t in leg_texts), leg_texts
        plt.close(fig)

        # ECDF continues to work
        fig2, ax2 = new_figure(120, 76)
        cdf_roc_plot(ax2, {"G1": [1.0, 2.0, 3.0, 4.0]}, mode="ecdf")
        assert len(ax2.lines) >= 1
        plt.close(fig2)


# ---------------------------------------------------------------------------
# P0-02: Pareto frontier order-invariant across all permutations & 4 modes
# ---------------------------------------------------------------------------
def _pairwise_pareto_ref(xs: np.ndarray, ys: np.ndarray, mode: str) -> set[tuple[float, float]]:
    min_x = mode.startswith("min_x")
    max_y = mode.endswith("max_y")
    ux = -xs if min_x else xs
    uy = ys if max_y else -ys
    n = len(xs)
    keep: set[tuple[float, float]] = set()
    for i in range(n):
        dominated = False
        for j in range(n):
            if ux[j] >= ux[i] and uy[j] >= uy[i] and (ux[j] > ux[i] or uy[j] > uy[i]):
                dominated = True
                break
        if not dominated:
            keep.add((float(xs[i]), float(ys[i])))
    return keep


def test_p0_02_pareto_order_invariant_all_modes():
    pts = [(1.0, 1.0, "A"), (1.0, 3.0, "B"), (2.0, 4.0, "C")]
    for mode in ("min_x_max_y", "max_x_max_y", "min_x_min_y", "max_x_min_y"):
        expected = None
        for perm in itertools.permutations(pts):
            xs = np.array([p[0] for p in perm])
            ys = np.array([p[1] for p in perm])
            idx = _pareto_frontier(xs, ys, mode)
            coords = [(float(xs[i]), float(ys[i])) for i in idx]
            ref = _pairwise_pareto_ref(xs, ys, mode)
            assert set(coords) == ref, f"mode={mode} perm={perm} got={coords} ref={ref}"
            if expected is None:
                expected = coords
            else:
                assert coords == expected

    # Duplicates & equal-y ties + plotted line artist verification
    xs = np.array([1.0, 1.0, 2.0, 1.0])
    ys = np.array([3.0, 3.0, 4.0, 1.0])
    idx = _pareto_frontier(xs, ys, "min_x_max_y")
    assert set((float(xs[i]), float(ys[i])) for i in idx) == {(1.0, 3.0), (2.0, 4.0)}

    with use_style(theme="nature"):
        fig, ax = new_figure(120, 76)
        scatter_regression_plot(ax, [1.0, 1.0, 2.0], [1.0, 3.0, 4.0], regression=False, pareto="min_x_max_y")
        pareto_line = next(ln for ln in ax.lines if ln.get_label() == "Pareto frontier")
        assert list(pareto_line.get_xdata()) == [1.0, 2.0]
        assert list(pareto_line.get_ydata()) == [3.0, 4.0]
        plt.close(fig)


# ---------------------------------------------------------------------------
# P0-03: Duplicate CSV keys & headers rejected
# ---------------------------------------------------------------------------
def test_p0_03_duplicate_csv_keys_and_headers_rejected(tmp_path: Path):
    (tmp_path / "Dup.csv").write_text("category,series,value\nA,X,10\nA,X,90\nB,X,30\n", encoding="utf-8")
    spec = _write_yaml(
        tmp_path / "dup.yaml",
        """figures:
  - id: Dup
    claim: Duplicate key test.
    evidence_type: comparison
    chart_type: bar_grouped
    builder: builtin:bar_grouped
    data: Dup.csv
    caption: Duplicate key bar chart.
    status: final
    section: "1"
    first_reference: "Sec 1"
""",
    )
    assert any(c.status == "FAIL" and "duplicate" in c.detail.lower() for c in check_spec_static(spec))
    assert cli_main(["build", "--spec", str(spec), "--out", str(tmp_path / "out_dup")]) == 1

    # Duplicate header in wide CSV
    (tmp_path / "DupHdr.csv").write_text("cat,S1,S1\nA,10,20\nB,30,40\n", encoding="utf-8")
    spec2 = _write_yaml(
        tmp_path / "duphdr.yaml",
        spec.read_text(encoding="utf-8").replace("Dup.csv", "DupHdr.csv"),
    )
    assert any(c.status == "FAIL" and "duplicate column header" in c.detail.lower() for c in check_spec_static(spec2))


# ---------------------------------------------------------------------------
# P0-04: Unified CLI JSON and Markdown report counts/rules
# ---------------------------------------------------------------------------
def test_p0_04_cli_json_and_markdown_report_unified(tmp_path: Path, capsys):
    repo_root = Path(__file__).resolve().parent.parent
    demo = repo_root / "skills" / "paper-figures" / "assets" / "demo" / "figures.yaml"
    out = tmp_path / "demo_out"
    assert cli_main(["build", "--spec", str(demo), "--out", str(out), "--strict-glyphs"]) == 0
    capsys.readouterr()

    rep = tmp_path / "all.md"
    rc = cli_main([
        "check", "--dir", str(out), "--docx", str(tmp_path / "absent.docx"),
        "--report", str(rep), "--strict", "--json",
    ])
    captured = capsys.readouterr()
    assert rc == 1
    data = json.loads(captured.out)
    n_fail = sum(c["status"] == "FAIL" for c in data)
    assert n_fail == 1
    assert any(c["rule"] == "paper.docx.missing" for c in data)
    md = rep.read_text(encoding="utf-8")
    assert "**FAIL**" in md
    assert "paper.docx.missing" in md
    assert f"total `{len(data)}`" in md

    # --report without --dir also works
    rep2 = tmp_path / "spec_only.md"
    rc2 = cli_main(["check", "--spec", str(demo), "--report", str(rep2), "--strict", "--json"])
    out2 = json.loads(capsys.readouterr().out)
    assert rc2 == 0
    assert f"total `{len(out2)}`" in rep2.read_text(encoding="utf-8")


# ---------------------------------------------------------------------------
# P0-05: Negative grouped bars preserve zero baseline
# ---------------------------------------------------------------------------
def test_p0_05_negative_bar_zero_baseline():
    with use_style(theme="nature"):
        for horiz in (False, True):
            for vals in ([-20.0, -10.0], [10.0, 20.0], [-15.0, 12.0], [0.0, 0.0]):
                fig, ax = new_figure(120, 72)
                grouped_bar_plot(ax, ["A", "B"], {"V": vals}, errors={"V": [2.0, 1.5]}, horizontal=horiz)
                lo, hi = ax.get_xlim() if horiz else ax.get_ylim()
                assert lo <= min(0.0, min(vals) - 2.0) + 1e-6
                assert hi >= max(0.0, max(vals) + 2.0) - 1e-6
                plt.close(fig)

        # Explicit truncated ylim warns without mutating user limits
        fig, ax = new_figure(120, 72)
        with pytest.warns(UserWarning, match="exclude zero baseline"):
            grouped_bar_plot(ax, ["A", "B"], {"V": [10.0, 20.0]}, ylim=(5.0, 25.0))
        assert ax.get_ylim() == (5.0, 25.0)
        plt.close(fig)


# ---------------------------------------------------------------------------
# P1-01a–e & P1-02: Layout fixes, log axes, preflight, nudge_y_positions
# ---------------------------------------------------------------------------
def test_p1_01_and_p1_02_layout_log_and_preflight(tmp_path: Path):
    # P1-01d: log_x / log_y on trend & multi_trend
    with use_style(theme="nature"):
        fig, ax = new_figure(120, 70)
        multi_line_plot(ax, [1.0, 10.0, 100.0], {"A": [1.0, 10.0, 100.0], "B": [2.0, 3.0, 4.0]}, log_x=True, log_y=True)
        assert ax.get_xscale() == "log" and ax.get_yscale() == "log"
        plt.close(fig)

        fig, ax = new_figure(120, 70)
        with pytest.raises(ValueError, match="strictly positive"):
            line_with_band(ax, [0.0, 1.0, 2.0], [1.0, 2.0, 3.0], log_x=True)
        plt.close(fig)

        # P1-01e: right-edge scatter label flips left
        fig, ax = new_figure(110, 70)
        scatter_regression_plot(
            ax,
            [1.0, 2.0, 10.0],
            [70.0, 72.0, 74.0],
            labels=["Short", "Mid", "Very Long Right Edge Label (175.3B)"],
            regression=False,
        )
        right_lbl = next(t for t in ax.texts if "175.3B" in t.get_text())
        assert right_lbl.get_ha() == "right"
        plt.close(fig)

        # P1-02: layout preflight catches overlaps & right-edge clips, clean passes
        fig_ov, ax_ov = new_figure(100, 60)
        ax_ov.text(0.5, 0.5, "DUP_TEXT_A", transform=ax_ov.transAxes, ha="center", va="center")
        ax_ov.text(0.5, 0.5, "DUP_TEXT_B", transform=ax_ov.transAxes, ha="center", va="center")
        issues_ov, verified_ov = check_layout_issues(fig_ov)
        assert verified_ov and any(it["kind"] == "text_overlap" for it in issues_ov)
        plt.close(fig_ov)

        fig_clip, ax_clip = new_figure(100, 60)
        ax_clip.text(1.02, 0.5, "CLIPPED_RIGHT_EDGE_TEXT_LONG", transform=ax_clip.transAxes, ha="left", va="center")
        issues_cl, verified_cl = check_layout_issues(fig_clip)
        assert verified_cl and any(it["kind"] == "clip_right" for it in issues_cl)
        plt.close(fig_clip)

    # P1-02: infeasible nudge_y_positions degrades gracefully within [lo, hi]
    with pytest.warns(RuntimeWarning, match="degrading to uniform spacing"):
        res = nudge_y_positions([0.5] * 20, 0.075, -0.04, 1.06)
    assert len(res) == 20
    assert min(res) >= -0.04 - 1e-9 and max(res) <= 1.06 + 1e-9
    assert all(res[i] <= res[i + 1] + 1e-9 for i in range(19))


# ---------------------------------------------------------------------------
# P1-03 & P1-04: Composite provenance + static/build contract alignment
# ---------------------------------------------------------------------------
def test_p1_03_and_p1_04_composite_provenance_and_contracts(tmp_path: Path):
    (tmp_path / "Log.csv").write_text("x,a,b\n1,1,2\n10,10,3\n100,100,4\n", encoding="utf-8")
    (tmp_path / "Bar.csv").write_text("category,series,value\nA,X,90\nB,X,30\n", encoding="utf-8")
    comp_yaml = _write_yaml(
        tmp_path / "comp.yaml",
        """figures:
  - id: Comp
    claim: Composite provenance test.
    evidence_type: comparison
    chart_type: composite
    builder: builtin:composite
    data_mode: none
    caption: Two-panel composite for provenance testing.
    status: final
    section: "2"
    first_reference: "Sec 2"
    outputs: [png, pdf]
    params:
      panels:
        - {builder: "builtin:multi_trend", data: Log.csv, params: {log_x: true, log_y: true}}
        - {builder: "builtin:bar_grouped", data: Bar.csv}
""",
    )
    out1 = tmp_path / "out1"
    rows1, reg1 = build_from_spec(comp_yaml, out1)
    assert rows1[0]["panels"] == "2"
    assert len(rows1[0]["input_sha256"]) == 64
    p1 = json.loads(rows1[0]["panel_inputs"])
    assert len(p1) == 2 and p1[0]["data_source"] == "Log.csv"
    assert all(c.status == "PASS" for c in check_registry(reg1, spec_path=comp_yaml))

    # Mutate Log.csv -> panel 0 hash & composite input_sha256 change, spec_sha256 unchanged
    (tmp_path / "Log.csv").write_text("x,a,b\n1,1,2\n10,10,3\n100,10,4\n", encoding="utf-8")
    assert any(c.status == "FAIL" and c.rule == "registry.input_verify" for c in check_registry(reg1, spec_path=comp_yaml))
    out2 = tmp_path / "out2"
    rows2, reg2 = build_from_spec(comp_yaml, out2)
    assert rows2[0]["spec_sha256"] == rows1[0]["spec_sha256"]
    assert rows2[0]["input_sha256"] != rows1[0]["input_sha256"]
    p2 = json.loads(rows2[0]["panel_inputs"])
    assert p2[0]["sha256"] != p1[0]["sha256"]
    assert p2[1]["sha256"] == p1[1]["sha256"]

    # P1-04: Bad.csv, unknown param, string "false" rejected statically
    (tmp_path / "Bad.csv").write_text("wrong,cols\n1,2\n", encoding="utf-8")
    bad_yaml = _write_yaml(
        tmp_path / "bad.yaml",
        """figures:
  - id: Bad
    claim: Bad CSV.
    evidence_type: trend
    chart_type: trend
    builder: builtin:trend
    data: Bad.csv
    caption: Bad trend CSV.
""",
    )
    assert any(c.status == "FAIL" and "missing required column" in c.detail for c in check_spec_static(bad_yaml))
    assert cli_main(["build", "--spec", str(bad_yaml), "--out", str(tmp_path / "bad_out")]) == 1

    unk_yaml = _write_yaml(
        tmp_path / "unk.yaml",
        """figures:
  - id: Unk
    claim: Unknown param.
    evidence_type: comparison
    chart_type: bar_grouped
    builder: builtin:bar_grouped
    data: Bar.csv
    caption: Unknown param test.
    params:
      log_yy: true
""",
    )
    with pytest.raises(SpecError, match="unknown parameter"):
        load_specs(unk_yaml)

    str_bool_yaml = _write_yaml(
        tmp_path / "strbool.yaml",
        """figures:
  - id: StrBool
    claim: String bool.
    evidence_type: comparison
    chart_type: bar_grouped
    builder: builtin:bar_grouped
    data: Bar.csv
    caption: String false bool test.
    params:
      show_values: "false"
""",
    )
    with pytest.raises(SpecError, match="must be a boolean"):
        load_specs(str_bool_yaml)


# ---------------------------------------------------------------------------
# P1-05: [A,B] -> [A] -> [A,B] ownership lifecycle
# ---------------------------------------------------------------------------
def test_p1_05_remove_and_restore_figure_ownership(tmp_path: Path):
    (tmp_path / "d.csv").write_text("cat,V\nX,10\nY,20\n", encoding="utf-8")
    fig_a = """  - id: FigA
    claim: Figure A.
    evidence_type: comparison
    chart_type: bar_grouped
    builder: builtin:bar_grouped
    data: d.csv
    caption: Synthetic figure A.
    outputs: [png, pdf]
"""
    fig_b = fig_a.replace("FigA", "FigB").replace("Figure A", "Figure B").replace("figure A", "figure B")
    spec_ab = _write_yaml(tmp_path / "ab.yaml", "figures:\n" + fig_a + fig_b)
    spec_a = _write_yaml(tmp_path / "a.yaml", "figures:\n" + fig_a)
    out = tmp_path / "lifecycle"

    # [A, B] -> [A] -> [A, B]
    build_from_spec(spec_ab, out)
    assert (out / "FigB.png").is_file()
    build_from_spec(spec_a, out)
    assert not (out / "FigB.png").exists()
    assert [r["fig_id"] for r in read_registry(out / "figure_registry.csv")] == ["FigA"]
    build_from_spec(spec_ab, out)
    assert (out / "FigB.png").is_file()
    assert [r["fig_id"] for r in read_registry(out / "figure_registry.csv")] == ["FigA", "FigB"]

    # Tampered FigB must NOT be deleted when switching to [A]
    (out / "FigB.png").write_bytes(b"user-edited")
    with pytest.raises(SpecError, match="locally modified/tampered"):
        build_from_spec(spec_a, out)
    assert (out / "FigB.png").read_bytes() == b"user-edited"


# ---------------------------------------------------------------------------
# P1-06, P1-07, P1-08, P2-05
# ---------------------------------------------------------------------------
def test_p1_06_vector_heatmap_and_unified_grayscale(tmp_path: Path):
    with use_style(theme="nature") as st:
        fig, ax = new_figure(110, 76)
        annotated_heatmap(ax, [[1.0, 0.2], [0.2, 1.0]], ["A", "B"], ["A", "B"], colorbar=True)
        outs = save_figure(fig, tmp_path / "vec_hm", formats=("pdf", "png", "svg"), style=st, strict_glyphs=False)
    pdf_p, png_p, svg_p = outs
    assert classify_figure_content(pdf_p) == "vector"
    assert classify_figure_content(svg_p) == "vector"
    png_checks = check_figure(png_p)
    gray_c = [c for c in png_checks if c.rule == "figure.png.grayscale_contrast"]
    assert len(gray_c) == 1 and "does not verify per-series separability" in gray_c[0].detail


def test_p1_07_constant_regression_no_nan_no_warning():
    with use_style(theme="nature"):
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            fig, ax = new_figure(110, 70)
            scatter_regression_plot(ax, [1.0, 2.0, 3.0], [2.0, 2.0, 2.0], regression=True, show_stats=True)
            txt = " ".join(t.get_text() for t in ax.texts)
            assert "N/A (constant y)" in txt
            assert "nan" not in txt.lower()
            assert "1.00" not in txt
            plt.close(fig)

            fig2, ax2 = new_figure(110, 70)
            scatter_regression_plot(ax2, [2.0, 2.0, 2.0], [1.0, 2.0, 3.0], regression=True, show_stats=True)
            txt2 = " ".join(t.get_text() for t in ax2.texts)
            assert "constant x" in txt2
            plt.close(fig2)
        div_warns = [w for w in caught if "divide" in str(w.message).lower() or "invalid value" in str(w.message).lower()]
        assert not div_warns


def test_p1_08_hyphenated_ref_and_docx_scope(tmp_path: Path):
    sample = "As shown in Fig-\nure 2, accuracy rises.\nFigure 2. Caption text for figure two.\n"
    caps = parse_captions(sample)
    refs = body_references(sample, caps)
    assert any(r.kind == "figure" and r.number == "2" for r in refs)
    assert len(parse_references("See Fig-\nure 2 and Table 3.")) == 2

    from docx import Document
    doc = Document()
    doc.add_paragraph("In Figure 1, accuracy reaches 42%.")
    p = doc.add_paragraph("Figure 1. Long synthetic caption claiming 99% accuracy across all benchmarks in this synthetic DOCX test.")
    p.style = "Caption"
    docx_p = tmp_path / "conflict.docx"
    doc.save(docx_p)
    checks = check_paper(docx_path=docx_p)
    scope_c = [c for c in checks if c.rule == "paper.docx.scope"]
    assert len(scope_c) == 1 and "does not verify numeric agreement" in scope_c[0].detail


def test_p2_05_multi_line_plot_type_hints():
    hints = typing.get_type_hints(multi_line_plot)
    assert "series" in hints
