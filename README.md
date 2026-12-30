# paper-figures

[![CI](https://github.com/wangzichen888/paper-figures/actions/workflows/ci.yml/badge.svg)](https://github.com/wangzichen888/paper-figures/actions/workflows/ci.yml)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-blue.svg)](https://www.python.org/)
[![License: AGPL-3.0-or-later](https://img.shields.io/badge/License-AGPL--3.0--or--later-blue.svg)](LICENSE)
[![Release v0.3.1](https://img.shields.io/badge/Release-v0.3.1-00A087.svg)](https://github.com/wangzichen888/paper-figures/releases)

English | **[简体中文](README_zh.md)**

A standalone, manifest-driven toolkit and **Agent Skill** for **publication-grade academic & competition paper figures** — combining **12 pure Matplotlib + NumPy recipes**, **5 cohesive themes**, **7 venue presets (`--venue`)**, **declarative multi-panel composites (`builtin:composite`)**, **portable SHA-256 registries**, and **one-command PDF/PNG/SVG/DOCX QA audit reports**.

![Default Matplotlib vs paper-figures v0.3.1](docs/gallery/hero-comparison.png)

### Shortest Reproducible Command
```bash
paper-figures build --spec examples/paper-showcase/figures.yaml --out build/showcase --venue nature --svg --strict-glyphs
paper-figures check --dir build/showcase --report build/showcase/qa_report.md
```

---

## 5 Publication Themes & 7 Venue Presets (`--venue`)

![Five built-in themes](docs/gallery/themes-5.png)

| Preset (`--venue`) | Full Width | Half-Col Width | Default Theme | Base Font | Target Use |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `nature` | `180.0 mm` | `89.0 mm` | `nature` | `8.0 pt` | Nature / NPG journals |
| `science` | `178.0 mm` | `85.0 mm` | `nature` | `8.0 pt` | Science journals |
| `ieee` | `181.6 mm` | `88.9 mm` | `ieee` | `8.0 pt` | IEEE Transactions (B&W safe) |
| `neurips` | `139.7 mm` | `67.5 mm` | `journal` | `8.0 pt` | NeurIPS proceedings |
| `icml` | `171.5 mm` | `82.6 mm` | `journal` | `8.0 pt` | ICML proceedings |
| `mcm` | `146.4 mm` | `71.0 mm` | `competition` | `8.0 pt` | MCM/ICM & A4 manuscripts |
| `slides` | `240.0 mm` | `116.0 mm` | `competition` | `11.0 pt` | Talks / posters (scaled fonts) |

---

## 12 Built-in Recipes (+ Declarative `builtin:composite`)

Browse all 19 reproducible synthetic figures (`F01`–`F19`) in **[docs/GALLERY.md](docs/GALLERY.md)**.

| Builder | Recipe | Best For |
| :--- | :--- | :--- |
| `builtin:interval` | `interval_plot` | Method comparisons & one-way sensitivity tornados |
| `builtin:distribution` | `distribution_panel` | 1–8 group violin + IQR box + jittered points |
| `builtin:trend` | `line_with_band` | Step/linear trends, uncertainty bands, NaN gaps |
| `builtin:multi_trend` | `multi_line_plot` | Crossing series with dual encoding & direct labels |
| `builtin:matrix` | `confusion_heatmap` | Confusion matrices with row totals & column-order safety |
| `builtin:flow` | `flow_boxes` | Role-tinted branching/merging analysis workflows |
| `builtin:bar_grouped` | `grouped_bar_plot` | Ablations, error bars, highlight, significance brackets |
| `builtin:stacked_bar` | `stacked_bar_plot` | Absolute & 100%-normalized stage/cost composition |
| `builtin:scatter_reg` | `scatter_regression_plot` | OLS + approx. 95% CI band, Pareto frontier, nudged labels |
| `builtin:heatmap` | `annotated_heatmap` | Rectangular / correlation heatmaps, diverging & masked upper |
| `builtin:radar` | `radar_plot` | 3–10 axis model capability comparison |
| `builtin:cdf_roc` | `cdf_roc_plot` | ROC (auto AUC + Youden) & Empirical CDF (quantiles) |
| **`builtin:composite`** | `build_composite` | **Declarative 2×2 / custom multi-panel YAML figures** |

---

## Quick Start

> **Distribution note**: `paper-figures` is currently distributed via GitHub source / release wheel & sdist (not yet published on PyPI). The **wheel** provides the Python package & `paper-figures` CLI; the **sdist / repository** additionally includes `examples/paper-showcase/`, `tools/render_gallery.py`, `docs/`, `tests/`, and `skills/paper-figures/`.

### 1. Install & Run Showcase (Same Virtual Environment)

**macOS / Linux (bash):**
```bash
git clone https://github.com/wangzichen888/paper-figures.git
cd paper-figures
python3 -m venv .venv
.venv/bin/python -m pip install -e ".[docx]"
.venv/bin/paper-figures check --spec examples/paper-showcase/figures.yaml --strict
.venv/bin/paper-figures build --spec examples/paper-showcase/figures.yaml --out build/showcase --venue nature --svg --strict-glyphs
.venv/bin/paper-figures check --dir build/showcase --report build/showcase/qa_report.md --strict
```

**Windows (PowerShell):**
```powershell
git clone https://github.com/wangzichen888/paper-figures.git
cd paper-figures
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[docx]"
.\.venv\Scripts\paper-figures.exe check --spec examples/paper-showcase/figures.yaml --strict
.\.venv\Scripts\paper-figures.exe build --spec examples/paper-showcase/figures.yaml --out build/showcase --venue nature --svg --strict-glyphs
.\.venv\Scripts\paper-figures.exe check --dir build/showcase --report build/showcase/qa_report.md --strict
```

### 2. Audit Existing Figures Only (No Manifest Required)
```bash
# Check existing PDF/PNG/SVG figures or a manuscript PDF/DOCX directly
.venv/bin/paper-figures check --figure path/to/fig.pdf --figure path/to/fig.png --strict --json
.venv/bin/paper-figures check --paper manuscript.pdf --docx manuscript.docx --strict --json
```

### 3. Reproduce the Full 19-Figure Gallery
```bash
.venv/bin/python tools/render_gallery.py --out build/gallery
```

---

## Using as an Agent Skill (Antigravity / Claude Code / Cursor / Codex)

Unlike prompt-only skill collections, `skills/paper-figures/SKILL.md` is backed by a deterministic Python CLI that **refuses to fabricate missing data** (fails statically on missing CSVs) and **preserves `[TBD]` placeholders** for unknown statistics.

- **Antigravity / Codex / Claude Code**: copy `skills/paper-figures/` into your workspace or global skills folder (e.g., `.agents/skills/paper-figures/` or `~/.claude/skills/paper-figures/`) and install the package (`pip install -e ".[docx]"`).
- **Cursor**: reference `skills/paper-figures/SKILL.md` inside `.cursor/rules/` and run `paper-figures check --spec ... --json` before calling `build`.

---

## Automated QA & Exit Codes
- `PASS`: verified cleanly
- `WARN`: style/threshold warning (e.g., low grayscale spread, raster image inside PDF)
- `UNKNOWN`: unverifiable without extra info (e.g., scanned PDF without OCR, missing PNG DPI without `--target-width-mm`)
- `FAIL`: confirmed defect or missing/invalid input
- Exit codes: `0` = ok · `1` = `FAIL` (or `WARN`/`UNKNOWN` under `--strict`) · `2` = CLI usage error

## Documentation
- [docs/GALLERY.md](docs/GALLERY.md) — All 19 synthetic examples (`F01`–`F19`)
- [docs/FIGURE_SPEC.md](docs/FIGURE_SPEC.md) — `figures.yaml` schema, `builtin:composite`, CLI flags
- [docs/CHART_SELECTOR.md](docs/CHART_SELECTOR.md) — Evidence-to-chart lookup table
- [docs/CAPTIONS.md](docs/CAPTIONS.md) — 7 caption templates (EN/ZH)
- [docs/VIZ_PLAYBOOK.md](docs/VIZ_PLAYBOOK.md) — 7-step evidence-driven workflow
- [docs/PITFALLS.md](docs/PITFALLS.md) — Pre-submission visual checklist
- [CHANGELOG.md](CHANGELOG.md) · [CONTRIBUTING.md](CONTRIBUTING.md) · [SOURCES.md](SOURCES.md)

<details>
<summary>Internal / Developer Traceability Docs</summary>

- [docs/SPEC_MAPPING_3_1.md](docs/SPEC_MAPPING_3_1.md) — 19-row audit traceability mapping
- [docs/MIGRATION_V1.md](docs/MIGRATION_V1.md) — Upgrading from legacy v1 scripts

</details>

## Running Tests
```bash
.venv/bin/python -m pip install -e ".[test]"   # Windows: .\.venv\Scripts\python.exe
.venv/bin/python -B -m pytest tests -q -ra
python tools/privacy_scan.py --target . --ignore-dev-dirs --json
```

## Security & Scope Note
- By default, `paper-figures` only executes safe built-in builders (`builtin:*`). `check --spec` never imports or executes external scripts.
- External `script:` builders require explicit `--allow-external-scripts --trusted-root <dir>` and execute **in-process** (path whitelist + symlink/junction checks, **not** an OS container sandbox).

## License
`paper-figures` itself is licensed under **[GNU AGPL v3.0 or later (`AGPL-3.0-or-later`)](LICENSE)**. Its `pymupdf` dependency is independently dual-licensed by Artifex (AGPL-3.0 or commercial); replacing `pymupdf` or purchasing a `pymupdf` commercial license does not change the license of `paper-figures`. See [SOURCES.md](SOURCES.md).
