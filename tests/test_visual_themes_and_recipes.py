"""Tests for Round 3 visual themes, half-column readability, emphasis, and recipes (VIS-01..07)."""
from __future__ import annotations

import matplotlib.pyplot as plt
import numpy as np
import pytest

from paper_figures.recipes import (
    confusion_heatmap,
    distribution_panel,
    flow_boxes,
    interval_plot,
    line_with_band,
    multi_line_plot,
)
from paper_figures.style import (
    VALID_THEMES,
    WIDTH_FULL_MM,
    WIDTH_HALF_MM,
    layout_metrics,
    load_style,
    new_figure,
    use_style,
)


def test_vis_01_02_half_column_metrics_above_6pt():
    lm_half = layout_metrics(WIDTH_HALF_MM)
    lm_full = layout_metrics(WIDTH_FULL_MM)
    assert lm_half["narrow"] is True
    assert lm_full["narrow"] is False
    for k, v in lm_half.items():
        if isinstance(v, (int, float)) and not isinstance(v, bool) and k not in {"marker_ms", "marker_highlight_ms"}:
            assert v >= 6.0, f"half-column metric {k}={v} pt is below 6.0 pt!"
    assert lm_full["title"] > lm_half["title"]


def test_vis_03_highlight_validation_and_reordered_emphasis():
    with use_style(theme="journal"):
        fig, ax = new_figure(WIDTH_FULL_MM, 58)
        with pytest.raises(ValueError, match="not found"):
            interval_plot(ax, ["A", "B"], [1.0, 2.0], [0.5, 1.5], [1.5, 2.5], highlight="Missing")
        plt.close(fig)

        fig, ax = new_figure(WIDTH_FULL_MM, 58)
        interval_plot(ax, ["Method A", "Method C", "Method B"], [54.1, 64.2, 58.5],
                      [50.4, 60.1, 54.8], [57.8, 68.3, 62.2], baseline=50.0, highlight="Method C")
        bold_ticks = [t.get_text() for t in ax.get_yticklabels() if t.get_fontweight() == "bold"]
        assert bold_ticks == ["Method C"]
        plt.close(fig)


def test_vis_04_three_themes_and_unknown_rejected():
    assert VALID_THEMES == {"journal", "engineering", "competition", "nature", "ieee"}
    with pytest.raises(ValueError, match="unknown theme"):
        load_style(theme="neon_party")
    for th in sorted(VALID_THEMES):
        st = load_style(theme=th)
        assert st.theme == th


def test_vis_05_06_07_matrix_totals_three_point_no_band_and_multi_line():
    with use_style(theme="engineering"):
        # Unequal denominator matrix row totals (F08)
        fig, ax = new_figure(100, 76)
        confusion_heatmap(ax, [[90, 8, 2], [1, 8, 1], [0, 5, 15]], ["A", "B", "C"], show_row_totals=True)
        yt = [t.get_text() for t in ax.get_yticklabels()]
        assert "n=100" in yt[0] and "n=10" in yt[1] and "n=20" in yt[2]
        plt.close(fig)

        # F03 three-point curve with NO band & dynamic peak highlight
        fig, ax = new_figure(WIDTH_HALF_MM, 60)
        line_with_band(ax, [0, 1, 2], [1.0, 2.0, 1.5], None, None, highlight_peak=True, discrete_xticks=True)
        assert len(ax.collections) == 0  # zero fabricated CI band!
        assert any("2.00" in t.get_text() for t in ax.texts)
        plt.close(fig)

        # F12 multi-series with crossing annotation
        fig, ax = new_figure(WIDTH_FULL_MM, 64)
        multi_line_plot(ax, [0, 1, 2, 3, 4], {"A": [1, 2, 3, 4, 5], "B": [5, 4, 3, 2, 1]},
                        crossing_xy=(2, 3), crossing_note="Crossing (2, 3)")
        assert any("Crossing" in t.get_text() for t in ax.texts)
        plt.close(fig)
