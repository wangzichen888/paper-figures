# paper-figures Gallery (19 Synthetic Examples)

All figures below are generated deterministically from purely synthetic data using `paper-figures v0.3.0`:

```bash
python tools/render_gallery.py --out build/gallery
```

## Hero Showcase

| Default Matplotlib vs. `paper-figures v0.3.0` | Five Built-in Themes |
| :---: | :---: |
| ![Hero Comparison](gallery/hero-comparison.png) | ![Five Themes](gallery/themes-5.png) |

## All 19 Gallery Figures (`F01`–`F19`)

| ID | Preview | Use Case | Builder / Recipe | Key Design Note |
| :--- | :---: | :--- | :--- | :--- |
| **F01** | ![F01](gallery/F01.png) | Method comparison vs. baseline | `builtin:interval` | Emphasis band, aligned values, vertical `50%` baseline |
| **F02** | ![F02](gallery/F02.png) | 2-class confusion matrix | `builtin:matrix` | Two-tier count (bold) over row % (muted), white dividers |
| **F03** | ![F03](gallery/F03.png) | Sparse 3-point trend (no CI) | `builtin:trend` | Discrete ticks, dynamic peak callout, zero fake band |
| **F04** | ![F04](gallery/F04.png) | 256-point trend with NaN gap | `builtin:trend` | Explicit break over missing indices `110..129` |
| **F05** | ![F05](gallery/F05.png) | Post-step trend + band | `builtin:trend` | Matched `post` step vertices for line and band |
| **F06** | ![F06](gallery/F06.png) | 8-group distribution (`n=133`) | `builtin:distribution` | Violin + IQR box + white median dot + distinct markers |
| **F07** | ![F07](gallery/F07.png) | Sensitivity tornado (`base=0 pp`) | `builtin:interval` | Span-sorted perturbation bars; non-CI disclosure |
| **F08** | ![F08](gallery/F08.png) | 3-class unequal-`n` matrix | `builtin:matrix` | Displays `n=100`, `n=10`, `n=20` row totals |
| **F09** | ![F09](gallery/F09.png) | Long Chinese/English labels | `builtin:interval` | CJK-aware wrapping & crisp regular+bold fonts |
| **F10** | ![F10](gallery/F10.png) | 5-node workflow diagram | `builtin:flow` | Role-tinted rounded cards & edge-to-edge arrows |
| **F11** | ![F11](gallery/F11.png) | 2×2 manuscript composite | `layout.grid` | Distinct `(a)`–`(d)` panel labels & balanced spacing |
| **F12** | ![F12](gallery/F12.png) | Crossing dual-series trend | `builtin:multi_trend` | Color + linestyle + marker + crossing callout |
| **F13** | ![F13](gallery/F13.png) | Ablation grouped bar + brackets | `builtin:bar_grouped` | Progressive slate comparators, coral highlight, `***` brackets |
| **F14** | ![F14](gallery/F14.png) | Accuracy vs. latency Pareto | `builtin:scatter_reg` | Pareto frontier envelope + white-haloed nudged labels |
| **F15** | ![F15](gallery/F15.png) | Diverging correlation heatmap | `builtin:heatmap` | Zero-centered `RdBu_r`, masked upper triangle |
| **F16** | ![F16](gallery/F16.png) | 6-axis capability radar | `builtin:radar` | Non-overlapping accent + dual encoding |
| **F17** | ![F17](gallery/F17.png) | 100% stacked latency breakdown | `builtin:stacked_bar` | Luminance-aware inside `%` labels |
| **F18** | ![F18](gallery/F18.png) | ROC curves + AUC + Youden | `builtin:cdf_roc` | Exact trapezoidal AUC + Youden callout |
| **F19** | ![F19](gallery/F19.png) | Declarative 2×2 YAML composite | `builtin:composite` | Built purely from `examples/paper-showcase/figures.yaml` |
