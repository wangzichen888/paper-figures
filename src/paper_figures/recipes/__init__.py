"""Reusable figure recipes (pure Matplotlib + NumPy)."""
from __future__ import annotations

from .annotations import annotated_crossing
from .distributions import distribution_panel
from .flows import flow_boxes
from .intervals import interval_plot
from .matrices import confusion_heatmap
from .trends import line_with_band, multi_line_plot

__all__ = [
    "annotated_crossing",
    "confusion_heatmap",
    "distribution_panel",
    "flow_boxes",
    "interval_plot",
    "line_with_band",
    "multi_line_plot",
]
