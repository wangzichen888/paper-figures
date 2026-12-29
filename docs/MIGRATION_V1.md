# Migrating from Legacy `v1` & Optional External Pipeline Integration

## 1. Key Changes from Legacy `v1` / Early `v2`
- **Package & CLI**: install via `pip install -e .` and import from `paper_figures.*` (replaces `visualization.v2.core.*` and `sys.path.insert` hacks).
- **CLI entrypoints**:
  - `paper-figures build --spec ... --out ...` (replaces `visualization/v2/scripts/build_figures.py`; default `--out` is now `figures_out` instead of `04_figures`).
  - `paper-figures check --spec/--figure/--paper/--docx/--registry --strict --json` (replaces `viz_check.py`).
- **Safety**: external `script:` builders are disabled by default; prefer `builtin:*` or explicitly authorize `--allow-external-scripts --trusted-root <dir>`.
- **Style API**: `apply_style(font="Times New Roman", size=8.0)` expects font family and font size — set figure dimensions in `new_figure(WIDTH_FULL_MM, 70)`.
- **Registry**: uses portable POSIX-relative paths anchored to `figure_registry.csv`'s directory, with per-format `sha256_{pdf,png,svg}`, `input_sha256`, `spec_sha256`, portable `profile_name` + `profile_sha256`, `profile_width_mm`, `effective_width_mm`, `effective_height_mm`, `builder_digest`, `effective_params`, and verified `content_kind`. Legacy 26-column registries remain readable by `check --registry`, while new builds write the full 34-column template (`docs/templates/figure_registry.csv`).

## 2. Optional External Manuscript Pipeline Integration
If you maintain a separate manuscript assembly pipeline (such as custom `qa_paper.py` or `export_paper.py` scripts):
- Import `parse_captions`, `body_references`, and `font_report` from `paper_figures.pdf_utils`.
- Read `figure_registry.csv` in `figures.yaml` ID order (using `read_registry` + `resolve_registry_path`) rather than assuming CSV row order matches an outdated manifest.
