# Changelog

## [0.3.1] — 2026-12-30

### Fixed (P0 Scientific Accuracy & QA Consistency)
- **P0-01 (`recipes/curves.py`, `contracts.py`)**: Strictly validate ROC curves (finite values, `[0, 1]` bounds, monotonic order preserving legal duplicate-FPR vertical segments, non-zero FPR span) in both `check --spec` and `build`; explicitly label partial FPR intervals as `pAUC[a–b]` instead of full `AUC`.
- **P0-02 (`recipes/scatter.py`)**: Made `_pareto_frontier` 100% order-invariant using exact non-dominance across all four optimization directions (`min_x_max_y`, `max_x_max_y`, `min_x_min_y`, `max_x_min_y`) with deterministic tie and duplicate-point handling.
- **P0-03 (`contracts.py`, `builtins.py`)**: Reject duplicate CSV column headers, ragged rows, duplicate `(category, series)` keys or missing combinations in `bar_grouped`, unpaired `low`/`high` error columns, and duplicate category rows in `stacked_bar`/`radar` before building.
- **P0-04 (`cli.py`, `report.py`)**: Run all requested checks (`--dir`, `--spec`, `--figure`, `--paper`, `--docx`, `--registry`) before generating `--report`, ensuring CLI exit code, JSON stdout, and Markdown report counts/rules always match (and supporting `--report` with or without `--dir`).
- **P0-05 (`recipes/bars.py`)**: Always include the `0.0` baseline and error bounds in automatic numeric axes for vertical and horizontal grouped bars (all-negative, all-positive, mixed, all-zero), place negative value labels cleanly below/left of bar ends, and warn on explicit truncated axes.

### Fixed (P1 Real-Paper Layout, Contracts, Registry, Packaging & Manuscript QA)
- **P1-01a–e (`recipes/bars.py`, `recipes/heatmap.py`, `recipes/scatter.py`, `recipes/trends.py`, `builtins.py`, `style.py`)**:
  - Reserved separate space for composite panel labels/titles above top-outside legends (`bar_grouped`/`stacked_bar`).
  - Aligned narrow `aspect="equal"` heatmap headers to the full GridSpec slot and reserved right-margin clearance for colorbars.
  - Added width-aware x-tick label wrapping/rotation preserving manual newlines and units in `bar_grouped` and `stacked_bar`.
  - Implemented `log_x`/`log_y` support (with strict `> 0` validation) for `builtin:trend` and `builtin:multi_trend`, and rejected unsupported `log_x`/`log_y` cleanly on other builders.
  - Measured rendered scatter point-label widths and auto-flipped right-edge labels left with leader lines.
- **P1-02 (`style.py`, `recipes/annotations.py`, `builder.py`, `report.py`)**: Wired deterministic post-draw layout/overlap/clipping preflight into builds and `figure_registry.csv` (`layout_status`, `layout_issues`), surfaced in directory QA; handled infeasible `nudge_y_positions` bounds deterministically with a warning instead of out-of-range inversion.
- **P1-03 (`spec.py`, `builder.py`, `registry.py`)**: Auto-inferred `panels` count for `builtin:composite` (erroring on explicit mismatch), recorded per-panel portable relative paths + SHA-256s (`panel_inputs`) and deterministic composite `input_sha256`, and added source-input verification when `--spec` is passed with `--registry`.
- **P1-04 (`contracts.py`, `spec.py`, `builder.py`)**: Unified per-builder CSV column, parameter schema, and strict boolean validation between `check --spec` and `build`.
- **P1-05 (`builder.py`)**: Cleanly retire unmodified managed files of figures removed from `figures.yaml` on full builds (backed up and rolled back atomically) so `[A, B] -> [A] -> [A, B]` preserves ownership without losing tampered/unmanaged file protection.
- **P1-06 (`recipes/heatmap.py`, `check_figure.py`, `report.py`)**: Rendered small/medium heatmaps (`nr * nc <= 400`) and colorbars as crisp vector cells (`pcolormesh`, zero 100-DPI raster images in Showcase `Fig3` PDF/SVG); added embedded-raster effective DPI checks; unified PNG grayscale check across single-figure and directory audits with accurate global-spread wording.
- **P1-07 (`recipes/scatter.py`)**: Handled constant-`y`, constant-`x`, and `n = 2` OLS regression cleanly without `R² = 1.00`, `r = nan`, or NumPy division warnings.
- **P1-08 (`pdf_utils.py`, `check_paper.py`)**: Joined hyphenated line breaks (`Fig-\nure 2`) with position-preserving offset maps; distinguished Type 3 fonts with embedded `CharProcs` (`WARN`) from truly unembedded fonts (`FAIL`); added explicit DOCX structural-check scope notice.
- **P1-09 (`tools/render_gallery.py`, `docs/GALLERY.md`, `examples/paper-showcase/figures.yaml`)**: Corrected F17 headline to match data (`8% -> 28%`), removed hardcoded `***` without statistical tests in F13/Hero, clarified F16 axis direction, and improved F18/F19 Youden callout placement.
- **P1-10 (`MANIFEST.in`, `.github/workflows/ci.yml`, `SOURCES.md`, `skills/paper-figures/SKILL.md`, `README*.md`, `docs/FIGURE_SPEC.md`)**: Included `examples/` in sdist, added sdist unpack + strict showcase verification in CI, removed `--report` from read-only Skill Route 3, and clarified `AGPL-3.0-or-later` vs `pymupdf` licensing.

## [0.3.0] — 2026-12-30

### Added
- **2 new publication themes** (`nature`, `ieee`) alongside `journal`, `engineering`, and `competition` (**5 themes total**).
- **7 venue layout presets (`--venue`)**: `nature` (180 mm), `science` (178 mm), `ieee` (181.6 mm), `neurips` (139.7 mm), `icml` (171.5 mm), `mcm` (146.4 mm), and `slides` (240 mm, presentation font scaling).
- **6 new pure Matplotlib + NumPy scientific recipes (6 → 12 built-ins)**:
  - `builtin:bar_grouped` (`grouped_bar_plot`): grouped ablation bars, error bars, highlight, significance brackets.
  - `builtin:stacked_bar` (`stacked_bar_plot`): absolute & 100%-normalized composition bars with adaptive inside labels.
  - `builtin:scatter_reg` (`scatter_regression_plot`): multi-group scatter, pure-NumPy OLS regression + approximate 95% CI band, Pareto frontier, non-overlapping nudged labels.
  - `builtin:heatmap` (`annotated_heatmap`): general rectangular/correlation heatmaps, diverging zero-centered colormaps, lower-triangle masking, white dividers.
  - `builtin:radar` (`radar_plot`): 3–10 axis polar capability chart with dual encoding and highlight.
  - `builtin:cdf_roc` (`cdf_roc_plot`): ROC curves (auto trapezoidal AUC + max-Youden point, NumPy 1.24–2.6 compatible) and Empirical CDF curves with quantile callouts.
- **Declarative multi-panel composite (`builtin:composite`)**: compose 2×2 or custom grids purely from `figures.yaml` with full static missing-CSV checks.
- **One-command directory QA report**: `paper-figures check --dir <dir> --report qa_report.md` with per-file metrics, actionable fixes, and PNG previews.
- **Visual QA & annotation primitives**: `nudge_y_positions`, `direct_end_labels`, `add_significance_bracket`, `set_title_block`, `check_text_overlaps`, `check_grayscale_contrast`.
- **End-to-end showcase**: `examples/paper-showcase/` (4 publication figures including 2×2 composite).
- **Hero comparison & 5-theme gallery assets**: `docs/gallery/hero-comparison.png`, `docs/gallery/themes-5.png`, and `F13`–`F19`.
- **CI privacy gate**: added `tools/privacy_scan.py` and showcase smoke build to GitHub Actions.

### Changed
- Updated `pyproject.toml` to SPDX `license = "AGPL-3.0-or-later"` (eliminating setuptools deprecation warning).
- Reorganized `README.md` / `README_zh.md` for external researchers and added multi-client Agent Skill setup instructions.

## [0.2.0] — 2026-12-30
- Initial public release under **GNU AGPL-3.0-or-later** (`LICENSE`).
- 6 built-in recipes (`interval`, `distribution`, `trend`, `multi_trend`, `matrix`, `flow`), 3 themes, atomic builds with rollback, portable SHA-256 registry, PDF/PNG/SVG/DOCX automated QA, and Agent Skill.
