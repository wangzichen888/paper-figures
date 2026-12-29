# Chart Selector

Select the chart family by **evidence type**, not habit. Note the right-most column distinguishes which chart types have a **built-in `paper-figures` recipe** vs. require a custom plotting function.

| Evidence Type | Recommended Chart | When to Use | Built-in Recipe / Builder |
| :--- | :--- | :--- | :--- |
| `comparison` | Horizontal point + interval plot | Compare 2–8 groups with uncertainty & reference baseline | `interval_plot` / `builtin:interval` |
| `distribution` | Violin + box + jittered points | Show spread, skewness, outliers across 1–8 groups | `distribution_panel` / `builtin:distribution` |
| `trend` | Line (or post-step) + uncertainty band | Show continuous or discrete change over time/scale | `line_with_band` / `builtin:trend` |
| `relationship` | Scatter + fit + interval / confusion matrix | Two continuous variables or observed-vs-predicted matrix | `confusion_heatmap` / `builtin:matrix` (scatter: custom) |
| `composition` | Stacked horizontal bar / small multiples | Part-to-whole shares across `<= 5` categories | Custom Matplotlib script |
| `workflow` | Framework block & arrow diagram | Paper overview (`Figure 1`) showing input -> output flow | `flow_boxes` / `builtin:flow` |
| `sensitivity` | Multi-scenario fan / overlapping bands | Compare baseline vs. perturbed parameter scenarios | `line_with_band` (multi-call) |

## Encoding Limits
- **Color budget**: Use 2–5 primary colors when possible; built-in `SERIES_COLORS` supports up to 8 distinct colorblind-friendly hues paired with redundant `MARKERS`.
- **Panel budget**: Aim for `<= 4` main panels per figure; move extra diagnostics to appendix.
- **Avoid**: Decorative 3D charts, unlabelled log axes, undocumented y-axis truncation, rainbow colormaps, and unverified screenshots.
