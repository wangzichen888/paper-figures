# Figure Manifest Specification (`figures.yaml`)

## 1. Path Resolution Rules (Strict, Zero CWD Fallback)
| Path | Resolved Relative To |
| :--- | :--- |
| `--spec`, `--out`, `--registry`, `--profile`, `--figure`, `--paper`, `--docx` | Caller's current working directory (CWD) |
| `data` inside `figures.yaml` | `figures.yaml`'s parent directory (must stay inside spec root; no CWD fallback) |
| `builder: script:<rel>.py` | `figures.yaml`'s parent directory (disabled unless `--allow-external-scripts --trusted-root <dir>`) |
| `output_*` inside `figure_registry.csv` | `figure_registry.csv`'s parent directory (stored with POSIX `/` separators; no CWD fallback) |

## 2. Schema Fields

| Field | Draft | Final | Type / Allowed Values |
| :--- | :---: | :---: | :--- |
| `id` | Required | Required | Safe filename stem (`^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$`, checked before trimming so leading/trailing spaces fail, no Windows reserved names, no case-insensitive duplicates; dots are preserved via suffix-appending: `Fig.1` -> `Fig.1.pdf`) |
| `claim` | Required | Required | Non-empty string (1-sentence conclusion) |
| `evidence_type` | Required | Required | `comparison`, `trend`, `distribution`, `relationship`, `composition`, `workflow`, `sensitivity` |
| `chart_type` | Required | Required | Non-empty string (e.g. `interval`, `distribution`, `trend`, `matrix`, `flow`) |
| `builder` | Required | Required | Registered `builtin:interval`, `builtin:distribution`, `builtin:trend`, `builtin:multi_trend`, `builtin:matrix`, `builtin:flow`, or authorized `script:<rel>.py` (`recipe:` is rejected) |
| `caption` | Required | Required | Non-empty string (preserved verbatim in registry) |
| `panels` | Optional (default `1`) | Optional (default `1`) | Positive integer (`>= 1`, booleans rejected) |
| `data_mode` | Optional | Optional | `file` (required for `builtin:interval`, `builtin:distribution`, `builtin:trend`, `builtin:matrix`), `literature`, or `none` (allowed for `builtin:flow`) |
| `data` | Optional if `data_mode != file` | Required if `data_mode == file` | Relative file path under spec directory |
| `section` | Optional | Required | Target manuscript section |
| `placement` | Optional (`body`) | Optional (`body`) | `body` or `appendix` |
| `first_reference` | Optional | Required | Section/paragraph of first in-text citation |
| `outputs` | Optional (`[pdf, png]`) | Optional (`[pdf, png]`) | Subset of `[pdf, png, svg]`; strictly respected by builder |
| `status` | Optional (`draft`) | Optional (`draft`) | `draft`, `review`, `final` (`final` auto-enforces strict glyph & replacement-font blocking during build) |
| `caption_status` | Optional (`draft`) | Optional (`draft`) | `draft`, `review`, `verified` (independent from `status`) |
| `params` | Optional (`{}`) | Optional (`{}`) | Mapping of builder-specific parameters |
| `notes` | Optional (`""`) | Optional (`""`) | Free-form provenance/review note |

## 3. Configuration Precedence
1. Explicit CLI flags (`--lang`, `--theme`, `--svg` adds SVG without dropping manifest formats)
2. Per-figure manifest fields (`outputs`, `params`)
3. Explicit `--profile path/to/profile.yaml` (missing or invalid profile fails immediately; CWD `competition.yaml` is never read implicitly)
4. Built-in defaults (`width_full_mm=146.4`, `width_half_mm=71.0`, `base_size=8.0`, `png_dpi=320`)

## 4. CLI Reference
```bash
# Static manifest validation (zero script execution)
paper-figures check --spec skills/paper-figures/assets/demo/figures.yaml --strict

# Build figures + portable registry
paper-figures build --spec skills/paper-figures/assets/demo/figures.yaml --out build/demo --svg

# Check figures, registry, and/or manuscript PDF/DOCX
paper-figures check --registry build/demo/figure_registry.csv --figure build/demo/Figure_Demo.pdf --strict --json
paper-figures check --paper manuscript.pdf --docx manuscript.docx --min-caption-chars 80 --strict --json
```
