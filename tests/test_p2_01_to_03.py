"""Regression tests for P2-01 through P2-03."""
from __future__ import annotations

import csv
from pathlib import Path
import xml.etree.ElementTree as ET

import matplotlib.pyplot as plt
import numpy as np

from paper_figures.builder import build_from_spec
from paper_figures.cli import main as cli_main
from paper_figures.layout import ci_note, flatten_axes, grid, n_label
from paper_figures.registry import FIELDS, read_registry
from paper_figures.style import WIDTH_FULL_MM, new_figure, use_style

from conftest import boxes_overlap


# ---------------------------------------------------------------------------
# P2-01: grid() squeeze semantics + flatten_axes + non-overlapping corner notes
# ---------------------------------------------------------------------------

def test_p2_01_grid_flatten_and_non_overlapping_corner_notes():
    with use_style():
        fig1, ax1 = grid(1, 1)
        assert not isinstance(ax1, np.ndarray)
        assert len(flatten_axes(ax1)) == 1
        plt.close(fig1)

        fig2, ax2 = grid(1, 2)
        assert isinstance(ax2, np.ndarray) and ax2.shape == (2,)
        assert len(flatten_axes(ax2)) == 2
        plt.close(fig2)

        fig3, ax3 = grid(2, 2, squeeze=False)
        assert isinstance(ax3, np.ndarray) and ax3.shape == (2, 2)
        assert len(flatten_axes(ax3)) == 4
        plt.close(fig3)

        # n_label + ci_note in the SAME corner must NOT overlap!
        fig, ax = new_figure(WIDTH_FULL_MM, 55)
        ax.plot([0, 1], [0, 1])
        t1 = n_label(ax, 200, unit=" trials", loc="lower right")
        t2 = ci_note(ax, "95% CI", loc="lower right")
        fig.canvas.draw()
        renderer = fig.canvas.get_renderer()
        b1 = t1.get_window_extent(renderer)
        b2 = t2.get_window_extent(renderer)
        assert not boxes_overlap(b1, b2)
        plt.close(fig)


# ---------------------------------------------------------------------------
# P2-02: Template header matches registry FIELDS & single blank template
# ---------------------------------------------------------------------------

def test_p2_02_registry_template_matches_schema(repo_root: Path):
    tpl_csv = repo_root / "docs" / "templates" / "figure_registry.csv"
    with tpl_csv.open(encoding="utf-8", newline="") as f:
        reader = list(csv.reader(f))
    assert len(reader) == 1, "template CSV must be blank header only (no old project rows)"
    assert reader[0] == FIELDS

    captions_doc = (repo_root / "docs" / "CAPTIONS.md").read_text(encoding="utf-8")
    assert "7 Categories" in captions_doc
    for i in range(1, 8):
        assert f"## {i}." in captions_doc

    mapping_doc = repo_root / "docs" / "SPEC_MAPPING_3_1.md"
    assert mapping_doc.exists()
    row_lines = [ln for ln in mapping_doc.read_text(encoding="utf-8").splitlines() if ln.startswith("| ") and ln[2:3].isdigit()]
    assert len(row_lines) == 19


# ---------------------------------------------------------------------------
# P2-03: Cross-run scientific reproducibility & provenance + tamper detection
# ---------------------------------------------------------------------------

def test_p2_03_cross_run_reproducibility_and_provenance(demo_spec: Path, tmp_path: Path):
    out1 = tmp_path / "run1"
    out2 = tmp_path / "run2"

    rows1, reg1 = build_from_spec(demo_spec, out1, svg=True)
    rows2, reg2 = build_from_spec(demo_spec, out2, svg=True)

    # Same input SHA-256, same PNG pixels/hash, provenance recorded
    assert rows1[0]["input_sha256"] == rows2[0]["input_sha256"]
    assert rows1[0]["sha256_png"] == rows2[0]["sha256_png"]
    assert "mpl=" in rows1[0]["provenance"] and "py=" in rows1[0]["provenance"]

    # Both SVGs parse cleanly and contain exact same rendered score text
    t1 = "".join(ET.parse(out1 / "Figure_Demo.svg").getroot().itertext())
    t2 = "".join(ET.parse(out2 / "Figure_Demo.svg").getroot().itertext())
    for expected in ("64.20%", "58.50%", "54.10%", "baseline = 50%"):
        assert expected in t1 and expected in t2

    # Replacing an artifact fails registry check
    (out1 / "Figure_Demo.png").write_bytes(b"tampered")
    assert cli_main(["check", "--registry", str(reg1)]) == 1


def test_p2_03_profile_override_distinguishes_widths_and_no_abs_path(tmp_path: Path):
    fake_user_dir = tmp_path / "fake_user_隐私目录"
    fake_user_dir.mkdir()
    prof = fake_user_dir / "journal.yaml"
    prof.write_text("figures:\n  width_full_mm: 180\n  base_size: 9\n", encoding="utf-8")
    csv_p = tmp_path / "d.csv"
    csv_p.write_text("label,estimate,low,high\nA,60,55,65\nB,70,66,74\n", encoding="utf-8")
    spec_p = tmp_path / "f.yaml"
    spec_p.write_text(
        """figures:
  - id: OverrideFig
    claim: Width override traceability.
    evidence_type: comparison
    chart_type: interval
    builder: builtin:interval
    data: d.csv
    outputs: [pdf, png]
    status: final
    section: "1"
    first_reference: "Sec 1"
    caption: Profile 180 mm overridden to 90 mm.
    params:
      width_mm: 90
""",
        encoding="utf-8",
    )
    rows, _ = build_from_spec(spec_p, tmp_path / "out", profile=prof)
    r = rows[0]
    assert r["profile_width_mm"] == "180.00"
    assert r["effective_width_mm"] == "90.00"
    assert r["profile_name"] == "journal"
    assert len(r["profile_sha256"]) == 64
    assert str(fake_user_dir) not in r["provenance"]
    assert "fake_user_" not in r["provenance"]
    assert r["spec_sha256"] and r["builder_digest"] and r["effective_params"]
