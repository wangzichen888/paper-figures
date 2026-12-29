"""Automated regression assertions for all 8 independent Codex Round 1 counterexamples."""
from __future__ import annotations

import contextlib
import hashlib
import io
import json
from pathlib import Path
from unittest.mock import patch

from docx import Document
import yaml

from paper_figures import builder
from paper_figures.builtins import build_matrix
from paper_figures.check_figure import check_figure
from paper_figures.check_paper import check_paper
from paper_figures.cli import main as cli_main
from paper_figures.spec import SpecError, load_specs


def _sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else "missing"


def _run_check(*args) -> tuple[int, str, list[dict]]:
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            rc = int(cli_main(["check", "--json", "--strict", *map(str, args)]))
        except SystemExit as exc:
            rc = int(exc.code)
    text = out.getvalue()
    parsed = json.loads(text)
    assert isinstance(parsed, list)
    return rc, text, parsed


def _write_manifest(root: Path, name: str, base: dict, **overrides) -> Path:
    p = root / f"{name}.yaml"
    p.write_text(yaml.safe_dump({"figures": [{**base, **overrides}]}), encoding="utf-8")
    return p


def test_repro_8_codex_counterexamples(tmp_path: Path):
    (tmp_path / "d.csv").write_text("label,estimate,low,high\nA,60,55,65\nB,70,66,74\n", encoding="utf-8")
    base = {
        "id": "Demo",
        "claim": "Test.",
        "evidence_type": "comparison",
        "chart_type": "interval",
        "builder": "builtin:interval",
        "data": "d.csv",
        "outputs": ["png"],
        "caption": "Synthetic.",
        "status": "final",
        "section": "1",
        "first_reference": "Section 1",
    }

    # 1. P0-04: unmanaged Demo.pdf/png/svg must all survive unchanged
    a = _write_manifest(tmp_path, "a", base)
    out = tmp_path / "unmanaged"
    out.mkdir()
    files = [out / f"Demo.{ext}" for ext in ("pdf", "png", "svg")]
    for f in files:
        f.write_bytes(b"private fixture")
    before = [_sha256(f) for f in files]
    try:
        builder.build_from_spec(a, out)
        raise AssertionError("expected SpecError for unmanaged existing files")
    except SpecError:
        pass
    assert [_sha256(f) for f in files] == before

    # 2. P0-07: simulated PermissionError in write_registry rolls back completely
    dst = tmp_path / "batch"
    _, reg = builder.build_from_spec(a, dst)
    snap = lambda: {p.name: _sha256(p) for p in dst.iterdir() if p.is_file()}
    old = snap()
    b = _write_manifest(tmp_path, "b", base, params={"xlabel": "New axis label"})
    with patch.object(builder, "write_registry", side_effect=PermissionError("simulated")):
        try:
            builder.build_from_spec(b, dst)
            raise AssertionError("expected PermissionError")
        except PermissionError:
            pass
    assert snap() == old
    rc_reg, _, checks_reg = _run_check("--registry", reg)
    assert rc_reg == 0 and all(c["status"] == "PASS" for c in checks_reg)

    # 3. P0-08: obs,B,A matrix preserves true diagonal (A->A=9, B->B=8)
    (tmp_path / "m.csv").write_text("obs,B,A\nA,1,9\nB,8,2\n", encoding="utf-8")
    m = _write_manifest(tmp_path, "m", base, data="m.csv", builder="builtin:matrix", chart_type="matrix")
    ax = build_matrix(load_specs(m)[0], tmp_path / "m.csv").axes[0]
    assert [x.get_text() for x in ax.get_xticklabels()] == ["A", "B"]
    assert ax.images[0].get_array().tolist() == [[9.0, 1.0], [2.0, 8.0]]

    # 4. P1-02: builtin:interval with data_mode: none fails strict check
    rc_102, _, c_102 = _run_check("--spec", _write_manifest(tmp_path, "empty", base, data="", data_mode="none"))
    assert rc_102 == 1 and any(c["status"] == "FAIL" for c in c_102)

    # 5. P1-04: standalone TABLE I + Normal body citing Fig. 9 must catch missing Fig. 9 caption
    doc = Document()
    doc.add_paragraph("See Table 1.")
    doc.add_paragraph("TABLE I", style="Caption")
    doc.add_paragraph("Normal body text and See Fig. 9. " + "A long ordinary sentence. " * 6)
    body_docx = tmp_path / "body.docx"
    doc.save(body_docx)
    rc_104, _, c_104 = _run_check("--docx", body_docx)
    assert rc_104 == 1
    assert any(
        c["rule"] == "paper.docx.referenced_without_caption"
        and c["status"] == "FAIL"
        and "Figure 9" in c["detail"]
        for c in c_104
    )

    # 6. P0-06: missing PDF + missing DOCX -> diff MUST be UNKNOWN (not PASS!)
    c_006 = {c.rule: c.status for c in check_paper(tmp_path / "none.pdf", tmp_path / "none.docx")}
    assert c_006["paper.pdf.missing"] == "FAIL"
    assert c_006["paper.docx.missing"] == "FAIL"
    assert c_006["paper.pdf_docx_diff"] == "UNKNOWN"

    # 7. P1-05: inherited font-size="8pt" with child transform="scale(0.2)" -> 1.6 pt WARN
    svg = tmp_path / "tiny.svg"
    svg.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" width="100mm" height="70mm">'
        '<g font-size="8pt"><text transform="scale(0.2)">abc</text></g></svg>',
        encoding="utf-8",
    )
    font_checks = [c for c in check_figure(svg) if "font" in c.rule]
    assert font_checks and font_checks[0].status == "WARN" and "1.6 pt" in font_checks[0].detail

    # 8. P1-10: `check --json` with no targets exits 2 AND emits parseable JSON array
    rc_110, raw_110, c_110 = _run_check()
    assert rc_110 == 2 and len(raw_110) > 0 and c_110[0]["rule"] == "cli.usage"
