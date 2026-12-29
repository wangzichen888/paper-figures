"""paper-figures: manifest-driven academic figure builder and QA checker."""
from __future__ import annotations

__version__ = "0.3.0"

from .checks import Check, exit_code_for, worst_status

__all__ = ["__version__", "Check", "exit_code_for", "worst_status"]
