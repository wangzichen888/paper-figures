"""Portable figure registry read/write and integrity verification.

Deliberately avoids importing PyMuPDF at module import time so schema/CSV tools
work cleanly even in minimal environments.
"""
from __future__ import annotations

import csv
import hashlib
import os
from pathlib import Path
import tempfile
from typing import Iterable

from .checks import Check

FIELDS = [
    "fig_id",
    "claim",
    "evidence_type",
    "chart_type",
    "panels",
    "data_source",
    "data_mode",
    "input_sha256",
    "panel_inputs",
    "section",
    "placement",
    "first_reference",
    "status",
    "caption_status",
    "caption",
    "builder",
    "build_status",
    "content_kind",
    "outputs",
    "output_pdf",
    "sha256_pdf",
    "output_png",
    "sha256_png",
    "output_svg",
    "sha256_svg",
    "provenance",
    "spec_sha256",
    "profile_name",
    "profile_sha256",
    "profile_width_mm",
    "effective_width_mm",
    "effective_height_mm",
    "builder_digest",
    "layout_status",
    "layout_issues",
    "effective_params",
    "notes",
]

REQUIRED_OWNERSHIP_COLUMNS = frozenset({
    "fig_id",
    "outputs",
    "output_pdf",
    "sha256_pdf",
    "output_png",
    "sha256_png",
    "output_svg",
    "sha256_svg",
})

REQUIRED_DRAFT = ["fig_id", "claim", "evidence_type", "chart_type", "panels", "placement", "status"]
REQUIRED_FINAL = REQUIRED_DRAFT + ["section", "first_reference", "caption"]
GENERATED_KEYS = [
    "input_sha256",
    "panel_inputs",
    "build_status",
    "content_kind",
    "outputs",
    "output_pdf",
    "sha256_pdf",
    "output_png",
    "sha256_png",
    "output_svg",
    "sha256_svg",
    "provenance",
    "spec_sha256",
    "profile_name",
    "profile_sha256",
    "profile_width_mm",
    "effective_width_mm",
    "effective_height_mm",
    "builder_digest",
    "layout_status",
    "layout_issues",
    "effective_params",
]


def sha256_file(path: str | Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def to_portable_relpath(target: Path, anchor_dir: Path) -> str:
    """Serialize `target` strictly as a POSIX relative path anchored to `anchor_dir`.

    Raises ValueError if the path cannot be represented portably (e.g. different Windows drive).
    """
    target_res = target.resolve()
    anchor_res = anchor_dir.resolve()
    try:
        rel = os.path.relpath(str(target_res), str(anchor_res))
    except ValueError as exc:
        raise ValueError(
            f"cannot write portable relative path from {anchor_res} to {target_res} "
            "(cross-drive or unrepresentable path)"
        ) from exc
    posix = Path(rel).as_posix()
    if posix.startswith("/") or (len(posix) >= 2 and posix[1] == ":"):
        raise ValueError(f"resolved path is not relative: {posix!r}")
    return posix


def resolve_registry_path(rel_value: str, registry_path: Path) -> Path:
    """Resolve an output path strictly relative to `registry_path.parent` (never CWD)."""
    raw = rel_value.strip()
    if not raw:
        raise ValueError("empty path")
    if "\\" in raw:
        # Normalize for resolution, though check_registry warns on non-POSIX separators
        raw_norm = raw.replace("\\", "/")
    else:
        raw_norm = raw
    p = Path(raw_norm)
    if p.is_absolute() or (len(raw_norm) >= 2 and raw_norm[1] == ":"):
        raise ValueError(f"non-portable absolute path in registry: {rel_value!r}")
    return (registry_path.resolve().parent / p).resolve()


def read_registry_with_header(path: str | Path) -> tuple[list[str], list[dict[str, str]]]:
    """Read registry CSV returning `(fieldnames, rows)` or raising ValueError on malformed CSV."""
    p = Path(path)
    if not p.exists():
        return [], []
    with p.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if not reader.fieldnames:
            raise ValueError(f"registry CSV has no header: {p}")
        return list(reader.fieldnames), list(reader)


def read_registry(path: str | Path) -> list[dict[str, str]]:
    _, rows = read_registry_with_header(path)
    return rows


def write_registry(path: str | Path, rows: Iterable[dict[str, str]]) -> None:
    """Atomically write registry CSV using an exclusive random temp file in the same directory.

    Never touches any pre-existing `.{name}.tmp` user file and cleans up ONLY the
    temp file created by this invocation if replacement does not complete (P0-04, P0-07).
    """
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    rows_list = list(rows)
    fields = list(FIELDS)
    for row in rows_list:
        for key in row:
            if key not in fields:
                fields.append(key)

    fd: int | None = None
    tmp_path: Path | None = None
    last_err: OSError | None = None
    for _ in range(16):
        try:
            fd, tmp_name = tempfile.mkstemp(
                prefix=f".{path.name}.",
                suffix=".tmp",
                dir=str(path.parent),
            )
            tmp_path = Path(tmp_name)
            break
        except FileExistsError as exc:
            last_err = exc
            continue
    if fd is None or tmp_path is None:
        raise OSError(f"failed to create exclusive temp file for registry {path}: {last_err}")

    replaced = False
    try:
        try:
            with os.fdopen(fd, "w", encoding="utf-8", newline="") as handle:
                fd = None  # owned by handle now
                writer = csv.DictWriter(handle, fieldnames=fields)
                writer.writeheader()
                for row in rows_list:
                    writer.writerow({key: row.get(key, "") for key in fields})
                handle.flush()
                try:
                    os.fsync(handle.fileno())
                except OSError:
                    pass
        finally:
            if fd is not None:
                try:
                    os.close(fd)
                except OSError:
                    pass
        os.replace(tmp_path, path)
        replaced = True
    finally:
        if not replaced and tmp_path is not None:
            try:
                tmp_path.unlink(missing_ok=True)
            except OSError:
                pass


def replace_row(rows: list[dict[str, str]], new_row: dict[str, str]) -> list[dict[str, str]]:
    """Replace an existing row's full generated state (clearing stale columns like old SVG)."""
    fig_id = (new_row.get("fig_id") or "").strip()
    cleaned = {k: "" for k in GENERATED_KEYS}
    cleaned.update(new_row)
    out = list(rows)
    for idx, existing in enumerate(out):
        if (existing.get("fig_id") or "").strip() == fig_id:
            merged = dict(existing)
            for gk in GENERATED_KEYS:
                merged[gk] = ""
            merged.update(cleaned)
            out[idx] = merged
            return out
    out.append(cleaned)
    return out


def check_registry(path: str | Path, *, spec_path: str | Path | None = None) -> list[Check]:
    path = Path(path)
    if not path.exists():
        return [Check("FAIL", "registry", f"missing {path}", file=str(path), rule="registry.missing")]
    try:
        rows = read_registry(path)
    except Exception as exc:
        return [Check("FAIL", "registry read", str(exc), file=str(path), rule="registry.read")]

    checks: list[Check] = [
        Check("PASS", "registry rows", str(len(rows)), file=str(path), rule="registry.rows")
    ]
    if not rows:
        checks.append(Check("WARN", "registry empty", str(path), file=str(path), rule="registry.empty"))
        return checks

    header = set(rows[0].keys())
    missing_cols = [c for c in REQUIRED_DRAFT if c not in header]
    checks.append(Check(
        "FAIL" if missing_cols else "PASS",
        "registry columns",
        str(missing_cols) if missing_cols else "ok",
        file=str(path),
        rule="registry.columns",
    ))

    seen_ids: dict[str, str] = {}
    duplicates: list[str] = []
    seen_outputs: dict[str, str] = {}
    output_collisions: list[str] = []

    for idx, row in enumerate(rows, start=2):
        fig_id = (row.get("fig_id") or "").strip()
        if not fig_id:
            checks.append(Check(
                "FAIL", "registry fig_id", f"empty fig_id at row {idx}",
                file=str(path), location=f"row {idx}", rule="registry.fig_id",
            ))
            continue

        folded = fig_id.lower()
        if folded in seen_ids:
            duplicates.append(fig_id)
        else:
            seen_ids[folded] = fig_id

        status = (row.get("status") or "draft").strip().lower()
        req = REQUIRED_FINAL if status == "final" else REQUIRED_DRAFT
        empty_fields = [c for c in req if not (row.get(c) or "").strip()]
        checks.append(Check(
            "FAIL" if (empty_fields and status == "final") else ("WARN" if empty_fields else "PASS"),
            f"{fig_id} fields",
            str(empty_fields) if empty_fields else "ok",
            file=str(path),
            location=fig_id,
            rule="registry.fields",
        ))

        content_kind = (row.get("content_kind") or "").strip().lower()
        if content_kind in {"vector", "mixed", "raster", "unknown"}:
            checks.append(Check(
                "UNKNOWN" if content_kind == "unknown" else "PASS",
                f"{fig_id} content_kind",
                content_kind,
                file=str(path),
                location=fig_id,
                rule="registry.content_kind",
                coverage="unverified" if content_kind == "unknown" else "verified",
            ))
        elif content_kind:
            checks.append(Check(
                "FAIL", f"{fig_id} content_kind", f"invalid content_kind {content_kind!r}",
                file=str(path), location=fig_id, rule="registry.content_kind",
            ))
        elif status == "final":
            checks.append(Check(
                "FAIL", f"{fig_id} content_kind", "final figure missing content_kind",
                file=str(path), location=fig_id, rule="registry.content_kind",
            ))

        declared_formats = [
            f.strip().lower()
            for f in (row.get("outputs") or "").split(",")
            if f.strip()
        ]
        present_formats = [
            fmt for fmt in ("pdf", "png", "svg") if (row.get(f"output_{fmt}") or "").strip()
        ]
        target_formats = list(dict.fromkeys([*declared_formats, *present_formats]))

        if not target_formats:
            checks.append(Check(
                "FAIL" if status == "final" else "UNKNOWN",
                f"{fig_id} outputs",
                "no output artifacts declared (unverified draft)" if status != "final" else "final figure has no declared outputs",
                file=str(path),
                location=fig_id,
                rule="registry.outputs",
                coverage="unverified" if status != "final" else "verified",
            ))
            continue

        verified_files_by_fmt: dict[str, Path] = {}
        for fmt in target_formats:
            col_path = f"output_{fmt}"
            col_hash = f"sha256_{fmt}"
            rel_val = (row.get(col_path) or "").strip()
            expected_hash = (row.get(col_hash) or "").strip()
            if not rel_val:
                checks.append(Check(
                    "FAIL", f"{fig_id} {col_path}", f"declared format '{fmt}' missing path",
                    file=str(path), location=fig_id, rule=f"registry.{col_path}",
                ))
                continue

            if "\\" in rel_val:
                checks.append(Check(
                    "WARN", f"{fig_id} {col_path} separator",
                    f"non-POSIX separator in {rel_val!r}",
                    file=str(path), location=fig_id, rule="registry.posix_path",
                ))

            try:
                resolved = resolve_registry_path(rel_val, path)
            except ValueError as exc:
                checks.append(Check(
                    "FAIL", f"{fig_id} {col_path}", str(exc),
                    file=str(path), location=fig_id, rule="registry.portable_path",
                ))
                continue

            norm_key = str(resolved).lower()
            if norm_key in seen_outputs and seen_outputs[norm_key] != fig_id:
                output_collisions.append(f"{fig_id} & {seen_outputs[norm_key]} -> {rel_val}")
            seen_outputs[norm_key] = fig_id

            if not resolved.exists() or not resolved.is_file():
                checks.append(Check(
                    "FAIL", f"{fig_id} {col_path}", f"missing file: {resolved}",
                    file=str(path), location=fig_id, rule=f"registry.{col_path}",
                ))
                continue

            verified_files_by_fmt[fmt] = resolved
            checks.append(Check(
                "PASS", f"{fig_id} {col_path}", rel_val,
                file=str(path), location=fig_id, rule=f"registry.{col_path}",
            ))

            if expected_hash:
                actual = sha256_file(resolved)
                checks.append(Check(
                    "PASS" if actual == expected_hash else "FAIL",
                    f"{fig_id} {col_hash}",
                    actual if actual == expected_hash else f"mismatch: expected {expected_hash[:12]}..., got {actual[:12]}...",
                    file=str(path),
                    location=fig_id,
                    rule=f"registry.{col_hash}",
                ))
            else:
                checks.append(Check(
                    "FAIL" if status == "final" else "WARN",
                    f"{fig_id} {col_hash}",
                    "missing sha256 digest" + (" (required for final)" if status == "final" else ""),
                    file=str(path), location=fig_id, rule=f"registry.{col_hash}",
                ))

        # Re-inspect actual artifact content to catch forged content_kind (P0-07)
        if content_kind and content_kind in {"vector", "mixed", "raster"} and verified_files_by_fmt:
            probe_path = (
                verified_files_by_fmt.get("pdf")
                or verified_files_by_fmt.get("svg")
                or verified_files_by_fmt.get("png")
            )
            if probe_path is not None:
                from .check_figure import classify_figure_content

                actual_kind = classify_figure_content(probe_path)
                if actual_kind == "unknown":
                    checks.append(Check(
                        "UNKNOWN",
                        f"{fig_id} content_kind verify",
                        f"could not verify declared content_kind={content_kind!r} from {probe_path.name}",
                        file=str(path),
                        location=fig_id,
                        rule="registry.content_kind_verify",
                        coverage="unverified",
                    ))
                elif actual_kind != content_kind:
                    checks.append(Check(
                        "FAIL",
                        f"{fig_id} content_kind verify",
                        f"declared content_kind={content_kind!r} contradicts actual artifact {probe_path.name} ({actual_kind!r})",
                        file=str(path),
                        location=fig_id,
                        rule="registry.content_kind_verify",
                    ))
                else:
                    checks.append(Check(
                        "PASS",
                        f"{fig_id} content_kind verify",
                        f"verified {actual_kind!r} from {probe_path.name}",
                        file=str(path),
                        location=fig_id,
                        rule="registry.content_kind_verify",
                    ))

    checks.append(Check(
        "FAIL" if duplicates else "PASS",
        "registry duplicate ids",
        str(duplicates) if duplicates else "none",
        file=str(path),
        rule="registry.duplicate_ids",
    ))
    checks.append(Check(
        "FAIL" if output_collisions else "PASS",
        "registry output collisions",
        str(output_collisions) if output_collisions else "none",
        file=str(path),
        rule="registry.output_collisions",
    ))

    if spec_path is not None:
        import json as _json
        spec_root = Path(spec_path).resolve().parent
        for row in rows:
            fid = (row.get("fig_id") or "").strip()
            p_raw = (row.get("panel_inputs") or "").strip()
            rec_hash = (row.get("input_sha256") or "").strip()
            if p_raw:
                try:
                    entries = _json.loads(p_raw)
                except Exception as exc:
                    checks.append(Check(
                        "FAIL", f"{fid} panel_inputs", f"invalid JSON: {exc}",
                        file=str(path), location=fid, rule="registry.input_verify",
                    ))
                    continue
                recomputed = []
                drift = []
                for ent in entries:
                    rel_src = ent.get("data_source", "")
                    exp_h = ent.get("sha256", "")
                    if not rel_src:
                        recomputed.append(ent)
                        continue
                    src_file = (spec_root / Path(rel_src)).resolve()
                    if not src_file.exists():
                        drift.append(f"panel[{ent.get('panel')}] missing {rel_src}")
                        continue
                    act_h = sha256_file(src_file)
                    if act_h != exp_h:
                        drift.append(f"panel[{ent.get('panel')}] {rel_src} changed ({exp_h[:10]}.. -> {act_h[:10]}..)")
                    recomputed.append({**ent, "sha256": act_h})
                comp_h = hashlib.sha256(
                    _json.dumps(recomputed, sort_keys=True, separators=(",", ":")).encode("utf-8")
                ).hexdigest()
                if drift or (rec_hash and comp_h != rec_hash):
                    checks.append(Check(
                        "FAIL", f"{fid} input verify",
                        "; ".join(drift) if drift else f"composite input_sha256 mismatch ({rec_hash[:10]}.. vs {comp_h[:10]}..)",
                        file=str(path), location=fid, rule="registry.input_verify",
                    ))
                else:
                    checks.append(Check(
                        "PASS", f"{fid} input verify", f"verified {len(entries)} panel input(s)",
                        file=str(path), location=fid, rule="registry.input_verify",
                    ))
            elif rec_hash and (row.get("data_source") or "").strip():
                rel_src = (row.get("data_source") or "").strip()
                src_file = (spec_root / Path(rel_src)).resolve()
                if not src_file.exists():
                    checks.append(Check(
                        "FAIL", f"{fid} input verify", f"missing source CSV: {rel_src}",
                        file=str(path), location=fid, rule="registry.input_verify",
                    ))
                else:
                    act_h = sha256_file(src_file)
                    checks.append(Check(
                        "PASS" if act_h == rec_hash else "FAIL",
                        f"{fid} input verify",
                        rel_src if act_h == rec_hash else f"{rel_src} changed ({rec_hash[:10]}.. -> {act_h[:10]}..)",
                        file=str(path), location=fid, rule="registry.input_verify",
                    ))
    return checks
