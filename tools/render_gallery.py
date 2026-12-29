"""Standalone single-environment gallery generator for `paper-figures`.

Generates all 12 reproducible synthetic example figures (F01–F12) using the
currently installed `paper-figures` package — no historical baseline required.

Usage:
    python tools/render_gallery.py --out build/gallery
    python tools/render_gallery.py --out build/gallery --theme engineering
"""
from __future__ import annotations

import argparse
import importlib.util
from pathlib import Path
import sys
import tempfile


def _load_render_review():
    here = Path(__file__).resolve().parent
    spec = importlib.util.spec_from_file_location("render_review", here / "render_review.py")
    if spec is None or spec.loader is None:
        raise RuntimeError("Could not load tools/render_review.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Reproduce F01-F12 gallery figures with the current environment.")
    parser.add_argument("--out", type=Path, default=Path("build/gallery"), help="Output directory")
    parser.add_argument("--theme", choices=["journal", "engineering", "competition"], default="journal")
    args = parser.parse_args(argv)

    rr = _load_render_review()
    out_dir = args.out.resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    case_ids = [f"F{i:02d}" for i in range(1, 13)]

    with tempfile.TemporaryDirectory(prefix="pf-gallery-") as td:
        t = Path(td)
        inp_dir = t / "inputs"
        rr._freeze_inputs(inp_dir)

        ns: dict = {}
        exec(rr._WORKER_CODE, ns)
        render_case = ns["render_case"]
        for cid in case_ids:
            fig_dir = t / cid
            render_case(cid, inp_dir, fig_dir, theme=args.theme)
            for ext in ("png", "pdf", "svg"):
                src = fig_dir / f"figure.{ext}"
                if src.is_file():
                    (out_dir / f"{cid}.{ext}").write_bytes(src.read_bytes())
        print(f"Rendered {len(case_ids)} gallery figures (theme={args.theme}) to {out_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
