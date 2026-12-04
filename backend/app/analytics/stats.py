"""Baseline NumPy numerical processing primitives for SmartPC analytics.

This module intentionally avoids synthetic catalog or commercial data.
It provides pure, reusable descriptive statistics over isolated numeric arrays
to validate NumPy integration in Phase 1 and support future quantitative
configuration comparisons and budget analysis.
"""

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np
from numpy.typing import ArrayLike


@dataclass(frozen=True, slots=True)
class DescriptiveStats:
    """Immutable container for basic descriptive statistics of a numeric sample."""

    count: int
    minimum: float
    maximum: float
    mean: float
    median: float
    std_dev: float


def compute_descriptive_stats(values: Sequence[float] | ArrayLike) -> DescriptiveStats:
    """Compute vectorized descriptive statistics for a non-empty 1D numeric sequence."""
    array = np.asarray(values, dtype=np.float64)
    if array.ndim != 1:
        raise ValueError("Input must be a 1D numeric sequence.")
    if array.size == 0:
        raise ValueError("Input numeric sequence cannot be empty.")
    if not np.all(np.isfinite(array)):
        raise ValueError("Input numeric sequence must contain only finite values.")

    return DescriptiveStats(
        count=int(array.size),
        minimum=float(np.min(array)),
        maximum=float(np.max(array)),
        mean=float(np.mean(array)),
        median=float(np.median(array)),
        std_dev=float(np.std(array)),
    )


def normalize_matrix_min_max(matrix: ArrayLike) -> np.ndarray:
    """Normalize each column of a 2D numeric matrix to the [0, 1] range.

    Columns with zero range (constant values) are mapped to 0.0 to avoid division by zero.
    """
    arr = np.asarray(matrix, dtype=np.float64)
    if arr.ndim != 2:
        raise ValueError("Input must be a 2D numeric matrix.")
    if arr.size == 0:
        raise ValueError("Input matrix cannot be empty.")

    col_min = np.min(arr, axis=0)
    col_max = np.max(arr, axis=0)
    col_range = col_max - col_min
    safe_range = np.where(col_range == 0.0, 1.0, col_range)
    normalized = np.where(col_range == 0.0, 0.0, (arr - col_min) / safe_range)
    return normalized
