# Changelog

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
