"""Shared pytest fixtures for paper-figures regression tests."""
from __future__ import annotations

import os
from pathlib import Path
import matplotlib

matplotlib.use("Agg")
import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture
def repo_root() -> Path:
    return REPO_ROOT


@pytest.fixture
def demo_spec(repo_root: Path) -> Path:
    return repo_root / "skills" / "paper-figures" / "assets" / "demo" / "figures.yaml"


def boxes_overlap(box_a, box_b) -> bool:
    """Return True if two Matplotlib display Bbox rectangles intersect strictly."""
    return not (
        box_a.x1 <= box_b.x0
        or box_b.x1 <= box_a.x0
        or box_a.y1 <= box_b.y0
        or box_b.y1 <= box_a.y0
    )
