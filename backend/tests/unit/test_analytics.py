"""Unit tests for isolated NumPy numerical helpers."""

import numpy as np
import pytest

from app.analytics.stats import compute_descriptive_stats, normalize_matrix_min_max


def test_compute_descriptive_stats_returns_expected_metrics() -> None:
    stats = compute_descriptive_stats([10.0, 20.0, 30.0, 40.0])

    assert stats.count == 4
    assert stats.minimum == pytest.approx(10.0)
    assert stats.maximum == pytest.approx(40.0)
    assert stats.mean == pytest.approx(25.0)
    assert stats.median == pytest.approx(25.0)
    assert stats.std_dev == pytest.approx(float(np.std([10.0, 20.0, 30.0, 40.0])))


def test_compute_descriptive_stats_rejects_empty_and_non_finite_inputs() -> None:
    with pytest.raises(ValueError, match="empty"):
        compute_descriptive_stats([])

    with pytest.raises(ValueError, match="finite"):
        compute_descriptive_stats([1.0, float("nan"), 3.0])


def test_normalize_matrix_min_max_scales_columns_and_handles_constant_columns() -> None:
    matrix = np.array(
        [
            [10.0, 5.0],
            [20.0, 5.0],
            [30.0, 5.0],
        ],
        dtype=np.float64,
    )
    normalized = normalize_matrix_min_max(matrix)

    expected = np.array(
        [
            [0.0, 0.0],
            [0.5, 0.0],
            [1.0, 0.0],
        ],
        dtype=np.float64,
    )
    assert np.allclose(normalized, expected)
