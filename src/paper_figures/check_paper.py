"""Paper-level checks for PDF and DOCX manuscripts (Round 2)."""
from __future__ import annotations

from collections import Counter
from pathlib import Path
import re
from typing import Any

from .checks import Check
from .pdf_utils import (
    Label,
    body_references,
    caption_block_span,
    font_report,
    images_with_dpi,
    label_sort_key,
    parse_captions,
    replacement_fonts,
    text_spans,
    unembedded_fonts,
)

DEFAULT_MIN_CAPTION_CHARS_EN = 80
DEFAULT_MIN_CAPTION_CHARS_ZH = 40

_REF_LEAD_RE = re.compile(
    r"^(?:see\b|as\s+shown\b|in\s+(?:fig|table)\b|见|参见|如图|如表|由图|由表|根据)",
    re.IGNORECASE,
)


def _label_str(key: tuple[str, str]) -> str:
    return f"{key[0].title()} {key[1]}"


def _is_label_only(line: str, label: Label) -> bool:
    """True only when the paragraph contains ONLY the label (e.g. 'TABLE I'), not a full caption."""
    remainder = line[len(label.raw):].strip(" .:：-\t")
    return len(remainder) == 0


def _looks_two_column(page) -> bool:
    """Heuristic check for two-column PDF pages where block order may be ambiguous."""
    try:
        blocks = [b for b in page.get_text("blocks") if b[6] == 0 and str(b[4]).strip()]
    except Exception:
        return False
    if len(blocks) < 4:
        return False
    mid = page.rect.width * 0.5
    left = [b for b in blocks if b[2] < mid - 4.0 and (b[2] - b[0]) > 40.0]
    right = [b for b in blocks if b[0] > mid + 4.0 and (b[2] - b[0]) > 40.0]
    if len(left) < 2 or len(right) < 2:
        return False
    overlapping = 0
    for lb in left:
        for rb in right:
            if lb[1] < rb[3] and rb[1] < lb[3]:
                overlapping += 1
                if overlapping >= 2:
                    return True
    return False


def _check_continuity(caption_keys: set[tuple[str, str]]) -> list[str]:
    """Return missing integer numbers per kind (e.g. Fig. 1 & Fig. 3 -> missing Figure 2)."""
    missing: list[str] = []
    for kind in ("figure", "table"):
        ints = sorted({int(num) for k, num in caption_keys if k == kind and num.isdigit()})
        if not ints:
            continue
        expected = set(range(1, ints[-1] + 1))
        for gap in sorted(expected - set(ints)):
            missing.append(f"{kind.title()} {gap}")
    return missing


def _check_global_order(first_ref_order: list[tuple[str, str]]) -> list[str]:
    """Check whether first integer mentions per kind appear in ascending order (1, 2, 3...)."""
    out_of_order: list[str] = []
    for kind in ("figure", "table"):
        seen_ints = [int(num) for k, num in first_ref_order if k == kind and num.isdigit()]
        max_so_far = 0
        for val in seen_ints:
            if val < max_so_far:
                out_of_order.append(f"{kind.title()} {val} cited after {kind.title()} {max_so_far}")
            else:
                max_so_far = val
    return out_of_order


def _fmt_locs(locs: list[str], limit: int = 6) -> str:
    unique: list[str] = []
    for loc in locs:
        if loc and loc not in unique:
            unique.append(loc)
    return "; ".join(unique[:limit])


def _evaluate_labels(
    source_tag: str,
    file_str: str,
    captions: list[tuple[Label, str, int, int | None, str]],  # (label, text, seq_pos, page, loc)
    refs: list[tuple[Label, int, int | None, str]],           # (label, seq_pos, page, loc)
    min_caption_chars: int,
    allow_same_page: bool,
) -> tuple[list[Check], set[tuple[str, str]], set[tuple[str, str]]]:
    checks: list[Check] = []
    caption_keys = {lbl.key for lbl, _, _, _, _ in captions}
    ref_keys = {lbl.key for lbl, _, _, _ in refs}

    cap_locs: dict[tuple[str, str], list[str]] = {}
    for lbl, _, _, _, loc in captions:
        cap_locs.setdefault(lbl.key, []).append(loc)

    ref_locs: dict[tuple[str, str], list[str]] = {}
    for lbl, _, _, loc in refs:
        ref_locs.setdefault(lbl.key, []).append(loc)

    checks.append(Check(
        "PASS" if caption_keys else "WARN",
        f"{source_tag} captions",
        ", ".join(_label_str(k) for k in sorted(caption_keys, key=label_sort_key)) if caption_keys else "none",
        file=file_str,
        location=_fmt_locs([loc for _, _, _, _, loc in captions]),
        rule=f"paper.{source_tag}.captions",
    ))

    # Ambiguous labels need manual confirmation
    ambiguous = [(str(lbl), loc) for lbl, _, _, _, loc in captions if lbl.ambiguous]
    if ambiguous:
        checks.append(Check(
            "UNKNOWN",
            f"{source_tag} ambiguous captions",
            f"needs review (unpunctuated without caption style): {[a[0] for a in ambiguous[:6]]}",
            file=file_str,
            location=_fmt_locs([a[1] for a in ambiguous]),
            rule=f"paper.{source_tag}.ambiguous_captions",
            coverage="unverified",
        ))

    # Duplicates (exclude explicitly marked continued tables)
    non_cont_counts = Counter(lbl.key for lbl, _, _, _, _ in captions if not lbl.is_continued)
    dup_keys = [k for k, cnt in non_cont_counts.items() if cnt > 1]
    duplicates = [_label_str(k) for k in dup_keys]
    checks.append(Check(
        "WARN" if duplicates else "PASS",
        f"{source_tag} caption duplicates",
        str(duplicates) if duplicates else "none",
        file=file_str,
        location=_fmt_locs([loc for k in dup_keys for loc in cap_locs.get(k, [])]),
        rule=f"paper.{source_tag}.duplicates",
    ))

    # 1. Referenced without caption
    missing_cap = sorted(ref_keys - caption_keys, key=label_sort_key)
    missing_locs = [f"{_label_str(k)}@{ref_locs[k][0]}" for k in missing_cap if ref_locs.get(k)]
    checks.append(Check(
        "FAIL" if missing_cap else "PASS",
        f"{source_tag} referenced without caption",
        str([_label_str(k) for k in missing_cap]) if missing_cap else "none",
        file=file_str,
        location=_fmt_locs(missing_locs),
        rule=f"paper.{source_tag}.referenced_without_caption",
    ))

    # 2. Caption never referenced
    uncited = sorted(caption_keys - ref_keys, key=label_sort_key)
    uncited_locs = [f"{_label_str(k)}@{cap_locs[k][0]}" for k in uncited if cap_locs.get(k)]
    checks.append(Check(
        "WARN" if uncited else "PASS",
        f"{source_tag} caption never referenced",
        str([_label_str(k) for k in uncited]) if uncited else "none",
        file=file_str,
        location=_fmt_locs(uncited_locs),
        rule=f"paper.{source_tag}.caption_never_referenced",
    ))

    # 3. Same-figure reference before caption (DOCX + allow_same_page -> UNKNOWN!)
    first_ref_pos: dict[tuple[str, str], tuple[int, int | None, str]] = {}
    first_ref_seq: list[tuple[str, str]] = []
    first_ref_locs: list[str] = []
    for lbl, pos, page, loc in refs:
        if lbl.key not in first_ref_pos:
            first_ref_pos[lbl.key] = (pos, page, loc)
            first_ref_seq.append(lbl.key)
            first_ref_locs.append(f"{_label_str(lbl.key)}@{loc}")

    if allow_same_page and source_tag == "docx":
        checks.append(Check(
            "UNKNOWN",
            f"{source_tag} reference before caption",
            "allow_same_page requested on DOCX, which has no reliable rendered page numbers",
            file=file_str,
            rule=f"paper.{source_tag}.reference_before_caption",
            coverage="unverified",
        ))
    else:
        late: list[str] = []
        late_locs: list[str] = []
        for lbl, _, cap_pos, cap_page, cap_loc in captions:
            if lbl.key in first_ref_pos:
                ref_pos, ref_page, ref_loc = first_ref_pos[lbl.key]
                if ref_pos > cap_pos:
                    if allow_same_page and cap_page is not None and ref_page is not None and cap_page == ref_page:
                        continue
                    late.append(_label_str(lbl.key))
                    late_locs.append(f"{_label_str(lbl.key)}:cap@{cap_loc},ref@{ref_loc}")
        checks.append(Check(
            "WARN" if late else "PASS",
            f"{source_tag} reference before caption",
            str(late[:8]) if late else "ok",
            file=file_str,
            location=_fmt_locs(late_locs),
            rule=f"paper.{source_tag}.reference_before_caption",
        ))

    # 4. Global ascending first-reference order (e.g. Fig. 3 before Fig. 1)
    out_of_order = _check_global_order(first_ref_seq)
    checks.append(Check(
        "WARN" if out_of_order else "PASS",
        f"{source_tag} global reference order",
        str(out_of_order[:8]) if out_of_order else "ok",
        file=file_str,
        location=_fmt_locs(first_ref_locs) if out_of_order else "",
        rule=f"paper.{source_tag}.global_order",
    ))

    # 5. Number continuity (e.g. missing Fig. 2)
    gaps = _check_continuity(caption_keys)
    checks.append(Check(
        "WARN" if gaps else "PASS",
        f"{source_tag} number continuity",
        f"missing {gaps}" if gaps else "continuous",
        file=file_str,
        location=_fmt_locs([loc for _, _, _, _, loc in captions]) if gaps else "",
        rule=f"paper.{source_tag}.continuity",
    ))

    # 6. Caption length
    short_caps: list[tuple[str, int]] = []
    short_locs: list[str] = []
    for lbl, cap_text, _, _, loc in captions:
        if len(cap_text.strip()) < min_caption_chars:
            short_caps.append((str(lbl), len(cap_text.strip())))
            short_locs.append(f"{lbl}@{loc}")
    checks.append(Check(
        "WARN" if short_caps else "PASS",
        f"{source_tag} caption length",
        f"below {min_caption_chars} chars: {short_caps[:6]}" if short_caps else f"all >= {min_caption_chars} chars",
        file=file_str,
        location=_fmt_locs(short_locs),
        rule=f"paper.{source_tag}.caption_length",
    ))

    return checks, caption_keys, ref_keys


def _check_paper_pdf_impl(
    pdf_path: str | Path,
    min_font_pt: float = 6.0,
    min_caption_chars: int = DEFAULT_MIN_CAPTION_CHARS_EN,
    min_image_dpi: float = 200.0,
    allow_same_page: bool = False,
) -> tuple[list[Check], set[tuple[str, str]], set[tuple[str, str]], bool, bool]:
    """Always checks PDF fonts, raster/DPI images, extraction coverage, reading order, AND labels.

    Returns `(checks, cap_keys, ref_keys, pdf_ok, pdf_complete)` where `pdf_complete=False`
    when one or more pages appear scanned/image-only/unextractable (P0-06).
    """
    import pymupdf

    p = Path(pdf_path)
    if not p.exists() or not p.is_file():
        return (
            [Check("FAIL", "paper pdf", f"missing file: {p}", file=str(p), rule="paper.pdf.missing")],
            set(),
            set(),
            False,
            False,
        )

    try:
        doc = pymupdf.open(p)
    except Exception as exc:
        return (
            [Check("FAIL", "paper pdf open", str(exc), file=str(p), rule="paper.pdf.open")],
            set(),
            set(),
            False,
            False,
        )

    checks: list[Check] = []
    all_captions: list[tuple[Label, str, int, int | None, str]] = []
    all_refs: list[tuple[Label, int, int | None, str]] = []
    unembedded_pages: list[str] = []
    type3_pages: list[str] = []
    unknown_font_pages: list[str] = []
    replacement_pages: list[str] = []
    low_dpi_imgs: list[dict[str, Any]] = []
    low_font_spans: list[tuple[int, float, str]] = []
    two_col_pages: list[int] = []
    unextractable_pages: list[tuple[int, str]] = []

    with doc:
        checks.append(Check("PASS", "paper pdf pages", str(len(doc)), file=str(p), rule="paper.pdf.pages"))
        offset = 0
        for page in doc:
            pno = page.number + 1
            loc = f"page {pno}"
            if _looks_two_column(page):
                two_col_pages.append(pno)
            text = page.get_text("text")
            non_ws_chars = len("".join(text.split()))
            page_imgs = images_with_dpi(page)
            page_drawings = len(page.get_drawings())

            # P0-06: distinguish genuinely blank/readable pages from scanned/unextractable pages!
            if non_ws_chars == 0 and (page_imgs or page_drawings > 0):
                reason = f"0 extractable chars with {len(page_imgs)} image(s) and {page_drawings} drawing(s)"
                unextractable_pages.append((pno, reason))
            elif non_ws_chars < 60 and any(
                im["width_pt"] >= 0.55 * page.rect.width and im["height_pt"] >= 0.55 * page.rect.height
                for im in page_imgs
            ):
                reason = f"only {non_ws_chars} extractable char(s) over full/large page-covering raster image"
                unextractable_pages.append((pno, reason))

            page_caps = parse_captions(text, page=pno)
            page_refs = body_references(text, page_caps, page=pno)
            for cap in page_caps:
                s, e = caption_block_span(text, cap)
                cap_text = text[s:e].strip()
                all_captions.append((cap, cap_text, offset + cap.start, pno, loc))
            for ref in page_refs:
                all_refs.append((ref, offset + ref.start, pno, loc))
            offset += len(text) + 1

            for f in font_report(page):
                if f.get("embed_status") == "type3_charprocs":
                    type3_pages.append(f"p{pno}:{f['basefont'] or f['name']}")
                elif f.get("embed_status") == "unknown":
                    unknown_font_pages.append(f"p{pno}:{f['basefont'] or f['name']}")
                elif not f["embedded"]:
                    unembedded_pages.append(f"p{pno}:{f['basefont'] or f['name']}")
                if f["replacement"]:
                    replacement_pages.append(f"p{pno}:{f['basefont'] or f['name']}")

            for img_info in page_imgs:
                eff_min = min(img_info["effective_dpi_x"], img_info["effective_dpi_y"])
                if img_info["width_pt"] >= 72.0 and img_info["height_pt"] >= 50.0:
                    if eff_min > 0 and eff_min < min_image_dpi:
                        low_dpi_imgs.append(img_info)
                    elif img_info["width_pt"] >= 180.0 and img_info["height_pt"] >= 120.0:
                        low_dpi_imgs.append(img_info)

            for span in text_spans(page):
                if span["size"] < min_font_pt:
                    low_font_spans.append((pno, round(span["size"], 1), span["text"][:20]))
                    break

    label_checks, cap_keys, ref_keys = _evaluate_labels(
        source_tag="pdf",
        file_str=str(p),
        captions=all_captions,
        refs=all_refs,
        min_caption_chars=min_caption_chars,
        allow_same_page=allow_same_page,
    )
    checks.extend(label_checks)

    if unextractable_pages:
        checks.append(Check(
            "UNKNOWN",
            "pdf text extraction coverage",
            "scanned/image-only/unextractable page(s) cannot be label-verified without OCR: "
            + "; ".join(f"page {pn} ({rs})" for pn, rs in unextractable_pages[:8]),
            file=str(p),
            location=_fmt_locs([f"page {pn}" for pn, _ in unextractable_pages]),
            rule="paper.pdf.unextractable_pages",
            coverage="unverified",
        ))

    if two_col_pages:
        checks.append(Check(
            "UNKNOWN",
            "pdf reading order",
            f"possible multi-column layout on page(s) {two_col_pages}; reading order & reference sequence require manual review",
            file=str(p),
            location=_fmt_locs([f"page {n}" for n in two_col_pages]),
            rule="paper.pdf.reading_order",
            coverage="unverified",
        ))

    checks.append(Check(
        "FAIL" if unembedded_pages else "PASS",
        "pdf fonts embedded",
        "all embedded" if not unembedded_pages else f"unembedded: {unembedded_pages[:6]}",
        file=str(p),
        location=_fmt_locs([item.split(":", 1)[0] for item in unembedded_pages]),
        rule="paper.pdf.fonts_embedded",
    ))
    if type3_pages:
        checks.append(Check(
            "WARN",
            "pdf type3 fonts",
            f"Type 3 font(s) with embedded CharProcs glyph streams (not external unembedded fonts, but may rasterize poorly): {type3_pages[:6]}",
            file=str(p),
            location=_fmt_locs([item.split(":", 1)[0] for item in type3_pages]),
            rule="paper.pdf.type3_fonts",
        ))
    if unknown_font_pages:
        checks.append(Check(
            "UNKNOWN",
            "pdf font embed status",
            f"could not verify embedding for font(s): {unknown_font_pages[:6]}",
            file=str(p),
            location=_fmt_locs([item.split(":", 1)[0] for item in unknown_font_pages]),
            rule="paper.pdf.fonts_unknown",
            coverage="unverified",
        ))
    if replacement_pages:
        checks.append(Check(
            "FAIL",
            "pdf replacement fonts",
            f"replacement/tofu fonts detected: {replacement_pages[:6]}",
            file=str(p),
            location=_fmt_locs([item.split(":", 1)[0] for item in replacement_pages]),
            rule="paper.pdf.replacement_fonts",
        ))
    checks.append(Check(
        "WARN" if low_dpi_imgs else "PASS",
        "pdf raster/low-dpi images",
        str(low_dpi_imgs[:5]) if low_dpi_imgs else "none",
        file=str(p),
        location=_fmt_locs([f"page {im['page']}" for im in low_dpi_imgs]),
        rule="paper.pdf.raster_images",
    ))
    checks.append(Check(
        "WARN" if low_font_spans else "PASS",
        "pdf text below min font",
        str(low_font_spans[:5]) if low_font_spans else f"all >= {min_font_pt:.1f} pt",
        file=str(p),
        location=_fmt_locs([f"page {item[0]}" for item in low_font_spans]),
        rule="paper.pdf.min_font",
    ))
    return checks, cap_keys, ref_keys, True, (len(unextractable_pages) == 0)


def check_paper_pdf(
    pdf_path: str | Path,
    min_font_pt: float = 6.0,
    min_caption_chars: int = DEFAULT_MIN_CAPTION_CHARS_EN,
    min_image_dpi: float = 200.0,
    allow_same_page: bool = False,
) -> tuple[list[Check], set[tuple[str, str]], set[tuple[str, str]]]:
    checks, cap_keys, ref_keys, _, _ = _check_paper_pdf_impl(
        pdf_path,
        min_font_pt=min_font_pt,
        min_caption_chars=min_caption_chars,
        min_image_dpi=min_image_dpi,
        allow_same_page=allow_same_page,
    )
    return checks, cap_keys, ref_keys


def _iter_docx_blocks(document) -> list[tuple[str, bool, str]]:
    """Iterate DOCX paragraphs AND table cells in document body XML order.

    Returns list of (text, is_caption_style, location_label).
    """
    from docx.oxml.table import CT_Tbl
    from docx.oxml.text.paragraph import CT_P
    from docx.table import Table
    from docx.text.paragraph import Paragraph

    blocks: list[tuple[str, bool, str]] = []
    p_idx = 0
    t_idx = 0
    for child in document.element.body.iterchildren():
        if isinstance(child, CT_P):
            p_idx += 1
            para = Paragraph(child, document)
            txt = para.text.strip()
            style_name = (para.style.name if para.style else "") or ""
            is_cap_style = ("caption" in style_name.lower()) or ("题注" in style_name)
            if txt:
                blocks.append((txt, is_cap_style, f"paragraph {p_idx}"))
        elif isinstance(child, CT_Tbl):
            t_idx += 1
            table = Table(child, document)
            for r_i, row in enumerate(table.rows, start=1):
                for c_i, cell in enumerate(row.cells, start=1):
                    for para in cell.paragraphs:
                        txt = para.text.strip()
                        style_name = (para.style.name if para.style else "") or ""
                        is_cap_style = ("caption" in style_name.lower()) or ("题注" in style_name)
                        if txt:
                            blocks.append((txt, is_cap_style, f"table {t_idx} r{r_i}c{c_i}"))
    return blocks


def _should_merge_docx_continuation(next_text: str, next_is_caption_style: bool) -> bool:
    """Only merge a standalone label line (e.g. `TABLE I`) when the next block explicitly
    carries Caption style (never swallow Normal body paragraphs regardless of length, P1-04).
    """
    if not next_is_caption_style:
        return False
    if parse_captions(next_text, is_caption_style=True):
        return False
    return True


def _check_paper_docx_impl(
    docx_path: str | Path,
    min_caption_chars: int = DEFAULT_MIN_CAPTION_CHARS_EN,
    allow_same_page: bool = False,
) -> tuple[list[Check], set[tuple[str, str]], set[tuple[str, str]], bool]:
    """Check DOCX captions, references, order, tables, and caption lengths."""
    p = Path(docx_path)
    if not p.exists() or not p.is_file():
        return (
            [Check("FAIL", "docx", f"missing file: {p}", file=str(p), rule="paper.docx.missing")],
            set(),
            set(),
            False,
        )
    try:
        from docx import Document
    except ImportError:
        return (
            [Check(
                "FAIL",
                "docx dependency",
                "python-docx is not installed; install with: pip install 'paper-figures[docx]'",
                file=str(p),
                rule="paper.docx.dependency",
            )],
            set(),
            set(),
            False,
        )
    try:
        document = Document(p)
    except Exception as exc:
        return (
            [Check("FAIL", "docx open", str(exc), file=str(p), rule="paper.docx.open")],
            set(),
            set(),
            False,
        )

    blocks = _iter_docx_blocks(document)
    all_captions: list[tuple[Label, str, int, int | None, str]] = []
    all_refs: list[tuple[Label, int, int | None, str]] = []

    i = 0
    while i < len(blocks):
        text, is_cap_style, loc = blocks[i]
        found_caps = parse_captions(text, is_caption_style=is_cap_style)
        if found_caps:
            for lbl in found_caps:
                cap_text = text
                if _is_label_only(text, lbl) and i + 1 < len(blocks):
                    next_text, next_style, _ = blocks[i + 1]
                    if _should_merge_docx_continuation(next_text, next_style):
                        cap_text = f"{text} {next_text}"
                        i += 1
                all_captions.append((lbl, cap_text, i, None, loc))
            i += 1
            continue

        for ref in body_references(text):
            all_refs.append((ref, i, None, loc))
        i += 1

    checks, cap_keys, ref_keys = _evaluate_labels(
        source_tag="docx",
        file_str=str(p),
        captions=all_captions,
        refs=all_refs,
        min_caption_chars=min_caption_chars,
        allow_same_page=allow_same_page,
    )
    checks.append(Check(
        "PASS",
        "docx check scope",
        "structural caption/reference QA only (does not verify numeric agreement, embedded image files, or rendered page numbers)",
        file=str(p),
        rule="paper.docx.scope",
    ))
    return checks, cap_keys, ref_keys, True


def check_paper_docx(
    docx_path: str | Path,
    min_caption_chars: int = DEFAULT_MIN_CAPTION_CHARS_EN,
    allow_same_page: bool = False,
) -> tuple[list[Check], set[tuple[str, str]], set[tuple[str, str]]]:
    checks, cap_keys, ref_keys, _ = _check_paper_docx_impl(
        docx_path,
        min_caption_chars=min_caption_chars,
        allow_same_page=allow_same_page,
    )
    return checks, cap_keys, ref_keys


def check_paper(
    pdf_path: str | Path | None = None,
    docx_path: str | Path | None = None,
    min_font_pt: float = 6.0,
    min_caption_chars: int = DEFAULT_MIN_CAPTION_CHARS_EN,
    min_image_dpi: float = 200.0,
    allow_same_page: bool = False,
) -> list[Check]:
    """Run PDF and/or DOCX paper checks independently and report any cross-source diff."""
    checks: list[Check] = []
    pdf_caps: set[tuple[str, str]] = set()
    pdf_refs: set[tuple[str, str]] = set()
    docx_caps: set[tuple[str, str]] = set()
    docx_refs: set[tuple[str, str]] = set()
    pdf_ok = False
    pdf_complete = False
    docx_ok = False

    if pdf_path is not None:
        c_pdf, pdf_caps, pdf_refs, pdf_ok, pdf_complete = _check_paper_pdf_impl(
            pdf_path,
            min_font_pt=min_font_pt,
            min_caption_chars=min_caption_chars,
            min_image_dpi=min_image_dpi,
            allow_same_page=allow_same_page,
        )
        checks.extend(c_pdf)

    if docx_path is not None:
        c_docx, docx_caps, docx_refs, docx_ok = _check_paper_docx_impl(
            docx_path,
            min_caption_chars=min_caption_chars,
            allow_same_page=allow_same_page,
        )
        checks.extend(c_docx)

    if pdf_path is not None and docx_path is not None:
        if not pdf_ok or not docx_ok:
            checks.append(Check(
                "UNKNOWN",
                "pdf vs docx label diff",
                f"cannot compare label sets because extraction did not succeed on both sides "
                f"(pdf_ok={pdf_ok}, docx_ok={docx_ok})",
                file=f"{pdf_path} | {docx_path}",
                rule="paper.pdf_docx_diff",
                coverage="unverified",
            ))
        elif not pdf_complete:
            unext_loc = next(
                (c.location for c in checks if c.rule == "paper.pdf.unextractable_pages"),
                "",
            )
            checks.append(Check(
                "UNKNOWN",
                "pdf vs docx label diff",
                "cannot confirm PDF and DOCX label sets match because PDF contains scanned/unextractable page(s); "
                f"see paper.pdf.unextractable_pages ({unext_loc or 'unknown page'})",
                file=f"{pdf_path} | {docx_path}",
                location=unext_loc,
                rule="paper.pdf_docx_diff",
                coverage="unverified",
            ))
        else:
            cap_only_pdf = sorted(pdf_caps - docx_caps, key=label_sort_key)
            cap_only_docx = sorted(docx_caps - pdf_caps, key=label_sort_key)
            ref_only_pdf = sorted(pdf_refs - docx_refs, key=label_sort_key)
            ref_only_docx = sorted(docx_refs - pdf_refs, key=label_sort_key)
            has_diff = bool(cap_only_pdf or cap_only_docx or ref_only_pdf or ref_only_docx)
            detail = (
                "PDF and DOCX label sets match"
                if not has_diff
                else (
                    f"captions_only_in_pdf={[_label_str(k) for k in cap_only_pdf]}, "
                    f"captions_only_in_docx={[_label_str(k) for k in cap_only_docx]}, "
                    f"refs_only_in_pdf={[_label_str(k) for k in ref_only_pdf]}, "
                    f"refs_only_in_docx={[_label_str(k) for k in ref_only_docx]}"
                )
            )
            checks.append(Check(
                "WARN" if has_diff else "PASS",
                "pdf vs docx label diff",
                detail,
                file=f"{pdf_path} | {docx_path}",
                rule="paper.pdf_docx_diff",
            ))
    return checks
