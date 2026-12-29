# Chart Selector

Select the chart family by **evidence type**, not habit. All 12 chart types below plus declarative multi-panel composition have built-in `paper-figures v0.3.0` recipes.

| Evidence Type | Recommended Chart | When to Use | Built-in Recipe / Builder |
| :--- | :--- | :--- | :--- |
| `comparison` | Horizontal point + interval plot | Compare 2–8 groups with uncertainty & reference baseline | `interval_plot` / `builtin:interval` |
| `comparison` | Grouped bar + error bars + brackets | Ablation studies & multi-benchmark scores | `grouped_bar_plot` / `builtin:bar_grouped` |
| `comparison` | Polar radar chart (3–10 axes) | Multi-dimensional capability profiles | `radar_plot` / `builtin:radar` |
| `distribution` | Violin + box + jittered points | Show spread, skewness, outliers across 1–8 groups | `distribution_panel` / `builtin:distribution` |
| `distribution` | Empirical CDF + quantile callouts | Compare latency/error distributions at P50/P95 | `cdf_roc_plot(mode="ecdf")` / `builtin:cdf_roc` |
| `trend` | Line (or post-step) + uncertainty band | Continuous/discrete change with explicit NaN gaps | `line_with_band` / `builtin:trend` |
| `trend` | Crossing multi-series + direct labels | Compare 2+ trajectories (color + style + marker) | `multi_line_plot` / `builtin:multi_trend` |
| `relationship` | Scatter + OLS 95% CI / Pareto frontier | Two continuous metrics, trade-offs, non-dominated set | `scatter_regression_plot` / `builtin:scatter_reg` |
| `relationship` | ROC curves + AUC + Youden point | Binary classification threshold comparison | `cdf_roc_plot(mode="roc")` / `builtin:cdf_roc` |
| `relationship` | Confusion matrix (counts / row %) | Observed-vs-predicted classification errors | `confusion_heatmap` / `builtin:matrix` |
| `relationship` | Correlation / hyperparameter heatmap | Rectangular or masked lower-triangle matrices | `annotated_heatmap` / `builtin:heatmap` |
| `composition` | Absolute or 100% stacked bar | Part-to-whole shares across `<= 6` categories | `stacked_bar_plot` / `builtin:stacked_bar` |
| `workflow` | Framework block & arrow diagram | Paper overview showing input → output flow | `flow_boxes` / `builtin:flow` |
| `sensitivity` | One-way sensitivity tornado (`center=0`) | Perturbation ranges ordered by span | `interval_plot(center=0)` / `builtin:interval` |
| *multi-panel* | Declarative 2×2 / custom composite | Combine up to 4 built-in sub-panels from YAML | `build_composite` / `builtin:composite` |

## Encoding Limits
- **Color budget**: Use 2–5 primary colors; themes include 8 colorblind-safe series hues paired with redundant markers and linestyles.
- **Panel budget**: Aim for `<= 4` main panels per figure; move extra diagnostics to appendix.
- **Avoid**: Decorative 3D charts, unlabelled log axes, undocumented y-axis truncation, rainbow colormaps, and unverified screenshots.
