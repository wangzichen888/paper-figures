"""Regression tests for P0-01 through P0-05."""
from __future__ import annotations

import json
import os
from pathlib import Path
import xml.etree.ElementTree as ET

import matplotlib.pyplot as plt
import numpy as np
import pytest

from paper_figures.builder import build_from_spec
from paper_figures.cli import main as cli_main
from paper_figures.recipes import interval_plot, line_with_band
from paper_figures.registry import read_registry, sha256_file
from paper_figures.spec import SpecError, from_dict, load_specs
from paper_figures.style import WIDTH_FULL_MM, apply_style, new_figure, save_figure, threshold, use_style

from conftest import boxes_overlap


# ---------------------------------------------------------------------------
# P0-01: Horizontal interval plot vertical baseline & non-overlapping labels
# ---------------------------------------------------------------------------

def test_p0_01_interval_baseline_vertical_and_no_overlap(tmp_path: Path):
    # Purely synthetic public regression dataset (no private baseline arrays)
    labels = ["Alpha", "Beta", "Gamma"]
    est = [62.5, 68.0, 59.2]
    lo = [58.0, 64.5, 54.8]
    hi = [67.0, 71.5, 63.6]

    with use_style(lang="en") as style:
        fig, ax = new_figure(WIDTH_FULL_MM, 58)
        interval_plot(ax, labels, est, lo, hi, baseline=50.0, xlabel="Score (%)")
        fig.subplots_adjust(left=0.22, right=0.95, top=0.86, bottom=0.20)
        fig.canvas.draw()
        renderer = fig.canvas.get_renderer()

        # Verify vertical baseline at x=50 and y-axis NOT expanded to 50
        vlines = [ln for ln in ax.lines if np.allclose(ln.get_xdata(), [50.0, 50.0])]
        assert len(vlines) == 1, "baseline must be drawn vertically at x=50"
        ymin, ymax = ax.get_ylim()
        assert -1.0 <= ymin <= 0.0 and ymax <= 3.5, f"y-axis unexpectedly expanded: {(ymin, ymax)}"
        assert all(l > 50.0 for l in lo)

        # Verify tick labels do not overlap each other
        tick_boxes = [t.get_window_extent(renderer) for t in ax.get_yticklabels() if t.get_text()]
        assert len(tick_boxes) == 3
        for i in range(len(tick_boxes)):
            for j in range(i + 1, len(tick_boxes)):
                assert not boxes_overlap(tick_boxes[i], tick_boxes[j])

        # Verify direct value annotations do not overlap each other or exit canvas
        fig_box = fig.bbox
        ann_boxes = [
            child.get_window_extent(renderer)
            for child in ax.texts
            if child.get_text().strip() and not child.get_text().startswith("baseline")
        ]
        assert len(ann_boxes) == 3
        for i, box in enumerate(ann_boxes):
            assert box.x0 >= fig_box.x0 and box.x1 <= fig_box.x1
            for j in range(i + 1, len(ann_boxes)):
                assert not boxes_overlap(box, ann_boxes[j])

        outs = save_figure(fig, tmp_path / "p0_01", formats=("pdf", "png", "svg"), style=style)
        svg_root = ET.parse(tmp_path / "p0_01.svg").getroot()
        assert svg_root.tag.endswith("svg")
        assert len(outs) == 3


def test_p0_01_baseline_zero_none_and_trend_horizontal_threshold():
    with use_style():
        for bl in (0.0, None):
            fig, ax = new_figure(WIDTH_FULL_MM, 50)
            interval_plot(ax, ["A", "B"], [2.0, 4.0], [1.0, 3.0], [3.0, 5.0], baseline=bl)
            assert ax.get_ylim()[1] <= 2.5
            plt.close(fig)

        # Trend horizontal threshold remains horizontal
        fig, ax = new_figure(WIDTH_FULL_MM, 50)
        line_with_band(ax, [1, 2, 3], [0.4, 0.6, 0.8], [0.3, 0.5, 0.7], [0.5, 0.7, 0.9])
        threshold(ax, 0.5, label="0.5", orientation="h")
        hlines = [
            ln for ln in ax.lines
            if len(ln.get_ydata()) == 2 and np.allclose(ln.get_ydata(), [0.5, 0.5])
        ]
        assert len(hlines) == 1
        plt.close(fig)


# ---------------------------------------------------------------------------
# P0-02: Manifest actually reads declared data, fails on missing CSV, allows flow without data
# ---------------------------------------------------------------------------

def test_p0_02_data_change_changes_output_and_missing_fails(tmp_path: Path, monkeypatch):
    spec_dir = tmp_path / "proj"
    data_dir = spec_dir / "data"
    data_dir.mkdir(parents=True)
    csv_a = data_dir / "a.csv"
    csv_b = data_dir / "b.csv"
    csv_a.write_text("label,estimate,low,high\nM1,60.0,55.0,65.0\nM2,70.0,66.0,74.0\n", encoding="utf-8")
    csv_b.write_text("label,estimate,low,high\nM1,60.0,55.0,65.0\nM2,82.5,79.0,86.0\n", encoding="utf-8")

    spec_file = spec_dir / "figures.yaml"

    def write_spec(data_rel: str) -> None:
        spec_file.write_text(
            f"""figures:
  - id: Fig_A
    claim: M2 exceeds M1.
    evidence_type: comparison
    chart_type: interval
    builder: builtin:interval
    data: {data_rel}
    caption: Synthetic comparison from {data_rel}.
    params:
      baseline: 50.0
      sort_by: none
""",
            encoding="utf-8",
        )

    out_a = tmp_path / "out_a"
    out_b = tmp_path / "out_b"
    other_cwd = tmp_path / "unrelated_cwd"
    other_cwd.mkdir()
    monkeypatch.chdir(other_cwd)

    write_spec("data/a.csv")
    rows_a, reg_a = build_from_spec(spec_file, out_a, svg=True)
    assert rows_a[0]["input_sha256"] == sha256_file(csv_a)
    svg_a = (out_a / "Fig_A.svg").read_text(encoding="utf-8")
    assert "70.00" in svg_a

    write_spec("data/b.csv")
    rows_b, reg_b = build_from_spec(spec_file, out_b, svg=True)
    assert rows_b[0]["input_sha256"] == sha256_file(csv_b)
    assert rows_b[0]["input_sha256"] != rows_a[0]["input_sha256"]
    svg_b = (out_b / "Fig_A.svg").read_text(encoding="utf-8")
    assert "82.50" in svg_b and "70.00" not in svg_b

    # Put a decoy missing.csv in CWD — must STILL fail because data resolves strictly to spec_dir!
    (other_cwd / "missing.csv").write_text("label,estimate,low,high\nX,1,0,2\n", encoding="utf-8")
    write_spec("missing.csv")
    prev_hash = sha256_file(out_a / "Fig_A.pdf")
    prev_reg = reg_a.read_text(encoding="utf-8")
    with pytest.raises(SpecError, match="Fig_A.*data"):
        build_from_spec(spec_file, out_a)
    assert sha256_file(out_a / "Fig_A.pdf") == prev_hash
    assert reg_a.read_text(encoding="utf-8") == prev_reg

    # Workflow figure with data_mode: none succeeds without CSV
    flow_spec = spec_dir / "flow.yaml"
    flow_spec.write_text(
        """figures:
  - id: Fig_Flow
    claim: Three-stage workflow.
    evidence_type: workflow
    chart_type: flow
    builder: builtin:flow
    data_mode: none
    caption: End-to-end pipeline overview.
""",
        encoding="utf-8",
    )
    rows_f, _ = build_from_spec(flow_spec, tmp_path / "out_flow")
    assert len(rows_f) == 1 and rows_f[0]["data_mode"] == "none"


# ---------------------------------------------------------------------------
# P0-03: No CWD fallback, static check never imports scripts, strict external auth
# ---------------------------------------------------------------------------

def test_p0_03_no_cwd_fallback_and_no_exec_on_check(tmp_path: Path, monkeypatch):
    spec_dir = tmp_path / "conf"
    cwd_dir = tmp_path / "cwd"
    spec_dir.mkdir()
    cwd_dir.mkdir()
    marker_cwd = tmp_path / "cwd_executed.txt"
    marker_spec = tmp_path / "spec_executed.txt"

    (cwd_dir / "custom.py").write_text(
        f"from pathlib import Path\nPath({str(marker_cwd)!r}).write_text('CWD')\n",
        encoding="utf-8",
    )
    spec_file = spec_dir / "figures.yaml"
    spec_file.write_text(
        """figures:
  - id: Fig_Ext
    claim: Custom script test.
    evidence_type: workflow
    chart_type: flow
    builder: script:custom.py
    data_mode: none
    caption: Custom builder test caption.
""",
        encoding="utf-8",
    )

    monkeypatch.chdir(cwd_dir)

    # 1. Static check NEVER executes scripts
    rc = cli_main(["check", "--spec", str(spec_file), "--json"])
    assert rc == 0
    assert not marker_cwd.exists() and not marker_spec.exists()

    # 2. Unauthorized build fails without executing anything
    with pytest.raises(SpecError, match="disabled by default"):
        build_from_spec(spec_file, tmp_path / "out")
    assert not marker_cwd.exists() and not marker_spec.exists()

    # 3. Even when authorized, missing spec_dir/custom.py must NOT fall back to CWD!
    with pytest.raises(SpecError, match="no CWD fallback"):
        build_from_spec(spec_file, tmp_path / "out", allow_external_scripts=True, trusted_root=tmp_path)
    assert not marker_cwd.exists()

    # 4. Path traversal & non-.py rejected
    bad_spec = spec_dir / "bad.yaml"
    bad_spec.write_text(
        """figures:
  - id: Fig_Bad
    claim: Traversal test.
    evidence_type: workflow
    chart_type: flow
    builder: script:../cwd/custom.py
    data_mode: none
    caption: Bad path test.
""",
        encoding="utf-8",
    )
    with pytest.raises(SpecError, match=r"\.\."):
        build_from_spec(bad_spec, tmp_path / "out", allow_external_scripts=True, trusted_root=tmp_path)
    assert not marker_cwd.exists()

    # 5. Authorized script inside spec_dir executes ONLY spec_dir version
    (spec_dir / "custom.py").write_text(
        f"from pathlib import Path\n"
        f"from paper_figures.style import new_figure\n"
        f"Path({str(marker_spec)!r}).write_text('SPEC')\n"
        f"def build(spec, data_path=None):\n"
        f"    fig, ax = new_figure(80, 50)\n"
        f"    ax.plot([0, 1], [0, 1])\n"
        f"    return fig\n",
        encoding="utf-8",
    )
    rows, _ = build_from_spec(
        spec_file, tmp_path / "out_ok", allow_external_scripts=True, trusted_root=spec_dir
    )
    assert len(rows) == 1
    assert marker_spec.exists() and not marker_cwd.exists()


# ---------------------------------------------------------------------------
# P0-04: Dotted IDs don't overwrite, unsafe IDs rejected, atomic rollback on failure
# ---------------------------------------------------------------------------

def test_p0_04_dotted_ids_safe_validation_and_atomic_rollback(tmp_path: Path):
    spec_file = tmp_path / "figures.yaml"
    spec_file.write_text(
        """figures:
  - id: Fig.1
    claim: First workflow.
    evidence_type: workflow
    chart_type: flow
    builder: builtin:flow
    data_mode: none
    outputs: [pdf, png, svg]
    caption: First dotted id figure.
  - id: Fig.2
    claim: Second workflow.
    evidence_type: workflow
    chart_type: flow
    builder: builtin:flow
    data_mode: none
    outputs: [pdf, png, svg]
    caption: Second dotted id figure.
""",
        encoding="utf-8",
    )
    out = tmp_path / "out"
    rows, reg_path = build_from_spec(spec_file, out)
    assert len(rows) == 2
    expected_files = {
        "Fig.1.pdf", "Fig.1.png", "Fig.1.svg",
        "Fig.2.pdf", "Fig.2.png", "Fig.2.svg",
    }
    actual_files = {p.name for p in out.iterdir() if p.name != "figure_registry.csv"}
    assert actual_files == expected_files
    assert rows[0]["output_pdf"] == "Fig.1.pdf"
    assert rows[1]["output_pdf"] == "Fig.2.pdf"

    # Reject unsafe IDs (including trailing/leading spaces!) and case-insensitive collisions before writing anything
    for bad_id in ("../outside", "sub/fig", "a\\b", "C:fig", "CON", "aux.1", "Fig.", "ABC ", " Fig", "figure_registry"):
        with pytest.raises(SpecError):
            from_dict({
                "id": bad_id, "claim": "c", "evidence_type": "workflow",
                "chart_type": "flow", "builder": "builtin:flow", "caption": "cap",
            })

    case_spec = tmp_path / "case.yaml"
    case_spec.write_text(
        """figures:
  - id: FigA
    claim: A
    evidence_type: workflow
    chart_type: flow
    builder: builtin:flow
    caption: A
  - id: figa
    claim: B
    evidence_type: workflow
    chart_type: flow
    builder: builtin:flow
    caption: B
""",
        encoding="utf-8",
    )
    with pytest.raises(SpecError, match="case-insensitive"):
        load_specs(case_spec)

    # Atomic rollback: figure #2 fails -> figure #1 old file & registry untouched
    prev_pdf_bytes = (out / "Fig.1.pdf").read_bytes()
    prev_reg_text = reg_path.read_text(encoding="utf-8")
    fail_script = tmp_path / "boom.py"
    fail_script.write_text("def build(spec, data_path=None):\n    raise RuntimeError('boom')\n", encoding="utf-8")
    rollback_spec = tmp_path / "rollback.yaml"
    rollback_spec.write_text(
        """figures:
  - id: Fig.1
    claim: Updated first workflow.
    evidence_type: workflow
    chart_type: flow
    builder: builtin:flow
    data_mode: none
    caption: Updated first figure.
  - id: Fig.2
    claim: Failing second figure.
    evidence_type: workflow
    chart_type: flow
    builder: script:boom.py
    data_mode: none
    caption: Should fail mid-batch.
""",
        encoding="utf-8",
    )
    with pytest.raises(RuntimeError, match="boom"):
        build_from_spec(
            rollback_spec, out, allow_external_scripts=True, trusted_root=tmp_path
        )
    assert (out / "Fig.1.pdf").read_bytes() == prev_pdf_bytes
    assert reg_path.read_text(encoding="utf-8") == prev_reg_text


def test_p0_04_unmanaged_files_and_tampered_stale_refused(tmp_path: Path):
    csv_p = tmp_path / "d.csv"
    csv_p.write_text("label,estimate,low,high\nA,60,55,65\nB,70,66,74\n", encoding="utf-8")
    spec_png = tmp_path / "png_only.yaml"
    spec_png.write_text(
        """figures:
  - id: Demo
    claim: Ownership test.
    evidence_type: comparison
    chart_type: interval
    builder: builtin:interval
    data: d.csv
    outputs: [png]
    caption: Synthetic ownership check.
    status: final
    section: "1"
    first_reference: "Sec 1"
""",
        encoding="utf-8",
    )
    unmanaged = tmp_path / "unmanaged"
    unmanaged.mkdir()
    fixtures = [unmanaged / f"Demo.{ext}" for ext in ("pdf", "png", "svg")]
    for f in fixtures:
        f.write_bytes(b"private fixture")
    before = {f.name: f.read_bytes() for f in fixtures}

    with pytest.raises(SpecError, match="unmanaged"):
        build_from_spec(spec_png, unmanaged)
    assert {f.name: f.read_bytes() for f in fixtures} == before
    assert not (unmanaged / "figure_registry.csv").exists()

    # Non-project CSV at registry path must be refused
    foreign = tmp_path / "foreign"
    foreign.mkdir()
    (foreign / "figure_registry.csv").write_text("col_a,col_b\n1,2\n", encoding="utf-8")
    with pytest.raises(SpecError, match="not a valid paper-figures registry"):
        build_from_spec(spec_png, foreign)

    # Managed 3-format build: tampering stale SVG refuses removal; unmodified stale SVG removes cleanly
    spec_all = tmp_path / "all.yaml"
    spec_all.write_text(spec_png.read_text(encoding="utf-8").replace("[png]", "[pdf, png, svg]"), encoding="utf-8")
    managed = tmp_path / "managed"
    build_from_spec(spec_all, managed)
    orig_svg = (managed / "Demo.svg").read_bytes()
    (managed / "Demo.svg").write_bytes(b"hand-edited svg")
    with pytest.raises(SpecError, match="modified/tampered"):
        build_from_spec(spec_png, managed)
    assert (managed / "Demo.svg").read_bytes() == b"hand-edited svg"
    # Restore unmodified managed SVG -> stale removal succeeds
    (managed / "Demo.svg").write_bytes(orig_svg)
    build_from_spec(spec_png, managed)
    assert not (managed / "Demo.svg").exists()
    assert not (managed / "Demo.pdf").exists()
    assert (managed / "Demo.png").exists()


# ---------------------------------------------------------------------------
# P0-05: apply_style argument validation & bundled demo works from arbitrary CWD
# ---------------------------------------------------------------------------

def test_p0_05_apply_style_rejects_numeric_font_and_demo_runs_anywhere(
    demo_spec: Path, tmp_path: Path, monkeypatch
):
    with pytest.raises(ValueError, match="font family name"):
        apply_style(WIDTH_FULL_MM, 70)  # type: ignore[arg-type]

    spaced_cwd = tmp_path / "中文 目录 test"
    spaced_cwd.mkdir()
    monkeypatch.chdir(spaced_cwd)

    out_dir = spaced_cwd / "demo_out"
    assert cli_main(["check", "--spec", str(demo_spec), "--strict"]) == 0
    assert cli_main(["build", "--spec", str(demo_spec), "--out", str(out_dir), "--svg"]) == 0
    assert cli_main([
        "check",
        "--registry", str(out_dir / "figure_registry.csv"),
        "--figure", str(out_dir / "Figure_Demo.pdf"),
        "--figure", str(out_dir / "Figure_Demo.png"),
        "--figure", str(out_dir / "Figure_Demo.svg"),
        "--strict",
    ]) == 0
