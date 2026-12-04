"""Public Pydantic v2 DTOs for Phase 5A budget advisor and NumPy descriptive analytics."""

from __future__ import annotations

from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_serializer, field_validator

from app.analytics.recommendation_stats import SampleStatsStatus
from app.functional.component_roles import ComponentRole
from app.functional.recommendation_contract import RecommendationStopReason
from app.schemas.configurator import (
    ConfiguratorEvaluateResponse,
    ConfiguratorItemRequest,
)

RecommendationOutcome = Literal[
    "PROPUESTAS_ENCONTRADAS",
    "PROPUESTAS_PARCIALES_POR_LIMITE",
    "SIN_PROPUESTAS_EN_DOMINIO_EVALUADO",
    "SIN_PROPUESTAS_POR_LIMITE_BUSQUEDA",
    "CATALOGO_INSUFICIENTE",
]

AllocationRuleStatus = Literal[
    "DENTRO_DE_RANGO",
    "POR_DEBAJO_DEL_MINIMO",
    "POR_ENCIMA_DEL_MAXIMO",
    "SIN_REGLA_CONFIGURADA",
    "ROL_OPCIONAL_OMITIDO",
]


def _fmt_dec2(value: Decimal) -> str:
    return f"{value:.2f}"


def _fmt_dec2_opt(value: Decimal | None) -> str | None:
    if value is None:
        return None
    return f"{value:.2f}"


class AdvisorFamilyDto(BaseModel):
    """Advisory profile family loaded from smartpc.familias_perfil_asesoria."""

    id: UUID
    codigo: str
    nombre: str
    descripcion: str | None = None
    icono: str | None = None
    posicion: int


class AdvisorBudgetRuleDto(BaseModel):
    """Orientative budget split rule loaded from smartpc.reglas_presupuesto_perfil."""

    id: UUID
    tipo_componente_codigo: str
    rol_configurador: ComponentRole | None = None
    porcentaje_min: Decimal | None = None
    porcentaje_max: Decimal | None = None
    obligatorio: bool
    prioridad: int | None = None

    @field_serializer("porcentaje_min", "porcentaje_max")
    def _serialize_pct(self, value: Decimal | None) -> str | None:
        return _fmt_dec2_opt(value)


class AdvisorProfileDto(BaseModel):
    """Advisory profile loaded from smartpc.perfiles_asesoria preserving original BD text."""

    id: UUID
    codigo: str
    nombre: str
    descripcion: str | None = None
    familia: AdvisorFamilyDto | None = None
    prioridad_cpu: int
    prioridad_gpu: int
    ram_minima_gb: int
    requiere_gpu_dedicada: bool
    presupuesto_sugerido_min: Decimal | None = None
    presupuesto_sugerido_max: Decimal | None = None
    reglas_presupuesto: list[AdvisorBudgetRuleDto]
    missing_budget_rule_roles: list[ComponentRole]
    rules_scope_note: str

    @field_serializer("presupuesto_sugerido_min", "presupuesto_sugerido_max")
    def _serialize_suggested(self, value: Decimal | None) -> str | None:
        return _fmt_dec2_opt(value)


class AdvisorProfilesResponse(BaseModel):
    """Response envelope for GET /api/v1/advisor/profiles."""

    total: int = Field(ge=0)
    families: list[AdvisorFamilyDto]
    profiles: list[AdvisorProfileDto]


class AdvisorRecommendRequest(BaseModel):
    """Stateless budget recommendation request under POST /api/v1/advisor/recommend."""

    model_config = ConfigDict(extra="forbid")

    profile_id: UUID
    budget_pen: Decimal = Field(
        gt=Decimal("0"),
        le=Decimal("999999.99"),
        decimal_places=2,
    )
    max_alternatives: int = Field(default=3, ge=1, le=3)

    @field_validator("budget_pen")
    @classmethod
    def _reject_non_finite_budget(cls, value: Decimal) -> Decimal:
        if not value.is_finite():
            raise ValueError("budget_pen must be a finite decimal amount.")
        return value


class ProfileComplianceDto(BaseModel):
    """Explicit verification of every hard requirement for a recommended build."""

    ram_minima_gb_required: int
    ram_total_gb_known: Decimal | None = None
    ram_compliant: bool
    gpu_required: bool
    gpu_included: bool
    video_output_satisfied: bool
    storage_included: bool
    all_mandatory_roles_present: bool
    cooler_included_on_cpu: bool | None = None
    cooler_cost_note: str | None = None

    @field_serializer("ram_total_gb_known")
    def _serialize_ram_gb(self, value: Decimal | None) -> str | None:
        if value is None:
            return None
        return format(value.normalize(), "f")


class RoleBudgetAllocationDto(BaseModel):
    """Exact Decimal allocation and orientative rule deviation per PC role."""

    role: ComponentRole
    included: bool
    subtotal_pen: Decimal
    share_of_total_pct: Decimal
    share_of_budget_pct: Decimal
    rule_min_pct: Decimal | None = None
    rule_max_pct: Decimal | None = None
    rule_obligatorio: bool | None = None
    rule_prioridad: int | None = None
    allocation_status: AllocationRuleStatus
    deviation_pct: Decimal | None = None
    note: str

    @field_serializer("subtotal_pen", "share_of_total_pct", "share_of_budget_pct")
    def _serialize_req(self, value: Decimal) -> str:
        return _fmt_dec2(value)

    @field_serializer("rule_min_pct", "rule_max_pct", "deviation_pct")
    def _serialize_opt(self, value: Decimal | None) -> str | None:
        return _fmt_dec2_opt(value)


class SearchCoverageDto(BaseModel):
    """Honest search bounds, truncation flags, and coverage telemetry."""

    engine_mode: str
    original_candidates_by_role: dict[str, int]
    considered_candidates_by_role: dict[str, int]
    candidates_truncated: bool
    nodes_explored: int = Field(ge=0)
    max_nodes: int = Field(ge=1)
    valid_combinations_found: int = Field(ge=0)
    search_truncated: bool
    stop_reason: RecommendationStopReason
    elapsed_ms: int = Field(ge=0)
    timeout_seconds: float
    search_scope_note: str


class SampleDescriptiveStatsDto(BaseModel):
    """Finite NumPy descriptive statistics for a clearly identified sample/population."""

    population_scope: str
    unit: str
    status: SampleStatsStatus
    total_count: int = Field(ge=0)
    valid_count: int = Field(ge=0)
    missing_count: int = Field(ge=0)
    minimum: float | None = None
    maximum: float | None = None
    mean: float | None = None
    median: float | None = None
    std_dev: float | None = None
    p25: float | None = None
    p75: float | None = None
    note: str


class RolePriceStatsDto(BaseModel):
    """Catalog-wide descriptive price stats for a single PC component role."""

    role: ComponentRole
    stats: SampleDescriptiveStatsDto


class AdvisorAnalyticsDto(BaseModel):
    """Descriptive NumPy statistics separating complete active catalog from returned proposals."""

    catalog_price_stats_by_role: list[RolePriceStatsDto]
    proposals_price_stats: SampleDescriptiveStatsDto
    limitations: list[str]


class AdvisorProposalDto(BaseModel):
    """Single explainable recommendation alternative re-verified by ConfiguratorService + Prolog."""

    rank: int = Field(ge=1)
    proposal_label: str
    selection_items: list[ConfiguratorItemRequest]
    evaluation: ConfiguratorEvaluateResponse
    profile_compliance: ProfileComplianceDto
    budget_allocations: list[RoleBudgetAllocationDto]
    selection_reasons: list[str]


class AdvisorRecommendResponse(BaseModel):
    """Complete stateless response for POST /api/v1/advisor/recommend."""

    outcome: RecommendationOutcome
    outcome_message: str
    profile: AdvisorProfileDto
    budget_pen: Decimal
    currency: Literal["PEN"] = "PEN"
    ranking_criteria: list[str]
    coverage: SearchCoverageDto
    proposals: list[AdvisorProposalDto]
    analytics: AdvisorAnalyticsDto

    @field_serializer("budget_pen")
    def _serialize_budget(self, value: Decimal) -> str:
        return _fmt_dec2(value)
