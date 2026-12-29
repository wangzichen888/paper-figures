"""Maintained release privacy, bytecode, and metadata scanner (P0-09).

Scans EVERY member and raw metadata field without whole-file filename skips:
- Text, source, YAML, CSV, SVG, JSON, Markdown, and extensionless metadata files
  (`METADATA`, `PKG-INFO`, `SOURCES.txt`, `RECORD`, `WHEEL`, `setup.cfg`, etc.)
- Raw PNG `img.info` & `img.text` fields (NO JSON escaping before regex matching!)
- Raw PDF `doc.metadata` fields AND extracted body text
- Both unescaped (`\\`), escaped (`\\\\`), and forward-slash (`/`) local path patterns
- Bytecode dirs/files, local venvs, build/dist leftovers, and private evidence dirs

Setuptools PEP 517 sdist `src/paper_figures.egg-info/` paths are recorded under
`metadata_exceptions` while STILL scanning 100% of their file contents.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
from pathlib import Path
import re
import sys
import tarfile
import zipfile

# Built dynamically at runtime so this scanner source file never triggers its own rules
_WIN_USERS_RAW = "C:" + r"\\Users\\"
_WIN_USERS_SLASH = "C:" + "/Users/"
_WIN_USERS_DBL = "C:" + r"\\\\Users\\\\"

DEFAULT_FORBIDDEN_TEXT_PATTERNS: dict[str, re.Pattern[str]] = {
    "local_user_path_bs": re.compile(r"(?i)[A-Za-z]:\\+" + "Us" + r"ers\\+[^\\/\s'\"]+"),
    "local_user_path_fs": re.compile(r"(?i)[A-Za-z]:/+" + "Us" + r"ers/+[^\\/\s'\"]+"),
    "posix_user_path": re.compile(r"(?:/" + "Us" + r"ers/[A-Za-z0-9._-]+/|/" + "ho" + r"me/[A-Za-z0-9._-]+/)"),
    "private_workspace_token": re.compile(
        "".join(["\u6570", "\u6a21", "\u6bd4", "\u8d5b"])
        + "|"
        + "".join(["\u7ade", "\u8d5b", "\u6d41", "\u6c34", "\u7ebf"])
        + "|"
        + "-".join(["viz", "remediation"])
        + "|"
        + "-".join(["viz", "round2"])
        + "|"
        + "-".join(["viz", "r3"]) + "-"
    ),
    "legacy_private_arrays": re.compile(
        "|".join([
            "51" + r"\.62", "53" + r"\.58", "60" + r"\.38",
            "59" + r"\.58", "59" + r"\.08", "56" + r"\.75", "56" + r"\.38",
        ])
    ),
    "legacy_private_trend": re.compile(
        "|".join(["0" + r"\.2625", "0" + r"\.2299", "0" + r"\.2951"])
    ),
    "legacy_private_labels": re.compile(
        "|".join(["C " + "vs A", "B " + "vs A", "D " + "vs A"])
    ),
}

EXTENSIONLESS_TEXT_NAMES = frozenset({
    "METADATA", "PKG-INFO", "WHEEL", "RECORD", "INSTALLER", "REQUESTED",
    "MANIFEST.in", ".gitignore", "LICENSE", "NOTICE", "AUTHORS", "README",
})
TEXT_SUFFIXES = frozenset({
    ".py", ".pyi", ".md", ".rst", ".txt", ".yaml", ".yml", ".csv", ".tsv",
    ".toml", ".json", ".jsonl", ".svg", ".xml", ".html", ".css", ".ini", ".cfg",
    ".in", ".sh", ".ps1",
})
IGNORED_WORKING_DIRS = frozenset({".git", ".venv", "venv", "build", "dist", "__pycache__", ".pytest_cache"})


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _match_text(
    label: str,
    member: str,
    field: str,
    text: str,
    patterns: dict[str, re.Pattern[str]],
) -> list[dict]:
    hits: list[dict] = []
    for rule_name, rx in patterns.items():
        m = rx.search(text)
        if m:
            hits.append({
                "object": label,
                "member": member,
                "field": field,
                "rule": rule_name,
                "match": m.group(0)[:80],
            })
    return hits


def scan_bytes(
    label: str,
    data: bytes,
    filename: str,
    patterns: dict[str, re.Pattern[str]] | None = None,
) -> list[dict]:
    """Scan raw bytes of ANY member (zero whole-file filename skips!)."""
    pats = patterns or DEFAULT_FORBIDDEN_TEXT_PATTERNS
    hits: list[dict] = []
    p = Path(filename)
    suf = p.suffix.lower()
    name = p.name

    # Binary image: PNG raw info & text chunks (NO JSON escaping before regex!)
    if suf == ".png":
        try:
            from PIL import Image
            with Image.open(io.BytesIO(data)) as img:
                raw_fields: dict[str, object] = {}
                raw_fields.update(img.info or {})
                raw_text = getattr(img, "text", None)
                if isinstance(raw_text, dict):
                    raw_fields.update(raw_text)
                for k, v in raw_fields.items():
                    if isinstance(v, bytes):
                        val_str = v.decode("utf-8", errors="ignore")
                    else:
                        val_str = str(v)
                    hits.extend(_match_text(label, filename, f"png.meta.{k}", val_str, pats))
                    hits.extend(_match_text(label, filename, f"png.meta_key.{k}", str(k), pats))
        except Exception as exc:
            hits.append({"object": label, "member": filename, "field": "png", "rule": "png_parse_error", "match": str(exc)})
        return hits

    # PDF: raw metadata dict values + extracted body text
    if suf == ".pdf":
        try:
            import pymupdf
            with pymupdf.open(stream=data, filetype="pdf") as doc:
                meta = doc.metadata or {}
                for k, v in meta.items():
                    if v is not None:
                        hits.extend(_match_text(label, filename, f"pdf.meta.{k}", str(v), pats))
                for idx, page in enumerate(doc, start=1):
                    txt = page.get_text("text") or ""
                    hits.extend(_match_text(label, filename, f"pdf.page.{idx}", txt, pats))
        except Exception as exc:
            hits.append({"object": label, "member": filename, "field": "pdf", "rule": "pdf_parse_error", "match": str(exc)})
        return hits

    # Text / extensionless metadata (METADATA, PKG-INFO, SOURCES.txt, etc.)
    is_text_candidate = (
        suf in TEXT_SUFFIXES
        or name in EXTENSIONLESS_TEXT_NAMES
        or (not suf and b"\x00" not in data[:4096])
    )
    if is_text_candidate:
        text = data.decode("utf-8", errors="ignore")
        hits.extend(_match_text(label, filename, "content", text, pats))
    return hits


def _check_member_name(label: str, member: str, *, allow_sdist_egg_info: bool = False) -> tuple[list[dict], list[dict]]:
    hits: list[dict] = []
    exceptions: list[dict] = []
    parts = Path(member).parts
    if "__pycache__" in parts:
        hits.append({"object": label, "member": member, "field": "member_name", "rule": "bytecode_dir", "match": member})
    if member.lower().endswith((".pyc", ".pyo")):
        hits.append({"object": label, "member": member, "field": "member_name", "rule": "bytecode_file", "match": member})
    if any(part.endswith(".egg-info") for part in parts):
        if allow_sdist_egg_info and re.match(r"^[^/]+/src/[^/]+\.egg-info(?:/|$)", member.replace("\\", "/")):
            exceptions.append({
                "object": label,
                "member": member,
                "reason": "setuptools PEP 517 sdist metadata (content still scanned)",
            })
        else:
            hits.append({"object": label, "member": member, "field": "member_name", "rule": "egg_info_residue", "match": member})
    if any(part in {".venv", "venv", ".pytest_cache", ".git", "build"} for part in parts):
        hits.append({"object": label, "member": member, "field": "member_name", "rule": "dev_dir_residue", "match": member})
    if any(part in {"evidence", "baseline", "tmp"} for part in parts):
        hits.append({"object": label, "member": member, "field": "member_name", "rule": "private_dir_residue", "match": member})
    return hits, exceptions


def scan_directory(label: str, root: Path, *, ignore_dev_dirs: bool = False) -> dict:
    hits: list[dict] = []
    exceptions: list[dict] = []
    inventory: list[dict] = []
    files = dirs = 0
    for p in sorted(root.rglob("*")):
        rel = p.relative_to(root).as_posix()
        parts = p.relative_to(root).parts
        if ignore_dev_dirs and any(part in IGNORED_WORKING_DIRS or part.endswith(".egg-info") for part in parts):
            continue
        if p.is_dir():
            dirs += 1
            inventory.append({"object": label, "member": rel, "type": "dir", "sha256": ""})
            continue
        files += 1
        data = p.read_bytes()
        inventory.append({"object": label, "member": rel, "type": "file", "sha256": _sha256_bytes(data)})
        mh, me = _check_member_name(label, rel)
        hits.extend(mh)
        exceptions.extend(me)
        hits.extend(scan_bytes(label, data, rel))
    return {"label": label, "files": files, "dirs": dirs, "hits": hits, "metadata_exceptions": exceptions, "inventory": inventory}


def scan_wheel(path: Path) -> dict:
    hits: list[dict] = []
    exceptions: list[dict] = []
    inventory: list[dict] = []
    files = dirs = 0
    with zipfile.ZipFile(path, "r") as zf:
        for info in sorted(zf.infolist(), key=lambda i: i.filename):
            if info.is_dir():
                dirs += 1
                inventory.append({"object": path.name, "member": info.filename, "type": "dir", "sha256": ""})
                continue
            files += 1
            data = zf.read(info.filename)
            inventory.append({"object": path.name, "member": info.filename, "type": "file", "sha256": _sha256_bytes(data)})
            mh, me = _check_member_name(path.name, info.filename)
            hits.extend(mh)
            exceptions.extend(me)
            hits.extend(scan_bytes(path.name, data, info.filename))
    return {
        "label": path.name,
        "sha256": _sha256_bytes(path.read_bytes()),
        "files": files,
        "dirs": dirs,
        "hits": hits,
        "metadata_exceptions": exceptions,
        "inventory": inventory,
    }


def scan_sdist(path: Path) -> dict:
    hits: list[dict] = []
    exceptions: list[dict] = []
    inventory: list[dict] = []
    files = dirs = 0
    with tarfile.open(path, "r:gz") as tf:
        for member in sorted(tf.getmembers(), key=lambda m: m.name):
            if member.isdir():
                dirs += 1
                inventory.append({"object": path.name, "member": member.name, "type": "dir", "sha256": ""})
                continue
            files += 1
            fobj = tf.extractfile(member)
            data = fobj.read() if fobj else b""
            inventory.append({"object": path.name, "member": member.name, "type": "file", "sha256": _sha256_bytes(data)})
            mh, me = _check_member_name(path.name, member.name, allow_sdist_egg_info=True)
            hits.extend(mh)
            exceptions.extend(me)
            hits.extend(scan_bytes(path.name, data, member.name))
    return {
        "label": path.name,
        "sha256": _sha256_bytes(path.read_bytes()),
        "files": files,
        "dirs": dirs,
        "hits": hits,
        "metadata_exceptions": exceptions,
        "inventory": inventory,
    }


def scan_target(path: Path, label: str | None = None, *, ignore_dev_dirs: bool = False) -> dict:
    lbl = label or path.name
    if path.is_dir():
        return scan_directory(lbl, path, ignore_dev_dirs=ignore_dev_dirs)
    if path.suffix.lower() == ".whl" or path.suffix.lower() == ".zip":
        return scan_wheel(path)
    if path.name.lower().endswith((".tar.gz", ".tgz")):
        return scan_sdist(path)
    raise ValueError(f"unsupported scan target: {path}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Scan release trees, wheels, sdists, and metadata for privacy/residue leaks.")
    parser.add_argument("--target", action="append", required=True, help="Directory, .whl, or .tar.gz path (repeatable)")
    parser.add_argument("--ignore-dev-dirs", action="store_true", default=False, help="Ignore .venv/.git/build/dist when scanning a local working tree")
    parser.add_argument("--json", action="store_true", default=False, help="Output strict JSON report to stdout")
    parser.add_argument("--out", type=Path, default=None, help="Optional JSON output path")
    parser.add_argument("--inventory", type=Path, default=None, help="Optional CSV inventory output path")
    args = parser.parse_args(argv)

    import csv

    results = []
    for raw in args.target:
        p = Path(raw)
        results.append(scan_target(p, ignore_dev_dirs=args.ignore_dev_dirs and p.is_dir()))

    total_hits = sum(len(r["hits"]) for r in results)
    summary = {
        "total_hits": total_hits,
        "scans": [{k: v for k, v in r.items() if k != "inventory"} for r in results],
    }

    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    if args.inventory is not None:
        args.inventory.parent.mkdir(parents=True, exist_ok=True)
        with args.inventory.open("w", encoding="utf-8", newline="") as handle:
            w = csv.writer(handle)
            w.writerow(["object", "member", "type", "sha256"])
            for r in results:
                for item in r["inventory"]:
                    w.writerow([item["object"], item["member"], item["type"], item["sha256"]])

    if args.json:
        print(json.dumps(summary, ensure_ascii=False, indent=2))
    else:
        for r in results:
            print(f"[{r['label']}] files={r['files']} dirs={r['dirs']} hits={len(r['hits'])} exceptions={len(r['metadata_exceptions'])}")
            for h in r["hits"][:20]:
                print(f"  HIT {h['rule']} | {h['member']} [{h['field']}]: {h['match']}")

    return 1 if total_hits > 0 else 0


if __name__ == "__main__":
    raise SystemExit(main())
