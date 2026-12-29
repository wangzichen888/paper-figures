# Visualization Playbook

> Goal: Every figure should support one clear sentence in the manuscript that a reviewer can restate in 10 seconds.

## 1. Seven-Step Workflow
1. **Write the 1-sentence claim** (subject, direction, condition).
2. **Pick the evidence type**: `comparison`, `trend`, `distribution`, `relationship`, `composition`, `workflow`, or `sensitivity`.
3. **Choose the chart type** from [CHART_SELECTOR.md](CHART_SELECTOR.md) (one evidence type per figure).
4. **Plan layout & panels**: 1×1, 1×2, or 2×2; recommended `<= 4` main panels (colorbars excluded from panel count).
5. **Decide placement**: recommended 4–6 main figures in body for a 15–20 page paper (advisory budget, not a universal contest rule); diagnostic/sensitivity details go to appendix.
6. **Draft the caption** using [CAPTIONS.md](CAPTIONS.md) (claim + encoding + `n`/conditions + uncertainty meaning + abbreviations).
7. **Build & audit** via `paper-figures build` (use `--strict-glyphs` on delivery; `status: final` enforces strict glyph & replacement-font blocking automatically) and `paper-figures check --strict`, followed by manual visual inspection.

## 2. Defaults, Automated Checks vs. Manual Review

| Parameter | Built-in Default | Automated Check Severity | Manual Review Required |
| :--- | :--- | :--- | :--- |
| Full / half width | `146.4 mm` / `71.0 mm` | PDF width `< 70.0 mm` -> `FAIL`; PNG (metadata DPI or `--target-width-mm`) and SVG `< 70.0 mm` -> `WARN` | Match target template column width |
| Minimum font size | Base `8.0 pt` (floor `6.0 pt`) | Effective font `< 6.0 pt` (including inherited SVG `font-size` and cumulative `transform`) -> `WARN`; uncomputable or outlined (0 `<text>` nodes) -> `UNKNOWN` | Inspect final printed scale |
| PNG resolution | Export `320 dpi` | `< 300 dpi` (metadata or effective DPI) -> `WARN`; missing DPI without `--target-width-mm` -> `UNKNOWN` | Print target `300–600 dpi` |
| PNG background | Opaque white canvas | Transparent pixels (`alpha < 255`, `figure.png.background`) -> `WARN`; non-white border (`figure.png.background_color`) -> `WARN` | Confirm no unintended dark/transparent borders |
| Vector / raster | PDF/SVG vector + white opaque PNG | Raster image in vector PDF/SVG -> `WARN`; `check --registry` re-inspects artifacts and fails if declared `content_kind` contradicts actual content (`vector`/`mixed`/`raster`/`unknown`) | Distinguish legitimate heatmaps (`mixed`) from accidentally rasterized line art |
| Palette & encoding | 8 Okabe–Ito derived series colors + marker cycling | Checked in recipes (`<= 8` groups default; redundant marker encoding) | Verify grayscale legibility |
| Missing data | Reject non-finite by default (`drop_nonfinite=False`, `allow_empty=False`, `allow_gaps=False`) | Raises `ValueError` by default; when explicitly opted in via `drop_nonfinite=True`, displays removed count `(dropped=k)` and stores raw/dropped/valid counts | Verify missing-data disclosure in caption |
| Theme | `journal` (default) / `engineering` / `competition` | Invalid theme raises `ValueError` | Match venue aesthetic; `engineering` adds B&W-friendly linestyles/markers |
| Half-column layout | Native `71.0 mm` width-aware typography (all text `>= 6.2 pt`) | PDF/PNG/SVG check effective font size `>= 6.0 pt` | Never shrink `146.4 mm` full-width PDF directly to `71.0 mm` |
| File ownership & rollback | Verified via `figure_registry.csv` SHA-256 + exclusive random temp CSV (`mkstemp`) | Never touches pre-existing `.{name}.tmp`; double-fault rollback preserves `.recovery-backup-*` | Back up manuscripts independently |
| Figure/table duplication | Separate roles: chart = pattern, table = exact lookup | Not automated | Ensure body does not repeat identical numbers in both figure and table |
| First reference & order | Strict ref-before-caption by default (`--allow-same-page` for PDF same-page; `UNKNOWN` on DOCX) | Independent checks with `location`: missing caption (`FAIL`), uncited (`WARN`), ref-before-caption (`WARN`/`UNKNOWN`), global order (`WARN`), continuity (`WARN`), two-column PDF reading order (`UNKNOWN`) | Two-column PDF reading order & cross-references |
| Caption length | Default `80` chars (EN) / configurable `--min-caption-chars` (`40` recommended for ZH) | Below threshold -> `WARN` | Verify 5 elements (`n`, unit, condition, uncertainty, abbreviations) and numeric match with body text |

## 3. Reproducibility & Provenance
- Every build records `input_sha256`, `spec_sha256`, `builder_digest`, portable logical `profile_name` + `profile_sha256` (never local absolute paths), `profile_width_mm`, `effective_width_mm`, `effective_height_mm`, JSON `effective_params`, per-format `sha256_{pdf,png,svg}`, and runtime `provenance` (`python`, `matplotlib`, `numpy`, style tag, dimensions, base font size).
- Per-format SHA-256 checks detect **missing or tampered artifacts** within a delivered build batch.
- Cross-run PDF/SVG files may contain creation dates or generated XML IDs, so cross-run scientific reproducibility is verified by comparing **data coordinates, axis limits, labels, physical dimensions, and rendered output**, not raw PDF byte equality.

See [SPEC_MAPPING_3_1.md](SPEC_MAPPING_3_1.md) for the complete 19-row traceability table.
