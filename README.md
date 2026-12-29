# paper-figures

[![License: AGPL-3.0-or-later](https://img.shields.io/badge/License-AGPL--3.0--or--later-blue.svg)](LICENSE)

English | **[简体中文](README_zh.md)**

A standalone, manifest-driven toolkit and Agent Skill for **reproducible academic & competition paper figures** — combining declarative `figures.yaml` builds, three cohesive publication themes (`journal`, `engineering`, `competition`), width-aware half-column typography, portable SHA-256 registries, and automated PDF/PNG/SVG/DOCX QA checks.

![paper-figures sample interval comparison](docs/gallery/F01.png)

Browse all 12 reproducible synthetic examples in **[docs/GALLERY.md](docs/GALLERY.md)**.

### Shortest Reproducible Command
```bash
paper-figures build --spec skills/paper-figures/assets/demo/figures.yaml --out build/demo --theme journal --strict-glyphs
```

## Features
- **Manifest-driven builds (`figures.yaml`)**: Strict schema validation, safe built-in builders (`builtin:interval`, `builtin:distribution`, `builtin:trend`, `builtin:multi_trend`, `builtin:matrix`, `builtin:flow`), ownership-verified writes & full rollback transactions, automatic strict glyph blocking on `status: final`, and portable POSIX-relative `figure_registry.csv` with logical profile provenance.
- **Verified plotting recipes**:
  - Horizontal interval plots & sensitivity tornado diagrams with vertical reference baselines (`ax.axvline`) and non-overlapping direct labels
  - 1–8 group distribution panels (violin + box + color/marker-encoded jitter, optional missing-group placeholder)
  - Step & linear trend bands with matched post-step interpolation and explicit NaN gap splitting
  - Dual-encoded crossing multi-series line plots (`multi_line_plot`)
  - Confusion heatmaps with strict `counts` vs `proportions` modes and optional row-total denominators
  - Role-tinted rounded-card workflow diagrams (`flow_boxes`)
- **Multi-layer automated QA (`paper-figures check`)**:
  - **Static spec check (`--spec`)**: zero code execution
  - **Figure checks (`--figure`)**: PDF width, font embedding, fallback/replacement font detection, content classification (`vector`/`mixed`/`raster`/`unknown`), PNG two-axis/effective DPI & real alpha transparency, SVG root/scale/CSS `font:` shorthand
  - **Manuscript checks (`--paper`, `--docx`)**: independent PDF + DOCX checks, Word table traversal, PDF-vs-DOCX label diff, 4-part reference/continuity/order rules, language-configurable caption length
  - **Registry checks (`--registry`)**: portable path verification and per-format SHA-256 integrity
- **Agent Skill included**: ready-to-use `skills/paper-figures/SKILL.md` with strict read-only audit, planning, and controlled build routes.

## Quick Start

### 1. Create a virtual environment and install

**macOS / Linux (bash)**
```bash
python3 -m venv .venv
.venv/bin/python -m pip install -e ".[docx]"
```

**Windows (PowerShell)**
```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[docx]"
```

### 2. Validate, build, and audit the bundled synthetic demo

**macOS / Linux (bash)**
```bash
.venv/bin/paper-figures check --spec skills/paper-figures/assets/demo/figures.yaml --strict
.venv/bin/paper-figures build --spec skills/paper-figures/assets/demo/figures.yaml --out build/demo --svg
.venv/bin/paper-figures check --registry build/demo/figure_registry.csv --figure build/demo/Figure_Demo.pdf --figure build/demo/Figure_Demo.png --figure build/demo/Figure_Demo.svg --strict
```

**Windows (PowerShell)**
```powershell
.\.venv\Scripts\paper-figures.exe check --spec skills/paper-figures/assets/demo/figures.yaml --strict
.\.venv\Scripts\paper-figures.exe build --spec skills/paper-figures/assets/demo/figures.yaml --out build/demo --svg
.\.venv\Scripts\paper-figures.exe check --registry build/demo/figure_registry.csv --figure build/demo/Figure_Demo.pdf --figure build/demo/Figure_Demo.png --figure build/demo/Figure_Demo.svg --strict
```

### 3. Use in Python
```python
from paper_figures.style import use_style, new_figure, save_figure, WIDTH_FULL_MM
from paper_figures.recipes import interval_plot

with use_style(lang="en") as style:
    fig, ax = new_figure(WIDTH_FULL_MM, 58)
    interval_plot(
        ax,
        labels=["Method C", "Method B", "Method A"],
        estimate=[64.2, 58.5, 54.1],
        low=[60.1, 54.8, 50.4],
        high=[68.3, 62.2, 57.8],
        baseline=50.0,
        xlabel="Score (%)",
    )
    save_figure(fig, "build/Figure_1", formats=("pdf", "png"), style=style)
```

## Exit Codes & Check Statuses
- `PASS`: verified cleanly
- `WARN`: risk or style threshold warning
- `UNKNOWN`: requested check could not be verified (e.g. missing PNG DPI without `--target-width-mm`, uncomputable SVG transform)
- `FAIL`: confirmed defect or unreadable/missing input
- Exit codes: `0` = ok, `1` = `FAIL` (or `WARN`/`UNKNOWN` under `--strict`), `2` = CLI usage error.

## Documentation
- [docs/GALLERY.md](docs/GALLERY.md) — 12 reproducible synthetic example figures (F01–F12)
- [docs/FIGURE_SPEC.md](docs/FIGURE_SPEC.md) — `figures.yaml` schema, path rules, CLI reference
- [docs/VIZ_PLAYBOOK.md](docs/VIZ_PLAYBOOK.md) — 7-step evidence-driven visualization workflow & defaults vs. automated checks
- [docs/SPEC_MAPPING_3_1.md](docs/SPEC_MAPPING_3_1.md) — 19-row traceability mapping from the original audit Section 3.1
- [docs/CHART_SELECTOR.md](docs/CHART_SELECTOR.md) — evidence-to-chart lookup table
- [docs/CAPTIONS.md](docs/CAPTIONS.md) — 7 caption templates (EN/ZH)
- [docs/PITFALLS.md](docs/PITFALLS.md) — pre-submission checklist
- [docs/MIGRATION_V1.md](docs/MIGRATION_V1.md) — upgrading from legacy v1 scripts & optional pipeline integration
- [SOURCES.md](SOURCES.md) — provenance, third-party dependencies, and license details

## Running Tests
```bash
# macOS / Linux
.venv/bin/python -m pip install -e ".[test]"
.venv/bin/python -B -m pytest tests -q

# Windows (PowerShell)
.\.venv\Scripts\python.exe -m pip install -e ".[test]"
.\.venv\Scripts\python.exe -B -m pytest tests -q
```

## Security & Scope Note
- By default, `paper-figures` only executes safe built-in builders (`builtin:*`). `check --spec` never imports or runs external scripts.
- External `script:` builders are disabled unless `--allow-external-scripts --trusted-root <dir>` is explicitly passed; authorized scripts run **in-process** (path whitelist + symlink/junction checks, **not** an OS container sandbox).

## License
Licensed under **[GNU AGPL v3.0 or later (`AGPL-3.0-or-later`)](LICENSE)** — aligned with the `AGPL-3.0` license option of our `pymupdf` dependency. See [SOURCES.md](SOURCES.md) for full dependency licensing notes.
