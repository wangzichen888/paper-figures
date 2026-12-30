"""File-level checks for a single figure (PDF, PNG, or SVG) — P0-07, P0-10, P1-05, P1-10 fixed."""
from __future__ import annotations

from pathlib import Path
import re
import xml.etree.ElementTree as ET

from .checks import Check
from .pdf_utils import font_report, images_with_dpi, page_size_mm, text_spans


def _svg_length_mm(value: str | None) -> float | None:
    if not value:
        return None
    val = value.strip()
    for unit, factor in (
        ("mm", 1.0),
        ("cm", 10.0),
        ("in", 25.4),
        ("pt", 25.4 / 72.0),
        ("px", 25.4 / 96.0),
    ):
        if val.endswith(unit):
            try:
                return float(val[: -len(unit)]) * factor
            except ValueError:
                return None
    try:
        return float(val) * 25.4 / 96.0
    except ValueError:
        return None


def _svg_pt(value: str | None, px_to_pt: float = 0.75) -> float | None:
    if not value:
        return None
    val = value.strip()
    for unit, factor in (
        ("pt", 1.0),
        ("px", px_to_pt),
        ("in", 72.0),
        ("mm", 72.0 / 25.4),
        ("cm", 72.0 / 2.54),
    ):
        if val.endswith(unit):
            try:
                return float(val[: -len(unit)]) * factor
            except ValueError:
                return None
    try:
        return float(val) * px_to_pt
    except ValueError:
        return None


def _parse_scale_factor(transform: str | None) -> float | None:
    """Return min |scale| factor from simple `scale(...)` / `matrix(...)`, or None if complex."""
    if not transform:
        return 1.0
    scales: list[float] = []
    try:
        for m in re.finditer(r"scale\(([^)]+)\)", transform):
            nums = [float(x) for x in re.split(r"[\s,]+", m.group(1).strip()) if x]
            if nums:
                scales.append(min(abs(x) for x in nums))
        for m in re.finditer(r"matrix\(([^)]+)\)", transform):
            nums = [float(x) for x in re.split(r"[\s,]+", m.group(1).strip()) if x]
            if len(nums) == 6:
                a, b, c, d = nums[:4]
                sx = (a * a + b * b) ** 0.5
                sy = (c * c + d * d) ** 0.5
                scales.append(min(sx, sy))
    except ValueError:
        return None
    if not scales:
        # Other transforms (translate/rotate) do not scale font size
        if re.search(r"skew", transform, re.IGNORECASE):
            return None
        return 1.0
    factor = 1.0
    for s in scales:
        factor *= s
    return factor


def _extract_css_font_size_raw(style: str, px_to_pt: float = 0.75) -> tuple[float | None, str | None]:
    """Return `(resolved_pt, unsupported_reason)` from a CSS declaration block."""
    # Explicit font-size: ...
    m_all = list(re.finditer(r"font-size\s*:\s*([^;]+)", style, re.IGNORECASE))
    if m_all:
        raw_val = m_all[-1].group(1).strip().split("!important")[0].strip()
        if re.search(r"\b(?:em|rem|ex|ch|%)\b|calc\(|var\(", raw_val, re.IGNORECASE):
            return None, f"unsupported relative/dynamic CSS font-size: {raw_val!r}"
        m_num = re.fullmatch(r"([0-9.]+(?:pt|px|mm|cm|in)?)", raw_val, re.IGNORECASE)
        if m_num:
            return _svg_pt(m_num.group(1), px_to_pt=px_to_pt), None
        return None, f"unrecognized CSS font-size: {raw_val!r}"

    # CSS shorthand `font: [weight] [style] <size>[/<lh>] <family>`
    m_short = list(re.finditer(r"(?<![A-Za-z-])font\s*:\s*([^;]+)", style, re.IGNORECASE))
    if m_short:
        shorthand = m_short[-1].group(1).strip()
        if re.search(r"calc\(|var\(", shorthand, re.IGNORECASE):
            return None, f"unsupported dynamic CSS font shorthand: {shorthand!r}"
        m_sz = re.search(r"\b([0-9.]+(?:pt|px|mm|cm|in|em|rem|%))\b", shorthand, re.IGNORECASE)
        if m_sz:
            tok = m_sz.group(1)
            if tok.lower().endswith(("em", "rem", "%")):
                return None, f"unsupported relative CSS font shorthand size: {tok!r}"
            return _svg_pt(tok, px_to_pt=px_to_pt), None
    return None, None


def _parse_svg_stylesheet(css_text: str, px_to_pt: float) -> tuple[list[tuple[list[str], tuple[int, int, int], float | None, str | None, int]], str | None]:
    """Parse simple CSS rules into `(chain, specificity, pt, unsupported_reason, order)` tuples.

    Supports `*`, tag (`text`, `g`), class (`.t`, `text.t`), `#id`, comma selector lists,
    and space-separated descendant chains (`g .t`). Flags `@import` / external URLs as unsupported.
    """
    cleaned = re.sub(r"/\*.*?\*/", "", css_text, flags=re.DOTALL)
    if re.search(r"@import\b", cleaned, re.IGNORECASE):
        return [], "external @import stylesheet is not fetched offline"
    rules: list[tuple[list[str], tuple[int, int, int], float | None, str | None, int]] = []
    order = 0
    for m in re.finditer(r"([^{}]+)\{([^{}]*)\}", cleaned):
        sel_block = m.group(1).strip()
        decls = m.group(2).strip()
        if sel_block.startswith("@"):
            if "font-size" in decls.lower() or re.search(r"(?<![A-Za-z-])font\s*:", decls, re.IGNORECASE):
                return [], f"unsupported CSS at-rule with font sizing: {sel_block[:40]!r}"
            continue
        pt, unsup = _extract_css_font_size_raw(decls, px_to_pt=px_to_pt)
        if pt is None and unsup is None:
            continue
        for raw_sel in sel_block.split(","):
            sel = raw_sel.strip()
            if not sel:
                continue
            if any(ch in sel for ch in (">", "+", "~", "[", ":")):
                # Mark complex combinator/pseudo selector so we don't misattribute font sizes
                rules.append(([sel], (0, 0, 0), None, f"unsupported CSS selector: {sel!r}", order))
                order += 1
                continue
            parts = [p for p in sel.split() if p]
            if not parts:
                continue
            ids = cls = tags = 0
            for part in parts:
                ids += len(re.findall(r"#[A-Za-z0-9_-]+", part))
                cls += len(re.findall(r"\.[A-Za-z0-9_-]+", part))
                tag_m = re.match(r"^([A-Za-z][A-Za-z0-9_-]*)", part)
                if tag_m:
                    tags += 1
            rules.append((parts, (ids, cls, tags), pt, unsup, order))
            order += 1
    return rules, None


def _match_simple_selector(token: str, node: ET.Element) -> bool:
    if token == "*":
        return True
    if any(ch in token for ch in (">", "+", "~", "[", ":")):
        return False
    local_tag = node.tag.split("}")[-1].lower()
    tag_m = re.match(r"^([A-Za-z][A-Za-z0-9_-]*)", token)
    if tag_m and tag_m.group(1).lower() != local_tag:
        return False
    node_id = (node.get("id") or "").strip()
    for id_req in re.findall(r"#([A-Za-z0-9_-]+)", token):
        if node_id != id_req:
            return False
    node_classes = set((node.get("class") or "").split())
    for cls_req in re.findall(r"\.([A-Za-z0-9_-]+)", token):
        if cls_req not in node_classes:
            return False
    return True


def _match_selector_chain(chain: list[str], ancestors: list[ET.Element]) -> bool:
    """Match a descendant selector chain ending on `ancestors[-1]`."""
    if not chain or not ancestors:
        return False
    if not _match_simple_selector(chain[-1], ancestors[-1]):
        return False
    idx = len(ancestors) - 2
    for part in reversed(chain[:-1]):
        found = False
        while idx >= 0:
            if _match_simple_selector(part, ancestors[idx]):
                found = True
                idx -= 1
                break
            idx -= 1
        if not found:
            return False
    return True


def classify_figure_content(path: str | Path) -> str:
    """Classify a single figure file as `vector`, `mixed`, `raster`, or `unknown`."""
    p = Path(path)
    if not p.exists():
        return "unknown"
    suf = p.suffix.lower()
    if suf == ".png":
        return "raster"
    if suf == ".pdf":
        try:
            import pymupdf
            with pymupdf.open(p) as doc:
                total_images = 0
                total_drawings = 0
                total_text = 0
                for page in doc:
                    total_images += len(page.get_image_info(xrefs=True))
                    total_drawings += len(page.get_drawings())
                    total_text += sum(1 for _ in text_spans(page))
                if total_images == 0 and (total_drawings > 0 or total_text > 0):
                    return "vector"
                if total_images > 0 and (total_drawings > 0 or total_text > 0):
                    return "mixed"
                if total_images > 0:
                    return "raster"
                return "unknown"
        except Exception:
            return "unknown"
    if suf == ".svg":
        try:
            root = ET.parse(p).getroot()
            if not root.tag.lower().endswith("svg"):
                return "unknown"
            has_img = any(n.tag.endswith("image") for n in root.iter())
            has_vec = any(
                n.tag.split("}")[-1] in {"path", "line", "rect", "circle", "polyline", "polygon", "text"}
                for n in root.iter()
            )
            if has_img and has_vec:
                return "mixed"
            if has_img:
                return "raster"
            if has_vec:
                return "vector"
            return "unknown"
        except Exception:
            return "unknown"
    return "unknown"


def _check_pdf(
    path: Path,
    min_width_mm: float,
    min_font_pt: float,
    require_vector: bool,
    min_dpi: float = 300.0,
) -> list[Check]:
    import pymupdf

    checks: list[Check] = []
    try:
        doc = pymupdf.open(path)
    except Exception as exc:
        return [Check("FAIL", f"{path.name} open", str(exc), file=str(path), rule="figure.pdf.open")]

    with doc:
        checks.append(Check("PASS", f"{path.name} pages", str(len(doc)), file=str(path), rule="figure.pdf.pages"))
        for page in doc:
            loc = f"page {page.number + 1}"
            width, height = page_size_mm(page)
            checks.append(Check(
                "PASS" if width >= min_width_mm else "FAIL",
                f"{path.name} p{page.number + 1} width",
                f"{width:.1f} x {height:.1f} mm (min {min_width_mm:.1f} mm)",
                file=str(path), location=loc, rule="figure.pdf.width",
            ))

            imgs = images_with_dpi(page)
            drawings = len(page.get_drawings())
            kind = "vector" if not imgs else ("mixed" if drawings > 0 else "raster")
            if imgs:
                low_dpi = [
                    im for im in imgs
                    if min(im["effective_dpi_x"], im["effective_dpi_y"]) < min_dpi
                ]
                if require_vector:
                    checks.append(Check(
                        "WARN",
                        f"{path.name} p{page.number + 1} vector",
                        f"{kind}: {len(imgs)} raster image(s) (e.g. {imgs[0]['width_mm']}x{imgs[0]['height_mm']} mm, "
                        f"eff DPI {imgs[0]['effective_dpi_x']}x{imgs[0]['effective_dpi_y']})",
                        file=str(path), location=loc, rule="figure.pdf.vector",
                    ))
                else:
                    checks.append(Check(
                        "PASS",
                        f"{path.name} p{page.number + 1} vector",
                        f"{kind}: {len(imgs)} raster image(s)",
                        file=str(path), location=loc, rule="figure.pdf.vector",
                    ))
                if low_dpi:
                    worst = min(low_dpi, key=lambda im: min(im["effective_dpi_x"], im["effective_dpi_y"]))
                    checks.append(Check(
                        "WARN",
                        f"{path.name} p{page.number + 1} raster dpi",
                        f"{len(low_dpi)} embedded raster(s) below {min_dpi:.0f} DPI "
                        f"(lowest: {worst['effective_dpi_x']}x{worst['effective_dpi_y']} DPI at "
                        f"{worst['width_mm']}x{worst['height_mm']} mm)",
                        file=str(path), location=loc, rule="figure.pdf.raster_dpi",
                    ))
            else:
                checks.append(Check(
                    "PASS",
                    f"{path.name} p{page.number + 1} vector",
                    f"{kind}: 0 raster image(s)",
                    file=str(path), location=loc, rule="figure.pdf.vector",
                ))

            fonts = font_report(page)
            unembedded = [f["basefont"] for f in fonts if not f["embedded"]]
            checks.append(Check(
                "PASS" if not unembedded else "FAIL",
                f"{path.name} p{page.number + 1} fonts embedded",
                "all embedded" if not unembedded else f"unembedded: {unembedded[:5]}",
                file=str(path), location=loc, rule="figure.pdf.fonts_embedded",
            ))

            replacements = [f["basefont"] for f in fonts if f["replacement"]]
            if replacements:
                checks.append(Check(
                    "FAIL",
                    f"{path.name} p{page.number + 1} replacement fonts",
                    f"fallback/replacement font detected (missing glyphs likely): {replacements}",
                    file=str(path), location=loc, rule="figure.pdf.replacement_fonts",
                ))

            sizes = [span["size"] for span in text_spans(page)]
            if sizes:
                checks.append(Check(
                    "PASS" if min(sizes) >= min_font_pt else "WARN",
                    f"{path.name} p{page.number + 1} min font",
                    f"{min(sizes):.1f} pt (min {min_font_pt:.1f} pt)",
                    file=str(path), location=loc, rule="figure.pdf.min_font",
                ))
            else:
                checks.append(Check(
                    "UNKNOWN",
                    f"{path.name} p{page.number + 1} min font",
                    "no extractable text spans (text may be outlined or absent)",
                    file=str(path), location=loc, rule="figure.pdf.min_font", coverage="unverified",
                ))

            checks.append(Check(
                "PASS" if drawings else "WARN",
                f"{path.name} p{page.number + 1} drawings",
                str(drawings),
                file=str(path), location=loc, rule="figure.pdf.drawings",
            ))
    return checks


def _check_png(
    path: Path,
    min_width_mm: float,
    min_dpi: float = 300.0,
    target_width_mm: float | None = None,
) -> list[Check]:
    try:
        from PIL import Image
    except ImportError as exc:
        return [Check(
            "FAIL", f"{path.name} pillow",
            f"Pillow required for PNG checks: {exc}",
            file=str(path), rule="figure.png.dependency",
        )]

    checks: list[Check] = []
    try:
        img = Image.open(path)
        img.load()
    except Exception as exc:
        return [Check("FAIL", f"{path.name} open", str(exc), file=str(path), rule="figure.png.open")]

    with img:
        raw_dpi = img.info.get("dpi")
        has_dpi = (
            isinstance(raw_dpi, (tuple, list))
            and len(raw_dpi) >= 2
            and raw_dpi[0] is not None
            and raw_dpi[1] is not None
            and float(raw_dpi[0]) > 0
            and float(raw_dpi[1]) > 0
        )

        if target_width_mm is not None and target_width_mm > 0:
            checks.append(Check(
                "PASS" if target_width_mm >= min_width_mm else "WARN",
                f"{path.name} width",
                f"target insertion width {target_width_mm:.1f} mm (min {min_width_mm:.1f} mm)",
                file=str(path), rule="figure.png.width",
            ))
            eff_dpi = img.width / (target_width_mm / 25.4)
            checks.append(Check(
                "PASS" if eff_dpi >= min_dpi else "WARN",
                f"{path.name} effective dpi",
                f"{eff_dpi:.1f} dpi at target {target_width_mm:.1f} mm ({img.width}x{img.height} px)",
                file=str(path), rule="figure.png.effective_dpi",
            ))
            if has_dpi:
                dpi_x, dpi_y = float(raw_dpi[0]), float(raw_dpi[1])
                checks.append(Check(
                    "PASS" if min(dpi_x, dpi_y) >= min_dpi else "WARN",
                    f"{path.name} dpi",
                    f"metadata x={dpi_x:.0f}, y={dpi_y:.0f} (recommended >= {min_dpi:.0f})",
                    file=str(path), rule="figure.png.dpi",
                ))
        elif has_dpi:
            dpi_x, dpi_y = float(raw_dpi[0]), float(raw_dpi[1])
            width_mm = img.width / dpi_x * 25.4
            checks.append(Check(
                "PASS" if width_mm >= min_width_mm else "WARN",
                f"{path.name} width",
                f"{width_mm:.1f} mm at {dpi_x:.0f}x{dpi_y:.0f} dpi",
                file=str(path), rule="figure.png.width",
            ))
            dpi_min = min(dpi_x, dpi_y)
            dpi_status = "PASS" if dpi_min >= min_dpi else "WARN"
            checks.append(Check(
                dpi_status,
                f"{path.name} dpi",
                f"x={dpi_x:.0f}, y={dpi_y:.0f} (recommended >= {min_dpi:.0f})",
                file=str(path), rule="figure.png.dpi",
            ))
        else:
            checks.append(Check(
                "UNKNOWN",
                f"{path.name} dpi",
                f"no DPI metadata in PNG ({img.width}x{img.height} px); pass target_width_mm to compute effective DPI",
                file=str(path), rule="figure.png.dpi", coverage="unverified",
            ))

        # Check actual transparency (do NOT falsely flag opaque white RGBA!)
        has_transparency = False
        if img.mode in {"RGBA", "LA"}:
            alpha = img.getchannel("A")
            min_alpha, _ = alpha.getextrema()
            has_transparency = min_alpha < 255
        elif img.mode == "P" and "transparency" in img.info:
            rgba = img.convert("RGBA")
            min_alpha, _ = rgba.getchannel("A").getextrema()
            has_transparency = min_alpha < 255

        checks.append(Check(
            "WARN" if has_transparency else "PASS",
            f"{path.name} background",
            "transparent pixels detected (alpha < 255); opaque white recommended"
            if has_transparency
            else f"opaque ({img.mode})",
            file=str(path), rule="figure.png.background",
        ))

        # Separate border background color check (catches opaque black / colored backgrounds)
        if not has_transparency:
            rgb = img.convert("RGB")
            w, h = rgb.size
            border_pixels: list[tuple[int, int, int]] = []
            step_x = max(1, w // 100)
            step_y = max(1, h // 100)
            for x in range(0, w, step_x):
                border_pixels.append(rgb.getpixel((x, 0)))
                border_pixels.append(rgb.getpixel((x, h - 1)))
            for y in range(0, h, step_y):
                border_pixels.append(rgb.getpixel((0, y)))
                border_pixels.append(rgb.getpixel((w - 1, y)))
            non_white = sum(1 for r, g, b in border_pixels if min(r, g, b) < 245)
            non_white_frac = (non_white / len(border_pixels)) if border_pixels else 0.0
            checks.append(Check(
                "WARN" if non_white_frac > 0.2 else "PASS",
                f"{path.name} background color",
                f"non-white border background ({non_white_frac * 100:.1f}% non-white border pixels)"
                if non_white_frac > 0.2
                else "white border background",
                file=str(path), rule="figure.png.background_color",
            ))

    # P1-06: Include grayscale luminance-spread check directly in single-figure PNG check
    checks.append(check_grayscale_contrast(path))
    return checks


def _check_svg(path: Path, min_width_mm: float, min_font_pt: float) -> list[Check]:
    checks: list[Check] = []
    try:
        root = ET.parse(path).getroot()
    except Exception as exc:
        return [Check("FAIL", f"{path.name} parse", str(exc), file=str(path), rule="figure.svg.parse")]

    local_root_tag = root.tag.split("}")[-1].lower()
    if local_root_tag != "svg":
        return [Check(
            "FAIL",
            f"{path.name} root",
            f"expected <svg> root element, got <{local_root_tag}>",
            file=str(path),
            rule="figure.svg.root",
        )]

    width = _svg_length_mm(root.get("width"))
    height = _svg_length_mm(root.get("height"))
    if width is None and root.get("viewBox"):
        parts = re.split(r"[\s,]+", root.get("viewBox", "").strip())
        if len(parts) == 4:
            width = _svg_length_mm(parts[2])
            height = _svg_length_mm(parts[3])

    if width is None:
        checks.append(Check(
            "UNKNOWN", f"{path.name} width", "missing width and viewBox",
            file=str(path), rule="figure.svg.width", coverage="unverified",
        ))
    else:
        checks.append(Check(
            "PASS" if width >= min_width_mm else "WARN",
            f"{path.name} width",
            f"{width:.1f} x {height:.1f} mm" if height else f"{width:.1f} mm",
            file=str(path), rule="figure.svg.width",
        ))

    text_nodes = [n for n in root.iter() if n.tag.endswith("text")]
    image_nodes = [n for n in root.iter() if n.tag.endswith("image")]
    checks.append(Check(
        "PASS" if text_nodes else "WARN",
        f"{path.name} text as text",
        f"{len(text_nodes)} text node(s)" if text_nodes else "0 text nodes (outlined or no text)",
        file=str(path), rule="figure.svg.text",
    ))
    checks.append(Check(
        "WARN" if image_nodes else "PASS",
        f"{path.name} vector",
        f"{len(image_nodes)} raster image(s)",
        file=str(path), rule="figure.svg.vector",
    ))

    # Determine true user-unit (px) -> pt scale from <svg width="..." viewBox="...">
    # For Matplotlib SVGs: width is in pt and viewBox width matches it 1:1 -> 1 px == 1.0 pt!
    px_to_pt = 0.75
    if width is not None and root.get("viewBox"):
        vb_parts = re.split(r"[\s,]+", root.get("viewBox", "").strip())
        if len(vb_parts) == 4:
            try:
                vb_w = float(vb_parts[2])
                if vb_w > 0:
                    width_pt = width * 72.0 / 25.4
                    px_to_pt = width_pt / vb_w
            except ValueError:
                pass

    # Parse embedded <style> rules WITHOUT blindly mixing unused rule sizes into effective_sizes (P1-05)
    css_rules: list[tuple[list[str], tuple[int, int, int], float | None, str | None, int]] = []
    unsupported_reason: str | None = None
    for el in root.iter():
        el_tag = el.tag.split("}")[-1].lower()
        if el_tag == "style" and el.text:
            parsed_rules, err = _parse_svg_stylesheet(el.text, px_to_pt=px_to_pt)
            if err:
                unsupported_reason = err
            else:
                css_rules.extend(parsed_rules)
        elif el_tag == "link" and (el.get("rel") or "").lower() == "stylesheet":
            unsupported_reason = "external <link rel='stylesheet'> is not fetched offline"

    # Walk tree tracking element ancestors, cumulative scale transforms & CSS specificity/inheritance
    effective_sizes: list[float] = []
    has_uncomputed_transform = False

    def resolve_node_font(node: ET.Element, ancestors: list[ET.Element], inherited_pt: float | None) -> tuple[float | None, str | None]:
        # Precedence: 1. inline style > 2. matching <style> rule (specificity, order) > 3. XML font-size attr > 4. inherited
        style_attr = node.get("style", "")
        if style_attr:
            inl_pt, inl_unsup = _extract_css_font_size_raw(style_attr, px_to_pt=px_to_pt)
            if inl_unsup:
                return None, inl_unsup
            if inl_pt is not None:
                return inl_pt, None

        best_key: tuple[tuple[int, int, int], int] | None = None
        best_pt: float | None = None
        best_unsup: str | None = None
        for chain, spec, pt, unsup, order in css_rules:
            if _match_selector_chain(chain, ancestors):
                cand_key = (spec, order)
                if best_key is None or cand_key >= best_key:
                    best_key = cand_key
                    best_pt = pt
                    best_unsup = unsup
        if best_key is not None:
            if best_unsup:
                return None, best_unsup
            if best_pt is not None:
                return best_pt, None

        raw_attr = node.get("font-size")
        if raw_attr is not None:
            attr_str = raw_attr.strip()
            if re.search(r"\b(?:em|rem|ex|ch|%)\b|calc\(|var\(", attr_str, re.IGNORECASE):
                return None, f"unsupported relative/dynamic font-size attribute: {attr_str!r}"
            attr_pt = _svg_pt(attr_str, px_to_pt=px_to_pt)
            if attr_pt is not None:
                return attr_pt, None

        return inherited_pt, None

    def walk(
        node: ET.Element,
        ancestors: list[ET.Element],
        parent_scale: float | None,
        inherited_font_pt: float | None,
    ) -> None:
        nonlocal has_uncomputed_transform, unsupported_reason
        node_scale = _parse_scale_factor(node.get("transform"))
        if parent_scale is None or node_scale is None:
            curr_scale = None
        else:
            curr_scale = parent_scale * node_scale

        curr_ancestors = [*ancestors, node]
        curr_font_pt, node_unsup = resolve_node_font(node, curr_ancestors, inherited_font_pt)

        local_tag = node.tag.split("}")[-1].lower()
        is_text_bearing = local_tag in {"text", "tspan", "textpath"}
        has_visible_text = bool((node.text or "").strip())

        if is_text_bearing and has_visible_text:
            if node_unsup:
                unsupported_reason = unsupported_reason or node_unsup
            elif curr_font_pt is not None:
                if curr_scale is None:
                    has_uncomputed_transform = True
                else:
                    effective_sizes.append(curr_font_pt * curr_scale)

        for child in node:
            walk(child, curr_ancestors, curr_scale, curr_font_pt)

    walk(root, [], 1.0, None)

    if unsupported_reason:
        checks.append(Check(
            "UNKNOWN", f"{path.name} min font",
            f"cannot reliably evaluate SVG CSS font size: {unsupported_reason}",
            file=str(path), rule="figure.svg.min_font", coverage="unverified",
        ))
    elif has_uncomputed_transform:
        checks.append(Check(
            "UNKNOWN", f"{path.name} min font",
            "complex SVG transform prevents exact effective font-size calculation",
            file=str(path), rule="figure.svg.min_font", coverage="unverified",
        ))
    elif effective_sizes:
        min_eff = min(effective_sizes)
        checks.append(Check(
            "PASS" if min_eff >= min_font_pt else "WARN",
            f"{path.name} min font",
            f"{min_eff:.1f} pt (effective, min {min_font_pt:.1f} pt)",
            file=str(path), rule="figure.svg.min_font",
        ))
    elif not text_nodes:
        checks.append(Check(
            "UNKNOWN", f"{path.name} min font",
            "no <text> nodes found (outlined text cannot be font-size verified)",
            file=str(path), rule="figure.svg.min_font", coverage="unverified",
        ))
    else:
        checks.append(Check(
            "UNKNOWN", f"{path.name} min font",
            "text nodes present without explicit font-size (inherited/external CSS)",
            file=str(path), rule="figure.svg.min_font", coverage="unverified",
        ))
    return checks


def check_grayscale_contrast(png_path: str | Path, min_spread: float = 25.0) -> Check:
    """Measure global foreground luminance spread (p90-p10) when converted to grayscale.

    Note: This checks overall foreground luminance span only; it does NOT prove
    individual data series are distinguishable from each other in grayscale print.
    """
    import numpy as np
    from PIL import Image

    p = Path(png_path)
    if not p.is_file():
        return Check("FAIL", f"{p.name} grayscale", f"missing file: {p}", file=str(p), rule="figure.png.grayscale_contrast")
    try:
        arr = np.asarray(Image.open(p).convert("L"), dtype=float)
    except Exception as exc:
        return Check("FAIL", f"{p.name} grayscale", str(exc), file=str(p), rule="figure.png.grayscale_contrast")

    fg = arr[arr < 245.0]
    if fg.size < 20:
        return Check(
            "UNKNOWN", f"{p.name} grayscale", "insufficient foreground pixels",
            file=str(p), rule="figure.png.grayscale_contrast", coverage="unverified",
        )
    p10, p90 = float(np.percentile(fg, 10)), float(np.percentile(fg, 90))
    spread = p90 - p10
    status = "PASS" if spread >= min_spread else "WARN"
    return Check(
        status,
        f"{p.name} grayscale",
        f"global foreground luminance spread p90-p10 = {spread:.1f} "
        f"(min {min_spread:.0f}; p10={p10:.0f}, p90={p90:.0f}; does not verify per-series separability)",
        file=str(p),
        rule="figure.png.grayscale_contrast",
    )


def check_figure(
    path: str | Path,
    min_width_mm: float = 70.0,
    min_font_pt: float = 6.0,
    require_vector: bool = True,
    min_dpi: float = 300.0,
    target_width_mm: float | None = None,
) -> list[Check]:
    """Check one figure file (PDF, PNG, or SVG)."""
    p = Path(path)
    if not p.exists() or not p.is_file():
        return [Check("FAIL", f"figure {p.name}", f"missing file: {p}", file=str(p), rule="figure.missing")]
    suf = p.suffix.lower()
    if suf == ".pdf":
        return _check_pdf(p, min_width_mm, min_font_pt, require_vector, min_dpi=min_dpi)
    if suf == ".png":
        return _check_png(p, min_width_mm, min_dpi=min_dpi, target_width_mm=target_width_mm)
    if suf == ".svg":
        return _check_svg(p, min_width_mm, min_font_pt)
    return [Check(
        "FAIL", f"figure {p.name}", f"unsupported figure format: {suf or '(none)'}",
        file=str(p), rule="figure.unsupported",
    )]
