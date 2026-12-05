"""Stateless configurator evaluation service bridging PostgreSQL catalog and SWI-Prolog.

Responsibilities:
- Enforce per-role cardinality, duplicate product checks, active PC-component validation,
  and exact server-side role verification.
- Calculate exact Decimal PEN pricing and optional budget delta strictly on the server.
- Normalize EAV attributes with Phase 4A pure contracts and delegate ALL compatibility
  inference to PrologEngine (never duplicating Prolog rules in Python).
- Preserve POR_VERIFICAR provenance and strip all private notes/metadata.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any
from uuid import UUID

from fastapi import status

from app.core.exceptions import AppError
from app.functional.compatibility_contract import (
    ChipsetMatrixEntry,
    CompatibilityEvaluationResult,
    NormalizedComponent,
    build_normalized_component_from_eav,
)
from app.functional.component_roles import ComponentRole, classify_category
from app.functional.provenance import VerificationStatus
from app.logic.engine import (
    PrologEngine,
    PrologEvaluationError,
    PrologPayloadTooLargeError,
    PrologTimeoutError,
)
from app.models.catalog import Producto
from app.repositories.configurator_repository import (
    CatalogEvaluationSnapshot,
    ConfiguratorRepository,
)
from app.schemas.configurator import (
    MAX_RAM_KITS,
    MAX_STORAGE_UNITS,
    SINGLE_SLOT_ROLES,
    ConfiguratorEvaluateRequest,
    ConfiguratorEvaluateResponse,
    ConfiguratorItemRequest,
    ConfiguratorPowerSummaryDto,
    ConfiguratorPricingSummaryDto,
    ConfiguratorRuleEvaluationDto,
    ConfiguratorSelectedItemDto,
    RamKitMetadataDto,
)

_COMMERCIAL_EVALUATION_SCOPE = (
    "Evaluacion declarativa en SWI-Prolog sobre fichas comerciales del catalogo SmartPC "
    "y matriz generica de chipset; no certifica revision exacta de placa ni BIOS de fabricante."
)
_COMMERCIAL_LIMITATION_NOTICE = (
    "Las fichas tecnicas del lote actual provienen del catalogo comercial y permanecen "
    "en estado POR_VERIFICAR hasta contar con evidencia certificada."
)


class ConfiguratorService:
    """Orchestrates server-side validation, pricing, normalization, and Prolog inference."""

    def __init__(
        self,
        repository: ConfiguratorRepository,
        prolog_engine: PrologEngine | None,
    ) -> None:
        self._repository = repository
        self._prolog_engine = prolog_engine

    def evaluate(
        self,
        request: ConfiguratorEvaluateRequest,
        *,
        timeout_seconds: float | None = None,
        catalog_snapshot: CatalogEvaluationSnapshot | None = None,
    ) -> ConfiguratorEvaluateResponse:
        """Evaluate an empty, partial, or complete PC configuration without persistence."""
        self._validate_request_cardinality(request.items)

        if self._prolog_engine is None:
            raise AppError(
                "El motor lógico de compatibilidad (SWI-Prolog) no está disponible.",
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                code="compatibility_engine_unavailable",
            )

        requested_ids = [item.product_id for item in request.items]
        products_by_id = (
            self._repository.fetch_products_by_ids(requested_ids)
            if catalog_snapshot is None
            else catalog_snapshot.products
        )
        chipset_rows = (
            (self._repository.fetch_chipset_matrix() if requested_ids else [])
            if catalog_snapshot is None
            else catalog_snapshot.chipset_rows
        )

        normalized_components: list[NormalizedComponent] = []
        selected_dtos: list[ConfiguratorSelectedItemDto] = []
        limitations: list[str] = []

        subtotal_pen = Decimal("0.00")
        total_units = 0

        for item in request.items:
            product = products_by_id.get(item.product_id)
            normalized = self._normalize_item(item, product)
            assert product is not None
            classification_role = normalized.role
            normalized_components.append(normalized)

            ram_kit_meta: RamKitMetadataDto | None = None
            if classification_role == ComponentRole.RAM:
                ram_kit_meta = _build_ram_kit_metadata(normalized, item.quantity)
                if ram_kit_meta.limitation_note:
                    limitations.append(ram_kit_meta.limitation_note)

            unit_price = Decimal(product.precio_base).quantize(Decimal("0.01"))
            line_subtotal = (unit_price * item.quantity).quantize(Decimal("0.01"))
            subtotal_pen = (subtotal_pen + line_subtotal).quantize(Decimal("0.01"))
            total_units += item.quantity

            primary_image = product.imagenes[0] if product.imagenes else None
            selected_dtos.append(
                ConfiguratorSelectedItemDto(
                    product_id=product.id,
                    role=classification_role,
                    quantity=item.quantity,
                    sku=product.sku,
                    nombre=product.nombre,
                    slug=product.slug,
                    marca_nombre=product.marca.nombre if product.marca else None,
                    imagen_principal_url=primary_image.url if primary_image else None,
                    imagen_origen_url=primary_image.origen_url if primary_image else None,
                    unit_price_pen=unit_price,
                    subtotal_pen=line_subtotal,
                    moneda_referencia=(product.moneda_referencia or "PEN").strip(),
                    review_status=normalized.review_status,
                    ram_kit_metadata=ram_kit_meta,
                )
            )

        chipset_matrix = [
            ChipsetMatrixEntry(
                socket=row.socket,
                generacion=row.generacion,
                chipset=row.chipset,
                requiere_actualizacion=bool(row.requiere_actualizacion),
            )
            for row in chipset_rows
        ]

        prolog_result = self._run_prolog_evaluation(
            normalized_components,
            chipset_matrix,
            timeout_seconds=timeout_seconds,
        )

        if any(
            comp.review_status != VerificationStatus.VERIFICADA for comp in normalized_components
        ):
            limitations.append(_COMMERCIAL_LIMITATION_NOTICE)

        pricing = _build_pricing_summary(
            subtotal_pen=subtotal_pen,
            total_units=total_units,
            budget_pen=request.budget_pen,
        )

        present_roles = [ComponentRole(role) for role in prolog_result.present_roles]
        missing_roles = [ComponentRole(role) for role in prolog_result.missing_roles]
        completeness_note = _build_completeness_note(
            is_complete=prolog_result.is_complete,
            missing_roles=missing_roles,
            selected_count=len(selected_dtos),
        )

        return ConfiguratorEvaluateResponse(
            overall_status=prolog_result.overall_status,
            is_complete=prolog_result.is_complete,
            completeness_note=completeness_note,
            evaluation_scope=_COMMERCIAL_EVALUATION_SCOPE,
            engine_mode=prolog_result.engine_mode,
            present_roles=present_roles,
            missing_roles=missing_roles,
            omitted_rules=list(prolog_result.omitted_rules),
            selected_items=selected_dtos,
            pricing=pricing,
            rules=[
                ConfiguratorRuleEvaluationDto(
                    rule_code=rule.rule_code,
                    status=rule.status,
                    logical_conclusion=rule.logical_conclusion,
                    evidence_quality=rule.evidence_quality,
                    component_ids=list(rule.component_ids),
                    roles=list(rule.roles),
                    explanation=rule.explanation,
                    conditions=list(rule.conditions),
                    missing_data=list(rule.missing_data),
                )
                for rule in prolog_result.rules
            ],
            conditions=list(prolog_result.conditions),
            missing_data=list(prolog_result.missing_data),
            limitations=list(dict.fromkeys(limitations)),
            power_summary=build_power_summary(normalized_components),
        )

    def candidate_statuses(
        self,
        original_items: list[ConfiguratorItemRequest],
        candidates: list[tuple[UUID, list[ConfiguratorItemRequest]]],
        snapshot: CatalogEvaluationSnapshot,
        *,
        timeout_seconds: float,
    ) -> list[VerificationStatus]:
        self._validate_request_cardinality(original_items)
        if self._prolog_engine is None:
            raise AppError(
                "El motor lógico de compatibilidad (SWI-Prolog) no está disponible.",
                status_code=503,
                code="compatibility_engine_unavailable",
            )

        normalized: dict[tuple[UUID, ComponentRole, int], NormalizedComponent] = {}

        def prepare(item: ConfiguratorItemRequest) -> NormalizedComponent:
            key = (item.product_id, item.role, item.quantity)
            if key not in normalized:
                normalized[key] = self._normalize_item(item, snapshot.products.get(item.product_id))
            return normalized[key]

        for item in original_items:
            prepare(item)
        builds = [
            (candidate_id, [prepare(item) for item in items]) for candidate_id, items in candidates
        ]
        matrix = [
            ChipsetMatrixEntry(
                row.socket, row.generacion, row.chipset, bool(row.requiere_actualizacion)
            )
            for row in snapshot.chipset_rows
        ]
        try:
            return self._prolog_engine.evaluate_candidates(
                builds, matrix, timeout_seconds=timeout_seconds
            )
        except PrologPayloadTooLargeError as exc:
            raise AppError(
                "El filtro excede el tamaño máximo de evaluación.",
                status_code=400,
                code="evaluation_payload_too_large",
            ) from exc
        except PrologTimeoutError as exc:
            raise AppError(
                "No se pudo completar el filtro de compatibilidad. Reintenta.",
                status_code=504,
                code="compatibility_engine_timeout",
            ) from exc
        except PrologEvaluationError as exc:
            raise AppError(
                "El motor lógico no pudo completar el filtro de compatibilidad.",
                status_code=502,
                code="compatibility_engine_error",
            ) from exc

    @staticmethod
    def _normalize_item(
        item: ConfiguratorItemRequest, product: Producto | None
    ) -> NormalizedComponent:
        if product is None:
            raise AppError(
                f"El producto '{item.product_id}' no existe en el catálogo.",
                status_code=status.HTTP_404_NOT_FOUND,
                code="configurator_product_not_found",
            )
        if not product.activo:
            raise AppError(
                f"El producto '{product.nombre}' no está activo para el configurador.",
                status_code=status.HTTP_400_BAD_REQUEST,
                code="product_inactive",
            )

        classification = classify_category(
            product.categoria.slug if product.categoria else None,
            product.categoria.nombre if product.categoria else None,
        )
        if not classification.is_pc_component or classification.role is None:
            raise AppError(
                f"El producto '{product.nombre}' pertenece a una categoría no admitida "
                "en el configurador de PC (periférico u otro).",
                status_code=status.HTTP_400_BAD_REQUEST,
                code="peripheral_not_allowed",
            )

        if classification.role != item.role:
            raise AppError(
                f"El producto '{product.nombre}' corresponde al rol "
                f"'{classification.role.value}', no a '{item.role.value}'.",
                status_code=status.HTTP_400_BAD_REQUEST,
                code="product_role_mismatch",
            )
        return build_normalized_component_from_eav(
            product_id=product.id,
            role=classification.role,
            raw_eav_rows=_extract_raw_eav_rows(product),
            quantity=item.quantity,
            name=product.nombre,
            certified_evidence=False,
        )

    def _validate_request_cardinality(self, items: list[ConfiguratorItemRequest]) -> None:
        seen_product_ids: set[UUID] = set()
        seen_single_roles: set[ComponentRole] = set()
        ram_total_kits = 0
        storage_total_units = 0

        for item in items:
            if item.product_id in seen_product_ids:
                raise AppError(
                    f"El producto '{item.product_id}' está repetido en la selección; "
                    "usa el campo quantity en roles que admiten múltiples unidades.",
                    status_code=status.HTTP_400_BAD_REQUEST,
                    code="duplicate_product_id",
                )
            seen_product_ids.add(item.product_id)

            if item.role in SINGLE_SLOT_ROLES:
                if item.role in seen_single_roles:
                    raise AppError(
                        f"El rol '{item.role.value}' admite como máximo 1 componente.",
                        status_code=status.HTTP_400_BAD_REQUEST,
                        code="role_cardinality_exceeded",
                    )
                if item.quantity != 1:
                    raise AppError(
                        f"El rol '{item.role.value}' solo admite quantity = 1.",
                        status_code=status.HTTP_400_BAD_REQUEST,
                        code="invalid_role_quantity",
                    )
                seen_single_roles.add(item.role)
            elif item.role == ComponentRole.RAM:
                ram_total_kits += item.quantity
                if ram_total_kits > MAX_RAM_KITS:
                    raise AppError(
                        f"El rol 'RAM' admite como máximo {MAX_RAM_KITS} kits en total.",
                        status_code=status.HTTP_400_BAD_REQUEST,
                        code="role_cardinality_exceeded",
                    )
            elif item.role == ComponentRole.ALMACENAMIENTO:
                storage_total_units += item.quantity
                if storage_total_units > MAX_STORAGE_UNITS:
                    raise AppError(
                        f"El rol 'ALMACENAMIENTO' admite como máximo {MAX_STORAGE_UNITS} "
                        "unidades en total.",
                        status_code=status.HTTP_400_BAD_REQUEST,
                        code="role_cardinality_exceeded",
                    )

    def _run_prolog_evaluation(
        self,
        components: list[NormalizedComponent],
        chipset_matrix: list[ChipsetMatrixEntry],
        *,
        timeout_seconds: float | None = None,
    ) -> CompatibilityEvaluationResult:
        assert self._prolog_engine is not None
        try:
            if timeout_seconds is not None:
                return self._prolog_engine.evaluate_compatibility(
                    components,
                    chipset_matrix,
                    timeout_seconds=timeout_seconds,
                )
            return self._prolog_engine.evaluate_compatibility(components, chipset_matrix)
        except PrologPayloadTooLargeError as exc:
            raise AppError(
                "La configuración enviada excede el tamaño máximo permitido para evaluación.",
                status_code=status.HTTP_400_BAD_REQUEST,
                code="evaluation_payload_too_large",
            ) from exc
        except PrologTimeoutError as exc:
            raise AppError(
                "La evaluación de compatibilidad excedió el tiempo máximo permitido.",
                status_code=status.HTTP_504_GATEWAY_TIMEOUT,
                code="compatibility_engine_timeout",
            ) from exc
        except PrologEvaluationError as exc:
            raise AppError(
                "El motor lógico de compatibilidad no pudo completar la evaluación.",
                status_code=status.HTTP_502_BAD_GATEWAY,
                code="compatibility_engine_error",
            ) from exc


def build_power_summary(components: list[NormalizedComponent]) -> ConfiguratorPowerSummaryDto:
    """Present published load fields, without substituting TDP/base or PSU capacity for load."""
    fields = {
        ComponentRole.CPU: "max_w",
        ComponentRole.GPU: "board_w",
        ComponentRole.PLACA: "estimated_w",
        ComponentRole.RAM: "power_w",
        ComponentRole.ALMACENAMIENTO: "power_w",
    }
    known = Decimal(0)
    missing = []
    psu = None
    present = {c.role for c in components}
    required = {
        ComponentRole.CPU,
        ComponentRole.PLACA,
        ComponentRole.RAM,
        ComponentRole.ALMACENAMIENTO,
    }
    cpu = next((c for c in components if c.role == ComponentRole.CPU), None)
    igpu = cpu.attributes.get("igpu") if cpu else None
    if not igpu or igpu.value is not True:
        required.add(ComponentRole.GPU)
    for component in components:
        field = (
            "continuous_w" if component.role == ComponentRole.FUENTE else fields.get(component.role)
        )
        if field is None:
            continue
        datum = component.attributes.get(field)
        value = datum.value if datum else None
        watts = (
            Decimal(str(value))
            if isinstance(value, (int, float, Decimal)) and not isinstance(value, bool)
            else None
        )
        if component.role == ComponentRole.FUENTE:
            psu = watts
        elif watts is None:
            missing.append(component.name or component.role.value)
        else:
            known += watts * component.quantity
    missing_roles = sorted(required - present, key=lambda role: role.value)
    return ConfiguratorPowerSummaryDto(
        known_load_w=known,
        total_load_w=known if not missing and not missing_roles else None,
        psu_continuous_w=psu,
        missing_components=missing,
        missing_roles=missing_roles,
    )


def _extract_raw_eav_rows(product: Producto) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for val in product.valores_atributo:
        if val.atributo is None:
            continue
        rows.append(
            {
                "codigo": val.atributo.codigo,
                "unidad": val.atributo.unidad,
                "valor_texto": val.valor_texto,
                "valor_numero": val.valor_numero,
                "valor_booleano": val.valor_booleano,
            }
        )
    return rows


def _build_ram_kit_metadata(
    normalized: NormalizedComponent,
    quantity: int,
) -> RamKitMetadataDto:
    """Compute exact kit totals without ever double-multiplying kit capacity by modules."""
    cap_datum = normalized.attributes.get("capacity_gb")
    mod_datum = normalized.attributes.get("modules")

    kit_cap = (
        Decimal(str(cap_datum.value))
        if cap_datum is not None and isinstance(cap_datum.value, (Decimal, int, float))
        else None
    )
    modules_per_kit = (
        int(mod_datum.value)
        if mod_datum is not None and isinstance(mod_datum.value, (Decimal, int))
        else None
    )

    total_cap = (kit_cap * quantity) if kit_cap is not None else None
    total_modules = (modules_per_kit * quantity) if modules_per_kit is not None else None

    missing_parts: list[str] = []
    if kit_cap is None:
        missing_parts.append("capacidad total del kit (GB)")
    if modules_per_kit is None:
        missing_parts.append("cantidad de módulos por kit")

    limitation_note: str | None = None
    if missing_parts:
        label = normalized.name or str(normalized.product_id)
        limitation_note = (
            f"La memoria RAM '{label}' no registra {', '.join(missing_parts)} en el catálogo; "
            "no es posible calcular todos los totales del kit."
        )

    return RamKitMetadataDto(
        modules_per_kit=modules_per_kit,
        kit_capacity_gb=kit_cap,
        total_modules=total_modules,
        total_capacity_gb=total_cap,
        limitation_note=limitation_note,
    )


def _build_pricing_summary(
    *,
    subtotal_pen: Decimal,
    total_units: int,
    budget_pen: Decimal | None,
) -> ConfiguratorPricingSummaryDto:
    if budget_pen is None:
        return ConfiguratorPricingSummaryDto(
            subtotal_pen=subtotal_pen,
            total_pen=subtotal_pen,
            total_units=total_units,
        )

    budget_q = budget_pen.quantize(Decimal("0.01"))
    delta = (budget_q - subtotal_pen).quantize(Decimal("0.01"))
    within = subtotal_pen <= budget_q
    excess = (subtotal_pen - budget_q).quantize(Decimal("0.01")) if not within else Decimal("0.00")

    return ConfiguratorPricingSummaryDto(
        subtotal_pen=subtotal_pen,
        total_pen=subtotal_pen,
        total_units=total_units,
        budget_pen=budget_q,
        within_budget=within,
        budget_delta_pen=delta,
        budget_excess_pen=excess,
    )


def _build_completeness_note(
    *,
    is_complete: bool,
    missing_roles: list[ComponentRole],
    selected_count: int,
) -> str:
    if selected_count == 0:
        return (
            "Configuración vacía: faltan los 7 roles del configurador "
            "(CPU, PLACA, RAM, ALMACENAMIENTO, GPU, FUENTE, GABINETE)."
        )
    if is_complete and not missing_roles:
        return "Configuración completa con los 7 roles de PC seleccionados."
    if is_complete and missing_roles == [ComponentRole.GPU]:
        return (
            "Configuración funcionalmente completa sin GPU dedicada porque la CPU seleccionada "
            "declara gráficos integrados (iGPU). El rol GPU permanece ausente."
        )
    missing_text = ", ".join(role.value for role in missing_roles)
    return f"Configuración parcial: faltan roles por seleccionar ({missing_text})."
