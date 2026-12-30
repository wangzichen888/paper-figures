---
name: paper-figures
description: >-
  Plan, build, and audit publication-ready academic and competition paper figures
  using the installed `paper-figures` CLI (YAML manifest builds, vector PDF/PNG/SVG
  export, portable registry verification, and PDF/DOCX caption & reference QA).
  Trigger for scientific or competition paper figure planning, manifest builds,
  caption drafting, or manuscript figure QA. Do NOT trigger for marketing posters,
  social graphics, club flyers, interactive web dashboards, or general graphic design.
---

# Paper Figures Skill

Use this skill for **evidence-driven academic and competition paper figures** backed by the installed `paper-figures` CLI.

## Prerequisites & Resource Resolution
- `paper-figures` CLI (`>= 0.3.1`) installed in the active environment (`paper-figures --help`), e.g. from the wheel or source package.
- Optional DOCX checks require `pip install "paper-figures[docx]"`.
- **Resource anchor**: Let `<SKILL_DIR>` be the directory containing this `SKILL.md` file (e.g. `./paper-figures` when copied standalone, or `./skills/paper-figures` inside the source repository). Resolve `references/*` and `assets/*` strictly relative to `<SKILL_DIR>`, never by assuming a parent repository path.
- **Boundary reminder**: CLI checks verify file structure, schema, hashes, fonts, DPI, and build-time Matplotlib layout geometry — they do **not** verify scientific truth, data provenance outside CSV files, or caption-to-text numeric agreement. DOCX checks verify caption/reference structure only and do not inspect embedded images or rendered page numbers.

## Three Operating Routes

Choose exactly ONE route based on the user's request — never mix read-only review with code execution.

### Route 1: Planning & Caption Drafting (Read-Only / Design)
- **When**: User wants to decide chart type, panel layout, placement, or draft/review captions.
- **Inputs**: Core claim, evidence type, data summary, uncertainty definition, and target language (`en`/`zh`).
- **Procedure**:
  1. Read `<SKILL_DIR>/references/playbook.md`, `<SKILL_DIR>/references/chart-selector.md`, and `<SKILL_DIR>/references/captions.md` on demand.
  2. Confirm the 1-sentence claim, evidence type, chart type, panel budget (<= 4), and body vs. appendix placement.
  3. Draft a figure brief and caption.
- **Stop Conditions**:
  - If sample size (`n`), units, conditions, or interval meaning (SD / SE / 95% CI / illustrative) are unknown, **do NOT invent them** — insert explicit `[TBD: interval meaning / n]` placeholders and ask the user to fill them.

### Route 2: Manifest Build (Write / Execute)
- **When**: User explicitly asks to generate or rebuild figures from a `figures.yaml` manifest and data files.
- **Inputs**: Path to `figures.yaml`, output directory, and verified local data file(s).
- **Procedure**:
  1. Run static validation FIRST:
     ```bash
     paper-figures check --spec path/to/figures.yaml --strict
     ```
  2. Verify every required local data file exists before building. If a declared CSV/data file is missing, **STOP immediately** and report the missing file — do NOT fabricate data or fall back to unrelated files.
  3. Build using registered `builtin:*` builders by default (`interval`, `distribution`, `trend`, `multi_trend`, `matrix`, `flow`, `bar_grouped`, `stacked_bar`, `scatter_reg`, `heatmap`, `radar`, `cdf_roc`, and declarative `composite`), respecting the manifest's declared `outputs` (do NOT force `--svg` unless the user or manifest requests SVG). Optional `--theme journal|nature|ieee|engineering|competition` and `--venue nature|science|ieee|neurips|icml|mcm|slides` apply publication-ready column widths and styling. Add `--strict-glyphs` on final/delivery builds (`status: final` also enforces strict glyph & replacement-font blocking automatically):
     ```bash
     paper-figures build --spec path/to/figures.yaml --out path/to/out --venue nature --strict-glyphs
     ```
     - **External `script:` safety rule**: External Python scripts are disabled by default. Never run `--allow-external-scripts` unless the user explicitly authorizes executing that trusted script inside an explicit `--trusted-root`.
  4. Audit **only the actual generated artifacts** (matching `outputs` in the manifest/registry) plus the registry CSV:
     - If the manifest produced only PNG: check `--registry ... --figure <OUT>/<ID>.png --strict` (do NOT check missing PDF/SVG).
     - If the manifest produced PDF, PNG, and SVG: pass all three `--figure` flags plus `--registry ... --strict`.
- **Manual Review Required**: Automated checks do NOT replace human visual inspection for label overlap, scientific meaning, grayscale legibility, or caption-to-text numeric agreement.

### Route 3: Read-Only QA Audit (Zero Execution, Zero Writes)
- **When**: User asks to review/audit a `figures.yaml` manifest, existing figure files (PDF/PNG/SVG), a registry CSV, or a manuscript PDF/DOCX.
- **Strict Rules**:
  - **NEVER** execute any builder script, modify source files, or write report files during a read-only audit.
  - Run ONLY read-only `paper-figures check` (without `--report`):
    ```bash
    paper-figures check --spec path/to/figures.yaml --strict --json
    paper-figures check --dir build/out --strict --json
    paper-figures check --figure fig.pdf --figure fig.png --registry figure_registry.csv --strict --json
    paper-figures check --paper manuscript.pdf --docx manuscript.docx --strict --json
    ```
  - **Optional write-authorized report export**: Only when the user explicitly asks to write a Markdown QA report file, add `--report path/to/qa_report.md`.
  - Report `PASS`, `WARN`, `FAIL`, and `UNKNOWN` items verbatim, explicitly noting what automated checks did **not** verify (e.g. scientific validity, numeric accuracy, two-column reading order when uncertain, per-series grayscale distinction).

## Quick Reproducible Demo
Bundled synthetic demo manifest (`<SKILL_DIR>/assets/demo/figures.yaml`, which explicitly declares `outputs: [pdf, png, svg]`):
```bash
# Replace <SKILL_DIR> with the actual path to this Skill directory
paper-figures check --spec "<SKILL_DIR>/assets/demo/figures.yaml" --strict
paper-figures build --spec "<SKILL_DIR>/assets/demo/figures.yaml" --out build/demo --strict-glyphs
paper-figures check --registry build/demo/figure_registry.csv --figure build/demo/Figure_Demo.pdf --figure build/demo/Figure_Demo.png --figure build/demo/Figure_Demo.svg --strict
```
For general manifests: omitting `outputs` defaults to `[pdf, png]`, and `[png]`-only manifests must only check `.png` plus `figure_registry.csv` without forcing `--svg` or checking nonexistent `.pdf`.
