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
| `builder` | Required | Required | Registered `builtin:interval`, `builtin:distribution`, `builtin:trend`, `builtin:multi_trend`, `builtin:matrix`, `builtin:flow`, `builtin:bar_grouped`, `builtin:stacked_bar`, `builtin:scatter_reg`, `builtin:heatmap`, `builtin:radar`, `builtin:cdf_roc`, `builtin:composite`, or authorized `script:<rel>.py` (`recipe:` is rejected) |
| `caption` | Required | Required | Non-empty string (preserved verbatim in registry) |
| `panels` | Optional (default `1`; auto-inferred for `builtin:composite`) | Optional | Positive integer (`>= 1`, booleans rejected); if explicitly set on `builtin:composite`, must equal `len(params.panels)` |
| `data_mode` | Optional | Optional | `file` (required for data-backed builders), `literature`, or `none` (allowed for `builtin:flow` and `builtin:composite`) |
| `data` | Optional if `data_mode != file` | Required if `data_mode == file` | Relative file path under spec directory |
| `section` | Optional | Required | Target manuscript section |
| `placement` | Optional (`body`) | Optional (`body`) | `body` or `appendix` |
| `first_reference` | Optional | Required | Section/paragraph of first in-text citation |
| `outputs` | Optional (`[pdf, png]`) | Optional (`[pdf, png]`) | Subset of `[pdf, png, svg]`; strictly respected by builder |
| `status` | Optional (`draft`) | Optional (`draft`) | `draft`, `review`, `final` (`final` auto-enforces strict glyph & replacement-font blocking during build) |
| `caption_status` | Optional (`draft`) | Optional (`draft`) | `draft`, `review`, `verified` (independent from `status`) |
| `params` | Optional (`{}`) | Optional (`{}`) | Mapping of builder-specific parameters |
| `notes` | Optional (`""`) | Optional (`""`) | Free-form provenance/review note |

## 3. Built-in Builder CSV Shapes & Parameter Contracts (`v0.3.1`)

Static validation (`check --spec`) and `build` share the same strict schema in `paper_figures.contracts`:
- Duplicate CSV column headers, blank headers, ragged rows, unknown `params` keys, and non-boolean strings (e.g. `"false"`) are rejected before writing any file.
- `log_x` / `log_y` are supported **only** on `builtin:trend` and `builtin:multi_trend` (strictly requiring `> 0` values) and rejected cleanly on all other builders.
- Common top-level `params`: `width_mm`, `height_mm`, `theme`, `title`, `subtitle`, `xlabel`, `ylabel`, `note`, `left`, `right`, `top`, `bottom`.

| Builder | Expected CSV Columns | Key Specific `params` | Common Failure Examples |
| :--- | :--- | :--- | :--- |
| `builtin:interval` | `label,estimate,low,high` | `sort_by`, `baseline`, `baseline_label`, `center`, `highlight`, `value_format`, `wrap_labels`, `n`, `ci_note` | `low > high`, `estimate` outside `[low, high]` |
| `builtin:distribution` | `group,value` (repeated `group` allowed) | `allow_empty`, `drop_nonfinite`, `seed` | Empty group without `allow_empty: true` |
| `builtin:trend` | `x,y` (optional paired `low,high`) | `label`, `no_band`, `step`, `allow_gaps`, `highlight_peak`, `discrete_xticks`, `log_x`, `log_y` | `low` without `high`; `x <= 0` with `log_x: true` |
| `builtin:multi_trend` | `<x_col>,<series1>,<series2>,...` | `crossing_note`, `crossing_xy`, `legend_loc`, `direct_labels`, `log_x`, `log_y` | `< 2` columns; non-positive values with `log_y: true` |
| `builtin:matrix` | Square matrix: `label,<c1>,<c2>,...` | `mode` (`counts`/`proportions`), `show_row_totals` | Row/column label mismatch; duplicate labels |
| `builtin:heatmap` | Rectangular matrix: `label,<c1>,<c2>,...` | `diverging`, `center`, `cmap`, `vmin`, `vmax`, `fmt`, `mask_upper`, `colorbar`, `colorbar_label`, `rotate_xticks` | `mask_upper: true` on non-square matrix |
| `builtin:bar_grouped` | Long: `category,series,value[,err\|low,high]` OR Wide: `<cat>,<s1>,<s2>,...` | `highlight`, `value_fmt`, `show_values`, `horizontal`, `significance_brackets`, `legend_loc`, `legend_ncol`, `ylim`, `rotate_xticks` | Duplicate `(category, series)` rows; missing grid pair; unpaired `low`/`high` |
| `builtin:stacked_bar` | `<cat>,<comp1>,<comp2>,...` | `normalize`, `label_threshold`, `fmt`, `bar_width`, `rotate_xticks` | Negative values; duplicate category rows |
| `builtin:scatter_reg` | `x,y[,group,label]` (or `x_col`, `y_col`) | `x_col`, `y_col`, `regression`, `show_stats`, `pareto`, `highlight_label`, `legend_loc` | `< 2` rows; invalid `pareto` direction |
| `builtin:radar` | `<metric>,<s1>,<s2>,...` (`>= 3` rows) | `vmin`, `vmax`, `highlight`, `legend_loc` | `< 3` metrics; duplicate metric rows |
| `builtin:cdf_roc` | ROC: `fpr,tpr,model` or `fpr,<m1>,...`; ECDF: `value[,group]` | `mode` (`roc`/`ecdf`), `show_youden`, `quantiles`, `highlight`, `legend_loc` | `fpr`/`tpr` outside `[0,1]`; non-monotonic ROC |
| `builtin:flow` | None required (`data_mode: none`) | `boxes`, `arrows`, `xlim`, `ylim` | Invalid `xlim`/`ylim` length |
| `builtin:composite` | None top-level; each panel declares `builder` + relative `data` | `panels`, `nrows`, `ncols`, `wspace`, `hspace` (`subtitle` not allowed on sub-panels) | `nrows * ncols < len(panels)`; explicit `panels` mismatch |

## 4. Configuration Precedence
1. Explicit CLI flags (`--lang`, `--theme`, `--venue`, `--svg` adds SVG without dropping manifest formats)
2. Per-figure manifest fields (`outputs`, `params`)
3. Explicit `--profile path/to/profile.yaml` (missing or invalid profile fails immediately; CWD `competition.yaml` is never read implicitly)
4. Built-in defaults (`width_full_mm=146.4`, `width_half_mm=71.0`, `base_size=8.0`, `png_dpi=320`)

## 5. CLI Reference
```bash
# Static manifest validation (zero script execution)
paper-figures check --spec examples/paper-showcase/figures.yaml --strict

# Build figures + portable registry (with build-time Matplotlib layout audit)
paper-figures build --spec examples/paper-showcase/figures.yaml --out build/showcase --venue nature --svg --strict-glyphs

# Audit existing figures only (no figures.yaml required)
paper-figures check --figure path/to/fig.pdf --figure path/to/fig.png --strict --json

# Audit directory + verify registry inputs against source spec + write unified Markdown report
paper-figures check --dir build/showcase --spec examples/paper-showcase/figures.yaml --registry build/showcase/figure_registry.csv --report build/showcase/qa_report.md --strict
paper-figures check --paper manuscript.pdf --docx manuscript.docx --min-caption-chars 80 --strict --json
```
