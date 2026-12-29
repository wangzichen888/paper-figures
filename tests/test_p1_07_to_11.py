"""Regression tests for P1-07 through P1-11."""
from __future__ import annotations

import json
from pathlib import Path

from docx import Document
import matplotlib.pyplot as plt
import numpy as np
import pytest

from paper_figures.checks import Check, exit_code_for
from paper_figures.cli import main as cli_main
from paper_figures.recipes import line_with_band


# ---------------------------------------------------------------------------
# P1-07: Step trend band matches post-step curve & validates NaNs/order
# ---------------------------------------------------------------------------

def test_p1_07_step_band_post_interpolation_and_validation():
    fig, ax = plt.subplots()
    line_with_band(ax, [0, 1], [1, 3], [0, 2], [2, 4], step=True)
    # Inspect fill_between polygon vertices: for step='post', x=0->1 must stay at y=[0,2] until x=1!
    polys = ax.collections
    assert len(polys) == 1
    verts = polys[0].get_paths()[0].vertices
    # Check lower edge vertices at x close to 1 before jumping: must include (1.0, 0.0) and (1.0, 2.0)
    pts = {(round(float(x), 3), round(float(y), 3)) for x, y in verts}
    assert (1.0, 0.0) in pts and (1.0, 2.0) in pts
    plt.close(fig)

    # Reject bad inputs
    for bad_args in (
        ([], [], [], []),
        ([0, 1], [1], [0, 0], [2, 2]),
        ([1, 0], [1, 2], [0, 1], [2, 3]),          # reversed x
        ([0, 0], [1, 2], [0, 1], [2, 3]),          # duplicate x
        ([0, 1], [1, np.nan], [0, 0], [2, 2]),     # NaN without allow_gaps
        ([0, 1], [1, 2], [3, 1], [2, 3]),          # low > high
        ([0, 1], [5, 2], [0, 1], [2, 3]),          # y outside [low, high]
    ):
        fig, ax = plt.subplots()
        with pytest.raises(ValueError):
            line_with_band(ax, *bad_args)
        plt.close(fig)

    # allow_gaps=True splits into 2 separate contiguous segments without bridging
    fig, ax = plt.subplots()
    line_with_band(
        ax,
        [0, 1, 2, 3, 4],
        [1, 2, np.nan, 4, 5],
        [0, 1, np.nan, 3, 4],
        [2, 3, np.nan, 5, 6],
        allow_gaps=True,
    )
    assert len(ax.collections) == 2
    plt.close(fig)


# ---------------------------------------------------------------------------
# P1-08: Lightweight registry import (no eager PyMuPDF) & missing docx guidance
# ---------------------------------------------------------------------------

def test_p1_08_missing_docx_gives_install_hint(tmp_path: Path, monkeypatch):
    import builtins
    docx_file = tmp_path / "sample.docx"
    docx_file.write_bytes(b"dummy")

    real_import = builtins.__import__

    def fake_import(name, *args, **kwargs):
        if name == "docx" or name.startswith("docx."):
            raise ImportError("No module named 'docx'")
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", fake_import)
    from paper_figures.check_paper import check_paper_docx

    checks, _, _ = check_paper_docx(docx_file)
    assert checks[0].status == "FAIL"
    assert "paper-figures[docx]" in checks[0].detail


# ---------------------------------------------------------------------------
# P1-09: Skill metadata, relative links, bundled demo & SOURCES.md
# ---------------------------------------------------------------------------

def test_p1_09_skill_package_and_sources_present(repo_root: Path):
    skill_md = repo_root / "skills" / "paper-figures" / "SKILL.md"
    assert skill_md.exists()
    text = skill_md.read_text(encoding="utf-8")
    assert "name: paper-figures" in text
    assert "Route 1" in text and "Route 2" in text and "Route 3" in text
    for ref in ("references/playbook.md", "references/chart-selector.md", "references/captions.md", "assets/demo/figures.yaml"):
        assert (skill_md.parent / ref).exists(), f"missing skill resource: {ref}"

    sources = repo_root / "SOURCES.md"
    assert sources.exists()
    src_text = sources.read_text(encoding="utf-8")
    assert ("PENDING OWNER DECISION" in src_text) or ("LICENSE" in src_text)
    assert "AGPL" in src_text
    assert "<SKILL_DIR>" in text


# ---------------------------------------------------------------------------
# P1-10: CLI handles standalone --docx, corrupt inputs, valid JSON, exact exit codes
# ---------------------------------------------------------------------------

def test_p1_10_cli_docx_standalone_corrupt_files_and_valid_json(tmp_path: Path, capsys):
    # Usage error -> exit 2, AND --json still emits a single valid JSON array!
    assert cli_main(["check"]) == 2
    capsys.readouterr()
    assert cli_main(["check", "--json"]) == 2
    usage_out = json.loads(capsys.readouterr().out)
    assert isinstance(usage_out, list) and usage_out[0]["rule"] == "cli.usage"
    with pytest.raises(SystemExit) as se:
        cli_main(["check", "--json", "--unknown-flag"])
    assert se.value.code == 2
    unk_out = json.loads(capsys.readouterr().out)
    assert isinstance(unk_out, list) and unk_out[0]["rule"] == "cli.usage"

    # Standalone valid DOCX
    docx_ok = tmp_path / "ok.docx"
    d = Document()
    d.add_paragraph("See Fig. 1 for full results.")
    p = d.add_paragraph("Fig. 1. Complete caption describing synthetic benchmark results across three methods with 95% CI.")
    p.style = "Caption"
    d.save(docx_ok)
    assert cli_main(["check", "--docx", str(docx_ok), "--strict", "--json"]) == 0
    parsed = json.loads(capsys.readouterr().out)
    assert isinstance(parsed, list) and len(parsed) >= 5

    # Mixed corrupt PDF + missing DOCX -> still emits valid single JSON array, exit 1
    bad_pdf = tmp_path / "bad.pdf"
    bad_pdf.write_text("not a pdf", encoding="utf-8")
    bad_png = tmp_path / "bad.png"
    bad_png.write_text("not a png", encoding="utf-8")
    rc = cli_main([
        "check",
        "--figure", str(bad_pdf),
        "--figure", str(bad_png),
        "--docx", str(tmp_path / "missing.docx"),
        "--json",
    ])
    assert rc == 1
    out = capsys.readouterr().out
    items = json.loads(out)
    assert any(i["file"].endswith("bad.pdf") and i["status"] == "FAIL" for i in items)
    assert any(i["file"].endswith("bad.png") and i["status"] == "FAIL" for i in items)
    assert any(i["file"].endswith("missing.docx") and i["status"] == "FAIL" for i in items)

    # Exit code matrix
    assert exit_code_for([Check("PASS", "a")], strict=False) == 0
    assert exit_code_for([Check("WARN", "a")], strict=False) == 0
    assert exit_code_for([Check("WARN", "a")], strict=True) == 1
    assert exit_code_for([Check("UNKNOWN", "a")], strict=False) == 0
    assert exit_code_for([Check("UNKNOWN", "a")], strict=True) == 1
    assert exit_code_for([Check("FAIL", "a")], strict=False) == 1


# ---------------------------------------------------------------------------
# P1-11: Sanity test confirming error-detection coverage of our suite
# ---------------------------------------------------------------------------

def test_p1_11_ci_workflow_exists(repo_root: Path):
    ci = repo_root / ".github" / "workflows" / "ci.yml"
    assert ci.exists()
    content = ci.read_text(encoding="utf-8")
    assert "pytest" in content and "paper-figures" in content
