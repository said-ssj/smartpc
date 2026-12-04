"""Public read-only catalog router under /api/v1/catalog."""

from __future__ import annotations

from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db_session
from app.functional.component_roles import ComponentRole
from app.repositories.catalog_repository import CatalogRepository
from app.schemas.catalog import (
    BrandListResponse,
    CatalogSortOption,
    CategoryListResponse,
    ProductDetailResponse,
    ProductListResponse,
    TechnicalFiltersResponse,
)
from app.services.catalog_service import CatalogService

router = APIRouter(prefix="/catalog", tags=["catalog"])


def get_catalog_service(
    session: Annotated[Session, Depends(get_db_session)],
) -> CatalogService:
    """Dependency provider wiring SQLAlchemy Session -> CatalogRepository -> CatalogService."""
    return CatalogService(repository=CatalogRepository(session=session))


@router.get(
    "/categories",
    response_model=CategoryListResponse,
    summary="Listar categorías del catálogo",
    description=(
        "Devuelve las categorías ordenadas de forma estable junto con su rol de configurador "
        "SmartPC (si aplica) y conteo de productos activos."
    ),
)
def list_categories(
    service: Annotated[CatalogService, Depends(get_catalog_service)],
) -> CategoryListResponse:
    return service.list_categories()


@router.get(
    "/brands",
    response_model=BrandListResponse,
    summary="Listar marcas del catálogo",
    description="Devuelve las marcas disponibles, opcionalmente filtradas por categoría.",
)
def list_brands(
    service: Annotated[CatalogService, Depends(get_catalog_service)],
    category: Annotated[
        str | None,
        Query(description="Slug o UUID de categoría para filtrar marcas con productos activos."),
    ] = None,
) -> BrandListResponse:
    return service.list_brands(category=category)


@router.get(
    "/filters",
    response_model=TechnicalFiltersResponse,
    summary="Listar filtros técnicos públicos tipados",
    description=(
        "Devuelve facetas técnicas públicas disponibles (TEXTO, NUMERO, BOOLEANO) "
        "excluyendo notas internas y metadatos privados."
    ),
)
def list_technical_filters(
    service: Annotated[CatalogService, Depends(get_catalog_service)],
    category: Annotated[
        str | None,
        Query(description="Slug o UUID de categoría para acotar las facetas técnicas."),
    ] = None,
) -> TechnicalFiltersResponse:
    return service.list_technical_filters(category=category)


@router.get(
    "/products",
    response_model=ProductListResponse,
    summary="Listar productos activos del catálogo con paginación y filtros",
    description=(
        "Listado paginado y determinista de productos activos en PEN, con búsqueda, "
        "filtros por categoría/marca/rol/precio y filtros técnicos tipados."
    ),
)
def list_products(
    service: Annotated[CatalogService, Depends(get_catalog_service)],
    q: Annotated[
        str | None, Query(max_length=120, description="Búsqueda por nombre, SKU o marca")
    ] = None,
    category: Annotated[str | None, Query(description="Slug o UUID de categoría")] = None,
    brand: Annotated[str | None, Query(description="Slug o UUID de marca")] = None,
    role: Annotated[
        ComponentRole | None, Query(description="Rol canónico de PC en SmartPC")
    ] = None,
    only_pc_components: Annotated[
        bool | None,
        Query(description="true para componentes principales de PC; false para periféricos"),
    ] = None,
    min_price: Annotated[
        Decimal | None, Query(ge=Decimal("0"), description="Precio mínimo (PEN)")
    ] = None,
    max_price: Annotated[
        Decimal | None, Query(ge=Decimal("0"), description="Precio máximo (PEN)")
    ] = None,
    attr_text: Annotated[
        list[str] | None,
        Query(description="Filtro técnico de texto repetible: CODIGO:VALOR"),
    ] = None,
    attr_bool: Annotated[
        list[str] | None,
        Query(description="Filtro técnico booleano repetible: CODIGO:true|false"),
    ] = None,
    attr_min: Annotated[
        list[str] | None,
        Query(description="Filtro técnico numérico mínimo repetible: CODIGO:NUMERO"),
    ] = None,
    attr_max: Annotated[
        list[str] | None,
        Query(description="Filtro técnico numérico máximo repetible: CODIGO:NUMERO"),
    ] = None,
    sort: Annotated[
        CatalogSortOption, Query(description="Orden determinista del catálogo")
    ] = "name_asc",
    page: Annotated[int, Query(ge=1, description="Número de página (1-indexado)")] = 1,
    page_size: Annotated[int, Query(ge=1, le=100, description="Tamaño de página (máx. 100)")] = 20,
    seed: Annotated[int, Query(ge=0, le=2147483647)] = 0,
) -> ProductListResponse:
    return service.list_products(
        q=q,
        category=category,
        brand=brand,
        role=role,
        only_pc_components=only_pc_components,
        min_price=min_price,
        max_price=max_price,
        attr_text=attr_text,
        attr_bool=attr_bool,
        attr_min=attr_min,
        attr_max=attr_max,
        sort=sort,
        seed=seed,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/products/{identifier}",
    response_model=ProductDetailResponse,
    summary="Obtener detalle de un producto activo por ID o slug",
    description=(
        "Devuelve ficha técnica EAV pública (estado POR_VERIFICAR o SIN_FICHA), galería con "
        "procedencia de URLs y excluye notas internas y metadatos privados."
    ),
)
def get_product_detail(
    identifier: str,
    service: Annotated[CatalogService, Depends(get_catalog_service)],
) -> ProductDetailResponse:
    return service.get_product_detail(identifier)
