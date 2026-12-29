"""Reusable figure recipes (pure Matplotlib + NumPy)."""
from __future__ import annotations

from .annotations import (
    add_significance_bracket,
    annotated_crossing,
    direct_end_labels,
    nudge_y_positions,
)
from .bars import grouped_bar_plot, stacked_bar_plot
from .curves import cdf_roc_plot
from .distributions import distribution_panel
from .flows import flow_boxes
from .heatmap import annotated_heatmap
from .intervals import interval_plot
from .matrices import confusion_heatmap
from .radar import radar_plot
from .scatter import scatter_regression_plot
from .trends import line_with_band, multi_line_plot

__all__ = [
    "add_significance_bracket",
    "annotated_crossing",
    "annotated_heatmap",
    "cdf_roc_plot",
    "confusion_heatmap",
    "direct_end_labels",
    "distribution_panel",
    "flow_boxes",
    "grouped_bar_plot",
    "interval_plot",
    "line_with_band",
    "multi_line_plot",
    "nudge_y_positions",
    "radar_plot",
    "scatter_regression_plot",
    "stacked_bar_plot",
]
