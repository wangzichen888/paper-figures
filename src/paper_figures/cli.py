"""Unified CLI entry point: `paper-figures build` and `paper-figures check`."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from typing import Sequence

from .builder import build_from_spec
from .check_figure import check_figure
from .check_paper import DEFAULT_MIN_CAPTION_CHARS_EN, check_paper
from .checks import Check, exit_code_for
from .registry import check_registry
from .report import audit_directory, write_qa_report
from .spec import SpecError, check_spec_static


def _reconfigure_utf8() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8")
            except Exception:
                pass


def _cmd_build(args: argparse.Namespace) -> int:
    try:
        rows, reg_path = build_from_spec(
            spec_path=args.spec,
            out_dir=args.out,
            registry_path=args.registry,
            only=args.only or None,
            svg=args.svg,
            profile=args.profile,
            lang=args.lang,
            theme=args.theme,
            venue=args.venue,
            allow_external_scripts=args.allow_external_scripts,
            trusted_root=args.trusted_root,
            strict_glyphs=args.strict_glyphs,
        )
    except (SpecError, ValueError, RuntimeError, OSError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    for row in rows:
        outs = [row[f"output_{fmt}"] for fmt in ("pdf", "png", "svg") if row.get(f"output_{fmt}")]
        print(f"built {row['fig_id']} [{row['content_kind']}]: " + ", ".join(outs))
    print(f"\n{len(rows)} figure(s); registry: {reg_path}")
    return 0


def _safe_run(file_label: str, rule: str, fn) -> list[Check]:
    try:
        return fn()
    except Exception as exc:
        return [Check("FAIL", f"{file_label} error", str(exc), file=file_label, rule=rule)]


def _json_usage_error(message: str) -> str:
    err = Check(
        "FAIL",
        "cli usage",
        message,
        rule="cli.usage",
    )
    return json.dumps([err.as_dict()], ensure_ascii=False, indent=2)


class _JsonAwareArgumentParser(argparse.ArgumentParser):
    def __init__(self, *args, json_mode: bool = False, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self._json_mode = json_mode

    def error(self, message: str):  # type: ignore[override]
        if self._json_mode:
            print(_json_usage_error(message))
            raise SystemExit(2)
        super().error(message)


def _cmd_check(args: argparse.Namespace) -> int:
    if not any((args.spec, args.figure, args.paper, args.docx, args.registry, args.dir)):
        msg = "provide at least one of --spec, --figure, --dir, --paper, --docx, or --registry"
        if args.json:
            print(_json_usage_error(msg))
        else:
            print(f"error: {msg}", file=sys.stderr)
        return 2

    checks: list[Check] = []
    file_summary: dict[str, dict[str, str]] = {}

    if args.dir:
        d_checks, file_summary = audit_directory(
            args.dir,
            min_width_mm=args.min_width_mm,
            min_font_pt=args.min_font_pt,
            min_dpi=args.min_dpi,
            target_width_mm=args.target_width_mm,
        )
        checks.extend(d_checks)

    if args.spec:
        checks.extend(_safe_run(str(args.spec), "spec.error", lambda: check_spec_static(args.spec)))

    for fig_path in args.figure:
        checks.extend(
            _safe_run(
                str(fig_path),
                "figure.error",
                lambda fp=fig_path: check_figure(
                    fp,
                    min_width_mm=args.min_width_mm,
                    min_font_pt=args.min_font_pt,
                    min_dpi=args.min_dpi,
                    target_width_mm=args.target_width_mm,
                ),
            )
        )

    if args.paper or args.docx:
        checks.extend(
            _safe_run(
                str(args.paper or args.docx),
                "paper.error",
                lambda: check_paper(
                    pdf_path=args.paper,
                    docx_path=args.docx,
                    min_font_pt=args.min_font_pt,
                    min_caption_chars=args.min_caption_chars,
                    allow_same_page=args.allow_same_page,
                ),
            )
        )

    if args.registry:
        checks.extend(
            _safe_run(
                str(args.registry),
                "registry.error",
                lambda: check_registry(args.registry, spec_path=args.spec),
            )
        )

    if args.report:
        rp = write_qa_report(args.report, args.dir, checks, file_summary)
        if not args.json:
            print(f"wrote QA report: {rp}\n")

    if args.json:
        print(json.dumps([c.as_dict() for c in checks], ensure_ascii=False, indent=2))
    else:
        width = max((len(c.name) for c in checks), default=0)
        for c in checks:
            loc = f" ({c.location})" if c.location else ""
            print(f"[{c.status:7s}] {c.name:<{width}}  {c.detail}{loc}")
        fails = sum(c.status == "FAIL" for c in checks)
        warns = sum(c.status == "WARN" for c in checks)
        unknowns = sum(c.status == "UNKNOWN" for c in checks)
        print(f"\n{len(checks)} checks, {fails} FAIL, {warns} WARN, {unknowns} UNKNOWN")

    return exit_code_for(checks, strict=args.strict)


def build_parser(*, json_mode: bool = False) -> argparse.ArgumentParser:
    parser = _JsonAwareArgumentParser(
        prog="paper-figures",
        description="Manifest-driven academic figure builder and automated QA checker.",
        json_mode=json_mode,
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_build = sub.add_parser("build", help="Build figures from a figures.yaml manifest", json_mode=json_mode)
    p_build.add_argument("--spec", type=Path, required=True, help="Path to figures.yaml")
    p_build.add_argument("--out", type=Path, default=Path("figures_out"), help="Output directory")
    p_build.add_argument("--registry", type=Path, default=None, help="Output registry CSV path")
    p_build.add_argument("--only", action="append", default=[], help="Build only specific figure ID(s)")
    p_build.add_argument("--svg", action="store_true", default=False, help="Also export SVG")
    p_build.add_argument("--profile", type=Path, default=None, help="Explicit YAML style profile")
    p_build.add_argument("--lang", default=None, help="Language code ('en' or 'zh')")
    p_build.add_argument(
        "--theme",
        default=None,
        help="Visual theme ('journal', 'nature', 'ieee', 'engineering', or 'competition')",
    )
    p_build.add_argument(
        "--venue",
        default=None,
        help="Venue preset ('nature', 'science', 'ieee', 'neurips', 'icml', 'mcm', 'slides')",
    )
    p_build.add_argument(
        "--allow-external-scripts",
        action="store_true",
        default=False,
        help="Explicitly authorize executing `script:` builders inside --trusted-root",
    )
    p_build.add_argument(
        "--trusted-root",
        type=Path,
        default=None,
        help="Directory boundary required when --allow-external-scripts is set",
    )
    p_build.add_argument(
        "--strict-glyphs",
        action="store_true",
        default=False,
        help="Fail build if any text glyph is missing from resolved fonts",
    )
    p_build.set_defaults(func=_cmd_build)

    p_check = sub.add_parser(
        "check",
        help="Run read-only QA checks on specs, figures, papers, or registries",
        json_mode=json_mode,
    )
    p_check.add_argument("--spec", type=Path, default=None, help="Static manifest check (no execution)")
    p_check.add_argument("--figure", action="append", type=Path, default=[], help="Figure PDF/PNG/SVG (repeatable)")
    p_check.add_argument("--dir", type=Path, default=None, help="Audit all figures and registry inside a directory")
    p_check.add_argument("--report", type=Path, default=None, help="Write a Markdown QA report (used with --dir)")
    p_check.add_argument("--paper", type=Path, default=None, help="Composed manuscript PDF")
    p_check.add_argument("--docx", type=Path, default=None, help="Manuscript DOCX (standalone or paired with --paper)")
    p_check.add_argument("--registry", type=Path, default=None, help="figure_registry.csv")
    p_check.add_argument("--min-width-mm", type=float, default=70.0)
    p_check.add_argument("--min-font-pt", type=float, default=6.0)
    p_check.add_argument("--min-dpi", type=float, default=300.0)
    p_check.add_argument("--target-width-mm", type=float, default=None, help="Target insertion width for PNG effective DPI")
    p_check.add_argument("--min-caption-chars", type=int, default=DEFAULT_MIN_CAPTION_CHARS_EN)
    p_check.add_argument("--allow-same-page", action="store_true", default=False, help="Allow caption before ref on the same PDF page")
    p_check.add_argument("--strict", action="store_true", default=False, help="Exit 1 on WARN or UNKNOWN as well as FAIL")
    p_check.add_argument("--json", action="store_true", default=False, help="Emit strict JSON array to stdout")
    p_check.set_defaults(func=_cmd_check)

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    _reconfigure_utf8()
    raw_argv = list(sys.argv[1:] if argv is None else argv)
    json_mode = "--json" in raw_argv
    parser = build_parser(json_mode=json_mode)
    args = parser.parse_args(raw_argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
