"""Shared Matplotlib style, 3 publication themes, width-aware typography, and safe export."""
from __future__ import annotations

from contextlib import contextmanager
from dataclasses import dataclass, field
import hashlib
import json
import math
from pathlib import Path
from typing import Any, Iterable, Iterator
import warnings

import matplotlib as mpl
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.ft2font import FT2Font

WIDTH_FULL_MM = 146.4  # Standard A4 manuscript text width
WIDTH_HALF_MM = 71.0   # Single-column / half width
MM = 1.0 / 25.4

# Okabe-Ito derived palette extended to 8 distinct colorblind-friendly series hues.
PALETTE = {
    "blue": "#0B5D8A",
    "orange": "#C85A17",
    "green": "#00896B",
    "purple": "#9E5A8B",
    "sky": "#4393C3",
    "yellow": "#D49A1A",
    "teal": "#00757A",
    "brown": "#7C5147",
    "grey": "#667085",
    "muted": "#8A98A6",
    "light": "#E6EBF0",
    "ink": "#1F2933",
    "red": "#B2182B",
}

SERIES_COLORS = [
    PALETTE["blue"],
    PALETTE["orange"],
    PALETTE["green"],
    PALETTE["purple"],
    PALETTE["sky"],
    PALETTE["yellow"],
    PALETTE["teal"],
    PALETTE["brown"],
]

MARKERS = ["o", "s", "^", "D", "v", "P", "X", "*"]
LINESTYLES = ["-", "--", "-.", ":", (0, (5, 2, 1, 2)), (0, (3, 1.5))]

# Regular + bold capable CJK fonts first (NEVER include DejaVu Serif here).
CJK_FONTS = [
    "Noto Serif CJK SC",
    "Source Han Serif SC",
    "Microsoft YaHei",
    "STSong",
    "SimSun",
    "Noto Sans CJK SC",
    "Songti SC",
    "PingFang SC",
    "Hiragino Sans GB",
    "Heiti SC",
]

CJK_SANS_FONTS = [
    "Microsoft YaHei",
    "Noto Sans CJK SC",
    "PingFang SC",
    "SimHei",
    "STSong",
    "SimSun",
    "Heiti SC",
]

LATIN_FONTS = [
    "Times New Roman",
    "Georgia",
    "DejaVu Serif",
    "Liberation Serif",
]

LATIN_SANS_FONTS = [
    "Arial",
    "DejaVu Sans",
    "Liberation Sans",
    "Segoe UI",
]

# Three cohesive, self-implemented scientific themes (VIS-04).
THEMES: dict[str, dict[str, Any]] = {
    "journal": {
        "family": "serif",
        "font_latin": "Times New Roman",
        "font_cjk": "Microsoft YaHei",
        "primary": "#0B5D8A",
        "accent": "#C85A17",
        "muted": "#7A8A99",
        "reference": "#6B7280",
        "grid": "#E5E9F0",
        "grid_ls": "-",
        "grid_alpha": 0.9,
        "axis": "#4B5563",
        "ink": "#1F2933",
        "cmap": "Blues",
        "series": ["#0B5D8A", "#C85A17", "#00896B", "#9E5A8B", "#4393C3", "#D49A1A", "#00757A", "#7C5147"],
        "linestyles": ["-", "--", "-.", ":", (0, (5, 2)), (0, (3, 1.5, 1, 1.5))],
        "markers": ["o", "s", "^", "D", "v", "P", "X", "*"],
        "lw_main": 1.8,
        "lw_secondary": 1.35,
        "lw_ref": 0.9,
        "lw_axis": 0.65,
        "spine_color": "#52606D",
        "highlight_bg": "#EDF5FA",
        "flow_fills": {
            "input": "#F1F5F9",
            "process": "#EBF3F8",
            "branch": "#F8FAFC",
            "output": "#E8F4F0",
        },
        "flow_edges": {
            "input": "#64748B",
            "process": "#0B5D8A",
            "branch": "#475569",
            "output": "#00896B",
        },
    },
    "engineering": {
        "family": "sans-serif",
        "font_latin": "Arial",
        "font_cjk": "Microsoft YaHei",
        "primary": "#111827",
        "accent": "#374151",
        "muted": "#6B7280",
        "reference": "#4B5563",
        "grid": "#D1D5DB",
        "grid_ls": ":",
        "grid_alpha": 0.85,
        "axis": "#1F2937",
        "ink": "#111827",
        "cmap": "Greys",
        "series": ["#111827", "#52525B", "#0F4C81", "#71717A", "#334155", "#6B7280", "#1E293B", "#94A3B8"],
        "linestyles": ["-", "--", "-.", ":", (0, (6, 2)), (0, (3, 1, 1, 1))],
        "markers": ["o", "s", "^", "D", "v", "P", "X", "*"],
        "lw_main": 1.8,
        "lw_secondary": 1.4,
        "lw_ref": 0.95,
        "lw_axis": 0.75,
        "spine_color": "#1F2937",
        "highlight_bg": "#F3F4F6",
        "flow_fills": {
            "input": "#F9FAFB",
            "process": "#F3F4F6",
            "branch": "#FFFFFF",
            "output": "#E5E7EB",
        },
        "flow_edges": {
            "input": "#374151",
            "process": "#111827",
            "branch": "#4B5563",
            "output": "#111827",
        },
    },
    "competition": {
        "family": "sans-serif",
        "font_latin": "Arial",
        "font_cjk": "Microsoft YaHei",
        "primary": "#0072B2",
        "accent": "#D55E00",
        "muted": "#7B8A97",
        "reference": "#5A6B7A",
        "grid": "#E6ECEF",
        "grid_ls": "-",
        "grid_alpha": 0.9,
        "axis": "#374151",
        "ink": "#1B2430",
        "cmap": "Blues",
        "series": ["#0072B2", "#D55E00", "#009E73", "#CC79A7", "#56B4E9", "#E69F00", "#008080", "#8C564B"],
        "linestyles": ["-", "--", "-.", ":", (0, (5, 2)), (0, (2, 1.5))],
        "markers": ["o", "s", "^", "D", "v", "P", "X", "*"],
        "lw_main": 2.0,
        "lw_secondary": 1.45,
        "lw_ref": 0.95,
        "lw_axis": 0.7,
        "spine_color": "#4A5568",
        "highlight_bg": "#FEF3EA",
        "flow_fills": {
            "input": "#F0F4F8",
            "process": "#E6F2F9",
            "branch": "#F8FAFC",
            "output": "#FDF0E7",
        },
        "flow_edges": {
            "input": "#5A6B7A",
            "process": "#0072B2",
            "branch": "#64748B",
            "output": "#D55E00",
        },
    },
    "nature": {
        "family": "sans-serif",
        "font_latin": "Arial",
        "font_cjk": "Microsoft YaHei",
        "primary": "#0072B2",
        "accent": "#E64B35",
        "muted": "#8491B4",
        "reference": "#5C6773",
        "grid": "#E8EDF2",
        "grid_ls": "-",
        "grid_alpha": 0.9,
        "axis": "#3B4252",
        "ink": "#1C2430",
        "cmap": "YlGnBu",
        "series": ["#0072B2", "#E64B35", "#00A087", "#3C5488", "#F39B7F", "#8491B4", "#91D1C2", "#7E6148"],
        "linestyles": ["-", "--", "-.", ":", (0, (5, 2)), (0, (3, 1.5, 1, 1.5))],
        "markers": ["o", "s", "^", "D", "v", "P", "X", "*"],
        "lw_main": 1.85,
        "lw_secondary": 1.35,
        "lw_ref": 0.85,
        "lw_axis": 0.65,
        "spine_color": "#434C5E",
        "highlight_bg": "#EDF7F5",
        "flow_fills": {
            "input": "#F3F6FA",
            "process": "#EBF4FA",
            "branch": "#F8FAFC",
            "output": "#EDF7F5",
        },
        "flow_edges": {
            "input": "#5C6773",
            "process": "#0072B2",
            "branch": "#3C5488",
            "output": "#00A087",
        },
    },
    "ieee": {
        "family": "serif",
        "font_latin": "Times New Roman",
        "font_cjk": "Microsoft YaHei",
        "primary": "#1B365D",
        "accent": "#B22222",
        "muted": "#6E7B8B",
        "reference": "#4A5568",
        "grid": "#DCE1E7",
        "grid_ls": ":",
        "grid_alpha": 0.9,
        "axis": "#222222",
        "ink": "#111111",
        "cmap": "Blues",
        "series": ["#1B365D", "#B22222", "#2E6B4E", "#6B4C9A", "#B87333", "#4A6572", "#333333", "#7F8C8D"],
        "linestyles": ["-", "--", "-.", ":", (0, (6, 2)), (0, (3, 1, 1, 1))],
        "markers": ["o", "s", "^", "D", "v", "P", "X", "*"],
        "lw_main": 1.65,
        "lw_secondary": 1.25,
        "lw_ref": 0.85,
        "lw_axis": 0.75,
        "spine_color": "#222222",
        "highlight_bg": "#F2F4F8",
        "flow_fills": {
            "input": "#F5F7FA",
            "process": "#EDF1F6",
            "branch": "#FFFFFF",
            "output": "#F7EFEF",
        },
        "flow_edges": {
            "input": "#4A5568",
            "process": "#1B365D",
            "branch": "#333333",
            "output": "#B22222",
        },
    },
}

# Venue-specific layout & typography presets (mm column widths).
VENUES: dict[str, dict[str, Any]] = {
    "nature": {"width_full_mm": 180.0, "width_half_mm": 89.0, "theme": "nature", "base_size": 8.0, "dpi": 320},
    "science": {"width_full_mm": 178.0, "width_half_mm": 85.0, "theme": "nature", "base_size": 8.0, "dpi": 320},
    "ieee": {"width_full_mm": 181.6, "width_half_mm": 88.9, "theme": "ieee", "base_size": 8.0, "dpi": 320},
    "neurips": {"width_full_mm": 139.7, "width_half_mm": 67.5, "theme": "journal", "base_size": 8.0, "dpi": 320},
    "icml": {"width_full_mm": 171.5, "width_half_mm": 82.6, "theme": "journal", "base_size": 8.0, "dpi": 320},
    "mcm": {"width_full_mm": 146.4, "width_half_mm": 71.0, "theme": "competition", "base_size": 8.0, "dpi": 320},
    "slides": {"width_full_mm": 240.0, "width_half_mm": 116.0, "theme": "competition", "base_size": 11.0, "dpi": 300},
}

VALID_THEMES = frozenset(THEMES)
VALID_VENUES = frozenset(VENUES)
VALID_FONT_WEIGHTS = frozenset({
    "normal", "regular", "book", "medium", "semibold", "demibold",
    "bold", "heavy", "black", "light", "ultralight", "extrabold",
})

_ACTIVE_STYLES: list["FigureStyle"] = []


@dataclass
class FigureStyle:
    width_full_mm: float = WIDTH_FULL_MM
    width_half_mm: float = WIDTH_HALF_MM
    font_latin: str = "Times New Roman"
    font_cjk: str = "Microsoft YaHei"
    font_path: str | None = None
    font_weight: str = "normal"
    base_size: float = 8.0
    lang: str = "en"
    theme: str = "journal"
    palette: dict[str, str] = field(default_factory=lambda: dict(PALETTE))
    svg: bool = False
    grid_color: str = "#E5E9F0"
    dpi: int = 320
    venue: str | None = None
    source: str = "builtin-default"
    profile_name: str = "builtin-default"
    profile_sha256: str = ""


def get_theme_spec(theme: str | None = None) -> dict[str, Any]:
    name = (theme or current_style().theme or "journal").strip().lower()
    if name not in THEMES:
        raise ValueError(f"unknown theme {name!r}; choose from {sorted(VALID_THEMES)}")
    return THEMES[name]


def _validate_venue(value: Any, source: str = "") -> str:
    ctx = f"{source}: " if source else ""
    name = _validate_str(value, "venue", source=source).lower()
    if name not in VALID_VENUES:
        raise ValueError(f"{ctx}unknown venue {name!r}; allowed: {sorted(VALID_VENUES)}")
    return name


def layout_metrics(width_mm: float | None = None) -> dict[str, Any]:
    """Width-aware typography & sizing guaranteeing all readable text >= 6.2 pt even at 71 mm."""
    active = current_style()
    w = active.width_full_mm if width_mm is None else float(width_mm)
    narrow = w < 95.0
    scale = (active.base_size / 8.0) if active.base_size >= 10.5 else 1.0
    if narrow:
        base = {
            "narrow": True,
            "title": 7.9,
            "label": 7.0,
            "tick": 6.4,
            "value": 6.4,
            "note": 6.2,
            "legend": 6.3,
            "panel": 8.2,
            "cell_primary": 7.4,
            "cell_secondary": 6.2,
            "ref_label": 6.2,
            "marker_ms": 4.6,
            "marker_highlight_ms": 5.4,
        }
    else:
        base = {
            "narrow": False,
            "title": 9.0,
            "label": 8.0,
            "tick": 7.3,
            "value": 7.4,
            "note": 6.8,
            "legend": 7.2,
            "panel": 9.2,
            "cell_primary": 8.8,
            "cell_secondary": 6.7,
            "ref_label": 6.9,
            "marker_ms": 5.2,
            "marker_highlight_ms": 6.3,
        }
    if scale != 1.0:
        for k, v in list(base.items()):
            if k not in {"narrow", "marker_ms", "marker_highlight_ms"}:
                base[k] = round(v * scale, 2)
    return base


def current_style() -> FigureStyle:
    return _ACTIVE_STYLES[-1] if _ACTIVE_STYLES else FigureStyle()


def _find_font_path(name: str, weight: str = "normal") -> str | None:
    """Resolve font path while avoiding Heavy/Black (weight >= 800) when `normal` is requested."""
    try:
        want_normal = str(weight).lower() in {"normal", "regular", "book", "400"}
        if want_normal:
            matches = [
                fe for fe in font_manager.fontManager.ttflist
                if fe.name.lower() == name.lower()
                and fe.style == "normal"
                and (isinstance(fe.weight, int) and 300 <= fe.weight <= 550 or str(fe.weight).lower() in {"normal", "regular", "book"})
            ]
            if matches:
                # Prefer closest to 400
                matches.sort(key=lambda fe: abs((fe.weight if isinstance(fe.weight, int) else 400) - 400))
                cand = matches[0].fname
                if cand and Path(cand).exists():
                    return cand
            # If the family ONLY exists as Heavy/Black (e.g. Source Han Serif SC Heavy), skip it for normal weight!
            any_family = [fe for fe in font_manager.fontManager.ttflist if fe.name.lower() == name.lower()]
            if any_family and all(
                isinstance(fe.weight, int) and fe.weight >= 800 for fe in any_family
            ):
                return None

        path = font_manager.findfont(
            font_manager.FontProperties(family=name, weight=weight),
            fallback_to_default=False,
        )
        return path if path and Path(path).exists() else None
    except Exception:
        return None


def _font_charmap(path: str) -> set[int]:
    try:
        font = FT2Font(path)
        return set(font.get_charmap().keys())
    except Exception:
        return set()


def _font_covers_basic_cjk(path: str) -> bool:
    cmap = _font_charmap(path)
    return all(ord(ch) in cmap for ch in "中图表结果")


def font_stack(style: FigureStyle) -> list[str]:
    """Return ordered candidate font family stack matching theme family and language."""
    ts = get_theme_spec(style.theme)
    is_sans = ts["family"] == "sans-serif"
    latin_pool = LATIN_SANS_FONTS if is_sans else LATIN_FONTS
    cjk_pool = CJK_SANS_FONTS if is_sans else CJK_FONTS

    if style.lang.lower().startswith("zh"):
        names = [style.font_cjk, *cjk_pool, style.font_latin, *latin_pool]
    else:
        names = [style.font_latin, *latin_pool]
    seen: set[str] = set()
    stack: list[str] = []
    for name in names:
        if name and name not in seen:
            seen.add(name)
            stack.append(name)
    return stack


def _resolve_stack(style: FigureStyle) -> list[str]:
    if style.font_path:
        custom_path = Path(style.font_path)
        if not custom_path.exists():
            raise ValueError(f"explicit font_path does not exist: {custom_path}")
        font_manager.fontManager.addfont(str(custom_path))
        prop = font_manager.FontProperties(fname=str(custom_path))
        custom_name = prop.get_name()
        if style.lang.lower().startswith("zh"):
            style = FigureStyle(**{**style.__dict__, "font_cjk": custom_name})
        else:
            style = FigureStyle(**{**style.__dict__, "font_latin": custom_name})

    stack = font_stack(style)
    available: list[tuple[str, str]] = []
    for name in stack:
        fpath = _find_font_path(name, weight=style.font_weight)
        if fpath is not None:
            available.append((name, fpath))

    if not available:
        fallback = _find_font_path("DejaVu Serif") or _find_font_path("DejaVu Sans") or ""
        available = [("DejaVu Serif", fallback)]

    if style.lang.lower().startswith("zh"):
        cjk_candidates = [
            (name, fpath)
            for name, fpath in available
            if fpath and _font_covers_basic_cjk(fpath)
        ]
        if not cjk_candidates:
            warnings.warn(
                "No CJK-capable font found for Chinese figures; install "
                "Noto Serif CJK SC / Source Han Serif SC / STSong / SimSun / Microsoft YaHei or pass font_path. "
                "Matplotlib may render Chinese characters as missing-glyph boxes.",
                RuntimeWarning,
                stacklevel=2,
            )
        else:
            good_cjk = [
                name for name, fpath in cjk_candidates
                if 0x20 in _font_charmap(fpath) and 0x2212 in _font_charmap(fpath)
            ]
            other_cjk = [name for name, _ in cjk_candidates if name not in good_cjk]
            latin_avail = [
                name for name, _ in available
                if name not in good_cjk and name not in other_cjk
            ]
            if good_cjk:
                return [*good_cjk, *other_cjk, *latin_avail]
            return [*other_cjk, *latin_avail]

    return [name for name, _ in available]


def _validate_float(value: Any, name: str, positive: bool = True, source: str = "") -> float:
    ctx = f"{source}: " if source else ""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{ctx}style field '{name}' must be a finite number, got {value!r}")
    val = float(value)
    if not math.isfinite(val):
        raise ValueError(f"{ctx}style field '{name}' must be finite (not NaN/Inf), got {value!r}")
    if positive and val <= 0:
        raise ValueError(f"{ctx}style field '{name}' must be > 0, got {val}")
    return val


def _validate_str(value: Any, name: str, source: str = "", *, allow_empty: bool = False) -> str:
    ctx = f"{source}: " if source else ""
    if not isinstance(value, str):
        raise ValueError(f"{ctx}style field '{name}' must be a string, got {type(value).__name__} ({value!r})")
    stripped = value.strip()
    if not allow_empty and not stripped:
        raise ValueError(f"{ctx}style field '{name}' must not be blank")
    return stripped


def _validate_font_weight(value: Any, source: str = "") -> str:
    ctx = f"{source}: " if source else ""
    if isinstance(value, bool):
        raise ValueError(f"{ctx}style field 'font_weight' must be a weight name or 100..900 integer, got {value!r}")
    if isinstance(value, int):
        if 100 <= value <= 900 and value % 100 == 0:
            return str(value)
        raise ValueError(f"{ctx}style field 'font_weight' numeric value must be 100..900 step 100, got {value!r}")
    weight = _validate_str(value, "font_weight", source=source).lower()
    if weight not in VALID_FONT_WEIGHTS:
        raise ValueError(
            f"{ctx}style field 'font_weight'={weight!r} not in {sorted(VALID_FONT_WEIGHTS)}"
        )
    return weight


def _validate_theme(value: Any, source: str = "") -> str:
    ctx = f"{source}: " if source else ""
    name = _validate_str(value, "theme", source=source).lower()
    if name not in VALID_THEMES:
        raise ValueError(f"{ctx}unknown theme {name!r}; allowed: {sorted(VALID_THEMES)}")
    return name


def load_style(
    profile: str | Path | dict[str, Any] | None = None,
    lang: str | None = None,
    theme: str | None = None,
    venue: str | None = None,
    **overrides: Any,
) -> FigureStyle:
    """Build a FigureStyle strictly from explicit profile + theme + overrides.

    Never silently reads CWD `competition.yaml` or parent `profiles/*.yaml`.
    Stores only portable `profile_name` and SHA-256 digest (never leaks absolute paths).
    """
    data: dict[str, Any] = {}
    profile_name = "builtin-default"
    profile_sha256 = ""
    err_ctx = "builtin-default"

    if isinstance(profile, dict):
        data = dict(profile)
        profile_name = "dict"
        err_ctx = "dict profile"
        profile_sha256 = hashlib.sha256(
            json.dumps(data, sort_keys=True, ensure_ascii=False, default=str).encode("utf-8")
        ).hexdigest()
    elif profile is not None:
        prof_path = Path(profile)
        if not prof_path.exists() or not prof_path.is_file():
            raise ValueError(f"explicit profile file not found: {prof_path}")
        import yaml

        raw_bytes = prof_path.read_bytes()
        profile_sha256 = hashlib.sha256(raw_bytes).hexdigest()
        profile_name = prof_path.stem or "profile"
        err_ctx = str(prof_path)
        try:
            loaded = yaml.safe_load(raw_bytes.decode("utf-8"))
        except Exception as exc:
            raise ValueError(f"invalid YAML in profile {prof_path}: {exc}") from exc
        if not isinstance(loaded, dict):
            raise ValueError(f"profile {prof_path} must be a YAML mapping")
        data = loaded

    figures = data.get("figures", {})
    if figures is None:
        figures = {}
    if not isinstance(figures, dict):
        raise ValueError(f"{err_ctx}: profile 'figures' section must be a mapping")

    raw_svg = figures.get("svg", False)
    if not isinstance(raw_svg, bool):
        raise ValueError(f"{err_ctx}: profile 'figures.svg' must be a boolean, got {raw_svg!r}")

    raw_venue = venue if venue is not None else figures.get("venue", data.get("venue"))
    validated_venue = _validate_venue(raw_venue, source=err_ctx) if raw_venue is not None else None
    vp = VENUES[validated_venue] if validated_venue is not None else None

    if theme is not None:
        raw_theme = theme
    elif "theme" in figures:
        raw_theme = figures["theme"]
    elif "theme" in data:
        raw_theme = data["theme"]
    elif vp is not None:
        raw_theme = vp["theme"]
    else:
        raw_theme = "journal"
    validated_theme = _validate_theme(raw_theme, source=err_ctx)
    ts = THEMES[validated_theme]

    raw_font_path = figures.get("font_path", data.get("font_path"))
    if raw_font_path is not None:
        raw_font_path = _validate_str(raw_font_path, "font_path", source=err_ctx)

    raw_lang = lang if lang is not None else data.get("language", "en")
    validated_lang = _validate_str(raw_lang, "language", source=err_ctx)

    default_latin = ts["font_latin"]
    default_cjk = ts["font_cjk"]
    default_w_full = vp["width_full_mm"] if vp else WIDTH_FULL_MM
    default_w_half = vp["width_half_mm"] if vp else WIDTH_HALF_MM
    default_base_size = vp["base_size"] if vp else 8.0
    default_dpi = int(vp["dpi"]) if vp else 320

    theme_palette = dict(PALETTE)
    theme_palette.update({
        "blue": ts["primary"],
        "orange": ts["accent"],
        "muted": ts["muted"],
        "grey": ts["reference"],
        "light": ts["grid"],
        "ink": ts["ink"],
    })

    style = FigureStyle(
        width_full_mm=_validate_float(figures.get("width_full_mm", default_w_full), "width_full_mm", source=err_ctx),
        width_half_mm=_validate_float(figures.get("width_half_mm", default_w_half), "width_half_mm", source=err_ctx),
        font_latin=_validate_str(figures.get("font_latin", data.get("font_latin", default_latin)), "font_latin", source=err_ctx),
        font_cjk=_validate_str(figures.get("font_cjk", data.get("font_cjk", default_cjk)), "font_cjk", source=err_ctx),
        font_path=raw_font_path,
        font_weight=_validate_font_weight(figures.get("font_weight", data.get("font_weight", "normal")), source=err_ctx),
        base_size=_validate_float(figures.get("base_size", data.get("base_size", default_base_size)), "base_size", source=err_ctx),
        lang=validated_lang,
        theme=validated_theme,
        palette=theme_palette,
        svg=raw_svg,
        grid_color=ts["grid"],
        dpi=int(figures.get("dpi", default_dpi)),
        venue=validated_venue,
        source=profile_name if profile is not None else (f"venue:{validated_venue}" if validated_venue else profile_name),
        profile_name=profile_name if profile is not None else (f"venue:{validated_venue}" if validated_venue else profile_name),
        profile_sha256=profile_sha256,
    )

    for key, value in overrides.items():
        if value is None:
            continue
        if not hasattr(style, key):
            raise ValueError(f"unknown style override: {key!r}")
        if key in {"width_full_mm", "width_half_mm", "base_size"}:
            value = _validate_float(value, key, source="override")
        elif key == "svg" and not isinstance(value, bool):
            raise ValueError(f"style override 'svg' must be bool, got {value!r}")
        elif key == "font_weight":
            value = _validate_font_weight(value, source="override")
        elif key == "theme":
            value = _validate_theme(value, source="override")
        elif key in {"font_latin", "font_cjk", "lang"}:
            value = _validate_str(value, key, source="override")
        setattr(style, key, value)
    return style


def _apply_style(style: FigureStyle) -> None:
    ts = get_theme_spec(style.theme)
    stack = _resolve_stack(style)
    family_key = "font.sans-serif" if ts["family"] == "sans-serif" else "font.serif"
    mpl.rcParams.update({
        "font.family": ts["family"],
        family_key: stack,
        "font.serif": stack,
        "font.sans-serif": stack,
        "font.weight": style.font_weight,
        "font.size": style.base_size,
        "axes.titlesize": style.base_size + 0.8,
        "axes.titleweight": "bold",
        "axes.labelsize": style.base_size,
        "axes.labelcolor": ts["ink"],
        "axes.linewidth": ts["lw_axis"],
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.edgecolor": ts["spine_color"],
        "xtick.labelsize": max(style.base_size - 0.7, 6.4),
        "ytick.labelsize": max(style.base_size - 0.7, 6.4),
        "xtick.color": ts["axis"],
        "ytick.color": ts["axis"],
        "xtick.major.width": 0.6,
        "ytick.major.width": 0.6,
        "xtick.major.size": 2.6,
        "ytick.major.size": 2.6,
        "legend.fontsize": max(style.base_size - 0.8, 6.3),
        "legend.frameon": False,
        "figure.facecolor": "white",
        "axes.facecolor": "white",
        "savefig.facecolor": "white",
        "pdf.fonttype": 42,
        "ps.fonttype": 42,
        "svg.fonttype": "none",
        "axes.grid": False,
        "grid.color": ts["grid"],
        "grid.linestyle": ts["grid_ls"],
        "grid.linewidth": 0.55,
        "grid.alpha": ts["grid_alpha"],
        "axes.axisbelow": True,
        "axes.unicode_minus": False,
    })


def apply_style(
    font: str | None = None,
    size: float | None = None,
    lang: str | None = None,
    profile: str | Path | dict[str, Any] | None = None,
    theme: str | None = None,
    venue: str | None = None,
    **overrides: Any,
) -> FigureStyle:
    """Apply style globally; preserves profile base_size unless `size` is explicitly given."""
    if font is not None:
        if not isinstance(font, str):
            raise ValueError(
                f"apply_style(font=...) expects a font family name (str), got {font!r}. "
                "To set figure dimensions, pass width_mm/height_mm to new_figure()."
            )
        overrides["font_latin"] = font
    if size is not None:
        overrides["base_size"] = size
    style = load_style(profile, lang=lang, theme=theme, venue=venue, **overrides)
    _apply_style(style)
    if _ACTIVE_STYLES:
        _ACTIVE_STYLES[-1] = style
    else:
        _ACTIVE_STYLES.append(style)
    return style


@contextmanager
def use_style(
    profile: str | Path | dict[str, Any] | None = None,
    lang: str | None = None,
    theme: str | None = None,
    venue: str | None = None,
    **overrides: Any,
) -> Iterator[FigureStyle]:
    """Context manager that restores rcParams and active style cleanly even on exceptions."""
    previous_rc = mpl.rcParams.copy()
    style = load_style(profile, lang=lang, theme=theme, venue=venue, **overrides)
    _ACTIVE_STYLES.append(style)
    try:
        _apply_style(style)
        yield style
    finally:
        _ACTIVE_STYLES.pop()
        mpl.rcParams.update(previous_rc)


def new_figure(
    width_mm: float | None = None,
    height_mm: float = 70.0,
    nrows: int = 1,
    ncols: int = 1,
    **kwargs: Any,
):
    """Create a figure using the active style's full width when width_mm is None."""
    active = current_style()
    width_mm = active.width_full_mm if width_mm is None else width_mm
    fig, axes = plt.subplots(
        nrows,
        ncols,
        figsize=(width_mm * MM, height_mm * MM),
        **kwargs,
    )
    return fig, axes


def check_figure_glyphs(fig, stack: Iterable[str] | None = None) -> list[str]:
    """Check whether all non-empty text characters in `fig` are covered by resolved fonts."""
    if stack is None:
        active_fam = mpl.rcParams.get("font.family", ["serif"])
        fam_kind = active_fam[0] if isinstance(active_fam, list) else str(active_fam)
        if fam_kind == "sans-serif":
            stack = list(mpl.rcParams.get("font.sans-serif", []))
        else:
            stack = list(mpl.rcParams.get("font.serif", []))
    weight = str(mpl.rcParams.get("font.weight", "normal"))
    union_cmap: set[int] = set()
    for fam in stack:
        fpath = _find_font_path(fam, weight=weight)
        if fpath:
            union_cmap |= _font_charmap(fpath)

    try:
        fig.canvas.draw()
    except Exception:
        pass

    missing_chars: dict[str, str] = {}
    for text_obj in fig.findobj(mpl.text.Text):
        try:
            if not text_obj.get_visible():
                continue
            raw = text_obj.get_text()
        except Exception:
            continue
        if not raw or not raw.strip():
            continue
        for ch in raw:
            if ch in ("\n", "\r", "\t"):
                continue
            code = ord(ch)
            if code not in union_cmap:
                missing_chars[ch] = f"U+{code:04X}"
    return [f"{ch!r} ({cp})" for ch, cp in missing_chars.items()]


def set_title_block(
    ax,
    title: str,
    subtitle: str | None = None,
    *,
    align: str = "left",
    pad: float = 10.0,
) -> None:
    """Render a crisp publication conclusion title with an optional muted subtitle."""
    ts = get_theme_spec()
    fig_w = ax.figure.get_size_inches()[0] * 25.4 if ax.figure else WIDTH_FULL_MM
    lm = layout_metrics(fig_w)
    if subtitle:
        x_pos = 0.0 if align == "left" else (0.5 if align == "center" else 1.0)
        ha = align
        ax.set_title(title, loc=align, pad=pad + lm["note"] + 4.0, fontsize=lm["title"], fontweight="bold", color=ts["ink"])
        ax.text(
            x_pos, 1.0 + (pad / 160.0), subtitle,
            transform=ax.transAxes,
            ha=ha, va="bottom",
            fontsize=lm["note"],
            color=ts["reference"],
        )
    else:
        ax.set_title(title, loc=align, pad=pad, fontsize=lm["title"], fontweight="bold", color=ts["ink"])


def check_layout_issues(
    fig,
    *,
    min_overlap_pt: float = 2.5,
    edge_tol_pt: float = 1.0,
) -> tuple[list[dict[str, Any]], bool]:
    """Deterministic post-draw layout preflight measuring overlaps and canvas clipping (P1-02).

    Returns ``(issues, verified)``. When a renderer cannot be obtained, ``verified`` is
    ``False`` so callers never mistake an unverified figure for zero issues.
    """
    try:
        fig.canvas.draw()
        renderer = fig.canvas.get_renderer()
    except Exception:
        return [], False
    if renderer is None:
        return [], False

    dpi = float(fig.dpi or 100.0)
    px_per_pt = dpi / 72.0
    min_ov_px = max(min_overlap_pt * px_per_pt, 2.0)
    edge_tol_px = max(edge_tol_pt * px_per_pt, 1.0)
    fig_w_px, fig_h_px = fig.get_size_inches() * dpi

    # Map every text artist inside a Legend to its parent Legend so internal legend items
    # are never falsely flagged as colliding with each other.
    legend_text_owner: dict[int, Any] = {}
    legend_boxes: list[tuple[str, Any, Any]] = []
    for leg in fig.findobj(mpl.legend.Legend):
        if not leg.get_visible():
            continue
        for t in leg.get_texts():
            legend_text_owner[id(t)] = leg
        if leg.get_title() is not None:
            legend_text_owner[id(leg.get_title())] = leg
        try:
            lbb = leg.get_window_extent(renderer=renderer)
            if lbb.width > 0 and lbb.height > 0:
                legend_boxes.append(("legend", lbb, leg))
        except Exception:
            continue

    # Collect hidden/off-range tick labels so axis('off') and out-of-view Matplotlib ticks
    # are not falsely reported as clipping or overlapping.
    skip_text_ids: set[int] = set()
    for ax_i in fig.axes:
        if not getattr(ax_i, "axison", True):
            for t in list(ax_i.get_xticklabels()) + list(ax_i.get_yticklabels()):
                skip_text_ids.add(id(t))
            skip_text_ids.add(id(ax_i.xaxis.label))
            skip_text_ids.add(id(ax_i.yaxis.label))
            continue
        xlo, xhi = sorted(ax_i.get_xlim())
        ylo, yhi = sorted(ax_i.get_ylim())
        xpad = max((xhi - xlo) * 1e-6, 1e-9)
        ypad = max((yhi - ylo) * 1e-6, 1e-9)
        for tick in ax_i.xaxis.get_major_ticks() + ax_i.xaxis.get_minor_ticks():
            loc = tick.get_loc()
            if not (xlo - xpad <= loc <= xhi + xpad):
                skip_text_ids.add(id(tick.label1))
                skip_text_ids.add(id(tick.label2))
        for tick in ax_i.yaxis.get_major_ticks() + ax_i.yaxis.get_minor_ticks():
            loc = tick.get_loc()
            if not (ylo - ypad <= loc <= yhi + ypad):
                skip_text_ids.add(id(tick.label1))
                skip_text_ids.add(id(tick.label2))

    issues: list[dict[str, Any]] = []
    text_boxes: list[tuple[str, Any, Any, Any]] = []

    for txt in fig.findobj(mpl.text.Text):
        if id(txt) in skip_text_ids:
            continue
        try:
            if not txt.get_visible():
                continue
            raw = txt.get_text().strip()
            if not raw:
                continue
            bb = txt.get_window_extent(renderer=renderer)
            if bb.width <= 0 or bb.height <= 0:
                continue
        except Exception:
            continue

        label_short = raw.replace("\n", " ")[:32]
        owner_leg = legend_text_owner.get(id(txt))
        text_boxes.append((label_short, bb, txt, owner_leg))

        # Edge clipping check against figure canvas
        if bb.x0 < -edge_tol_px:
            issues.append({
                "kind": "clip_left",
                "element": label_short,
                "overflow_px": round(float(-bb.x0), 1),
                "detail": f"{label_short!r} clips left canvas edge by {-bb.x0:.1f} px",
            })
        if bb.x1 > fig_w_px + edge_tol_px:
            issues.append({
                "kind": "clip_right",
                "element": label_short,
                "overflow_px": round(float(bb.x1 - fig_w_px), 1),
                "detail": f"{label_short!r} clips right canvas edge by {bb.x1 - fig_w_px:.1f} px",
            })
        if bb.y0 < -edge_tol_px:
            issues.append({
                "kind": "clip_bottom",
                "element": label_short,
                "overflow_px": round(float(-bb.y0), 1),
                "detail": f"{label_short!r} clips bottom canvas edge by {-bb.y0:.1f} px",
            })
        if bb.y1 > fig_h_px + edge_tol_px:
            issues.append({
                "kind": "clip_top",
                "element": label_short,
                "overflow_px": round(float(bb.y1 - fig_h_px), 1),
                "detail": f"{label_short!r} clips top canvas edge by {bb.y1 - fig_h_px:.1f} px",
            })

    # Pairwise text-vs-text overlaps (skip texts inside the same Legend)
    for i in range(len(text_boxes)):
        t1, b1, _, leg1 = text_boxes[i]
        for j in range(i + 1, len(text_boxes)):
            t2, b2, _, leg2 = text_boxes[j]
            if leg1 is not None and leg1 is leg2:
                continue
            ox = min(b1.x1, b2.x1) - max(b1.x0, b2.x0)
            oy = min(b1.y1, b2.y1) - max(b1.y0, b2.y0)
            if ox > min_ov_px and oy > min_ov_px:
                issues.append({
                    "kind": "text_overlap",
                    "element": f"{t1} <-> {t2}",
                    "overlap_px": [round(float(ox), 1), round(float(oy), 1)],
                    "detail": f"{t1!r} overlaps {t2!r} ({ox:.1f}x{oy:.1f} px)",
                })

    # Legend overall bbox vs canvas edges & external texts (ticks, titles, panel labels)
    for _, lbb, leg in legend_boxes:
        if lbb.x1 > fig_w_px + edge_tol_px:
            issues.append({
                "kind": "legend_clip_right",
                "element": "legend",
                "overflow_px": round(float(lbb.x1 - fig_w_px), 1),
                "detail": f"legend clips right canvas edge by {lbb.x1 - fig_w_px:.1f} px",
            })
        if lbb.y1 > fig_h_px + edge_tol_px:
            issues.append({
                "kind": "legend_clip_top",
                "element": "legend",
                "overflow_px": round(float(lbb.y1 - fig_h_px), 1),
                "detail": f"legend clips top canvas edge by {lbb.y1 - fig_h_px:.1f} px",
            })
        for t1, b1, _, owner_leg in text_boxes:
            if owner_leg is leg:
                continue
            ox = min(lbb.x1, b1.x1) - max(lbb.x0, b1.x0)
            oy = min(lbb.y1, b1.y1) - max(lbb.y0, b1.y0)
            if ox > min_ov_px and oy > min_ov_px:
                issues.append({
                    "kind": "legend_overlap",
                    "element": f"legend <-> {t1}",
                    "overlap_px": [round(float(ox), 1), round(float(oy), 1)],
                    "detail": f"legend overlaps {t1!r} ({ox:.1f}x{oy:.1f} px)",
                })

    return issues, True


def check_text_overlaps(fig, min_overlap_px: float = 4.0) -> list[str]:
    """Detect screen-space overlapping visible text artists across a rendered figure."""
    dpi = float(fig.dpi or 100.0)
    min_pt = min_overlap_px * 72.0 / dpi
    issues, _ = check_layout_issues(fig, min_overlap_pt=min_pt)
    return [it["detail"] for it in issues if it["kind"] in {"text_overlap", "legend_overlap"}]


def preflight(
    fig,
    style: FigureStyle | None = None,
    min_font_pt: float = 6.0,
    max_panels: int = 4,
    check_overlaps: bool = True,
) -> list[str]:
    """Return human-readable warnings for a figure before saving."""
    style = style or current_style()
    warnings_out: list[str] = []
    width_mm, _ = (value * 25.4 for value in fig.get_size_inches())
    if width_mm < style.width_half_mm - 1.0:
        warnings_out.append(
            f"figure width {width_mm:.1f} mm is below half-column "
            f"{style.width_half_mm:.1f} mm"
        )
    main_axes = [ax for ax in fig.axes if ax.get_label() != "<colorbar>"]
    if len(main_axes) > max_panels:
        warnings_out.append(f"{len(main_axes)} panels exceeds the recommended {max_panels}")
    sizes = []
    for text in fig.findobj(mpl.text.Text):
        try:
            if text.get_visible() and text.get_text().strip():
                sizes.append(text.get_fontsize())
        except Exception:
            continue
    if sizes and min(sizes) < min_font_pt:
        warnings_out.append(f"smallest text {min(sizes):.1f} pt is below {min_font_pt:.1f} pt")
    missing = check_figure_glyphs(fig)
    if missing:
        warnings_out.append(
            "missing glyphs in active font stack: "
            + ", ".join(missing[:8])
            + " (configure font_cjk / font_latin / font_path)"
        )
    if check_overlaps:
        layout_issues, verified = check_layout_issues(fig)
        fig._pf_layout_audit = {"verified": verified, "issues": layout_issues}
        if not verified:
            warnings_out.append("layout preflight unverified (renderer unavailable)")
        else:
            for item in layout_issues[:10]:
                warnings_out.append(f"layout {item['kind']}: {item['detail']}")
    return warnings_out


def panel_label(
    ax,
    letter: str,
    title: str | None = None,
    size: float | None = None,
    *,
    slot_box: Any = None,
) -> None:
    """Place a collision-free panel label and optional title (P1-01a, P1-01b)."""
    ts = get_theme_spec()
    fig = ax.figure
    fig_w = fig.get_size_inches()[0] * 25.4 if fig else WIDTH_FULL_MM
    lm = layout_metrics(fig_w)
    fs_panel = size if size is not None else lm["panel"]
    has_top_leg = bool(getattr(ax, "_pf_top_legend", False))
    pad_pt = 21.0 if has_top_leg else 8.0

    # For narrow aspect='equal' panels inside a composite GridSpec slot, align header
    # to the full slot width so `(b)` never collides with a centered title.
    if slot_box is not None and fig is not None:
        try:
            fig.canvas.draw()
        except Exception:
            pass
        ax_pos = ax.get_position()
        if ax_pos.width < slot_box.width * 0.85:
            fig_h_pt = fig.get_size_inches()[1] * 72.0
            y_fig = min(max(ax_pos.y1, slot_box.y1) + (pad_pt / max(fig_h_pt, 1.0)), 0.96)
            header_txt = f"{letter}  {title}" if title else letter
            fig.text(
                slot_box.x0,
                y_fig,
                header_txt,
                ha="left",
                va="bottom",
                fontsize=lm["title"] if title else fs_panel,
                fontweight="bold",
                color=ts["ink"],
            )
            return

    if title:
        ax.set_title(
            f"{letter}  {title}",
            loc="left",
            pad=pad_pt,
            fontsize=lm["title"],
            fontweight="bold",
            color=ts["ink"],
        )
    else:
        ax.annotate(
            letter,
            xy=(0.0, 1.0),
            xycoords="axes fraction",
            xytext=(0, pad_pt),
            textcoords="offset points",
            va="bottom",
            ha="left",
            fontsize=fs_panel,
            fontweight="bold",
            color=ts["ink"],
            annotation_clip=False,
        )


def direct_label(ax, x, y, text: str, color: str | None = None, **kwargs: Any) -> None:
    ts = get_theme_spec()
    fig_w = ax.figure.get_size_inches()[0] * 25.4 if ax.figure else WIDTH_FULL_MM
    lm = layout_metrics(fig_w)
    kwargs.setdefault("xytext", (4, 0))
    kwargs.setdefault("va", "center")
    kwargs.setdefault("fontsize", lm["value"])
    ax.annotate(
        text,
        (x, y),
        textcoords="offset points",
        color=color or ts["ink"],
        **kwargs,
    )


def threshold(
    ax,
    value: float,
    label: str | None = None,
    color: str | None = None,
    orientation: str = "h",
    label_pos: str = "top",
) -> None:
    """Draw a subtle dashed reference threshold line (`orientation='h'` or `'v'`)."""
    ts = get_theme_spec()
    fig_w = ax.figure.get_size_inches()[0] * 25.4 if ax.figure else WIDTH_FULL_MM
    lm = layout_metrics(fig_w)
    line_color = color or ts["reference"]
    if orientation == "v":
        ax.axvline(value, color=line_color, lw=ts["lw_ref"], ls=(0, (3.2, 2.4)), zorder=1)
        if label:
            if label_pos == "above":
                ax.annotate(
                    label,
                    xy=(value, 1.0),
                    xycoords=("data", "axes fraction"),
                    xytext=(0, 3),
                    textcoords="offset points",
                    ha="center",
                    va="bottom",
                    fontsize=lm["ref_label"],
                    color=line_color,
                    annotation_clip=False,
                )
            else:
                ax.annotate(
                    label,
                    xy=(value, 1.0),
                    xycoords=("data", "axes fraction"),
                    xytext=(3, -2),
                    textcoords="offset points",
                    ha="left",
                    va="top",
                    fontsize=lm["ref_label"],
                    color=line_color,
                )
    elif orientation == "h":
        ax.axhline(value, color=line_color, lw=ts["lw_ref"], ls=(0, (3.2, 2.4)), zorder=1)
        if label:
            ax.text(
                ax.get_xlim()[1],
                value,
                label,
                ha="right",
                va="bottom",
                fontsize=lm["ref_label"],
                color=line_color,
            )
    else:
        raise ValueError(f"orientation must be 'h' or 'v', got {orientation!r}")


def _output_with_ext(stem: Path, ext: str) -> Path:
    ext = ext.lstrip(".").lower()
    return stem.parent / f"{stem.name}.{ext}"


def save_figure(
    fig,
    stem: str | Path,
    png_dpi: int = 320,
    tight: bool = False,
    svg: bool | None = None,
    formats: Iterable[str] | None = None,
    style: FigureStyle | None = None,
    check: bool = True,
    strict_glyphs: bool = False,
    close: bool = True,
) -> list[Path]:
    """Save figure strictly in the requested formats (default: PDF + PNG, plus SVG if enabled)."""
    stem = Path(stem)
    stem.parent.mkdir(parents=True, exist_ok=True)
    active = style or current_style()

    if formats is not None:
        requested = [str(f).lower().lstrip(".") for f in formats]
    else:
        requested = ["pdf", "png"]

    want_svg = active.svg if svg is None else bool(svg)
    if want_svg and "svg" not in requested:
        requested.append("svg")

    seen: set[str] = set()
    ordered_formats: list[str] = []
    for fmt in requested:
        if fmt not in {"pdf", "png", "svg"}:
            raise ValueError(f"unsupported output format: {fmt!r}")
        if fmt not in seen:
            seen.add(fmt)
            ordered_formats.append(fmt)

    if not ordered_formats:
        raise ValueError("at least one output format is required")

    missing_glyphs = check_figure_glyphs(fig)
    if check:
        for message in preflight(fig, active):
            warnings.warn(message, RuntimeWarning, stacklevel=2)

    if strict_glyphs and missing_glyphs:
        if close:
            plt.close(fig)
        raise RuntimeError(
            "missing glyphs detected during strict export: "
            + ", ".join(missing_glyphs[:12])
            + ". Install a matching CJK/Latin font or set font_path."
        )

    extra = {"bbox_inches": "tight", "pad_inches": 0.02} if tight else {}
    outputs: list[Path] = []
    glyph_warnings: list[str] = []

    try:
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            for fmt in ordered_formats:
                target = _output_with_ext(stem, fmt)
                if fmt == "png":
                    fig.savefig(target, dpi=png_dpi, format="png", facecolor="white", **extra)
                else:
                    fig.savefig(target, format=fmt, facecolor="white", **extra)
                outputs.append(target)
        for rec in caught:
            msg = str(rec.message)
            if "missing from font" in msg.lower():
                glyph_warnings.append(msg)
            else:
                warnings.warn(rec.message, rec.category, stacklevel=2)
    except Exception:
        for created in outputs:
            created.unlink(missing_ok=True)
        raise
    finally:
        if close:
            plt.close(fig)

    if glyph_warnings:
        if strict_glyphs:
            for created in outputs:
                created.unlink(missing_ok=True)
            raise RuntimeError("font missing-glyph warnings during save: " + "; ".join(glyph_warnings[:5]))
        for msg in glyph_warnings:
            warnings.warn(msg, RuntimeWarning, stacklevel=2)

    if strict_glyphs:
        pdf_out = next((p for p in outputs if p.suffix.lower() == ".pdf"), None)
        if pdf_out is not None and pdf_out.exists():
            import pymupdf
            from .pdf_utils import replacement_fonts

            bad_fonts: list[str] = []
            with pymupdf.open(pdf_out) as doc:
                for page in doc:
                    for f in replacement_fonts(page):
                        bad_fonts.append(f"p{page.number + 1}:{f['basefont']}")
            if bad_fonts:
                for created in outputs:
                    created.unlink(missing_ok=True)
                raise RuntimeError(
                    "replacement/fallback font(s) detected in exported PDF: "
                    + ", ".join(bad_fonts[:6])
                    + ". Configure a font covering all glyphs or pass font_path."
                )

    return outputs
