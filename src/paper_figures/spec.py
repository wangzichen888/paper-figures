"""Strict figure manifest schema (`figures.yaml`) and safety validation."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
import re
from typing import Any

import yaml

from .checks import Check
from .contracts import validate_builtin_csv, validate_builtin_params

EVIDENCE_TYPES = frozenset({
    "comparison",
    "trend",
    "distribution",
    "relationship",
    "composition",
    "workflow",
    "sensitivity",
})
PLACEMENTS = frozenset({"body", "appendix"})
STATUSES = frozenset({"draft", "review", "final"})
CAPTION_STATUSES = frozenset({"draft", "review", "verified"})
DATA_MODES = frozenset({"file", "literature", "none"})
VALID_OUTPUTS = frozenset({"pdf", "png", "svg"})
BUILTIN_DATA_REQUIREMENTS: dict[str, frozenset[str]] = {
    "builtin:interval": frozenset({"file"}),
    "builtin:distribution": frozenset({"file"}),
    "builtin:trend": frozenset({"file"}),
    "builtin:multi_trend": frozenset({"file"}),
    "builtin:matrix": frozenset({"file"}),
    "builtin:flow": frozenset({"none", "literature", "file"}),
    "builtin:bar_grouped": frozenset({"file"}),
    "builtin:stacked_bar": frozenset({"file"}),
    "builtin:scatter_reg": frozenset({"file"}),
    "builtin:heatmap": frozenset({"file"}),
    "builtin:radar": frozenset({"file"}),
    "builtin:cdf_roc": frozenset({"file"}),
    "builtin:composite": frozenset({"none", "file"}),
}

BUILTIN_BUILDERS = frozenset(BUILTIN_DATA_REQUIREMENTS)

_WINDOWS_RESERVED = frozenset({
    "CON", "PRN", "AUX", "NUL",
    *(f"COM{i}" for i in range(1, 10)),
    *(f"LPT{i}" for i in range(1, 10)),
})
_SAFE_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")


class SpecError(ValueError):
    """Raised when a figure manifest fails schema or safety validation."""


@dataclass(frozen=True)
class FigureSpec:
    id: str
    claim: str
    evidence_type: str
    chart_type: str
    builder: str
    caption: str
    panels: int = 1
    data: str = ""
    data_mode: str = "file"
    section: str = ""
    placement: str = "body"
    first_reference: str = ""
    outputs: tuple[str, ...] = ("pdf", "png")
    outputs_explicit: bool = False
    status: str = "draft"
    caption_status: str = "draft"
    notes: str = ""
    params: dict[str, Any] = field(default_factory=dict)


def _ctx(file_label: str, index: int | None, field_name: str) -> str:
    idx_part = f"figures[{index}]" if index is not None else "figure"
    return f"{file_label}: {idx_part}.{field_name}"


def _require_str(
    data: dict[str, Any],
    key: str,
    file_label: str,
    index: int | None,
    *,
    strip: bool = True,
) -> str:
    if key not in data or data[key] is None:
        raise SpecError(f"{_ctx(file_label, index, key)} is required and cannot be null")
    val = data[key]
    if not isinstance(val, str):
        raise SpecError(f"{_ctx(file_label, index, key)} must be a string, got {type(val).__name__}")
    if not val.strip():
        raise SpecError(f"{_ctx(file_label, index, key)} must not be blank")
    return val.strip() if strip else val


def _optional_str(data: dict[str, Any], key: str, file_label: str, index: int | None, default: str = "") -> str:
    if key not in data or data[key] is None:
        return default
    val = data[key]
    if not isinstance(val, str):
        raise SpecError(f"{_ctx(file_label, index, key)} must be a string, got {type(val).__name__}")
    return val.strip()


def validate_safe_id(fig_id: str, file_label: str = "<spec>", index: int | None = None) -> str:
    """Validate that `fig_id` is safe as a cross-platform filename stem."""
    if not fig_id:
        raise SpecError(f"{_ctx(file_label, index, 'id')} must not be empty")
    if "/" in fig_id or "\\" in fig_id or ":" in fig_id or ".." in fig_id:
        raise SpecError(f"{_ctx(file_label, index, 'id')} contains unsafe path characters: {fig_id!r}")
    if fig_id.endswith((".", " ")) or fig_id.startswith((".", " ")):
        raise SpecError(f"{_ctx(file_label, index, 'id')} cannot start or end with dot/space: {fig_id!r}")
    if not _SAFE_ID_RE.fullmatch(fig_id):
        raise SpecError(f"{_ctx(file_label, index, 'id')} contains unsupported characters: {fig_id!r}")
    base_upper = fig_id.split(".", 1)[0].upper()
    if base_upper in _WINDOWS_RESERVED or fig_id.upper() in _WINDOWS_RESERVED:
        raise SpecError(f"{_ctx(file_label, index, 'id')} uses Windows reserved name: {fig_id!r}")
    if fig_id.lower() == "figure_registry":
        raise SpecError(f"{_ctx(file_label, index, 'id')} collides with registry filename: {fig_id!r}")
    return fig_id


def from_dict(data: Any, file_label: str = "<spec>", index: int | None = None) -> FigureSpec:
    if not isinstance(data, dict):
        raise SpecError(f"{_ctx(file_label, index, '')} entry must be a YAML mapping, got {type(data).__name__}")

    fig_id = validate_safe_id(_require_str(data, "id", file_label, index, strip=False), file_label, index)
    claim = _require_str(data, "claim", file_label, index)

    evidence_type = _require_str(data, "evidence_type", file_label, index).lower()
    if evidence_type not in EVIDENCE_TYPES:
        raise SpecError(
            f"{_ctx(file_label, index, 'evidence_type')}={evidence_type!r} not in {sorted(EVIDENCE_TYPES)}"
        )

    chart_type = _require_str(data, "chart_type", file_label, index)
    caption = _require_str(data, "caption", file_label, index)

    panels_explicit = "panels" in data and data["panels"] is not None
    raw_panels = data.get("panels", 1) if panels_explicit else 1
    if isinstance(raw_panels, bool) or not isinstance(raw_panels, int) or raw_panels < 1:
        raise SpecError(f"{_ctx(file_label, index, 'panels')} must be a positive integer, got {raw_panels!r}")

    builder = _require_str(data, "builder", file_label, index)
    if builder.startswith("recipe:"):
        raise SpecError(
            f"{_ctx(file_label, index, 'builder')} 'recipe:' is not implemented; "
            f"use one of {sorted(BUILTIN_BUILDERS)} or an authorized 'script:<relpath>.py'"
        )
    if builder.startswith("builtin:"):
        if builder not in BUILTIN_BUILDERS:
            raise SpecError(
                f"{_ctx(file_label, index, 'builder')} unknown builtin {builder!r}; "
                f"supported: {sorted(BUILTIN_BUILDERS)}"
            )
    elif builder.startswith("script:"):
        rel = builder.split(":", 1)[1].strip()
        if not rel:
            raise SpecError(f"{_ctx(file_label, index, 'builder')} empty script path")
    else:
        raise SpecError(
            f"{_ctx(file_label, index, 'builder')} must start with 'builtin:' or 'script:', got {builder!r}"
        )

    placement = _optional_str(data, "placement", file_label, index, "body").lower()
    if placement not in PLACEMENTS:
        raise SpecError(f"{_ctx(file_label, index, 'placement')}={placement!r} not in {sorted(PLACEMENTS)}")

    status = _optional_str(data, "status", file_label, index, "draft").lower()
    if status not in STATUSES:
        raise SpecError(f"{_ctx(file_label, index, 'status')}={status!r} not in {sorted(STATUSES)}")

    caption_status = _optional_str(data, "caption_status", file_label, index, "draft").lower()
    if caption_status not in CAPTION_STATUSES:
        raise SpecError(
            f"{_ctx(file_label, index, 'caption_status')}={caption_status!r} not in {sorted(CAPTION_STATUSES)}"
        )

    outputs_explicit = "outputs" in data and data["outputs"] is not None
    if outputs_explicit:
        raw_out = data["outputs"]
        if isinstance(raw_out, str):
            raw_list = [raw_out]
        elif isinstance(raw_out, list):
            raw_list = raw_out
        else:
            raise SpecError(f"{_ctx(file_label, index, 'outputs')} must be a list of formats")
        if not raw_list:
            raise SpecError(f"{_ctx(file_label, index, 'outputs')} must not be empty")
        cleaned: list[str] = []
        for item in raw_list:
            if not isinstance(item, str):
                raise SpecError(f"{_ctx(file_label, index, 'outputs')} items must be strings, got {item!r}")
            low = item.strip().lower()
            if low not in VALID_OUTPUTS:
                raise SpecError(
                    f"{_ctx(file_label, index, 'outputs')} unsupported format {low!r}; "
                    f"allowed: {sorted(VALID_OUTPUTS)}"
                )
            if low not in cleaned:
                cleaned.append(low)
        outputs = tuple(cleaned)
    else:
        outputs = ("pdf", "png")

    data_val = _optional_str(data, "data", file_label, index, "")
    raw_data_mode = _optional_str(data, "data_mode", file_label, index, "")
    if raw_data_mode:
        data_mode = raw_data_mode.lower()
        if data_mode not in DATA_MODES:
            raise SpecError(f"{_ctx(file_label, index, 'data_mode')}={data_mode!r} not in {sorted(DATA_MODES)}")
    else:
        if not data_val and evidence_type == "workflow":
            data_mode = "none"
        elif data_val.lower() == "none":
            data_mode = "none"
            data_val = ""
        else:
            data_mode = "file" if data_val else "none"

    section = _optional_str(data, "section", file_label, index, "")
    first_ref = _optional_str(data, "first_reference", file_label, index, "")
    notes = _optional_str(data, "notes", file_label, index, "")

    params = data.get("params", {})
    if params is None:
        params = {}
    if not isinstance(params, dict):
        raise SpecError(f"{_ctx(file_label, index, 'params')} must be a mapping")

    # Shared built-in data requirement & parameter contract check (static check & build agree)
    validate_builtin_data_mode(builder, data_mode, data_val, file_label, index, fig_id)

    if builder == "builtin:composite":
        comp_panels = _validate_composite_panels(params, file_label, index, fig_id)
        if panels_explicit:
            if raw_panels != len(comp_panels):
                raise SpecError(
                    f"{_ctx(file_label, index, 'panels')} (id={fig_id!r}): explicit panels={raw_panels} "
                    f"does not match len(params.panels)={len(comp_panels)}"
                )
        else:
            raw_panels = len(comp_panels)

    if builder.startswith("builtin:"):
        try:
            validate_builtin_params(builder, params, f"{file_label}: {fig_id}")
        except ValueError as exc:
            raise SpecError(str(exc)) from exc

    # Stricter requirements for final figures
    if status == "final":
        missing_final = []
        if not section:
            missing_final.append("section")
        if not first_ref:
            missing_final.append("first_reference")
        if data_mode == "file" and not data_val:
            missing_final.append("data")
        if missing_final:
            raise SpecError(
                f"{_ctx(file_label, index, 'status')}='final' (id={fig_id!r}) requires non-empty fields: {missing_final}"
            )

    return FigureSpec(
        id=fig_id,
        claim=claim,
        evidence_type=evidence_type,
        chart_type=chart_type,
        builder=builder,
        caption=caption,
        panels=raw_panels,
        data=data_val,
        data_mode=data_mode,
        section=section,
        placement=placement,
        first_reference=first_ref,
        outputs=outputs,
        outputs_explicit=outputs_explicit,
        status=status,
        caption_status=caption_status,
        notes=notes,
        params=dict(params),
    )


def load_specs(path: str | Path) -> list[FigureSpec]:
    path = Path(path)
    if not path.exists():
        raise SpecError(f"spec file missing: {path}")
    try:
        raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    except Exception as exc:
        raise SpecError(f"{path}: invalid YAML: {exc}") from exc
    if not isinstance(raw, dict):
        raise SpecError(f"{path}: root must be a YAML mapping")
    items = raw.get("figures")
    if not isinstance(items, list) or not items:
        raise SpecError(f"{path}: needs a non-empty 'figures' list")

    specs = [from_dict(item, file_label=str(path), index=i) for i, item in enumerate(items)]

    # Check exact AND case-insensitive ID collisions (important on Windows/macOS)
    seen_exact: set[str] = set()
    seen_folded: dict[str, str] = {}
    for spec in specs:
        if spec.id in seen_exact:
            raise SpecError(f"{path}: duplicate figure id {spec.id!r}")
        seen_exact.add(spec.id)
        folded = spec.id.lower()
        if folded in seen_folded:
            raise SpecError(
                f"{path}: case-insensitive figure id collision: {seen_folded[folded]!r} vs {spec.id!r}"
            )
        seen_folded[folded] = spec.id
    return specs


def _validate_composite_panels(
    params: dict[str, Any],
    file_label: str,
    index: int | None,
    fig_id: str,
) -> list[dict[str, Any]]:
    panels = params.get("panels")
    if not isinstance(panels, list) or not panels:
        raise SpecError(
            f"{_ctx(file_label, index, 'params.panels')} (id={fig_id!r}): "
            "builtin:composite requires a non-empty 'params.panels' list"
        )
    allowed_sub = BUILTIN_BUILDERS - {"builtin:composite"}
    for pi, panel in enumerate(panels):
        if not isinstance(panel, dict):
            raise SpecError(
                f"{_ctx(file_label, index, f'params.panels[{pi}]')} (id={fig_id!r}): must be a mapping"
            )
        sub_b = str(panel.get("builder", "")).strip()
        if sub_b not in allowed_sub:
            raise SpecError(
                f"{_ctx(file_label, index, f'params.panels[{pi}].builder')} (id={fig_id!r}): "
                f"invalid sub-builder {sub_b!r}; allowed: {sorted(allowed_sub)}"
            )
        sub_req = BUILTIN_DATA_REQUIREMENTS[sub_b]
        sub_data = str(panel.get("data", "") or "").strip()
        if "none" not in sub_req and not sub_data:
            raise SpecError(
                f"{_ctx(file_label, index, f'params.panels[{pi}].data')} (id={fig_id!r}): "
                f"sub-builder {sub_b!r} requires a relative 'data' file path"
            )
    return panels


def resolve_composite_panel_data(panel: dict[str, Any], spec_path: Path, fig_id: str, pi: int) -> Path | None:
    sub_data = str(panel.get("data", "") or "").strip()
    if not sub_data:
        return None
    raw_path = Path(sub_data)
    if raw_path.is_absolute():
        raise SpecError(f"{fig_id}.panels[{pi}]: data path must be relative to spec directory, got {sub_data!r}")
    spec_root = spec_path.resolve().parent
    resolved = (spec_root / raw_path).resolve()
    try:
        resolved.relative_to(spec_root)
    except ValueError as exc:
        raise SpecError(f"{fig_id}.panels[{pi}]: data path escapes spec directory: {sub_data!r}") from exc
    if not resolved.exists() or not resolved.is_file():
        raise SpecError(
            f"{fig_id}.panels[{pi}]: field 'data' points to missing file {resolved} (from {sub_data!r})"
        )
    return resolved


def validate_builtin_data_mode(
    builder: str,
    data_mode: str,
    data_val: str,
    file_label: str = "<spec>",
    index: int | None = None,
    fig_id: str = "",
) -> None:
    """Enforce declared data requirements for every registered built-in builder."""
    if builder not in BUILTIN_DATA_REQUIREMENTS:
        return
    allowed = BUILTIN_DATA_REQUIREMENTS[builder]
    id_part = f" (id={fig_id!r})" if fig_id else ""
    if data_mode not in allowed:
        raise SpecError(
            f"{_ctx(file_label, index, 'data_mode')}{id_part}: builder {builder!r} requires "
            f"data_mode in {sorted(allowed)}, got {data_mode!r}"
        )
    if data_mode == "file" and not data_val:
        raise SpecError(
            f"{_ctx(file_label, index, 'data')}{id_part}: builder {builder!r} with "
            f"data_mode='file' requires a non-empty 'data' path"
        )


def resolve_data_path(spec: FigureSpec, spec_path: Path) -> Path | None:
    """Resolve `spec.data` strictly relative to `spec_path.parent` (never CWD fallback)."""
    validate_builtin_data_mode(spec.builder, spec.data_mode, spec.data, str(spec_path), None, spec.id)
    if spec.data_mode in {"none", "literature"} or not spec.data:
        if spec.data_mode == "file" and not spec.data:
            raise SpecError(f"{spec.id}: data_mode='file' requires a 'data' path")
        return None
    raw_path = Path(spec.data)
    if raw_path.is_absolute():
        raise SpecError(f"{spec.id}: data path must be relative to spec directory, got absolute path {spec.data!r}")
    spec_root = spec_path.resolve().parent
    resolved = (spec_root / raw_path).resolve()
    try:
        resolved.relative_to(spec_root)
    except ValueError as exc:
        raise SpecError(f"{spec.id}: data path escapes spec directory: {spec.data!r}") from exc
    if not resolved.exists() or not resolved.is_file():
        raise SpecError(
            f"{spec.id}: field 'data' points to missing file {resolved} (from {spec.data!r})"
        )
    return resolved


def check_spec_static(spec_path: str | Path) -> list[Check]:
    """Pure static manifest check — NEVER imports or executes any builder script."""
    path = Path(spec_path)
    checks: list[Check] = []
    try:
        specs = load_specs(path)
    except SpecError as exc:
        return [Check("FAIL", "spec schema", str(exc), file=str(path), rule="spec.schema")]
    except OSError as exc:
        return [Check("FAIL", "spec read", str(exc), file=str(path), rule="spec.read")]

    checks.append(Check("PASS", "spec schema", f"{len(specs)} figure(s)", file=str(path), rule="spec.schema"))
    for spec in specs:
        try:
            validate_builtin_data_mode(spec.builder, spec.data_mode, spec.data, str(path), None, spec.id)
        except SpecError as exc:
            checks.append(Check(
                "FAIL", f"{spec.id} data", str(exc),
                file=str(path), location=spec.id, rule="spec.data",
            ))
            continue
        if spec.builder == "builtin:composite":
            panels = spec.params.get("panels", [])
            sub_ok = True
            if spec.data:
                try:
                    resolve_data_path(spec, path)
                except SpecError as exc:
                    sub_ok = False
                    checks.append(Check(
                        "FAIL", f"{spec.id} data", str(exc),
                        file=str(path), location=spec.id, rule="spec.data",
                    ))
            for pi, panel in enumerate(panels):
                try:
                    resolved_sub = resolve_composite_panel_data(panel, path, spec.id, pi)
                    sub_b = str(panel.get("builder", ""))
                    if resolved_sub is None and "none" not in BUILTIN_DATA_REQUIREMENTS[sub_b]:
                        raise SpecError(f"{spec.id}.panels[{pi}]: missing required 'data' file")
                    if resolved_sub is not None:
                        sub_params = dict(panel.get("params") or {})
                        validate_builtin_csv(sub_b, resolved_sub, sub_params, f"{spec.id}.panels[{pi}]")
                except (SpecError, ValueError) as exc:
                    sub_ok = False
                    checks.append(Check(
                        "FAIL", f"{spec.id} panel[{pi}] data", str(exc),
                        file=str(path), location=spec.id, rule="spec.data",
                    ))
            if sub_ok:
                checks.append(Check(
                    "PASS", f"{spec.id} data", f"{len(panels)} composite panel(s) verified",
                    file=str(path), location=spec.id, rule="spec.data",
                ))
        elif spec.data_mode == "file":
            try:
                resolved = resolve_data_path(spec, path)
                if spec.builder.startswith("builtin:") and resolved is not None:
                    validate_builtin_csv(spec.builder, resolved, spec.params, spec.id)
                checks.append(Check(
                    "PASS", f"{spec.id} data", str(resolved.name) if resolved else "none",
                    file=str(path), location=spec.id, rule="spec.data",
                ))
            except (SpecError, ValueError) as exc:
                checks.append(Check(
                    "FAIL", f"{spec.id} data", str(exc),
                    file=str(path), location=spec.id, rule="spec.data",
                ))
        else:
            checks.append(Check(
                "PASS", f"{spec.id} data", f"data_mode={spec.data_mode}",
                file=str(path), location=spec.id, rule="spec.data",
            ))

        if spec.builder.startswith("script:"):
            checks.append(Check(
                "WARN",
                f"{spec.id} builder",
                f"external script '{spec.builder}' requires explicit authorization to execute (not imported during check)",
                file=str(path),
                location=spec.id,
                rule="spec.external_script",
            ))
        else:
            checks.append(Check(
                "PASS",
                f"{spec.id} builder",
                spec.builder,
                file=str(path),
                location=spec.id,
                rule="spec.builder",
            ))
    return checks
