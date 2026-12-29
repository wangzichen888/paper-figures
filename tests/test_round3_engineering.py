"""Round 3 engineering regression tests (P0-04, P0-06, P0-07, P0-09, P1-04, P1-05, P2-03)."""
from __future__ import annotations

import hashlib
import os
from pathlib import Path
from unittest.mock import patch
import zipfile

from docx import Document
from PIL import Image, PngImagePlugin
import pymupdf
import pytest
import yaml

from paper_figures import builder, registry
from paper_figures.check_figure import check_figure
from paper_figures.check_paper import check_paper, check_paper_docx


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _make_png_spec(root: Path, name: str = "spec", xlabel: str = "Score") -> Path:
    csv_p = root / "d.csv"
    if not csv_p.exists():
        csv_p.write_text("label,estimate,low,high\nA,60,55,65\nB,70,66,74\n", encoding="utf-8")
    sp = root / f"{name}.yaml"
    sp.write_text(
        yaml.safe_dump({"figures": [{
            "id": "Demo", "claim": "Test.", "evidence_type": "comparison", "chart_type": "interval",
            "builder": "builtin:interval", "data": "d.csv", "outputs": ["png"],
            "caption": "Synthetic.", "status": "final", "section": "1", "first_reference": "Sec 1",
            "params": {"xlabel": xlabel},
        }]}),
        encoding="utf-8",
    )
    return sp


def test_p0_04_predictable_tmp_files_preserved(tmp_path: Path):
    sp = _make_png_spec(tmp_path)
    out = tmp_path / "out"
    out.mkdir()

    # Default registry predictable temp file must survive untouched
    user_tmp_default = out / ".figure_registry.csv.tmp"
    user_tmp_default.write_bytes(b"KEEP_DEFAULT_TMP")
    h1 = _sha(user_tmp_default)
    builder.build_from_spec(sp, out)
    assert user_tmp_default.exists() and _sha(user_tmp_default) == h1

    # Custom registry predictable temp file must survive untouched
    custom_dir = tmp_path / "custom"
    custom_dir.mkdir()
    custom_reg = custom_dir / "records.csv"
    user_tmp_custom = custom_dir / ".records.csv.tmp"
    user_tmp_custom.write_bytes(b"KEEP_CUSTOM_TMP")
    h2 = _sha(user_tmp_custom)
    builder.build_from_spec(sp, custom_dir, registry_path=custom_reg)
    assert user_tmp_custom.exists() and _sha(user_tmp_custom) == h2
    assert custom_reg.exists()


def test_p0_07_real_write_final_replace_failure_and_double_fault(tmp_path: Path):
    sp1 = _make_png_spec(tmp_path, "s1", "Old")
    sp2 = _make_png_spec(tmp_path, "s2", "New")

    # 1. Existing batch: real write finishes, ONLY final os.replace(tmp -> reg) fails once!
    out = tmp_path / "batch"
    _, reg = builder.build_from_spec(sp1, out)
    snap_before = {p.name: _sha(p) for p in sorted(out.iterdir())}
    real_replace = os.replace
    hit = {"n": 0}

    def fail_final_reg(src, dst):
        if Path(dst).resolve() == reg.resolve() and hit["n"] == 0:
            hit["n"] += 1
            raise PermissionError("simulated final replace failure")
        return real_replace(src, dst)

    with patch("paper_figures.registry.os.replace", side_effect=fail_final_reg):
        with pytest.raises(PermissionError):
            builder.build_from_spec(sp2, out)

    snap_after = {p.name: _sha(p) for p in sorted(out.iterdir())}
    assert hit["n"] == 1
    assert snap_after == snap_before  # NO leftover random .tmp either!

    # 2. First build failure leaves ZERO half-batch, temp CSV, or staging directory
    fresh = tmp_path / "fresh"
    fresh.mkdir()
    unrelated = fresh / "keep.txt"
    unrelated.write_text("do not touch", encoding="utf-8")
    hit2 = {"n": 0}

    def fail_fresh_reg(src, dst):
        if Path(dst).name == "figure_registry.csv" and hit2["n"] == 0:
            hit2["n"] += 1
            raise PermissionError("simulated first-build final replace failure")
        return real_replace(src, dst)

    with patch("paper_figures.registry.os.replace", side_effect=fail_fresh_reg):
        with pytest.raises(PermissionError):
            builder.build_from_spec(sp1, fresh)
    assert sorted(p.name for p in fresh.iterdir()) == ["keep.txt"]

    # 3. Double fault (commit fails AND rollback fails) preserves durable backup & raises RuntimeError
    out_df = tmp_path / "double_fault"
    builder.build_from_spec(sp1, out_df)
    with patch.object(builder, "write_registry", side_effect=PermissionError("commit fail")):
        with patch.object(builder, "_restore_file_from_backup", side_effect=OSError("rollback disk error")):
            with pytest.raises(RuntimeError, match="rollback was incomplete"):
                builder.build_from_spec(sp2, out_df)
    backups = [p for p in out_df.iterdir() if p.name.startswith(".recovery-backup-")]
    assert len(backups) == 1 and any(backups[0].iterdir())


def test_p0_06_scanned_pdf_returns_unknown_diff(tmp_path: Path):
    # Rasterize "See Figure 9." into an image-only PDF with 0 extractable chars
    src = pymupdf.open()
    pg = src.new_page(width=595, height=842)
    pg.insert_text((72, 120), "See Figure 9.", fontname="helv", fontsize=24)
    scan_png = tmp_path / "scan.png"
    pg.get_pixmap(dpi=150).save(scan_png)
    src.close()

    scan_pdf = tmp_path / "scan.pdf"
    sp = pymupdf.open()
    spg = sp.new_page(width=595, height=842)
    spg.insert_image(spg.rect, filename=str(scan_png))
    sp.save(scan_pdf)
    sp.close()

    empty_docx = tmp_path / "empty.docx"
    d = Document()
    d.add_paragraph("Readable manuscript text containing zero figures or tables.")
    d.save(empty_docx)

    checks = check_paper(scan_pdf, empty_docx)
    by_rule = {c.rule: c for c in checks}
    assert by_rule["paper.pdf.unextractable_pages"].status == "UNKNOWN"
    assert by_rule["paper.pdf_docx_diff"].status == "UNKNOWN"
    assert "page 1" in by_rule["paper.pdf_docx_diff"].location

    # Truly blank PDF (0 chars, 0 images, 0 drawings) is NOT flagged as scanned
    blank_pdf = tmp_path / "blank.pdf"
    bp = pymupdf.open()
    bp.new_page(width=595, height=842)
    bp.save(blank_pdf)
    bp.close()
    blank_checks = {c.rule: c for c in check_paper(blank_pdf, empty_docx)}
    assert "paper.pdf.unextractable_pages" not in blank_checks
    assert blank_checks["paper.pdf_docx_diff"].status == "PASS"


def test_p1_04_ordinary_paragraphs_never_merged_into_table_caption(tmp_path: Path):
    s113 = "This ordinary paragraph discusses how the participants arrived and how our research team collected their answers."
    s154 = s113 + " " + "Longer. " * 5
    boundary = [s113 + " " + "x" * (n - 114) for n in (119, 120, 121)]
    assert (len(s113), len(s154)) == (113, 154)

    for idx, txt in enumerate([s113, s154, *boundary]):
        doc = Document()
        doc.add_paragraph("See Table 1.")
        doc.add_paragraph("TABLE I", style="Caption")
        doc.add_paragraph(txt)
        p = tmp_path / f"case_{idx}.docx"
        doc.save(p)
        chks, _, _ = check_paper_docx(p, min_caption_chars=80)
        clen = next(c for c in chks if c.rule == "paper.docx.caption_length")
        assert clen.status == "WARN" and "('Table 1', 7)" in clen.detail, f"len={len(txt)} merged! {clen}"


def test_p1_05_svg_css_class_and_unused_rules(tmp_path: Path):
    # Codex Section 4.2 exact counterexample: .t {font-size:8pt} inside scale(0.2) -> 1.6 pt WARN!
    tiny = tmp_path / "tiny.svg"
    tiny.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" width="100mm" height="70mm">'
        '<style>.t {font-size:8pt}</style>'
        '<g transform="scale(0.2)"><text class="t" x="30" y="50">abc</text></g>'
        '</svg>',
        encoding="utf-8",
    )
    c_tiny = next(c for c in check_figure(tiny) if c.rule == "figure.svg.min_font")
    assert c_tiny.status == "WARN" and "1.6 pt" in c_tiny.detail

    # Positive control: scale(1) -> 8.0 pt PASS
    ok_svg = tmp_path / "ok.svg"
    ok_svg.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" width="100mm" height="70mm">'
        '<style>.t {font-size:8pt} .unused {font-size:1pt}</style>'
        '<g transform="scale(1)"><text class="t" x="30" y="50">abc</text></g>'
        '</svg>',
        encoding="utf-8",
    )
    c_ok = next(c for c in check_figure(ok_svg) if c.rule == "figure.svg.min_font")
    assert c_ok.status == "PASS" and "8.0 pt" in c_ok.detail


def test_p0_09_privacy_scanner_catches_all_vectors(tmp_path: Path, repo_root: Path):
    import importlib.util
    scanner_p = repo_root / "tools" / "privacy_scan.py"
    if not scanner_p.exists():
        pytest.skip("tools/privacy_scan.py not present in this checkout")
    spec = importlib.util.spec_from_file_location("pf_privacy_scan", scanner_p)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    fake = "C:" + "\\Users\\" + "FakePerson\\demo"
    # 1. TXT
    assert mod.scan_bytes("t", fake.encode("utf-8"), "note.txt")
    # 2. PNG raw Author metadata
    im = Image.new("RGB", (8, 8), (255, 255, 255))
    info = PngImagePlugin.PngInfo()
    info.add_text("Author", fake)
    png_p = tmp_path / "a.png"
    im.save(png_p, pnginfo=info)
    hits_png = mod.scan_bytes("t", png_p.read_bytes(), "a.png")
    assert hits_png and any(h["field"] == "png.meta.Author" for h in hits_png)
    # 3. Extensionless METADATA
    hits_meta = mod.scan_bytes("t", f"Author: {fake}\n".encode("utf-8"), "pkg.dist-info/METADATA")
    assert hits_meta and hits_meta[0]["rule"] == "local_user_path_bs"
    # 4. test_p0_06_to_10.py is NOT skipped
    assert mod.scan_bytes("t", fake.encode("utf-8"), "tests/test_p0_06_to_10.py")
    # 5. PDF author metadata
    dp = pymupdf.open()
    dp.new_page()
    dp.set_metadata({"author": fake})
    pdf_bytes = dp.tobytes()
    dp.close()
    hits_pdf = mod.scan_bytes("t", pdf_bytes, "doc.pdf")
    assert hits_pdf and any(h["field"] == "pdf.meta.author" for h in hits_pdf)


def test_p2_03_builder_digest_includes_source_hash():
    assert "+src:" in builder._BUILDER_VERSION
