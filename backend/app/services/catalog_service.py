"""Application service for the SmartPC read-only public catalog API.

Applies functional normalization, strict private-attribute stripping, Decimal validation,
and honest provenance notices across every public DTO.
"""

from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Sequence
from decimal import Decimal, InvalidOperation
from uuid import UUID

from fastapi import status

from app.core.exceptions import AppError
from app.functional.component_roles import ComponentRole, classify_category
from app.functional.provenance import DataOrigin, ImageUrlOrigin, normalize_eav_row
from app.functional.technical_dictionary import (
    CATALOG_TECH_BY_CODE,
    CATALOG_TECH_STATUS_CODE,
    is_private_attribute_code,
    is_public_filter_code,
)
from app.models.catalog import Categoria, ImagenProducto, Producto
from app.repositories.catalog_repository import CatalogRepository, ProductSearchFilters
from app.schemas.catalog import (
    BrandListResponse,
    BrandSummaryDto,
    CatalogSortOption,
    CategoryListResponse,
    CategorySummaryDto,
    PaginationMetaDto,
    ProductBrandRefDto,
    ProductCategoryRefDto,
    ProductDetailResponse,
    ProductImageDto,
    ProductListItemDto,
    ProductListResponse,
    PublicTechnicalAttributeDto,
    TechnicalFilterFacetDto,
    TechnicalFiltersResponse,
    TechnicalSheetDto,
    TechnicalSheetOrigin,
    TechnicalSheetReviewState,
)

_COMMERCIAL_SHEET_NOTICE = (
    "Ficha comercial pendiente de revisión (POR_VERIFICAR); no certifica compatibilidad "
    "oficial por modelo, revisión de placa ni versión de BIOS."
)
_EMPTY_SHEET_NOTICE = (
    "Este producto aún no cuenta con especificaciones técnicas públicas registradas en el catálogo."
)

_IMAGE_URL_NOTICES: dict[str, str] = {
    ImageUrlOrigin.SUPABASE_ORIGEN_RYA.value: (
        "Imagen referenciada al almacenamiento de origen RYA; puede no estar disponible "
        "si el proyecto origen está pausado."
    ),
    ImageUrlOrigin.UNSPLASH_REQUIERE_REVISION.value: (
        "Imagen externa (Unsplash) pendiente de revisión editorial y licencia."
    ),
    ImageUrlOrigin.GOOGLE_THUMBNAIL_REQUIERE_REVISION.value: (
        "Miniatura externa pendiente de revisión editorial."
    ),
    ImageUrlOrigin.EXTERNA_REQUIERE_REVISION.value: (
        "Imagen externa referenciada por URL; no alojada en SmartPC."
    ),
}


class CatalogService:
    """Orchestrates catalog read use cases over CatalogRepository and functional rules."""

    def __init__(self, repository: CatalogRepository) -> None:
        self._repository = repository

    def list_categories(self) -> CategoryListResponse:
        rows = self._repository.list_categories_with_counts()
        items = [self._to_category_summary(cat, count) for cat, count in rows]
        return CategoryListResponse(total=len(items), items=items)

    def list_brands(self, *, category: str | None = None) -> BrandListResponse:
        category_ids = self._resolve_category_filter_ids(
            category=category,
            role=None,
            only_pc_components=None,
        )
        rows = self._repository.list_brands_with_counts(category_ids=category_ids)
        items = [
            BrandSummaryDto(
                id=brand.id,
                nombre=brand.nombre,
                slug=brand.slug,
                logo_url=brand.logo_url,
                descripcion=brand.descripcion,
                productos_activos=count,
            )
            for brand, count in rows
        ]
        return BrandListResponse(total=len(items), items=items)

    def list_technical_filters(self, *, category: str | None = None) -> TechnicalFiltersResponse:
        resolved_slug: str | None = None
        category_ids: tuple[UUID, ...] | None = None
        if category and category.strip():
            cat = self._repository.find_category_by_identifier(category)
            if cat is None:
                return TechnicalFiltersResponse(
                    categoria_slug=category.strip(),
                    total=0,
                    facets=[],
                )
            resolved_slug = cat.slug
            category_ids = (cat.id,)

        rows = self._repository.list_public_filter_rows(category_ids=category_ids)

        text_values: dict[str, set[str]] = defaultdict(set)
        num_values: dict[str, list[Decimal]] = defaultdict(list)
        bool_values: dict[str, set[bool]] = defaultdict(set)
        seen_codes: set[str] = set()

        for attr, val_text, val_num, val_bool in rows:
            code = attr.codigo.upper()
            if not is_public_filter_code(code) or is_private_attribute_code(code):
                continue
            seen_codes.add(code)
            if val_text is not None and val_text.strip():
                text_values[code].add(val_text.strip())
            elif val_num is not None:
                num_values[code].append(val_num)
            elif val_bool is not None:
                bool_values[code].add(val_bool)

        facets: list[TechnicalFilterFacetDto] = []
        for code in sorted(seen_codes):
            spec = CATALOG_TECH_BY_CODE.get(code)
            if spec is None:
                continue
            if spec.value_type == "TEXTO":
                values = sorted(text_values.get(code, set()), key=str.lower)
                if not values:
                    continue
                facets.append(
                    TechnicalFilterFacetDto(
                        codigo=code,
                        familia=spec.family,
                        clave=spec.key,
                        etiqueta=spec.label,
                        tipo_dato="TEXTO",
                        unidad=spec.unit,
                        valores_texto=values,
                    )
                )
            elif spec.value_type == "NUMERO":
                nums = num_values.get(code, [])
                if not nums:
                    continue
                facets.append(
                    TechnicalFilterFacetDto(
                        codigo=code,
                        familia=spec.family,
                        clave=spec.key,
                        etiqueta=spec.label,
                        tipo_dato="NUMERO",
                        unidad=spec.unit,
                        min_valor=min(nums),
                        max_valor=max(nums),
                    )
                )
            elif spec.value_type == "BOOLEANO":
                bools = sorted(bool_values.get(code, set()), reverse=True)
                if not bools:
                    continue
                facets.append(
                    TechnicalFilterFacetDto(
                        codigo=code,
                        familia=spec.family,
                        clave=spec.key,
                        etiqueta=spec.label,
                        tipo_dato="BOOLEANO",
                        unidad=spec.unit,
                        valores_booleano=bools,
                    )
                )

        facets.sort(key=lambda item: (item.familia, item.etiqueta.lower(), item.codigo))
        return TechnicalFiltersResponse(
            categoria_slug=resolved_slug,
            total=len(facets),
            facets=facets,
        )

    def list_products(
        self,
        *,
        q: str | None = None,
        category: str | None = None,
        brand: str | None = None,
        role: ComponentRole | None = None,
        only_pc_components: bool | None = None,
        min_price: Decimal | None = None,
        max_price: Decimal | None = None,
        attr_text: Sequence[str] | None = None,
        attr_bool: Sequence[str] | None = None,
        attr_min: Sequence[str] | None = None,
        attr_max: Sequence[str] | None = None,
        sort: CatalogSortOption = "name_asc",
        seed: int = 0,
        page: int = 1,
        page_size: int = 20,
    ) -> ProductListResponse:
        self._validate_price_range(min_price, max_price)
        parsed_text = self._parse_text_attr_filters(attr_text or ())
        parsed_bool = self._parse_bool_attr_filters(attr_bool or ())
        parsed_min = self._parse_numeric_attr_filters(attr_min or (), param_name="attr_min")
        parsed_max = self._parse_numeric_attr_filters(attr_max or (), param_name="attr_max")
        self._validate_numeric_attr_ranges(parsed_min, parsed_max)

        category_ids = self._resolve_category_filter_ids(
            category=category,
            role=role,
            only_pc_components=only_pc_components,
        )
        brand_ids = self._resolve_brand_filter_ids(brand)

        filters = ProductSearchFilters(
            query_text=q.strip() if q and q.strip() else None,
            category_ids=category_ids,
            brand_ids=brand_ids,
            min_price=min_price,
            max_price=max_price,
            text_attr_filters=parsed_text,
            bool_attr_filters=parsed_bool,
            min_attr_filters=parsed_min,
            max_attr_filters=parsed_max,
            sort=sort,
            seed=seed,
            page=page,
            page_size=page_size,
        )

        products, total, ids_with_sheet = self._repository.list_products(filters)
        total_pages = math.ceil(total / page_size) if total > 0 else 0

        items = [
            self.to_product_list_item(product, has_sheet=product.id in ids_with_sheet)
            for product in products
        ]
        return ProductListResponse(
            items=items,
            pagination=PaginationMetaDto(
                page=page,
                page_size=page_size,
                total_items=total,
                total_pages=total_pages,
                has_next=page < total_pages,
                has_prev=page > 1 and total_pages > 0,
            ),
            sort=sort,
            moneda_referencia="PEN",
        )

    def get_product_detail(self, identifier: str) -> ProductDetailResponse:
        cleaned = identifier.strip()
        if not cleaned:
            raise AppError(
                "El identificador del producto no puede estar vacío.",
                status_code=status.HTTP_400_BAD_REQUEST,
                code="invalid_product_identifier",
            )

        product = self._repository.get_active_product_detail(cleaned)
        if product is None:
            raise AppError(
                f"No se encontró un producto activo para '{cleaned}'.",
                status_code=status.HTTP_404_NOT_FOUND,
                code="product_not_found",
            )

        gallery = [self._to_image_dto(img) for img in product.imagenes]
        sheet = self._build_public_technical_sheet(product)

        return ProductDetailResponse(
            id=product.id,
            sku=product.sku,
            nombre=product.nombre,
            slug=product.slug,
            descripcion=product.descripcion,
            precio_base=product.precio_base,
            moneda_referencia=product.moneda_referencia.strip(),
            categoria=self._to_category_ref(product.categoria),
            marca=(
                ProductBrandRefDto(
                    id=product.marca.id,
                    nombre=product.marca.nombre,
                    slug=product.marca.slug,
                )
                if product.marca is not None
                else None
            ),
            tipo_codigo=product.tipo.codigo,
            galeria=gallery,
            ficha_tecnica=sheet,
        )

    def _to_category_summary(self, cat: Categoria, active_count: int) -> CategorySummaryDto:
        classified = classify_category(cat.slug, cat.nombre)
        return CategorySummaryDto(
            id=cat.id,
            parent_id=cat.parent_id,
            nombre=cat.nombre,
            slug=cat.slug,
            acronimo=cat.acronimo,
            posicion=cat.posicion,
            rol_configurador=classified.role,
            es_componente_pc=classified.is_pc_component,
            familia_tecnica=classified.technical_family,
            productos_activos=active_count,
        )

    def _to_category_ref(self, cat: Categoria) -> ProductCategoryRefDto:
        classified = classify_category(cat.slug, cat.nombre)
        return ProductCategoryRefDto(
            id=cat.id,
            nombre=cat.nombre,
            slug=cat.slug,
            rol_configurador=classified.role,
            es_componente_pc=classified.is_pc_component,
            familia_tecnica=classified.technical_family,
        )

    def _to_image_dto(self, img: ImagenProducto) -> ProductImageDto:
        notice = _IMAGE_URL_NOTICES.get(img.origen_url)
        return ProductImageDto(
            id=img.id,
            url=img.url,
            texto_alternativo=img.texto_alternativo,
            posicion=img.posicion,
            principal=img.principal,
            origen_url=img.origen_url,
            requiere_revision_url=True,
            aviso_url=notice,
        )

    def to_product_list_item(self, product: Producto, *, has_sheet: bool) -> ProductListItemDto:
        primary_img = self._to_image_dto(product.imagenes[0]) if product.imagenes else None
        review_state: TechnicalSheetReviewState = "POR_VERIFICAR" if has_sheet else "SIN_FICHA"
        return ProductListItemDto(
            id=product.id,
            sku=product.sku,
            nombre=product.nombre,
            slug=product.slug,
            precio_base=product.precio_base,
            moneda_referencia=product.moneda_referencia.strip(),
            categoria=self._to_category_ref(product.categoria),
            marca=(
                ProductBrandRefDto(
                    id=product.marca.id,
                    nombre=product.marca.nombre,
                    slug=product.marca.slug,
                )
                if product.marca is not None
                else None
            ),
            imagen_principal=primary_img,
            tiene_ficha_tecnica=has_sheet,
            estado_revision_tecnica=review_state,
        )

    def _build_public_technical_sheet(self, product: Producto) -> TechnicalSheetDto:
        raw_status: str | None = None
        for row in product.valores_atributo:
            if row.atributo and row.atributo.codigo.upper() == CATALOG_TECH_STATUS_CODE:
                raw_status = row.valor_texto
                break

        public_attrs: list[PublicTechnicalAttributeDto] = []
        origins_seen: set[DataOrigin] = set()

        for row in product.valores_atributo:
            attr = row.atributo
            if attr is None or is_private_attribute_code(attr.codigo):
                continue

            normalized = normalize_eav_row(
                attribute_code=attr.codigo,
                attribute_unit=attr.unidad,
                valor_texto=row.valor_texto,
                valor_numero=row.valor_numero,
                valor_booleano=row.valor_booleano,
                raw_commercial_status=raw_status,
            )
            if normalized.is_internal:
                continue

            spec = CATALOG_TECH_BY_CODE.get(attr.codigo.upper())
            label = spec.label if spec is not None else attr.nombre.removeprefix("Ficha · ").strip()
            origins_seen.add(normalized.data_origin)

            assert normalized.original_value is not None
            assert normalized.normalized_value is not None
            public_attrs.append(
                PublicTechnicalAttributeDto(
                    codigo=attr.codigo,
                    familia=normalized.family,
                    clave=normalized.field_key,
                    etiqueta=label,
                    tipo_dato=attr.tipo_dato,  # type: ignore[arg-type]
                    valor_original=normalized.original_value,
                    unidad_original=normalized.original_unit,
                    valor_normalizado=normalized.normalized_value,
                    unidad_normalizada=normalized.normalized_unit,
                    tipo_metrica_potencia=(
                        normalized.power_metric_kind.value
                        if normalized.power_metric_kind is not None
                        else None
                    ),
                    origen_dato=normalized.data_origin.value,
                    notas_conversion=list(normalized.conversion_notes),
                )
            )

        public_attrs.sort(key=lambda item: (item.etiqueta.lower(), item.codigo))

        if not public_attrs:
            return TechnicalSheetDto(
                estado_revision="SIN_FICHA",
                origen_datos="SIN_DATOS",
                completa=False,
                aviso_procedencia=_EMPTY_SHEET_NOTICE,
                total_atributos=0,
                atributos=[],
            )

        if len(origins_seen) > 1:
            origin_summary: TechnicalSheetOrigin = "MIXTO"
        elif DataOrigin.EAV_LEGACY in origins_seen:
            origin_summary = "EAV_LEGACY"
        else:
            origin_summary = "CATALOGO_COMERCIAL_EAV"

        return TechnicalSheetDto(
            estado_revision="POR_VERIFICAR",
            origen_datos=origin_summary,
            completa=False,
            aviso_procedencia=_COMMERCIAL_SHEET_NOTICE,
            total_atributos=len(public_attrs),
            atributos=public_attrs,
        )

    def _resolve_category_filter_ids(
        self,
        *,
        category: str | None,
        role: ComponentRole | None,
        only_pc_components: bool | None,
    ) -> tuple[UUID, ...] | None:
        selected_ids: set[UUID] | None = None

        if category and category.strip():
            found = self._repository.find_category_by_identifier(category)
            if found is None:
                return ()
            selected_ids = {found.id}

        if role is not None or only_pc_components is not None:
            all_cats = self._repository.list_categories_with_counts()
            matching: set[UUID] = set()
            for cat, _count in all_cats:
                classified = classify_category(cat.slug, cat.nombre)
                if role is not None and classified.role != role:
                    continue
                if only_pc_components is True and not classified.is_pc_component:
                    continue
                if only_pc_components is False and classified.is_pc_component:
                    continue
                matching.add(cat.id)
            selected_ids = matching if selected_ids is None else (selected_ids & matching)

        if selected_ids is None:
            return None
        return tuple(sorted(selected_ids))

    def _resolve_brand_filter_ids(self, brand: str | None) -> tuple[UUID, ...] | None:
        if not brand or not brand.strip():
            return None
        found = self._repository.find_brand_by_identifier(brand)
        if found is None:
            return ()
        return (found.id,)

    def _validate_price_range(
        self,
        min_price: Decimal | None,
        max_price: Decimal | None,
    ) -> None:
        if min_price is not None and min_price < Decimal("0"):
            raise AppError(
                "min_price no puede ser negativo.",
                status_code=status.HTTP_400_BAD_REQUEST,
                code="invalid_price_filter",
            )
        if max_price is not None and max_price < Decimal("0"):
            raise AppError(
                "max_price no puede ser negativo.",
                status_code=status.HTTP_400_BAD_REQUEST,
                code="invalid_price_filter",
            )
        if min_price is not None and max_price is not None and min_price > max_price:
            raise AppError(
                "min_price no puede ser mayor que max_price.",
                status_code=status.HTTP_400_BAD_REQUEST,
                code="invalid_price_range",
            )

    def _parse_text_attr_filters(self, raw_items: Sequence[str]) -> tuple[tuple[str, str], ...]:
        parsed: list[tuple[str, str]] = []
        for raw in raw_items:
            code, val = _split_filter_pair(raw, param_name="attr_text")
            spec = _require_public_filter_spec(code, expected_type="TEXTO")
            if not val:
                raise AppError(
                    f"Filtro attr_text vacío para '{spec.catalog_tech_code}'.",
                    status_code=status.HTTP_400_BAD_REQUEST,
                    code="invalid_attribute_filter",
                )
            parsed.append((spec.catalog_tech_code, val))
        return tuple(parsed)

    def _parse_bool_attr_filters(self, raw_items: Sequence[str]) -> tuple[tuple[str, bool], ...]:
        parsed: list[tuple[str, bool]] = []
        for raw in raw_items:
            code, val = _split_filter_pair(raw, param_name="attr_bool")
            spec = _require_public_filter_spec(code, expected_type="BOOLEANO")
            lowered = val.lower()
            if lowered in {"true", "1", "si", "sí", "yes"}:
                bool_val = True
            elif lowered in {"false", "0", "no"}:
                bool_val = False
            else:
                raise AppError(
                    f"Valor booleano inválido '{val}' para '{spec.catalog_tech_code}'.",
                    status_code=status.HTTP_400_BAD_REQUEST,
                    code="invalid_attribute_filter",
                )
            parsed.append((spec.catalog_tech_code, bool_val))
        return tuple(parsed)

    def _parse_numeric_attr_filters(
        self,
        raw_items: Sequence[str],
        *,
        param_name: str,
    ) -> tuple[tuple[str, Decimal], ...]:
        parsed: list[tuple[str, Decimal]] = []
        for raw in raw_items:
            code, val = _split_filter_pair(raw, param_name=param_name)
            spec = _require_public_filter_spec(code, expected_type="NUMERO")
            try:
                dec = Decimal(val)
            except InvalidOperation as exc:
                raise AppError(
                    f"Valor numérico inválido '{val}' en {param_name} "
                    f"para '{spec.catalog_tech_code}'.",
                    status_code=status.HTTP_400_BAD_REQUEST,
                    code="invalid_attribute_filter",
                ) from exc
            if not dec.is_finite():
                raise AppError(
                    f"Valor numérico no finito en {param_name} para '{spec.catalog_tech_code}'.",
                    status_code=status.HTTP_400_BAD_REQUEST,
                    code="invalid_attribute_filter",
                )
            parsed.append((spec.catalog_tech_code, dec))
        return tuple(parsed)

    def _validate_numeric_attr_ranges(
        self,
        mins: Sequence[tuple[str, Decimal]],
        maxs: Sequence[tuple[str, Decimal]],
    ) -> None:
        min_map: dict[str, Decimal] = {}
        for code, val in mins:
            min_map[code] = max(min_map[code], val) if code in min_map else val
        for code, max_val in maxs:
            if code in min_map and min_map[code] > max_val:
                raise AppError(
                    f"Rango numérico inválido para '{code}': mínimo {min_map[code]} > {max_val}.",
                    status_code=status.HTTP_400_BAD_REQUEST,
                    code="invalid_attribute_range",
                )


def _split_filter_pair(raw: str, *, param_name: str) -> tuple[str, str]:
    if ":" not in raw:
        raise AppError(
            f"Formato inválido en {param_name}='{raw}'. Usa 'CODIGO:VALOR'.",
            status_code=status.HTTP_400_BAD_REQUEST,
            code="invalid_attribute_filter",
        )
    code_part, value_part = raw.split(":", 1)
    code = code_part.strip().upper()
    value = value_part.strip()
    if not code:
        raise AppError(
            f"Código de atributo vacío en {param_name}='{raw}'.",
            status_code=status.HTTP_400_BAD_REQUEST,
            code="invalid_attribute_filter",
        )
    return code, value


def _require_public_filter_spec(code: str, *, expected_type: str):
    if is_private_attribute_code(code) or not is_public_filter_code(code):
        raise AppError(
            f"El atributo '{code}' no está permitido como filtro técnico público.",
            status_code=status.HTTP_400_BAD_REQUEST,
            code="forbidden_attribute_filter",
        )
    spec = CATALOG_TECH_BY_CODE.get(code)
    if spec is None or spec.value_type != expected_type:
        raise AppError(
            f"El atributo '{code}' no corresponde al tipo '{expected_type}'.",
            status_code=status.HTTP_400_BAD_REQUEST,
            code="invalid_attribute_filter_type",
        )
    return spec
