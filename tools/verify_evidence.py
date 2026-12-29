"""Automated evidence index, CSV width, path, test-node, and SHA256SUMS validator (P1-11)."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
from pathlib import Path
import re
import sys


def _sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest().upper()


def validate_csv_widths(csv_path: Path, expected_headers: list[str] | None = None) -> list[str]:
    errors: list[str] = []
    if not csv_path.is_file():
        return [f"missing CSV: {csv_path}"]
    with csv_path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.reader(f)
        rows = list(reader)
    if not rows:
        return [f"empty CSV: {csv_path}"]
    header = rows[0]
    if expected_headers is not None and header != expected_headers:
        errors.append(f"{csv_path.name}: header mismatch {header!r} != {expected_headers!r}")
    width = len(header)
    for line_no, row in enumerate(rows[1:], start=2):
        if len(row) != width:
            errors.append(f"{csv_path.name}: row {line_no} has {len(row)} columns, expected {width}: {row!r}")
    return errors


def validate_index(
    root: Path,
    index_path: Path,
    *,
    collected_nodes: set[str] | None = None,
    sha_manifest: Path | None = None,
) -> list[str]:
    errors: list[str] = []
    errors.extend(validate_csv_widths(index_path))
    if errors:
        return errors

    with index_path.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))

    seen_keys: set[tuple[str, str]] = set()
    for idx, row in enumerate(rows, start=2):
        item = (row.get("item") or "").strip()
        ev_rel = (row.get("evidence_path") or "").strip()
        node = (row.get("test_node") or "").strip()
        expected_sha = (row.get("sha256") or "").strip().upper()
        if not item:
            errors.append(f"{index_path.name}:{idx}: blank item")
        if not ev_rel:
            errors.append(f"{index_path.name}:{idx}: blank evidence_path")
            continue
        if ".." in ev_rel and ("01.md" in ev_rel or "04.md" in ev_rel or "*" in ev_rel):
            errors.append(f"{index_path.name}:{idx}: glob/range shorthand is not a valid path: {ev_rel!r}")
            continue
        ev_abs = (root / ev_rel).resolve()
        try:
            ev_abs.relative_to(root.resolve())
        except ValueError:
            errors.append(f"{index_path.name}:{idx}: path escapes root: {ev_rel!r}")
            continue
        if not ev_abs.exists():
            errors.append(f"{index_path.name}:{idx}: missing evidence file: {ev_rel!r}")
        elif expected_sha and ev_abs.is_file():
            actual_sha = _sha256_file(ev_abs)
            if actual_sha != expected_sha:
                errors.append(f"{index_path.name}:{idx}: sha256 mismatch for {ev_rel}: expected {expected_sha[:12]} got {actual_sha[:12]}")
        dup_key = (item, ev_rel)
        if dup_key in seen_keys:
            errors.append(f"{index_path.name}:{idx}: duplicate row key {dup_key!r}")
        seen_keys.add(dup_key)

        if collected_nodes is not None and node and "::" in node:
            if node not in collected_nodes:
                errors.append(f"{index_path.name}:{idx}: unknown pytest node: {node!r}")

    # Validate external SHA256SUMS if present
    if sha_manifest is not None and sha_manifest.is_file():
        for line_no, raw in enumerate(sha_manifest.read_text(encoding="utf-8").splitlines(), start=1):
            ln = raw.strip()
            if not ln:
                continue
            m = re.match(r"^([0-9A-Fa-f]{64})\s+\*?(.+)$", ln)
            if not m:
                errors.append(f"{sha_manifest.name}:{line_no}: malformed line {ln!r}")
                continue
            exp_h, rel_p = m.group(1).upper(), m.group(2).strip()
            target = root / rel_p
            if not target.is_file():
                errors.append(f"{sha_manifest.name}:{line_no}: missing file {rel_p!r}")
            else:
                act_h = _sha256_file(target)
                if act_h != exp_h:
                    errors.append(f"{sha_manifest.name}:{line_no}: sha256 mismatch on {rel_p}: expected {exp_h[:12]} got {act_h[:12]}")

    return errors


def validate_commands_jsonl(path: Path) -> list[str]:
    errors: list[str] = []
    if not path.is_file():
        return [f"missing commands.jsonl: {path}"]
    for line_no, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not raw.strip():
            continue
        try:
            obj = json.loads(raw)
        except json.JSONDecodeError as exc:
            errors.append(f"{path.name}:{line_no}: invalid JSON: {exc}")
            continue
        cmd = str(obj.get("cmd") or "")
        if "..." in cmd:
            errors.append(f"{path.name}:{line_no}: ellipsis placeholder forbidden in cmd: {cmd!r}")
        for req in ("stage", "cmd", "env", "exit", "log"):
            if req not in obj:
                errors.append(f"{path.name}:{line_no}: missing field {req!r}")
    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate Round 3 evidence CSVs, paths, nodes, commands, and SHA256SUMS.")
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--index", type=Path, required=True)
    parser.add_argument("--nodes-file", type=Path, default=None, help="File listing collected pytest node IDs (one per line)")
    parser.add_argument("--sha-manifest", type=Path, default=None, help="Optional SHA256SUMS file")
    parser.add_argument("--commands", type=Path, default=None, help="Optional commands.jsonl")
    parser.add_argument("--extra-csv", action="append", type=Path, default=[], help="Additional CSVs to check column widths")
    args = parser.parse_args(argv)

    collected: set[str] | None = None
    if args.nodes_file and args.nodes_file.is_file():
        collected = {
            ln.strip().replace("\\", "/")
            for ln in args.nodes_file.read_text(encoding="utf-8").splitlines()
            if "::" in ln
        }

    errors: list[str] = []
    errors.extend(validate_index(args.root, args.index, collected_nodes=collected, sha_manifest=args.sha_manifest))
    for ec in args.extra_csv:
        errors.extend(validate_csv_widths(ec))
    if args.commands:
        errors.extend(validate_commands_jsonl(args.commands))

    if errors:
        print(f"EVIDENCE VALIDATION FAILED ({len(errors)} error(s)):", file=sys.stderr)
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        return 1
    print("EVIDENCE VALIDATION PASSED (0 errors)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
