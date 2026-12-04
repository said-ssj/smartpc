"""NumPy descriptive statistics over real SmartPC price populations and proposal samples.

Design invariants (ADR 0004):
- Pure, non-mutating computation over explicit numeric sequences (missing/None values excluded
  and counted transparently).
- Explicitly classifies empty, singular (n=1), constant (min==max), and variable samples.
- Guarantees zero NaN or Infinity values ever leave this module.
- Clearly separates full active catalog populations from returned proposal samples.
- Descriptive only: NEVER used for contractual money totals, budget limits, or performance scores.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal
from typing import Literal

import numpy as np

from app.analytics.stats import compute_descriptive_stats

SampleStatsStatus = Literal[
    "OK",
    "MUESTRA_VACIA",
    "MUESTRA_SINGULAR",
    "MUESTRA_CONSTANTE",
]


@dataclass(frozen=True, slots=True)
class SampleDescriptiveSummary:
    """JSON-safe descriptive statistics with explicit population/sample metadata."""

    population_scope: str
    unit: str
    status: SampleStatsStatus
    total_count: int
    valid_count: int
    missing_count: int
    minimum: float | None
    maximum: float | None
    mean: float | None
    median: float | None
    std_dev: float | None
    p25: float | None
    p75: float | None
    note: str


def _safe_round(value: float, digits: int = 2) -> float:
    if not np.isfinite(value):
        raise ValueError(f"Computed non-finite descriptive statistic: {value!r}")
    return round(float(value), digits)


def summarize_numeric_sample(
    values: Sequence[Decimal | float | int | None],
    *,
    population_scope: str,
    unit: str = "PEN",
) -> SampleDescriptiveSummary:
    """Compute finite NumPy descriptive statistics without mutating input or emitting NaN/Inf."""
    total_count = len(values)
    valid_floats: list[float] = []
    missing_count = 0

    for item in values:
        if item is None:
            missing_count += 1
            continue
        if isinstance(item, Decimal):
            if not item.is_finite():
                missing_count += 1
                continue
            valid_floats.append(float(item))
        else:
            fval = float(item)
            if not np.isfinite(fval):
                missing_count += 1
                continue
            valid_floats.append(fval)

    valid_count = len(valid_floats)
    if valid_count == 0:
        return SampleDescriptiveSummary(
            population_scope=population_scope,
            unit=unit,
            status="MUESTRA_VACIA",
            total_count=total_count,
            valid_count=0,
            missing_count=missing_count,
            minimum=None,
            maximum=None,
            mean=None,
            median=None,
            std_dev=None,
            p25=None,
            p75=None,
            note="No existen valores numéricos finitos en esta muestra.",
        )

    arr = np.array(valid_floats, dtype=np.float64, copy=True)
    base = compute_descriptive_stats(arr)
    q25 = float(np.percentile(arr, 25))
    q75 = float(np.percentile(arr, 75))

    if valid_count == 1:
        status: SampleStatsStatus = "MUESTRA_SINGULAR"
        note = "Muestra de un único elemento; la dispersión (desviación estándar) es 0.00."
    elif base.minimum == base.maximum:
        status = "MUESTRA_CONSTANTE"
        note = "Todos los valores válidos de la muestra son idénticos; dispersión igual a 0.00."
    else:
        status = "OK"
        note = (
            f"Estadística descriptiva sobre {valid_count} valor(es) válidos en {unit} "
            "(no mide rendimiento técnico)."
        )

    return SampleDescriptiveSummary(
        population_scope=population_scope,
        unit=unit,
        status=status,
        total_count=total_count,
        valid_count=valid_count,
        missing_count=missing_count,
        minimum=_safe_round(base.minimum),
        maximum=_safe_round(base.maximum),
        mean=_safe_round(base.mean),
        median=_safe_round(base.median),
        std_dev=_safe_round(base.std_dev),
        p25=_safe_round(q25),
        p75=_safe_round(q75),
        note=note,
    )
