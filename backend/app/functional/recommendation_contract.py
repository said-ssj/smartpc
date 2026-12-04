"""Pure immutable contracts and integer-cent serialization for Phase 5A recommendation search.

Key invariants (ADR 0004):
- All monetary values transported to SWI-Prolog are exact integer cents (PEN * 100).
- All rule percentage bounds transported to SWI-Prolog are exact integer basis points (% * 100).
- Never convert contractual money or budget bounds to float.
- Never mutate caller inputs when slicing or ordering candidate pools.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from typing import Any, Literal
from uuid import UUID

from app.functional.compatibility_contract import (
    ChipsetMatrixEntry,
    NormalizedComponent,
    serialize_evaluation_payload,
)
from app.functional.component_roles import ComponentRole

RecommendationStopReason = Literal[
    "EXHAUSTED",
    "MAX_NODES_REACHED",
    "TIME_LIMIT_REACHED",
    "INSUFFICIENT_CATALOG",
]

DEFAULT_MAX_CANDIDATES_PER_ROLE = 20
DEFAULT_MAX_SEARCH_NODES = 15_000


def decimal_pen_to_cents(amount: Decimal) -> int:
    """Convert an exact Decimal PEN amount to exact integer cents (never via float)."""
    if not amount.is_finite():
        raise ValueError("Monetary amount must be finite.")
    quantized = amount.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return int(quantized * 100)


def percent_to_basis_points(percent: Decimal | None) -> int | None:
    """Convert a percentage (e.g. Decimal('35.00')) to integer basis points (3500)."""
    if percent is None:
        return None
    if not percent.is_finite():
        raise ValueError("Percentage bound must be finite.")
    quantized = percent.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return int(quantized * 100)


@dataclass(frozen=True, slots=True)
class RecommendationProfileRule:
    """Immutable orientative budget-allocation rule read from smartpc.reglas_presupuesto_perfil."""

    role: ComponentRole
    porcentaje_min: Decimal | None
    porcentaje_max: Decimal | None
    obligatorio: bool
    prioridad: int


@dataclass(frozen=True, slots=True)
class RecommendationProfileSpec:
    """Immutable profile specification passed into declarative search."""

    profile_id: UUID
    codigo: str
    nombre: str
    ram_minima_gb: int
    requiere_gpu_dedicada: bool
    prioridad_cpu: int
    prioridad_gpu: int
    rules: tuple[RecommendationProfileRule, ...] = ()


@dataclass(frozen=True, slots=True)
class PricedCandidateComponent:
    """Immutable normalized PC component paired with its authoritative server-side PEN price."""

    component: NormalizedComponent
    price_pen: Decimal

    @property
    def price_cents(self) -> int:
        return decimal_pen_to_cents(self.price_pen)


@dataclass(frozen=True, slots=True)
class PrologProposalItem:
    """Single item selected inside a Prolog recommendation proposal."""

    product_id: UUID
    role: ComponentRole
    quantity: int


@dataclass(frozen=True, slots=True)
class PrologProposalRecord:
    """Single deduplicated build candidate returned by SWI-Prolog search."""

    signature: str
    total_cents: int
    conditional_rule_count: int
    allocation_deviation_penalty_bp: int
    unused_budget_cents: int
    items: tuple[PrologProposalItem, ...]


@dataclass(frozen=True, slots=True)
class PrologRecommendationResult:
    """Structured search outcome returned by SWI-Prolog recommendation engine."""

    proposals: tuple[PrologProposalRecord, ...]
    nodes_explored: int
    valid_combinations_found: int
    search_truncated: bool
    stop_reason: RecommendationStopReason
    engine_mode: str


def cap_candidates_by_role(
    candidates_by_role: Mapping[ComponentRole, Sequence[PricedCandidateComponent]],
    *,
    max_per_role: int = DEFAULT_MAX_CANDIDATES_PER_ROLE,
) -> tuple[
    dict[ComponentRole, tuple[PricedCandidateComponent, ...]],
    dict[str, int],
    dict[str, int],
    bool,
]:
    """Deterministically sort by (price_cents ASC, product_id ASC) and cap each role pool.

    Returns (capped_pools, original_counts, considered_counts, any_truncated) without mutating
    the caller's lists.
    """
    if max_per_role < 1:
        raise ValueError("max_per_role must be >= 1.")

    capped: dict[ComponentRole, tuple[PricedCandidateComponent, ...]] = {}
    original_counts: dict[str, int] = {}
    considered_counts: dict[str, int] = {}
    any_truncated = False

    for role in ComponentRole:
        raw_pool = list(candidates_by_role.get(role, ()))
        original_counts[role.value] = len(raw_pool)
        # Deterministic ordering: cheapest first improves lower-bound pruning & reproducibility
        raw_pool.sort(key=lambda entry: (entry.price_cents, str(entry.component.product_id)))
        if len(raw_pool) > max_per_role:
            any_truncated = True
            selected = tuple(raw_pool[:max_per_role])
        else:
            selected = tuple(raw_pool)
        capped[role] = selected
        considered_counts[role.value] = len(selected)

    return capped, original_counts, considered_counts, any_truncated


def serialize_recommendation_payload(
    *,
    budget_pen: Decimal,
    profile: RecommendationProfileSpec,
    candidates_by_role: Mapping[ComponentRole, Sequence[PricedCandidateComponent]],
    chipset_matrix: Sequence[ChipsetMatrixEntry] = (),
    max_alternatives: int = 3,
    max_nodes: int = DEFAULT_MAX_SEARCH_NODES,
    soft_time_limit_seconds: float = 3.5,
) -> dict[str, Any]:
    """Serialize normalized candidates, exact integer-cent budget, and profile rules for Prolog."""
    budget_cents = decimal_pen_to_cents(budget_pen)
    serialized_candidates: dict[str, list[dict[str, Any]]] = {}

    for role in ComponentRole:
        role_entries = candidates_by_role.get(role, ())
        role_serialized: list[dict[str, Any]] = []
        for entry in role_entries:
            base_payload = serialize_evaluation_payload([entry.component])
            comp_dict = dict(base_payload["components"][0])
            comp_dict["price_cents"] = entry.price_cents
            role_serialized.append(comp_dict)
        serialized_candidates[role.value] = role_serialized

    matrix_payload = serialize_evaluation_payload([], chipset_matrix)["chipset_matrix"]

    serialized_rules = [
        {
            "role": rule.role.value,
            "porcentaje_min_bp": percent_to_basis_points(rule.porcentaje_min),
            "porcentaje_max_bp": percent_to_basis_points(rule.porcentaje_max),
            "obligatorio": bool(rule.obligatorio),
            "prioridad": int(rule.prioridad),
        }
        for rule in profile.rules
    ]

    return {
        "budget_cents": budget_cents,
        "max_alternatives": int(max_alternatives),
        "max_nodes": int(max_nodes),
        "soft_time_limit_seconds": float(soft_time_limit_seconds),
        "profile": {
            "id": str(profile.profile_id),
            "ram_minima_gb": int(profile.ram_minima_gb),
            "requiere_gpu_dedicada": bool(profile.requiere_gpu_dedicada),
            "prioridad_cpu": int(profile.prioridad_cpu),
            "prioridad_gpu": int(profile.prioridad_gpu),
            "rules": serialized_rules,
        },
        "candidates": serialized_candidates,
        "chipset_matrix": matrix_payload,
    }
