"""Public Pydantic v2 DTOs for the SmartPC read-only catalog API (/api/v1/catalog).

All schemas strictly exclude internal notes, power notes, variant notes, private metadata,
internal reference costs, and personal/commerce fields.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_serializer

from app.functional.component_roles import ComponentRole

CatalogSortOption = Literal["name_asc", "name_desc", "price_asc", "price_desc", "newest", "random"]
TechnicalSheetReviewState = Literal["POR_VERIFICAR", "SIN_FICHA"]
TechnicalSheetOrigin = Literal["CATALOGO_COMERCIAL_EAV", "EAV_LEGACY", "MIXTO", "SIN_DATOS"]


def _format_decimal_two(value: Decimal) -> str:
    return f"{value:.2f}"


def _format_decimal_clean(value: Decimal | None) -> str | None:
    if value is None:
        return None
    normalized = value.normalize()
    text = format(normalized, "f")
    return text


class CategorySummaryDto(BaseModel):
    """Public category item with SmartPC role classification and active product count."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    parent_id: UUID | None = None
    nombre: str
    slug: str
    acronimo: str | None = None
    posicion: int
    rol_configurador: ComponentRole | None = None
    es_componente_pc: bool
    familia_tecnica: str | None = None
    productos_activos: int = Field(ge=0)


class CategoryListResponse(BaseModel):
    """Response envelope for GET /api/v1/catalog/categories."""

    total: int = Field(ge=0)
    items: list[CategorySummaryDto]


class BrandSummaryDto(BaseModel):
    """Public brand item with active product count."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    nombre: str
    slug: str
    logo_url: str | None = None
    descripcion: str | None = None
    productos_activos: int = Field(ge=0)


class BrandListResponse(BaseModel):
    """Response envelope for GET /api/v1/catalog/brands."""

    total: int = Field(ge=0)
    items: list[BrandSummaryDto]


class ProductCategoryRefDto(BaseModel):
    """Compact category reference embedded in product list and detail DTOs."""

    id: UUID
    nombre: str
    slug: str
    rol_configurador: ComponentRole | None = None
    es_componente_pc: bool
    familia_tecnica: str | None = None


class ProductBrandRefDto(BaseModel):
    """Compact brand reference embedded in product list and detail DTOs."""

    id: UUID
    nombre: str
    slug: str


class ProductImageDto(BaseModel):
    """Public gallery image DTO preserving URL provenance without claiming binary hosting."""

    id: UUID
    url: str
    texto_alternativo: str | None = None
    posicion: int
    principal: bool
    origen_url: str
    requiere_revision_url: bool
    aviso_url: str | None = None


class ProductListItemDto(BaseModel):
    """Public product card summary for paginated catalog listings."""

    id: UUID
    sku: str
    nombre: str
    slug: str
    precio_base: Decimal
    moneda_referencia: str = "PEN"
    categoria: ProductCategoryRefDto
    marca: ProductBrandRefDto | None = None
    imagen_principal: ProductImageDto | None = None
    tiene_ficha_tecnica: bool
    estado_revision_tecnica: TechnicalSheetReviewState

    @field_serializer("precio_base")
    def _serialize_price(self, value: Decimal) -> str:
        return _format_decimal_two(value)


class PaginationMetaDto(BaseModel):
    """Deterministic pagination metadata."""

    page: int = Field(ge=1)
    page_size: int = Field(ge=1)
    total_items: int = Field(ge=0)
    total_pages: int = Field(ge=0)
    has_next: bool
    has_prev: bool


class ProductListResponse(BaseModel):
    """Paginated response for GET /api/v1/catalog/products."""

    items: list[ProductListItemDto]
    pagination: PaginationMetaDto
    sort: CatalogSortOption
    moneda_referencia: str = "PEN"


class PublicTechnicalAttributeDto(BaseModel):
    """Single public technical attribute row (strictly excluding private/internal notes)."""

    codigo: str
    familia: str | None = None
    clave: str | None = None
    etiqueta: str
    tipo_dato: Literal["TEXTO", "NUMERO", "BOOLEANO"]
    valor_original: str | Decimal | bool
    unidad_original: str | None = None
    valor_normalizado: str | Decimal | bool
    unidad_normalizada: str | None = None
    tipo_metrica_potencia: str | None = None
    origen_dato: str
    notas_conversion: list[str] = Field(default_factory=list)

    @field_serializer("valor_original", "valor_normalizado")
    def _serialize_value(self, value: str | Decimal | bool) -> str | bool:
        if isinstance(value, Decimal):
            return _format_decimal_clean(value) or "0"
        return value


class TechnicalSheetDto(BaseModel):
    """Public technical sheet with explicit review status and provenance notice."""

    estado_revision: TechnicalSheetReviewState
    origen_datos: TechnicalSheetOrigin
    completa: bool
    aviso_procedencia: str
    total_atributos: int = Field(ge=0)
    atributos: list[PublicTechnicalAttributeDto]


class ProductDetailResponse(BaseModel):
    """Full public read-only detail for GET /api/v1/catalog/products/{identifier}."""

    id: UUID
    sku: str
    nombre: str
    slug: str
    descripcion: str | None = None
    precio_base: Decimal
    moneda_referencia: str = "PEN"
    categoria: ProductCategoryRefDto
    marca: ProductBrandRefDto | None = None
    tipo_codigo: str
    galeria: list[ProductImageDto]
    ficha_tecnica: TechnicalSheetDto

    @field_serializer("precio_base")
    def _serialize_price(self, value: Decimal) -> str:
        return _format_decimal_two(value)


class TechnicalFilterFacetDto(BaseModel):
    """Typed public filter facet exposed by GET /api/v1/catalog/filters."""

    codigo: str
    familia: str
    clave: str
    etiqueta: str
    tipo_dato: Literal["TEXTO", "NUMERO", "BOOLEANO"]
    unidad: str | None = None
    valores_texto: list[str] = Field(default_factory=list)
    min_valor: Decimal | None = None
    max_valor: Decimal | None = None
    valores_booleano: list[bool] = Field(default_factory=list)

    @field_serializer("min_valor", "max_valor")
    def _serialize_bounds(self, value: Decimal | None) -> str | None:
        return _format_decimal_clean(value)


class TechnicalFiltersResponse(BaseModel):
    """Response envelope for GET /api/v1/catalog/filters."""

    categoria_slug: str | None = None
    total: int = Field(ge=0)
    facets: list[TechnicalFilterFacetDto]
