"""Validation helpers shared by figure recipes."""
from __future__ import annotations

import numpy as np


def as_float(value, name: str, allow_nan: bool = False) -> np.ndarray:
    array = np.asarray(value, dtype=float)
    if array.ndim != 1:
        array = array.ravel()
    if array.size == 0:
        raise ValueError(f"{name} is empty")
    if not allow_nan and not np.all(np.isfinite(array)):
        raise ValueError(f"{name} contains NaN or inf")
    if allow_nan and np.any(np.isinf(array)):
        raise ValueError(f"{name} contains inf")
    return array


def same_length(**arrays) -> int:
    lengths = {name: len(value) for name, value in arrays.items()}
    unique = set(lengths.values())
    if len(unique) > 1:
        raise ValueError(f"length mismatch: {lengths}")
    return unique.pop() if unique else 0


def check_ci(estimate, low, high, require_inside: bool = True) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    est = as_float(estimate, "estimate")
    lo = as_float(low, "low")
    hi = as_float(high, "high")
    same_length(estimate=est, low=lo, high=hi)
    if np.any(lo > hi):
        raise ValueError("low must not exceed high")
    if require_inside and (np.any(est < lo) or np.any(est > hi)):
        raise ValueError("estimate must lie inside [low, high]")
    return est, lo, hi
