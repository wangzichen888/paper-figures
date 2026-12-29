"""Tests for v0.3.0: 5 themes, 7 venue presets, 6 new recipes, composite, QA report, overlaps."""
from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pytest
import yaml

from paper_figures import __version__
from paper_figures.builder import build_from_spec
from paper_figures.check_figure import check_grayscale_contrast
from paper_figures.cli import main as cli_main
from paper_figures.recipes import (
    add_significance_bracket,
    annotated_heatmap,
    cdf_roc_plot,
    grouped_bar_plot,
    nudge_y_positions,
    radar_plot,
    scatter_regression_plot,
    stacked_bar_plot,
)
from paper_figures.report import audit_directory, write_qa_report
from paper_figures.spec import SpecError, check_spec_static
from paper_figures.style import (
    VALID_THEMES,
    VALID_VENUES,
    check_text_overlaps,
    layout_metrics,
    load_style,
    new_figure,
    use_style,
)


def test_v03_version_themes_and_venues():
    assert __version__ == "0.3.0"
    assert {"journal", "nature", "ieee", "engineering", "competition"} == VALID_THEMES
    assert {"nature", "science", "ieee", "neurips", "icml", "mcm", "slides"} == VALID_VENUES
    st_nat = load_style(venue="nature")
    assert st_nat.width_full_mm == 180.0 and st_nat.theme == "nature"
    st_ieee = load_style(venue="ieee", theme="engineering")
    assert st_ieee.width_full_mm == 181.6 and st_ieee.theme == "engineering"
    with pytest.raises(ValueError, match="unknown venue"):
        load_style(venue="blog_post")
    with use_style(venue="slides"):
        assert layout_metrics()["title"] > 10.0


def test_v03_annotation_helpers():
    ys = [1.0, 1.01, 1.02, 5.0]
    nudged = nudge_y_positions(ys, min_gap=0.5, lo=0.0, hi=6.0)
    assert len(nudged) == 4
    s = sorted(nudged)
    assert all(s[i + 1] - s[i] >= 0.499 for i in range(3))

    with use_style(theme="nature"):
        fig, ax = new_figure(120, 70)
        ax.bar([0, 1], [60, 75])
        ax.set_ylim(0, 90)
        add_significance_bracket(ax, 0, 1, 78, "+15 pp***")
        assert any("***" in t.get_text() for t in ax.texts)
        plt.close(fig)


def test_v03_six_new_recipes_render_cleanly():
    with use_style(theme="nature"):
        # Grouped bar
        fig, ax = new_figure(140, 74)
        grouped_bar_plot(
            ax, ["A", "B", "C"],
            {"Base": [50, 40, 60], "FT": [58, 46, 65], "Ours": [66, 54, 72]},
            errors={"Base": [2, 2, 2], "FT": [1.5, 1.5, 1.5], "Ours": [1, 1, 1]},
            highlight="Ours", title="Ablation", subtitle="Synthetic",
        )
        plt.close(fig)

        # Stacked 100% bar
        fig, ax = new_figure(140, 70)
        stacked_bar_plot(ax, ["M1", "M2"], {"A": [20, 40], "B": [80, 60]}, normalize=True, title="Share")
        plt.close(fig)

        # Scatter + OLS + Pareto
        fig, ax = new_figure(140, 78)
        scatter_regression_plot(
            ax, [10, 20, 30, 40, 50], [50, 62, 68, 70, 75],
            groups=["G1", "G1", "G2", "G2", "G2"],
            labels=["a", "b", "c", "d", "e"],
            regression=True, pareto="min_x_max_y", highlight_label="b",
        )
        plt.close(fig)

        # Heatmap diverging + triangular mask
        fig, ax = new_figure(110, 82)
        mat = np.array([[1.0, 0.5, -0.4], [0.5, 1.0, -0.2], [-0.4, -0.2, 1.0]])
        annotated_heatmap(ax, mat, ["X", "Y", "Z"], ["X", "Y", "Z"], diverging=True, mask_upper=True)
        plt.close(fig)

        # Radar
        fig, ax = plt.subplots(figsize=(4.5, 3.6), subplot_kw={"projection": "polar"})
        radar_plot(ax, ["Acc", "Spd", "Rob", "Cal"], {"Base": [60, 70, 55, 65], "Ours": [85, 80, 82, 84]}, vmax=100, highlight="Ours")
        plt.close(fig)

        # ROC + ECDF
        fig, ax = new_figure(120, 76)
        cdf_roc_plot(ax, {"Base": ([0, 0.2, 1], [0, 0.6, 1]), "Ours": ([0, 0.1, 1], [0, 0.8, 1])}, mode="roc", highlight="Ours")
        assert any("AUC" in t.get_text() for t in ax.get_legend().get_texts())
        plt.close(fig)

        fig, ax = new_figure(120, 76)
        cdf_roc_plot(ax, {"Base": [1, 2, 3, 4, 5], "Ours": [0.5, 1, 1.5, 2, 2.5]}, mode="ecdf", highlight="Ours")
        plt.close(fig)


def test_v03_composite_static_missing_csv_fails(tmp_path: Path):
    spec = tmp_path / "figures.yaml"
    spec.write_text(yaml.safe_dump({"figures": [{
        "id": "Comp", "claim": "c", "evidence_type": "comparison", "chart_type": "composite",
        "builder": "builtin:composite", "data_mode": "none", "caption": "cap",
        "params": {"panels": [{"label": "(a)", "builder": "builtin:bar_grouped", "data": "missing.csv"}]},
    }]}), encoding="utf-8")
    checks = check_spec_static(spec)
    assert any(c.rule == "spec.data" and c.status == "FAIL" for c in checks)
    with pytest.raises(SpecError, match="missing file"):
        build_from_spec(spec, tmp_path / "out")


def test_v03_text_overlap_detector():
    with use_style(theme="journal"):
        fig, ax = new_figure(100, 60)
        ax.text(0.5, 0.5, "OVERLAPPING_A", transform=ax.transAxes, ha="center", va="center")
        ax.text(0.5, 0.5, "OVERLAPPING_B", transform=ax.transAxes, ha="center", va="center")
        ovs = check_text_overlaps(fig)
        assert ovs, "expected overlap detection on identical coordinates"
        plt.close(fig)


def test_v03_showcase_end_to_end_and_qa_report(tmp_path: Path):
    repo_root = Path(__file__).resolve().parent.parent
    showcase_spec = repo_root / "examples" / "paper-showcase" / "figures.yaml"
    if not showcase_spec.is_file():
        pytest.skip("examples/paper-showcase not present in sdist")

    out = tmp_path / "showcase_out"
    rc = cli_main(["build", "--spec", str(showcase_spec), "--out", str(out), "--venue", "nature", "--svg", "--strict-glyphs"])
    assert rc == 0
    assert (out / "Fig3_Summary_2x2.pdf").is_file()
    assert (out / "Fig1_Ablation.png").is_file()

    gray = check_grayscale_contrast(out / "Fig1_Ablation.png")
    assert gray.status == "PASS"

    report = out / "qa_report.md"
    checks, summary = audit_directory(out)
    assert not any(c.status == "FAIL" for c in checks)
    write_qa_report(report, out, checks, summary)
    txt = report.read_text(encoding="utf-8")
    assert "Fig1_Ablation.pdf" in txt and "Fig3_Summary_2x2.pdf" in txt
