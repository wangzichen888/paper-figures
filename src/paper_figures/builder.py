"""Atomic, ownership-verified, manifest-driven figure builder (Round 2)."""
from __future__ import annotations

import hashlib
import importlib.util
import inspect
import json
import os
from pathlib import Path
import shutil
import stat
import sys
import uuid
from typing import Any, Callable

import matplotlib
import numpy

from .builtins import BUILTIN_REGISTRY
from .check_figure import classify_figure_content
from .contracts import validate_builtin_csv
from .registry import (
    REQUIRED_OWNERSHIP_COLUMNS,
    read_registry_with_header,
    replace_row,
    resolve_registry_path,
    sha256_file,
    to_portable_relpath,
    write_registry,
)
from .spec import FigureSpec, SpecError, load_specs, resolve_data_path
from .style import FigureStyle, _output_with_ext, load_style, save_figure, use_style

_PACKAGE_VERSION = "0.3.1"


def _package_source_digest() -> str:
    """Deterministic SHA-256 across sorted Python source files in this installed package."""
    pkg_root = Path(__file__).resolve().parent
    h = hashlib.sha256()
    for py_file in sorted(pkg_root.rglob("*.py")):
        rel = py_file.relative_to(pkg_root).as_posix()
        h.update(rel.encode("utf-8"))
        h.update(b"\x00")
        h.update(py_file.read_bytes())
        h.update(b"\x00")
    return h.hexdigest()


_BUILDER_VERSION = f"paper-figures/{_PACKAGE_VERSION}+src:{_package_source_digest()[:12]}"


def _is_reparse_or_symlink(path: Path) -> bool:
    """Detect POSIX symlinks AND Windows NTFS junctions / reparse points."""
    try:
        if path.is_symlink():
            return True
    except OSError:
        pass
    if hasattr(path, "is_junction"):
        try:
            if path.is_junction():
                return True
        except OSError:
            pass
    try:
        st = os.lstat(path)
    except OSError:
        return False
    flag = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0)
    attrs = getattr(st, "st_file_attributes", 0)
    return bool(flag and (attrs & flag))


def _resolve_external_script(
    spec: FigureSpec,
    spec_path: Path,
    allow_external_scripts: bool,
    trusted_root: Path | None,
) -> Path:
    if not allow_external_scripts:
        raise SpecError(
            f"{spec.id}: external builder '{spec.builder}' is disabled by default for safety. "
            "Use a registered 'builtin:*' builder, or pass --allow-external-scripts --trusted-root <dir>."
        )
    if trusted_root is None:
        raise SpecError(
            f"{spec.id}: --trusted-root is required when --allow-external-scripts is enabled."
        )

    rel_str = spec.builder.split(":", 1)[1].strip()
    rel_path = Path(rel_str)
    if rel_path.is_absolute():
        raise SpecError(f"{spec.id}: external script path must be relative to spec dir, got {rel_str!r}")
    if ".." in rel_path.parts:
        raise SpecError(f"{spec.id}: external script path must not contain '..': {rel_str!r}")

    # Strictly relative to spec_path.parent (NO CWD fallback!)
    spec_root = spec_path.resolve().parent
    candidate = spec_root / rel_path
    if not os.path.lexists(candidate):
        raise SpecError(f"{spec.id}: external script not found at {candidate} (no CWD fallback)")
    if candidate.suffix.lower() != ".py":
        raise SpecError(f"{spec.id}: external script must be a .py file, got {candidate.name!r}")

    # Reject any symlink or NTFS junction along the relative path inside spec_root
    check_cur = spec_root
    for part in rel_path.parts:
        check_cur = check_cur / part
        if _is_reparse_or_symlink(check_cur):
            resolved_link = check_cur.resolve()
            resolved_root = trusted_root.resolve()
            try:
                resolved_link.relative_to(resolved_root)
            except ValueError as exc:
                raise SpecError(
                    f"{spec.id}: symlink/junction {check_cur} escapes trusted_root {resolved_root}"
                ) from exc
            raise SpecError(f"{spec.id}: symlink/junction external script refused: {check_cur}")

    resolved_root = trusted_root.resolve()
    resolved_script = candidate.resolve()
    try:
        resolved_script.relative_to(resolved_root)
    except ValueError as exc:
        raise SpecError(
            f"{spec.id}: external script {resolved_script} escapes trusted_root {resolved_root}"
        ) from exc
    if not resolved_script.is_file():
        raise SpecError(f"{spec.id}: external script is not a regular file: {resolved_script}")
    return resolved_script


def _load_builder(
    spec: FigureSpec,
    spec_path: Path,
    allow_external_scripts: bool,
    trusted_root: Path | None,
) -> tuple[Callable[..., Any], str]:
    if spec.builder.startswith("builtin:"):
        fn = BUILTIN_REGISTRY.get(spec.builder)
        if fn is None:
            raise SpecError(f"{spec.id}: unknown builtin builder {spec.builder!r}")
        return fn, _BUILDER_VERSION

    if spec.builder.startswith("script:"):
        script = _resolve_external_script(spec, spec_path, allow_external_scripts, trusted_root)
        script_digest = f"sha256:{sha256_file(script)}"
        module_name = f"paper_figures_ext_{uuid.uuid4().hex[:10]}"
        mod_spec = importlib.util.spec_from_file_location(module_name, script)
        if mod_spec is None or mod_spec.loader is None:
            raise SpecError(f"{spec.id}: cannot load module from {script}")
        module = importlib.util.module_from_spec(mod_spec)
        mod_spec.loader.exec_module(module)
        build_fn = getattr(module, "build", None)
        if not callable(build_fn):
            raise SpecError(f"{spec.id}: {script} must define callable build(spec, data_path=None)")
        return build_fn, script_digest

    raise SpecError(f"{spec.id}: unsupported builder {spec.builder!r}")


def _invoke_builder(fn: Callable[..., Any], spec: FigureSpec, data_path: Path | None):
    sig = inspect.signature(fn)
    params = list(sig.parameters.values())
    if len(params) >= 2 or any(p.kind == inspect.Parameter.VAR_KEYWORD for p in params):
        fig = fn(spec, data_path=data_path)
    else:
        fig = fn(spec)
    if fig is None or not hasattr(fig, "savefig"):
        raise SpecError(f"{spec.id}: builder '{spec.builder}' did not return a Matplotlib Figure")
    return fig


def _effective_formats(spec: FigureSpec, style: FigureStyle, cli_svg: bool) -> list[str]:
    """Precedence: CLI `--svg` adds svg; explicit `spec.outputs` overrides profile; else profile + defaults."""
    if spec.outputs_explicit:
        fmts = list(spec.outputs)
    else:
        fmts = ["pdf", "png"]
        if style.svg and "svg" not in fmts:
            fmts.append("svg")
    if cli_svg and "svg" not in fmts:
        fmts.append("svg")
    return fmts


def _read_registry_for_ownership(reg_p: Path) -> tuple[bool, list[dict[str, str]], dict[str, tuple[str, str, str]]]:
    """Strictly validate an existing registry before allowing overwrites or deletions.

    Returns `(reg_exists, rows, managed_map)` where `managed_map` maps
    `resolved_path.lower() -> (fig_id, fmt, expected_sha256)`.
    """
    if not os.path.lexists(reg_p):
        return False, [], {}
    if _is_reparse_or_symlink(reg_p):
        raise SpecError(f"registry path is a symlink/junction (refused): {reg_p}")
    if not reg_p.is_file():
        raise SpecError(f"registry path is not a regular file: {reg_p}")
    try:
        fieldnames, rows = read_registry_with_header(reg_p)
    except Exception as exc:
        raise SpecError(f"existing registry is unreadable/invalid CSV ({reg_p}): {exc}") from exc

    header_set = set(fieldnames)
    missing_cols = sorted(REQUIRED_OWNERSHIP_COLUMNS - header_set)
    if missing_cols:
        raise SpecError(
            f"existing CSV {reg_p} is not a valid paper-figures registry (missing columns: {missing_cols})"
        )

    managed: dict[str, tuple[str, str, str]] = {}
    seen_ids: set[str] = set()
    for idx, row in enumerate(rows, start=2):
        fid = (row.get("fig_id") or "").strip()
        if not fid:
            raise SpecError(f"existing registry {reg_p} has blank fig_id at row {idx}")
        folded = fid.lower()
        if folded in seen_ids:
            raise SpecError(f"existing registry {reg_p} has duplicate fig_id {fid!r}")
        seen_ids.add(folded)
        for fmt in ("pdf", "png", "svg"):
            rel_val = (row.get(f"output_{fmt}") or "").strip()
            if not rel_val:
                continue
            try:
                resolved = resolve_registry_path(rel_val, reg_p)
            except ValueError as exc:
                raise SpecError(f"existing registry {reg_p} has unsafe path for {fid}.{fmt}: {exc}") from exc
            key = str(resolved).lower()
            expected_hash = (row.get(f"sha256_{fmt}") or "").strip()
            managed[key] = (fid, fmt, expected_hash)
    return True, rows, managed


def _verify_file_writable_by_owner(
    target: Path,
    fig_id: str,
    fmt: str,
    reg_exists: bool,
    managed_map: dict[str, tuple[str, str, str]],
    *,
    action: str,
) -> None:
    """Block overwriting or deleting any unmanaged, tampered, or foreign-owned file."""
    if not os.path.lexists(target):
        return
    if _is_reparse_or_symlink(target):
        raise SpecError(f"{fig_id}: refusing to {action} symlink/junction target: {target}")
    if not target.is_file():
        raise SpecError(f"{fig_id}: refusing to {action} non-regular target: {target}")
    if not reg_exists:
        raise SpecError(
            f"{fig_id}: refusing to {action} existing unmanaged file {target.name} "
            "(no verified figure_registry.csv present)"
        )
    key = str(target.resolve()).lower()
    owner = managed_map.get(key)
    if owner is None:
        raise SpecError(
            f"{fig_id}: refusing to {action} unmanaged file {target.name} "
            "(not recorded in figure_registry.csv)"
        )
    owner_id, owner_fmt, expected_hash = owner
    if owner_id != fig_id or owner_fmt != fmt:
        raise SpecError(
            f"{fig_id}: ownership conflict on {target.name} "
            f"(registered to {owner_id!r} format {owner_fmt!r}, requested {fig_id!r} format {fmt!r})"
        )
    if not expected_hash:
        raise SpecError(
            f"{fig_id}: refusing to {action} {target.name} (missing sha256 in registry; cannot verify unmodified ownership)"
        )
    actual_hash = sha256_file(target)
    if actual_hash != expected_hash:
        raise SpecError(
            f"{fig_id}: refusing to {action} locally modified/tampered file {target.name} "
            f"(expected sha256 {expected_hash[:12]}..., got {actual_hash[:12]}...)"
        )


def _validate_target_paths(
    specs: list[FigureSpec],
    out_dir: Path,
    registry_path: Path,
    style: FigureStyle,
    cli_svg: bool,
    reg_exists: bool,
    managed_map: dict[str, tuple[str, str, str]],
    *,
    retire_removed: bool = False,
    existing_rows: list[dict[str, str]] | None = None,
) -> list[Path]:
    """Pre-check ALL output paths & stale removals BEFORE creating/writing anything."""
    if _is_reparse_or_symlink(out_dir):
        raise SpecError(f"output directory is a symlink/junction (refused): {out_dir}")
    out_root = out_dir.resolve()
    reg_resolved = registry_path.resolve()
    # Verify registry anchor can express paths inside out_root portably
    to_portable_relpath(out_root / "probe.pdf", reg_resolved.parent)

    seen_targets: dict[str, str] = {}
    planned_stale: list[Path] = []
    for spec in specs:
        fmts = _effective_formats(spec, style, cli_svg)
        for fmt in fmts:
            target = _output_with_ext(out_root / spec.id, fmt)
            if os.path.lexists(target) and _is_reparse_or_symlink(target):
                raise SpecError(f"{spec.id}: target path is a symlink/junction (refused): {target}")
            resolved = target.resolve()
            try:
                resolved.relative_to(out_root)
            except ValueError as exc:
                raise SpecError(f"{spec.id}: output path escapes output directory: {resolved}") from exc
            if resolved == reg_resolved:
                raise SpecError(f"{spec.id}: output path collides with registry file: {resolved}")
            key = str(resolved).lower()
            if key in seen_targets:
                raise SpecError(
                    f"{spec.id}: output path collision with {seen_targets[key]} at {resolved.name}"
                )
            seen_targets[key] = spec.id
            _verify_file_writable_by_owner(
                target, spec.id, fmt, reg_exists, managed_map, action="overwrite"
            )

        # Check stale formats: ONLY remove if registered as owned by this (fig_id, fmt) AND unmodified!
        for ext in ("pdf", "png", "svg"):
            if ext in fmts:
                continue
            old_file = _output_with_ext(out_root / spec.id, ext)
            if not os.path.lexists(old_file):
                continue
            old_key = str(old_file.resolve()).lower() if not _is_reparse_or_symlink(old_file) else ""
            if reg_exists and old_key in managed_map:
                owner_id, owner_fmt, _ = managed_map[old_key]
                if owner_id == spec.id and owner_fmt == ext:
                    _verify_file_writable_by_owner(
                        old_file, spec.id, ext, reg_exists, managed_map, action="remove stale"
                    )
                    planned_stale.append(old_file)
            # If unmanaged / not owned by this spec in registry, leave it untouched (never delete!)

    # P1-05: On full builds, cleanly retire unmodified artifacts belonging to figures
    # removed from figures.yaml so they do not become orphaned unmanaged blockers.
    if retire_removed and reg_exists and existing_rows:
        active_ids = {s.id for s in specs}
        for row in existing_rows:
            old_id = (row.get("fig_id") or "").strip()
            if not old_id or old_id in active_ids:
                continue
            for ext in ("pdf", "png", "svg"):
                rel_val = (row.get(f"output_{ext}") or "").strip()
                if not rel_val:
                    continue
                old_file = resolve_registry_path(rel_val, registry_path)
                if not os.path.lexists(old_file):
                    continue
                _verify_file_writable_by_owner(
                    old_file, old_id, ext, reg_exists, managed_map, action="remove retired"
                )
                if old_file not in planned_stale:
                    planned_stale.append(old_file)
    return planned_stale


def _detect_content_kind(outputs: list[Path]) -> str:
    pdf = next((p for p in outputs if p.suffix.lower() == ".pdf"), None)
    if pdf is not None:
        return classify_figure_content(pdf)
    svg = next((p for p in outputs if p.suffix.lower() == ".svg"), None)
    if svg is not None:
        return classify_figure_content(svg)
    png = next((p for p in outputs if p.suffix.lower() == ".png"), None)
    if png is not None:
        return "raster"
    return "unknown"


def _restore_file_from_backup(backup: Path, target: Path) -> None:
    tmp_restore = target.parent / f".restore-{uuid.uuid4().hex[:8]}"
    shutil.copy2(backup, tmp_restore)
    os.replace(tmp_restore, target)


def build_from_spec(
    spec_path: str | Path,
    out_dir: str | Path,
    registry_path: str | Path | None = None,
    only: list[str] | None = None,
    svg: bool = False,
    profile: str | Path | dict[str, Any] | None = None,
    lang: str | None = None,
    theme: str | None = None,
    venue: str | None = None,
    allow_external_scripts: bool = False,
    trusted_root: str | Path | None = None,
    strict_glyphs: bool = False,
) -> tuple[list[dict[str, str]], Path]:
    """Build figures atomically from `figures.yaml` and update `figure_registry.csv`.

    - Refuses to overwrite or delete unmanaged or locally modified files (P0-04).
    - Rolls back ALL replaced/removed files and registry if ANY step fails (P0-07).
    - Auto-enforces strict glyph/replacement-font blocking for `status: final` (P0-10).
    - Records portable logical profile names, hashes, and effective params (P0-09, P2-03).
    """
    spec_p = Path(spec_path)
    out_p = Path(out_dir)
    reg_p = Path(registry_path) if registry_path is not None else (out_p / "figure_registry.csv")
    tr_root = Path(trusted_root) if trusted_root is not None else None

    all_specs = load_specs(spec_p)
    spec_sha256 = sha256_file(spec_p)
    if only:
        wanted = set(only)
        selected = [s for s in all_specs if s.id in wanted]
        missing = wanted - {s.id for s in selected}
        if missing:
            raise SpecError(f"unknown figure ids in --only: {sorted(missing)}")
    else:
        selected = all_specs

    # Resolve style early so invalid profile/theme/venue fails before creating output directories
    preview_style = load_style(profile=profile, lang=lang, theme=theme, venue=venue)

    # Pre-validate ALL data files, composite panels, CSV contracts & external scripts BEFORE touching disk
    resolved_data_map: dict[str, Path | None] = {}
    for spec in selected:
        dpath = resolve_data_path(spec, spec_p)
        resolved_data_map[spec.id] = dpath
        if spec.builder == "builtin:composite":
            from .spec import resolve_composite_panel_data
            for pi, panel in enumerate(spec.params.get("panels", [])):
                sub_dpath = resolve_composite_panel_data(panel, spec_p, spec.id, pi)
                sub_b = str(panel.get("builder", ""))
                if sub_dpath is not None:
                    validate_builtin_csv(sub_b, sub_dpath, dict(panel.get("params") or {}), f"{spec.id}.panels[{pi}]")
        elif spec.builder.startswith("builtin:") and dpath is not None:
            validate_builtin_csv(spec.builder, dpath, spec.params, spec.id)
        if spec.builder.startswith("script:"):
            _resolve_external_script(spec, spec_p, allow_external_scripts, tr_root)

    # Ownership precheck against existing registry (never creates out_p on failure!)
    reg_exists, existing_rows, managed_map = _read_registry_for_ownership(reg_p)
    planned_stale = _validate_target_paths(
        selected, out_p, reg_p, preview_style, cli_svg=svg,
        reg_exists=reg_exists, managed_map=managed_map,
        retire_removed=(not bool(only)),
        existing_rows=existing_rows,
    )

    out_dir_existed = out_p.exists()
    out_p.mkdir(parents=True, exist_ok=True)
    staging_dir = out_p / f".staging-{uuid.uuid4().hex[:10]}"
    backup_dir = staging_dir / "_backup"
    staging_dir.mkdir(parents=True, exist_ok=False)
    backup_dir.mkdir(parents=True, exist_ok=False)

    staged_moves: list[tuple[Path, Path]] = []
    new_rows: list[dict[str, str]] = []
    committed_ok = False
    preserve_backup_dir: Path | None = None

    try:
        for spec in selected:
            data_path = resolved_data_map[spec.id]
            panel_inputs_json = ""
            data_source_val = spec.data
            if spec.builder == "builtin:composite":
                from .spec import resolve_composite_panel_data
                spec_root = spec_p.resolve().parent
                panel_entries = []
                rel_sources = []
                for pi, panel in enumerate(spec.params.get("panels", [])):
                    sub_dpath = resolve_composite_panel_data(panel, spec_p, spec.id, pi)
                    rel_src = to_portable_relpath(sub_dpath, spec_root) if sub_dpath is not None else ""
                    sub_hash = sha256_file(sub_dpath) if sub_dpath is not None else ""
                    if rel_src:
                        rel_sources.append(rel_src)
                    panel_entries.append({
                        "panel": pi,
                        "label": str(panel.get("label", f"({chr(97 + pi)})")),
                        "builder": str(panel.get("builder", "")),
                        "data_source": rel_src,
                        "sha256": sub_hash,
                    })
                panel_inputs_json = json.dumps(panel_entries, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
                input_hash = hashlib.sha256(panel_inputs_json.encode("utf-8")).hexdigest()
                if not data_source_val and rel_sources:
                    data_source_val = ";".join(rel_sources)
            else:
                input_hash = sha256_file(data_path) if data_path else ""
            builder_fn, builder_digest = _load_builder(spec, spec_p, allow_external_scripts, tr_root)
            effective_strict_glyphs = bool(strict_glyphs or spec.status == "final")

            eff_theme = spec.params.get("theme") if theme is None else theme
            with use_style(profile=profile, lang=lang, theme=eff_theme, venue=venue) as active_style:
                fmts = _effective_formats(spec, active_style, cli_svg=svg)
                if spec.builder == "builtin:composite":
                    fig = builder_fn(spec, data_path, spec_path=spec_p)
                else:
                    fig = _invoke_builder(builder_fn, spec, data_path)
                w_in, h_in = fig.get_size_inches()
                eff_w_mm = round(float(w_in) * 25.4, 2)
                eff_h_mm = round(float(h_in) * 25.4, 2)
                staged_outputs = save_figure(
                    fig,
                    staging_dir / spec.id,
                    png_dpi=active_style.dpi,
                    formats=fmts,
                    svg=False,  # already resolved cleanly into `fmts`
                    style=active_style,
                    strict_glyphs=effective_strict_glyphs,
                )
                layout_audit = getattr(fig, "_pf_layout_audit", None)
                if not isinstance(layout_audit, dict) or not layout_audit.get("verified", False):
                    layout_status = "unverified"
                    layout_issues_json = "[]"
                else:
                    l_issues = list(layout_audit.get("issues") or [])
                    layout_status = "verified_clean" if not l_issues else f"warnings:{len(l_issues)}"
                    layout_issues_json = json.dumps(l_issues[:20], ensure_ascii=False, separators=(",", ":"))

            content_kind = _detect_content_kind(staged_outputs)
            profile_tag = (
                f"{active_style.profile_name}@{active_style.profile_sha256[:12]}"
                if active_style.profile_sha256
                else active_style.profile_name
            )
            provenance = (
                f"py={sys.version_info.major}.{sys.version_info.minor};"
                f"mpl={matplotlib.__version__};np={numpy.__version__};"
                f"style={profile_tag};theme={active_style.theme};lang={active_style.lang};"
                f"profile_w={active_style.width_full_mm}mm;w={eff_w_mm}mm;h={eff_h_mm}mm;"
                f"fs={active_style.base_size}pt"
            )
            effective_params = json.dumps(
                {
                    "width_mm": eff_w_mm,
                    "height_mm": eff_h_mm,
                    "profile_width_mm": active_style.width_full_mm,
                    "base_size": active_style.base_size,
                    "font_latin": active_style.font_latin,
                    "font_cjk": active_style.font_cjk,
                    "font_weight": active_style.font_weight,
                    "lang": active_style.lang,
                    "theme": active_style.theme,
                    "outputs": fmts,
                    "png_dpi": 320,
                    "strict_glyphs": effective_strict_glyphs,
                    "params": spec.params,
                },
                sort_keys=True,
                ensure_ascii=False,
                default=str,
            )
            row: dict[str, str] = {
                "fig_id": spec.id,
                "claim": spec.claim,
                "evidence_type": spec.evidence_type,
                "chart_type": spec.chart_type,
                "panels": str(spec.panels),
                "data_source": data_source_val,
                "data_mode": spec.data_mode,
                "input_sha256": input_hash,
                "panel_inputs": panel_inputs_json,
                "section": spec.section,
                "placement": spec.placement,
                "first_reference": spec.first_reference,
                "status": spec.status,
                "caption_status": spec.caption_status,
                "caption": spec.caption,
                "builder": spec.builder,
                "build_status": "built",
                "content_kind": content_kind,
                "outputs": ",".join(fmts),
                "output_pdf": "",
                "sha256_pdf": "",
                "output_png": "",
                "sha256_png": "",
                "output_svg": "",
                "sha256_svg": "",
                "provenance": provenance,
                "spec_sha256": spec_sha256,
                "profile_name": active_style.profile_name,
                "profile_sha256": active_style.profile_sha256,
                "profile_width_mm": f"{active_style.width_full_mm:.2f}",
                "effective_width_mm": f"{eff_w_mm:.2f}",
                "effective_height_mm": f"{eff_h_mm:.2f}",
                "builder_digest": builder_digest,
                "layout_status": layout_status,
                "layout_issues": layout_issues_json,
                "effective_params": effective_params,
                "notes": spec.notes,
            }

            for staged_path in staged_outputs:
                ext = staged_path.suffix.lstrip(".").lower()
                final_path = _output_with_ext(out_p / spec.id, ext)
                staged_moves.append((staged_path, final_path))
                row[f"output_{ext}"] = to_portable_relpath(final_path, reg_p.parent)
                row[f"sha256_{ext}"] = sha256_file(staged_path)

            new_rows.append(row)

        # Compute final registry rows before mutating ANY live file
        if only:
            final_rows = list(existing_rows)
            for r in new_rows:
                final_rows = replace_row(final_rows, r)
        else:
            final_rows = new_rows

        # Back up all files that will be replaced or removed, plus existing registry
        backups: dict[Path, Path | None] = {}
        for _, final_path in staged_moves:
            if final_path.exists():
                bkp = backup_dir / f"{len(backups)}_{final_path.name}"
                shutil.copy2(final_path, bkp)
                backups[final_path] = bkp
            else:
                backups[final_path] = None
        for stale in planned_stale:
            if stale.exists() and stale not in backups:
                bkp = backup_dir / f"{len(backups)}_{stale.name}"
                shutil.copy2(stale, bkp)
                backups[stale] = bkp
        reg_backup: Path | None = None
        if reg_p.exists():
            reg_backup = backup_dir / f"reg_{reg_p.name}"
            shutil.copy2(reg_p, reg_backup)

        # Transactional commit: replace figures, remove stale managed files, write registry
        replaced_targets: list[Path] = []
        removed_stale: list[Path] = []
        try:
            for staged_path, final_path in staged_moves:
                os.replace(staged_path, final_path)
                replaced_targets.append(final_path)
            for stale in planned_stale:
                stale.unlink(missing_ok=True)
                removed_stale.append(stale)
            write_registry(reg_p, final_rows)
            committed_ok = True
        except BaseException as orig_exc:
            # Full rollback of replaced/created files, removed stale files, and registry!
            rollback_errors: list[str] = []
            for target in reversed(replaced_targets):
                bkp = backups.get(target)
                try:
                    if bkp is not None and bkp.exists():
                        _restore_file_from_backup(bkp, target)
                    else:
                        target.unlink(missing_ok=True)
                except OSError as rb_exc:
                    rollback_errors.append(f"restore {target}: {rb_exc}")
            for stale in removed_stale:
                bkp = backups.get(stale)
                if bkp is not None and bkp.exists():
                    try:
                        _restore_file_from_backup(bkp, stale)
                    except OSError as rb_exc:
                        rollback_errors.append(f"restore stale {stale}: {rb_exc}")
            try:
                if reg_backup is not None and reg_backup.exists():
                    _restore_file_from_backup(reg_backup, reg_p)
                else:
                    reg_p.unlink(missing_ok=True)
            except OSError as rb_exc:
                rollback_errors.append(f"restore registry {reg_p}: {rb_exc}")

            if rollback_errors:
                # Double fault: preserve backup directory durably and report exact recovery steps!
                durable_bkp = out_p / f".recovery-backup-{uuid.uuid4().hex[:8]}"
                try:
                    shutil.move(str(backup_dir), str(durable_bkp))
                    preserve_backup_dir = durable_bkp
                except OSError as mv_exc:
                    preserve_backup_dir = backup_dir
                    rollback_errors.append(f"move backup dir: {mv_exc}")
                raise RuntimeError(
                    f"commit failed ({type(orig_exc).__name__}: {orig_exc}) AND rollback was incomplete "
                    f"({'; '.join(rollback_errors)}). Recovery backup preserved at: {preserve_backup_dir}. "
                    f"Manual recovery: copy each backed-up file back over its target and delete {preserve_backup_dir} only after checking registry integrity."
                ) from orig_exc
            raise
    finally:
        if preserve_backup_dir is None:
            shutil.rmtree(staging_dir, ignore_errors=True)
        else:
            # Remove only non-backup temp staging files if backup lives inside staging_dir
            if preserve_backup_dir.parent == staging_dir:
                for child in list(staging_dir.iterdir()):
                    if child != preserve_backup_dir:
                        if child.is_dir():
                            shutil.rmtree(child, ignore_errors=True)
                        else:
                            child.unlink(missing_ok=True)
            else:
                shutil.rmtree(staging_dir, ignore_errors=True)
        if not committed_ok and not out_dir_existed and preserve_backup_dir is None:
            try:
                if out_p.exists() and not any(out_p.iterdir()):
                    out_p.rmdir()
            except OSError:
                pass

    return new_rows, reg_p
