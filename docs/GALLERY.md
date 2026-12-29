# paper-figures Gallery (Synthetic Examples)

All 12 figures below are generated deterministically from purely synthetic inputs using `paper-figures` (`journal` theme, `320 dpi` PNG / vector PDF & SVG) via:

```bash
python tools/render_gallery.py --out build/gallery
```

(Windows PowerShell uses the same command; for internal before/after comparisons across two installed environments, see `tools/render_review.py`.)

| ID | Preview | Use Case | Builder / Recipe | Key Design Note | Limitations |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **F01** | ![F01 Method Comparison](gallery/F01.png) | Method comparison with reference baseline | `builtin:interval` (`interval_plot`) | Emphasizes `Method C`, tabular aligned values, vertical `50%` baseline | Synthetic illustrative intervals (not 95% CI) |
| **F02** | ![F02 2-Class Matrix](gallery/F02.png) | 2-class confusion matrix (column-order safe) | `builtin:matrix` (`confusion_heatmap`) | Two-tier count (bold) over row % (muted), white cell dividers | Contains embedded raster image (`mixed` PDF) |
| **F03** | ![F03 3-Point Trend](gallery/F03.png) | Sparse observed series without intervals | `builtin:trend` (`low=None, high=None`) | Discrete ticks, dynamic peak callout, zero fabricated band | Does not interpolate or imply significance |
| **F04** | ![F04 Gap Trend](gallery/F04.png) | 256-point trend with explicit NaN gap | `builtin:trend` (`allow_gaps=True`) | Line & band break cleanly over missing indices `110..129` | Missingness reason must be stated in caption |
| **F05** | ![F05 Post-Step Trend](gallery/F05.png) | Piecewise-constant post-step trend + band | `builtin:trend` (`step=True`) | Central line and shaded band share identical post-step vertices | Confirm step convention (`post` vs `pre`) |
| **F06** | ![F06 8-Group Distribution](gallery/F06.png) | Multi-group distribution with outlier (`n=133`) | `builtin:distribution` (`distribution_panel`) | Violin + IQR box + white median dot + marker-coded jitter | Jitter shifts x only; sample size `n` shown |
| **F07** | ![F07 Sensitivity Tornado](gallery/F07.png) | One-way parameter sensitivity around baseline `0` | `builtin:interval` (`center=0.0`) | Bars ordered by span (`S1` = 20 pp); no fake CI marker | Perturbation range — not a statistical CI |
| **F08** | ![F08 3-Class Matrix](gallery/F08.png) | Confusion matrix with unequal row totals | `builtin:matrix` (`show_row_totals=True`) | Shows `n=100`, `n=10`, `n=20` beside row labels | Raw color encodes count; read `%` for row rate |
| **F09** | ![F09 Long ZH Labels](gallery/F09.png) | Long Chinese/English model names | `builtin:interval` (`wrap_labels=True`) | CJK-aware wrapping keeps full names readable without clipping | Requires regular-weight CJK font installed |
| **F10** | ![F10 Workflow Diagram](gallery/F10.png) | 5-node branching/merging analysis workflow | `builtin:flow` (`flow_boxes`) | Role-tinted rounded cards, edge-to-edge arrows, zero text overlap | Fixed manual box coordinates |
| **F11** | ![F11 2x2 Composite](gallery/F11.png) | 4-panel manuscript composite `(a)`–`(d)` | `layout.grid` + recipes | Consistent panel labels and reading order across 4 evidence types | Verify final printed width (`146.4 mm`) |
| **F12** | ![F12 Crossing Series](gallery/F12.png) | Crossing dual-series comparison | `builtin:multi_trend` (`multi_line_plot`) | Distinct color + linestyle + marker + crossing callout `(2, 3)` | Keep legend clear of crossing points |
