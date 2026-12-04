"""Public Pydantic v2 DTOs for the stateless SmartPC configurator evaluation API (Phase 4B).

Strictly forbids extra client-supplied pricing/compatibility fields, enforces exact
Decimal arithmetic in PEN, and excludes private/internal catalog notes or metadata.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_serializer, field_validator

from app.functional.compatibility_contract import EvidenceQuality, LogicalConclusion
from app.functional.component_roles import ComponentRole
from app.functional.provenance import VerificationStatus
from app.schemas.catalog import CatalogSortOption, PaginationMetaDto, ProductListItemDto

MAX_CONFIGURATOR_ITEMS = 16
MAX_RAM_KITS = 4
MAX_STORAGE_UNITS = 8

SINGLE_SLOT_ROLES: frozenset[ComponentRole] = frozenset(
    {
        ComponentRole.CPU,
        ComponentRole.PLACA,
        ComponentRole.GPU,
        ComponentRole.FUENTE,
        ComponentRole.GABINETE,
    }
)


def _format_decimal_two(value: Decimal) -> str:
    return f"{value:.2f}"


def _format_decimal_two_optional(value: Decimal | None) -> str | None:
    if value is None:
        return None
    return f"{value:.2f}"


def _format_decimal_clean_optional(value: Decimal | None) -> str | None:
    if value is None:
        return None
    return format(value.normalize(), "f")


class ConfiguratorItemRequest(BaseModel):
    """Single selected PC component in an evaluation request."""

    model_config = ConfigDict(extra="forbid")

    product_id: UUID
    role: ComponentRole
    quantity: int = Field(default=1, ge=1, le=MAX_STORAGE_UNITS)


class ConfiguratorEvaluateRequest(BaseModel):
    """Stateless evaluation payload under POST /api/v1/configurator/evaluate."""

    model_config = ConfigDict(extra="forbid")

    items: list[ConfiguratorItemRequest] = Field(
        default_factory=list,
        max_length=MAX_CONFIGURATOR_ITEMS,
    )
    budget_pen: Decimal | None = Field(
        default=None,
        gt=Decimal("0"),
        le=Decimal("999999.99"),
        decimal_places=2,
    )

    @field_validator("budget_pen")
    @classmethod
    def _reject_non_finite_budget(cls, value: Decimal | None) -> Decimal | None:
        if value is not None and not value.is_finite():
            raise ValueError("budget_pen must be a finite decimal amount.")
        return value


class RamKitMetadataDto(BaseModel):
    """Explicit kit metadata for RAM products so kits are never double-multiplied."""

    modules_per_kit: int | None = None
    kit_capacity_gb: Decimal | None = None
    total_modules: int | None = None
    total_capacity_gb: Decimal | None = None
    limitation_note: str | None = None

    @field_serializer("kit_capacity_gb", "total_capacity_gb")
    def _serialize_gb(self, value: Decimal | None) -> str | None:
        return _format_decimal_clean_optional(value)


class ConfiguratorSelectedItemDto(BaseModel):
    """Server-resolved component entry with authoritative PEN pricing."""

    product_id: UUID
    role: ComponentRole
    quantity: int = Field(ge=1)
    sku: str
    nombre: str
    slug: str
    marca_nombre: str | None = None
    imagen_principal_url: str | None = None
    imagen_origen_url: str | None = None
    unit_price_pen: Decimal
    subtotal_pen: Decimal
    moneda_referencia: str = "PEN"
    review_status: VerificationStatus
    ram_kit_metadata: RamKitMetadataDto | None = None

    @field_serializer("unit_price_pen", "subtotal_pen")
    def _serialize_money(self, value: Decimal) -> str:
        return _format_decimal_two(value)


class ConfiguratorPricingSummaryDto(BaseModel):
    """Exact Decimal PEN pricing summary calculated strictly on the server."""

    currency: Literal["PEN"] = "PEN"
    subtotal_pen: Decimal
    total_pen: Decimal
    total_units: int = Field(ge=0)
    budget_pen: Decimal | None = None
    within_budget: bool | None = None
    budget_delta_pen: Decimal | None = None
    budget_excess_pen: Decimal | None = None

    @field_serializer("subtotal_pen", "total_pen")
    def _serialize_required_money(self, value: Decimal) -> str:
        return _format_decimal_two(value)

    @field_serializer("budget_pen", "budget_delta_pen", "budget_excess_pen")
    def _serialize_optional_money(self, value: Decimal | None) -> str | None:
        return _format_decimal_two_optional(value)


class ConfiguratorRuleEvaluationDto(BaseModel):
    """Explainable per-rule verdict directly mapped from SWI-Prolog."""

    rule_code: str
    status: VerificationStatus
    logical_conclusion: LogicalConclusion
    evidence_quality: EvidenceQuality
    component_ids: list[str]
    roles: list[str]
    explanation: str
    conditions: list[str] = Field(default_factory=list)
    missing_data: list[str] = Field(default_factory=list)


class ConfiguratorPowerSummaryDto(BaseModel):
    known_load_w: Decimal
    total_load_w: Decimal | None
    psu_continuous_w: Decimal | None
    missing_components: list[str]
    missing_roles: list[ComponentRole]

    @field_serializer("known_load_w", "total_load_w", "psu_continuous_w")
    def _serialize_watts(self, value: Decimal | None) -> str | None:
        return _format_decimal_clean_optional(value)


class ConfiguratorEvaluateResponse(BaseModel):
    """Complete explainable evaluation response for POST /api/v1/configurator/evaluate."""

    overall_status: VerificationStatus
    is_complete: bool
    completeness_note: str
    evaluation_scope: str
    engine_mode: str
    present_roles: list[ComponentRole]
    missing_roles: list[ComponentRole]
    omitted_rules: list[str]
    selected_items: list[ConfiguratorSelectedItemDto]
    pricing: ConfiguratorPricingSummaryDto
    rules: list[ConfiguratorRuleEvaluationDto]
    conditions: list[str]
    missing_data: list[str]
    limitations: list[str]
    power_summary: ConfiguratorPowerSummaryDto | None = None


class ConfiguratorCandidatesRequest(ConfiguratorEvaluateRequest):
    role: ComponentRole
    q: str = Field(default="", max_length=120)
    sort: CatalogSortOption = "price_asc"
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=8, ge=1, le=100)


class ConfiguratorCandidateDto(ProductListItemDto):
    compatibility_status: VerificationStatus


class ConfiguratorCandidatesResponse(BaseModel):
    items: list[ConfiguratorCandidateDto]
    pagination: PaginationMetaDto
    sort: CatalogSortOption
    hidden_incompatible_count: int
    moneda_referencia: str = "PEN"
