"""Read-only SQLAlchemy repository for the private 'smartpc' catalog schema.

Design guarantees:
- Zero N+1 queries (uses GROUP BY aggregates, joinedload, selectinload, and batch lookups).
- Zero dynamic SQL identifier interpolation: sorting and filtering use static whitelists
  and strictly bound SQLAlchemy parameters.
- Stable pagination via explicit deterministic tie-breaker (Producto.id.asc()).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import String, and_, asc, cast, desc, exists, func, or_, select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.functional.technical_dictionary import is_private_attribute_code, is_public_filter_code
from app.models.catalog import (
    AtributoTecnico,
    Categoria,
    Marca,
    Producto,
    ValorAtributoProducto,
)
from app.schemas.catalog import CatalogSortOption


@dataclass(frozen=True, slots=True)
class ProductSearchFilters:
    """Validated query parameters passed from CatalogService to CatalogRepository."""

    query_text: str | None = None
    category_ids: tuple[UUID, ...] | None = None
    brand_ids: tuple[UUID, ...] | None = None
    min_price: Decimal | None = None
    max_price: Decimal | None = None
    text_attr_filters: tuple[tuple[str, str], ...] = ()
    bool_attr_filters: tuple[tuple[str, bool], ...] = ()
    min_attr_filters: tuple[tuple[str, Decimal], ...] = ()
    max_attr_filters: tuple[tuple[str, Decimal], ...] = ()
    sort: CatalogSortOption = "name_asc"
    seed: int = 0
    page: int = 1
    page_size: int = 20


# Static whitelist of sort orders — NEVER built from raw user strings.
_SORT_CLAUSES: dict[CatalogSortOption, tuple[Any, ...]] = {
    "name_asc": (asc(func.lower(Producto.nombre)), asc(Producto.id)),
    "name_desc": (desc(func.lower(Producto.nombre)), asc(Producto.id)),
    "price_asc": (asc(Producto.precio_base), asc(func.lower(Producto.nombre)), asc(Producto.id)),
    "price_desc": (desc(Producto.precio_base), asc(func.lower(Producto.nombre)), asc(Producto.id)),
    "newest": (desc(Producto.created_at), asc(Producto.id)),
}


class CatalogRepository:
    """Encapsulates read-only SQL queries against smartpc.* tables."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def list_categories_with_counts(self) -> list[tuple[Categoria, int]]:
        """Return all categories ordered stably with active product counts in one query."""
        stmt = (
            select(Categoria, func.count(Producto.id).label("active_count"))
            .outerjoin(
                Producto,
                and_(Producto.categoria_id == Categoria.id, Producto.activo.is_(True)),
            )
            .group_by(Categoria.id)
            .order_by(asc(Categoria.posicion), asc(func.lower(Categoria.nombre)), asc(Categoria.id))
        )
        rows = self._session.execute(stmt).all()
        return [(row[0], int(row[1])) for row in rows]

    def find_category_by_identifier(self, identifier: str) -> Categoria | None:
        """Find a category by UUID string or exact slug."""
        parsed_uuid = _try_parse_uuid(identifier)
        if parsed_uuid is not None:
            stmt = select(Categoria).where(Categoria.id == parsed_uuid)
        else:
            stmt = select(Categoria).where(func.lower(Categoria.slug) == identifier.strip().lower())
        return self._session.execute(stmt).scalar_one_or_none()

    def list_brands_with_counts(
        self,
        *,
        category_ids: Sequence[UUID] | None = None,
    ) -> list[tuple[Marca, int]]:
        """Return brands ordered stably with active product counts in one grouped query."""
        join_conditions: list[Any] = [
            Producto.marca_id == Marca.id,
            Producto.activo.is_(True),
        ]
        if category_ids is not None:
            if not category_ids:
                return []
            join_conditions.append(Producto.categoria_id.in_(category_ids))

        if category_ids is not None:
            stmt = (
                select(Marca, func.count(Producto.id).label("active_count"))
                .join(Producto, and_(*join_conditions))
                .group_by(Marca.id)
                .order_by(asc(func.lower(Marca.nombre)), asc(Marca.id))
            )
        else:
            stmt = (
                select(Marca, func.count(Producto.id).label("active_count"))
                .outerjoin(Producto, and_(*join_conditions))
                .group_by(Marca.id)
                .order_by(asc(func.lower(Marca.nombre)), asc(Marca.id))
            )
        rows = self._session.execute(stmt).all()
        return [(row[0], int(row[1])) for row in rows]

    def find_brand_by_identifier(self, identifier: str) -> Marca | None:
        """Find a brand by UUID string or exact slug."""
        parsed_uuid = _try_parse_uuid(identifier)
        if parsed_uuid is not None:
            stmt = select(Marca).where(Marca.id == parsed_uuid)
        else:
            stmt = select(Marca).where(func.lower(Marca.slug) == identifier.strip().lower())
        return self._session.execute(stmt).scalar_one_or_none()

    def list_public_filter_rows(
        self,
        *,
        category_ids: Sequence[UUID] | None = None,
    ) -> list[tuple[AtributoTecnico, str | None, Decimal | None, bool | None]]:
        """Batch-fetch distinct active EAV values for public filterable facets."""
        stmt = (
            select(
                AtributoTecnico,
                ValorAtributoProducto.valor_texto,
                ValorAtributoProducto.valor_numero,
                ValorAtributoProducto.valor_booleano,
            )
            .join(
                ValorAtributoProducto,
                ValorAtributoProducto.atributo_id == AtributoTecnico.id,
            )
            .join(Producto, Producto.id == ValorAtributoProducto.producto_id)
            .where(Producto.activo.is_(True))
        )
        if category_ids is not None:
            if not category_ids:
                return []
            stmt = stmt.where(Producto.categoria_id.in_(category_ids))

        rows = self._session.execute(stmt).all()
        return [
            (row[0], row[1], row[2], row[3]) for row in rows if is_public_filter_code(row[0].codigo)
        ]

    def list_products(
        self,
        filters: ProductSearchFilters,
    ) -> tuple[list[Producto], int, set[UUID]]:
        """Return paginated active products, total count, and IDs having public EAV attributes."""
        predicates = self._build_product_predicates(filters)
        if predicates is None:
            return [], 0, set()

        count_stmt = select(func.count(Producto.id)).where(*predicates)
        total = int(self._session.execute(count_stmt).scalar_one())
        if total == 0:
            return [], 0, set()

        offset = (filters.page - 1) * filters.page_size
        order_clauses = (
            (func.md5(cast(Producto.id, String) + str(filters.seed)).asc(), Producto.id.asc())
            if filters.sort == "random"
            else _SORT_CLAUSES[filters.sort]
        )

        items_stmt = (
            select(Producto)
            .options(
                joinedload(Producto.categoria),
                joinedload(Producto.marca),
                selectinload(Producto.imagenes),
            )
            .where(*predicates)
            .order_by(*order_clauses)
            .offset(offset)
            .limit(filters.page_size)
        )
        products = list(self._session.execute(items_stmt).scalars().unique().all())
        if not products:
            return [], total, set()

        page_product_ids = [p.id for p in products]
        products_with_public_sheet = self._batch_product_ids_with_public_eav(page_product_ids)
        return products, total, products_with_public_sheet

    def get_active_product_detail(self, identifier: str) -> Producto | None:
        """Fetch an active product by UUID or slug with gallery and EAV in batch loads."""
        parsed_uuid = _try_parse_uuid(identifier)
        if parsed_uuid is not None:
            id_clause = Producto.id == parsed_uuid
        else:
            id_clause = func.lower(Producto.slug) == identifier.strip().lower()

        stmt = (
            select(Producto)
            .options(
                joinedload(Producto.categoria),
                joinedload(Producto.marca),
                joinedload(Producto.tipo),
                selectinload(Producto.imagenes),
                selectinload(Producto.valores_atributo).joinedload(ValorAtributoProducto.atributo),
            )
            .where(Producto.activo.is_(True), id_clause)
        )
        return self._session.execute(stmt).scalars().unique().one_or_none()

    def _batch_product_ids_with_public_eav(self, product_ids: Sequence[UUID]) -> set[UUID]:
        """Batch-determine which products in a page have at least one public EAV attribute."""
        stmt = (
            select(ValorAtributoProducto.producto_id, AtributoTecnico.codigo)
            .join(AtributoTecnico, AtributoTecnico.id == ValorAtributoProducto.atributo_id)
            .where(ValorAtributoProducto.producto_id.in_(product_ids))
        )
        rows = self._session.execute(stmt).all()
        return {row[0] for row in rows if not is_private_attribute_code(row[1])}

    def _build_product_predicates(self, filters: ProductSearchFilters) -> list[Any] | None:
        predicates: list[Any] = [Producto.activo.is_(True)]

        if filters.category_ids is not None:
            if not filters.category_ids:
                return None
            predicates.append(Producto.categoria_id.in_(filters.category_ids))

        if filters.brand_ids is not None:
            if not filters.brand_ids:
                return None
            predicates.append(Producto.marca_id.in_(filters.brand_ids))

        if filters.min_price is not None:
            predicates.append(Producto.precio_base >= filters.min_price)

        if filters.max_price is not None:
            predicates.append(Producto.precio_base <= filters.max_price)

        if filters.query_text:
            pattern = f"%{filters.query_text}%"
            brand_match = exists(
                select(1).where(
                    Marca.id == Producto.marca_id,
                    Marca.nombre.ilike(pattern),
                )
            )
            predicates.append(
                or_(
                    Producto.nombre.ilike(pattern),
                    Producto.sku.ilike(pattern),
                    Producto.descripcion.ilike(pattern),
                    brand_match,
                )
            )

        for code, expected_text in filters.text_attr_filters:
            predicates.append(
                exists(
                    select(1)
                    .select_from(ValorAtributoProducto)
                    .join(AtributoTecnico, AtributoTecnico.id == ValorAtributoProducto.atributo_id)
                    .where(
                        ValorAtributoProducto.producto_id == Producto.id,
                        AtributoTecnico.codigo == code,
                        func.lower(ValorAtributoProducto.valor_texto) == expected_text.lower(),
                    )
                )
            )

        for code, expected_bool in filters.bool_attr_filters:
            predicates.append(
                exists(
                    select(1)
                    .select_from(ValorAtributoProducto)
                    .join(AtributoTecnico, AtributoTecnico.id == ValorAtributoProducto.atributo_id)
                    .where(
                        ValorAtributoProducto.producto_id == Producto.id,
                        AtributoTecnico.codigo == code,
                        ValorAtributoProducto.valor_booleano.is_(expected_bool),
                    )
                )
            )

        for code, min_val in filters.min_attr_filters:
            predicates.append(
                exists(
                    select(1)
                    .select_from(ValorAtributoProducto)
                    .join(AtributoTecnico, AtributoTecnico.id == ValorAtributoProducto.atributo_id)
                    .where(
                        ValorAtributoProducto.producto_id == Producto.id,
                        AtributoTecnico.codigo == code,
                        ValorAtributoProducto.valor_numero >= min_val,
                    )
                )
            )

        for code, max_val in filters.max_attr_filters:
            predicates.append(
                exists(
                    select(1)
                    .select_from(ValorAtributoProducto)
                    .join(AtributoTecnico, AtributoTecnico.id == ValorAtributoProducto.atributo_id)
                    .where(
                        ValorAtributoProducto.producto_id == Producto.id,
                        AtributoTecnico.codigo == code,
                        ValorAtributoProducto.valor_numero <= max_val,
                    )
                )
            )

        return predicates


def _try_parse_uuid(raw: str) -> UUID | None:
    try:
        return UUID(raw.strip())
    except ValueError:
        return None
