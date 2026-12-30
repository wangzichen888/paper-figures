"""Caption/reference parser and PDF inspection helpers (P0-03, P0-10, P1-03 fixed)."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re
from typing import Iterator, Sequence

# ---------------------------------------------------------------------------
# Strict Roman & Unicode Roman numerals
# ---------------------------------------------------------------------------

_UNICODE_ROMAN_MAP = {
    "Ⅰ": "I", "Ⅱ": "II", "Ⅲ": "III", "Ⅳ": "IV", "Ⅴ": "V",
    "Ⅵ": "VI", "Ⅶ": "VII", "Ⅷ": "VIII", "Ⅸ": "IX", "Ⅹ": "X",
    "Ⅺ": "XI", "Ⅻ": "XII",
}
_STRICT_ROMAN_RE = re.compile(
    r"^M{0,3}(CM|CD|D?C{0,3})(XC|XL|L?X{0,3})(IX|IV|V?I{0,3})$"
)
_ROMAN_VALUES = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100, "D": 500, "M": 1000}


def normalize_unicode_roman(raw: str) -> str:
    return "".join(_UNICODE_ROMAN_MAP.get(ch, ch) for ch in raw)


def roman_to_int(value: str, case_sensitive: bool = True) -> int | None:
    """Convert a strict canonical Roman numeral (I..MMMCMXCIX) to int.

    Rejects malformed strings such as 'IIII', 'VV', or lowercase words like 'is'/'in'/'do'
    when `case_sensitive=True`.
    """
    if not value:
        return None
    norm = normalize_unicode_roman(value.strip())
    if case_sensitive and norm != norm.upper():
        return None
    upper = norm.upper()
    if not upper or not _STRICT_ROMAN_RE.fullmatch(upper):
        return None
    total = 0
    previous = 0
    for ch in reversed(upper):
        curr = _ROMAN_VALUES[ch]
        total += -curr if curr < previous else curr
        previous = curr
    return total if total > 0 else None


def canonical_kind(raw: str) -> str:
    low = raw.strip().rstrip(".").lower()
    if low in {"fig", "figs", "figure", "figures", "图"}:
        return "figure"
    if low in {"table", "tables", "tab", "tabs", "表"}:
        return "table"
    return low


def canonical_number(raw: str) -> str:
    """Normalize Arabic/Roman/Appendix/Section numbers while preserving distinct prefixes."""
    s = normalize_unicode_roman(raw.strip())
    if not s:
        return ""
    if s.isdigit():
        return str(int(s))
    # Section numbers like 2.1 or 2-1 stay intact (distinct from 2)
    if re.fullmatch(r"\d+[.-]\d+", s):
        return s
    # Appendix/Supplement numbers like S1, A1, B2 stay distinct
    if re.fullmatch(r"[A-Za-z]\d+", s):
        return s.upper()
    roman = roman_to_int(s, case_sensitive=True)
    if roman is not None:
        return str(roman)
    return s


@dataclass(frozen=True)
class Label:
    kind: str
    number: str
    raw: str
    start: int
    end: int
    line: str
    ambiguous: bool = False
    is_continued: bool = False
    page: int | None = None

    @property
    def key(self) -> tuple[str, str]:
        return (self.kind, self.number)

    def __str__(self) -> str:
        return f"{self.kind.title()} {self.number}"


# Number token: section (2.1 / 2-1), appendix (S1 / A1), digits (12),
# uppercase strict Roman (I, II, IV...) or Unicode Roman (Ⅰ..Ⅻ).
# IMPORTANT: Do NOT use re.IGNORECASE on the Roman alternative so English words
# like "is", "in", "do", "id" are NEVER parsed as Roman numerals!
_NUM_TOKEN = r"(?:\d+[.-]\d+|[A-Z]\d+|\d+|[IVXLCDM]+|[Ⅰ-Ⅻ]+)"
_NUM_WITH_PANEL = rf"(?P<num>{_NUM_TOKEN})(?P<panel>[a-z])?"

# Caption line starts at beginning of line.
_CAPTION_LINE_RE = re.compile(
    r"^[ \t]*(?:"
    r"(?P<kind_en>(?:[Ff]ig(?:ure)?\.?|[Tt]able|TABLE|FIG(?:URE)?\.?))[ \t]*(?P<num_en>"
    rf"{_NUM_TOKEN}"
    r")(?=[ \t.:：\n]|$)"
    r"|"
    r"(?P<kind_zh>[图表])[ \t]*(?P<num_zh>"
    rf"{_NUM_TOKEN}"
    r")(?=[ \t.:：\n\u4e00-\u9fff]|$)"
    r")[ \t]*(?P<punct>[.:：])?",
    re.MULTILINE,
)

# Reference group matcher supporting singular/plural + range/list:
#   Fig. 1, Figure 1a, Figs. 1–3, Tables I and II, 见图 1、2 和 3, 图 2-1, Fig. S1
_KIND_EN = r"(?:[Ff]ig(?:ure)?s?\.?|[Tt]ables?|TABLES?|FIGS?(?:URES?)?\.?)"
_KIND_ZH = r"(?:图|表)"
_SEP = r"(?:\s*(?:[-–—~至到]|,|、|and|和|与)\s*)"
_REF_GROUP_RE = re.compile(
    rf"(?<![A-Za-z0-9])(?P<kind>{_KIND_EN}|{_KIND_ZH})[ \t]*"
    rf"(?P<nums>{_NUM_TOKEN}(?:[a-z])?(?:{_SEP}{_NUM_TOKEN}(?:[a-z])?)*)"
    r"(?![A-Za-z0-9])"
)

_SINGLE_NUM_RE = re.compile(rf"^(?P<num>{_NUM_TOKEN})(?P<panel>[a-z])?$")
_RANGE_RE = re.compile(rf"^(?P<a>{_NUM_TOKEN})(?:[a-z])?\s*(?:–|—|~|至|到)\s*(?P<b>{_NUM_TOKEN})(?:[a-z])?$")
# ASCII hyphen range ONLY when both sides are pure integers/Romans and right > left (avoids 2-1 section!)
_HYPHEN_RANGE_RE = re.compile(r"^(?P<a>\d+|[IVXLCDM]+)-(?P<b>\d+|[IVXLCDM]+)$")

_ZH_BODY_VERBS = re.compile(
    r"^\s*(?:展示|显示|表明|给出|可见|说明|反映|对比|比较|总结|列出|是|为|可以|中(?:可以|可见|展示|显示|给出)?|所示)"
)
_EN_BODY_VERBS = re.compile(
    r"^\s*(?:shows?|illustrates?|presents?|compares?|gives?|summari[sz]es?|"
    r"reports?|lists?|is|are|was|were|can|may|will|would|has|have|demonstrates?|depicts?)\b",
    re.IGNORECASE,
)
_EXTERNAL_REF_RE = re.compile(
    r"(?:(?:their|its|the\s+authors'?|the\s+paper'?s|ref\.?|reference)\s*|"
    r"in\s+\[\d+\]\s*,?\s*|in\s+[A-Z][a-z]+(?:\s+et\s+al\.?)?\s*\(\d{4}\)\s*,?\s*)$",
    re.IGNORECASE,
)
_CONTINUED_RE = re.compile(r"\(\s*continued\s*\)|续表|（续）|\(续\)", re.IGNORECASE)


def _line_end(text: str, start: int) -> int:
    end = text.find("\n", start)
    return len(text) if end == -1 else end


def _is_valid_num_token(raw_num: str) -> bool:
    s = normalize_unicode_roman(raw_num.strip())
    if not s:
        return False
    if s.isdigit() or re.fullmatch(r"\d+[.-]\d+", s) or re.fullmatch(r"[A-Z]\d+", s):
        return True
    return roman_to_int(s, case_sensitive=True) is not None


def _is_external_reference(text: str, start: int) -> bool:
    prefix = text[max(0, start - 48):start]
    return bool(_EXTERNAL_REF_RE.search(prefix))


def _expand_num_list(raw_nums: str, is_plural: bool) -> list[str]:
    """Expand `1–3`, `I and II`, `1、2 和 3` into individual canonical numbers.

    Preserves section numbers like `2-1` or `2.1` intact.
    """
    raw = raw_nums.strip()
    # Split on list delimiters first (comma, Chinese comma, and, 和, 与)
    parts = re.split(r"\s*(?:,|、|\band\b|和|与)\s*", raw)
    expanded: list[str] = []
    for part in parts:
        part = part.strip()
        if not part:
            continue
        m_range = _RANGE_RE.match(part)
        if m_range:
            a_raw, b_raw = m_range.group("a"), m_range.group("b")
            a_int = int(a_raw) if a_raw.isdigit() else roman_to_int(a_raw)
            b_int = int(b_raw) if b_raw.isdigit() else roman_to_int(b_raw)
            if a_int is not None and b_int is not None and 0 < b_int - a_int <= 25:
                for val in range(a_int, b_int + 1):
                    expanded.append(str(val))
                continue
        # Only treat ASCII hyphen as a range when plural ("Figs. 1-3") OR b > a with Roman numerals;
        # otherwise keep "2-1" as a section number!
        m_hyph = _HYPHEN_RANGE_RE.match(part)
        if m_hyph and is_plural:
            a_raw, b_raw = m_hyph.group("a"), m_hyph.group("b")
            a_int = int(a_raw) if a_raw.isdigit() else roman_to_int(a_raw)
            b_int = int(b_raw) if b_raw.isdigit() else roman_to_int(b_raw)
            if a_int is not None and b_int is not None and 0 < b_int - a_int <= 25:
                for val in range(a_int, b_int + 1):
                    expanded.append(str(val))
                continue
        m_single = _SINGLE_NUM_RE.match(part)
        if m_single and _is_valid_num_token(m_single.group("num")):
            expanded.append(canonical_number(m_single.group("num")))
    return expanded


def parse_captions(
    text: str,
    *,
    is_caption_style: bool = False,
    page: int | None = None,
) -> list[Label]:
    """Return caption labels at line starts.

    When `is_caption_style=True` (e.g. DOCX paragraph styled as Caption),
    unpunctuated English headings like `Figure 1 Results` are accepted as captions.
    """
    labels: list[Label] = []
    for match in _CAPTION_LINE_RE.finditer(text):
        raw_kind = match.group("kind_en") or match.group("kind_zh") or ""
        raw_num = match.group("num_en") or match.group("num_zh") or ""
        if not _is_valid_num_token(raw_num):
            continue
        kind = canonical_kind(raw_kind)
        if kind not in {"figure", "table"}:
            continue
        end = _line_end(text, match.start())
        line = text[match.start():end].strip()
        rest = text[match.end():end]
        punct = match.group("punct")
        is_cjk = any("\u4e00" <= ch <= "\u9fff" for ch in raw_kind)
        ambiguous = False

        if not is_caption_style and not punct and rest.strip():
            if is_cjk:
                # Chinese body prose like "图1展示了误差。" or "图1中可以看到..."
                # vs caption title like "图1 显示器亮度分布" (noun phrase, no prose verb)
                # Note: "显示器" starts with "显示" -> only match verb when NOT followed by noun suffix "器"!
                if _ZH_BODY_VERBS.match(rest) and not rest.lstrip().startswith("显示器"):
                    continue
                if re.search(r"[。！？]$", rest.strip()) and not re.search(r"\s", rest.strip()):
                    continue
            else:
                if _EN_BODY_VERBS.match(rest):
                    continue
                # Unpunctuated English line without explicit caption style (e.g. "Figure 1 Results")
                # is ambiguous unless style confirms it; mark ambiguous rather than falsely dropping
                # or falsely treating clear body prose as caption.
                ambiguous = True

        labels.append(
            Label(
                kind=kind,
                number=canonical_number(raw_num),
                raw=match.group(0).strip(),
                start=match.start(),
                end=match.end(),
                line=line,
                ambiguous=ambiguous,
                is_continued=bool(_CONTINUED_RE.search(line)),
                page=page,
            )
        )
    return labels


def _join_hyphenated_breaks(text: str) -> tuple[str, list[int]]:
    """Join English word hyphenations across line breaks (e.g. ``Fig-\\nure 2`` -> ``Figure 2``)
    while returning an index map from normalized character positions back to original offsets.
    """
    out_chars: list[str] = []
    idx_map: list[int] = []
    n = len(text)
    i = 0
    while i < n:
        if (
            text[i] == "-"
            and i > 0
            and text[i - 1].isalpha()
            and i + 1 < n
            and text[i + 1] in {"\n", "\r"}
        ):
            j = i + 1
            while j < n and text[j] in {"\r", "\n", " ", "\t"}:
                j += 1
            if j < n and text[j].islower():
                i = j
                continue
        out_chars.append(text[i])
        idx_map.append(i)
        i += 1
    return "".join(out_chars), idx_map


def parse_references(text: str, page: int | None = None) -> list[Label]:
    """Return every figure/table reference in text, expanding ranges/lists safely."""
    norm_text, idx_map = _join_hyphenated_breaks(text)
    labels: list[Label] = []
    for match in _REF_GROUP_RE.finditer(norm_text):
        raw_kind = match.group("kind")
        kind = canonical_kind(raw_kind)
        if kind not in {"figure", "table"}:
            continue
        if _is_external_reference(norm_text, match.start()):
            continue
        is_plural = raw_kind.rstrip(".").lower().endswith("s")
        numbers = _expand_num_list(match.group("nums"), is_plural=is_plural)
        if not numbers:
            continue
        orig_start = idx_map[match.start()] if match.start() < len(idx_map) else len(text)
        orig_end = (idx_map[match.end() - 1] + 1) if match.end() > 0 and (match.end() - 1) < len(idx_map) else orig_start
        end = _line_end(text, orig_start)
        line = text[orig_start:end].strip()
        for num in numbers:
            labels.append(
                Label(
                    kind=kind,
                    number=num,
                    raw=match.group(0).strip(),
                    start=orig_start,
                    end=orig_end,
                    line=line,
                    page=page,
                )
            )
    return labels


def caption_block_span(text: str, caption: Label, max_chars: int = 800) -> tuple[int, int]:
    """Estimate the end of a multi-line caption block (stops at blank line or next label)."""
    start = caption.start
    first_line_end = _line_end(text, start)
    cursor = first_line_end
    limit = min(len(text), start + max_chars)

    while cursor < limit:
        if text[cursor:cursor + 1] != "\n":
            break
        next_start = cursor + 1
        next_end = _line_end(text, next_start)
        next_line = text[next_start:next_end]
        stripped = next_line.strip()
        if not stripped:
            break
        # Stop if next line begins another caption or a section heading
        if _CAPTION_LINE_RE.match(next_line):
            break
        if re.match(r"^(?:\d+(?:\.\d+)*\s+[A-Z\u4e00-\u9fff]|#{1,4}\s)", stripped):
            break
        # Heuristic: if first line already ended with a sentence terminator AND next line looks
        # like a new body paragraph starting with body reference or standard prose, stop when
        # it is not an explicit continuation like "continued in..."
        if re.search(r"[.。!?！？]$", text[start:cursor].rstrip()):
            if not re.match(r"^(?:continued|note:|notes?:|source:|注[：:])", stripped, re.IGNORECASE):
                break
        # Stop before body-reference lead-in lines even when title line has no terminal punctuation
        # (e.g. "表 1 参数设置\n见表1。")
        if re.match(
            r"^(?:见|参见|如图|如表|由图|由表|从图|从表|在图|在表|根据表|根据图|"
            r"see\s+(?:fig|table)|as\s+shown\s+in\s+(?:fig|table)|in\s+(?:fig|table))",
            stripped,
            re.IGNORECASE,
        ):
            break
        cursor = next_end
    return (start, cursor)


def body_references(
    text: str,
    captions: Sequence[Label] | None = None,
    page: int | None = None,
) -> list[Label]:
    """Return references strictly outside full caption spans (including multi-line captions)."""
    cap_list = list(captions) if captions is not None else parse_captions(text, page=page)
    spans = [caption_block_span(text, c) for c in cap_list]
    refs: list[Label] = []
    for ref in parse_references(text, page=page):
        if any(s <= ref.start < e for s, e in spans):
            continue
        refs.append(ref)
    return refs


def label_sort_key(label: Label | tuple[str, str]) -> tuple[int, int, str]:
    kind, number = (label.kind, label.number) if isinstance(label, Label) else label
    kind_order = 0 if kind == "figure" else 1
    if number.isdigit():
        return (kind_order, int(number), "")
    return (kind_order, 10**9, number)


# ---------------------------------------------------------------------------
# PDF helpers (PyMuPDF imported lazily inside functions)
# ---------------------------------------------------------------------------

def open_pdf(path: str | Path):
    import pymupdf
    return pymupdf.open(path)


def page_size_mm(page) -> tuple[float, float]:
    return (page.rect.width * 25.4 / 72.0, page.rect.height * 25.4 / 72.0)


def text_spans(page) -> Iterator[dict]:
    for block in page.get_text("dict")["blocks"]:
        if block.get("type") != 0:
            continue
        for line in block.get("lines", []):
            for span in line.get("spans", []):
                if span.get("text", "").strip():
                    yield span


def font_report(page) -> list[dict]:
    rows = []
    doc = getattr(page, "parent", None)
    for font in page.get_fonts(full=True):
        xref, ext, ftype, basefont, name, encoding = font[:6]
        is_replacement = "lastresort" in str(basefont).lower() or "tofu" in str(basefont).lower()
        embedded = ext not in {"n/a", ""}
        type3_charprocs = False
        embed_status = "embedded" if embedded else "unembedded"
        if not embedded and str(ftype).lower() == "type3":
            if doc is not None and isinstance(xref, int) and xref > 0:
                try:
                    obj_str = doc.xref_object(xref, compressed=False)
                    if "/CharProcs" in obj_str:
                        embedded = True
                        type3_charprocs = True
                        embed_status = "type3_charprocs"
                except Exception:
                    embed_status = "unknown"
            else:
                embed_status = "unknown"
        rows.append({
            "xref": xref,
            "ext": ext,
            "type": ftype,
            "basefont": basefont,
            "name": name,
            "encoding": encoding,
            "embedded": embedded,
            "type3_charprocs": type3_charprocs,
            "embed_status": embed_status,
            "replacement": is_replacement,
        })
    return rows


def unembedded_fonts(page) -> list[dict]:
    return [row for row in font_report(page) if not row["embedded"]]


def replacement_fonts(page) -> list[dict]:
    return [row for row in font_report(page) if row["replacement"]]


def images_with_dpi(page) -> list[dict]:
    """Return every image on `page` with display size (pt/mm), pixel size, and effective DPI."""
    import pymupdf

    out = []
    for info in page.get_image_info(xrefs=True):
        box = pymupdf.Rect(info["bbox"])
        px_w = int(info.get("width") or 0)
        px_h = int(info.get("height") or 0)
        w_in = box.width / 72.0 if box.width > 0 else 0.0
        h_in = box.height / 72.0 if box.height > 0 else 0.0
        eff_dpi_x = (px_w / w_in) if w_in > 0 and px_w > 0 else 0.0
        eff_dpi_y = (px_h / h_in) if h_in > 0 and px_h > 0 else 0.0
        out.append({
            "page": page.number + 1,
            "width_pt": round(box.width, 1),
            "height_pt": round(box.height, 1),
            "width_mm": round(box.width * 25.4 / 72.0, 1),
            "height_mm": round(box.height * 25.4 / 72.0, 1),
            "px_width": px_w,
            "px_height": px_h,
            "effective_dpi_x": round(eff_dpi_x, 1),
            "effective_dpi_y": round(eff_dpi_y, 1),
        })
    return out
