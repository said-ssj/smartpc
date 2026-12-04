"""Stateless budget advisor service orchestrating PostgreSQL, SWI-Prolog search, and NumPy stats.

Design invariants (ADR 0004):
- All hard compatibility and search constraints are enforced declaratively in SWI-Prolog
  (prolog/rules/recommendation.pl + prolog/rules/compatibility.pl).
- All monetary totals, budget checks, and allocation percentages are exact Decimal in PEN.
- Global wall-clock deadline covers Prolog search (including Janus lock wait) and every
  server-side re-evaluation via ConfiguratorService.
- Descriptive NumPy statistics strictly separate full active catalog population from
  returned proposal samples and never emit NaN/Infinity.
"""

from __future__ import annotations

import time
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from fastapi import status

from app.analytics.recommendation_stats import (
    SampleDescriptiveSummary,
    summarize_numeric_sample,
)
from app.core.exceptions import AppError
from app.functional.compatibility_contract import (
    ALL_PC_ROLES,
    ChipsetMatrixEntry,
    NormalizedComponent,
    build_normalized_component_from_eav,
)
from app.functional.component_roles import ComponentRole, classify_category
from app.functional.provenance import VerificationStatus
from app.functional.recommendation_contract import (
    DEFAULT_MAX_CANDIDATES_PER_ROLE,
    DEFAULT_MAX_SEARCH_NODES,
    PricedCandidateComponent,
    PrologRecommendationResult,
    RecommendationProfileRule,
    RecommendationProfileSpec,
    cap_candidates_by_role,
)
from app.logic.engine import (
    PrologEngine,
    PrologEvaluationError,
    PrologPayloadTooLargeError,
    PrologTimeoutError,
)
from app.models.catalog import (
    FamiliaPerfilAsesoria,
    PerfilAsesoria,
    Producto,
    ReglaPresupuestoPerfil,
)
from app.repositories.advisor_repository import AdvisorRepository
from app.repositories.configurator_repository import CatalogEvaluationSnapshot
from app.schemas.advisor import (
    AdvisorAnalyticsDto,
    AdvisorBudgetRuleDto,
    AdvisorFamilyDto,
    AdvisorProfileDto,
    AdvisorProfilesResponse,
    AdvisorProposalDto,
    AdvisorRecommendRequest,
    AdvisorRecommendResponse,
    AllocationRuleStatus,
    ProfileComplianceDto,
    RecommendationOutcome,
    RoleBudgetAllocationDto,
    RolePriceStatsDto,
    SampleDescriptiveStatsDto,
    SearchCoverageDto,
)
from app.schemas.configurator import (
    ConfiguratorEvaluateRequest,
    ConfiguratorEvaluateResponse,
    ConfiguratorItemRequest,
)
from app.services.configurator_service import ConfiguratorService

DEFAULT_GLOBAL_RECOMMEND_TIMEOUT_SECONDS = 9.0

_RANKING_CRITERIA: tuple[str, ...] = (
    "1. Cumplimiento estricto de presupuesto exacto (total <= presupuesto PEN), roles obligatorios "
    "(incluyendo ALMACENAMIENTO), RAM total conocida >= ram_minima_gb y cero conflictos en Prolog.",
    "2. Alternativas de precio sobre las combinaciones exploradas: económica, intermedia "
    "y mayor inversión, sin inferir rendimiento por precio. Con una alternativa se prioriza "
    "el reparto del perfil. No se garantiza el mínimo global si hay truncamiento.",
    "3. Menor cantidad de reglas en estado CONDICIONAL (ej. menor necesidad de BIOS previa, "
    "disipador externo o margen de fuente ajustado).",
    "4. Menor desviación ponderada respecto a los rangos porcentuales orientativos de "
    "reglas_presupuesto_perfil (prioridad de perfil BD; no representa benchmarks de rendimiento).",
    "5. Desempate por menor presupuesto sin utilizar y por firma léxica de IDs. "
    "La alternativa intermedia se aproxima al punto medio de precios retenidos.",
    "Nota: el ordenamiento no anuncia mayor rendimiento por precio ni garantiza óptimo global "
    "cuando existe truncamiento de candidatos, nodos o tiempo.",
)

_RULES_SCOPE_NOTE = (
    "Los porcentajes de reglas_presupuesto_perfil actúan como orientación explicable de reparto "
    "(los máximos pueden superar 100 % y ALMACENAMIENTO carece de rango configurado). El "
    "presupuesto total, los roles mínimos, la RAM mínima y la ausencia de conflictos en Prolog "
    "son restricciones duras."
)


class AdvisorService:
    """Orchestrates profile listing, bounded Prolog recommendation, re-evaluation, and NumPy."""

    def __init__(
        self,
        repository: AdvisorRepository,
        configurator_service: ConfiguratorService,
        prolog_engine: PrologEngine | None,
        *,
        max_candidates_per_role: int = DEFAULT_MAX_CANDIDATES_PER_ROLE,
        max_search_nodes: int = DEFAULT_MAX_SEARCH_NODES,
        total_timeout_seconds: float = DEFAULT_GLOBAL_RECOMMEND_TIMEOUT_SECONDS,
    ) -> None:
        self._repository = repository
        self._configurator_service = configurator_service
        self._prolog_engine = prolog_engine
        self._max_candidates_per_role = max_candidates_per_role
        self._max_search_nodes = max_search_nodes
        self._total_timeout_seconds = total_timeout_seconds

    def list_profiles(self) -> AdvisorProfilesResponse:
        """Return active profile families, active profiles, and budget allocation rules from BD."""
        families = self._repository.fetch_active_families()
        profiles = self._repository.fetch_active_profiles()

        family_map = {fam.id: fam for fam in families}
        missing_family_ids = [p.familia_id for p in profiles if p.familia_id not in family_map]
        if missing_family_ids:
            family_map.update(self._repository.fetch_families_by_ids(missing_family_ids))

        rules_by_profile = self._repository.fetch_budget_rules_by_profile_ids(
            [p.id for p in profiles]
        )

        family_dtos = [_to_family_dto(fam) for fam in families]
        profile_dtos = [
            _to_profile_dto(
                profile,
                family_map.get(profile.familia_id),
                rules_by_profile.get(profile.id, []),
            )
            for profile in profiles
        ]

        return AdvisorProfilesResponse(
            total=len(profile_dtos),
            families=family_dtos,
            profiles=profile_dtos,
        )

    def recommend(self, request: AdvisorRecommendRequest) -> AdvisorRecommendResponse:
        """Execute bounded declarative recommendation without persistence."""
        started_monotonic = time.monotonic()
        deadline = started_monotonic + self._total_timeout_seconds

        if self._prolog_engine is None:
            raise AppError(
                "El motor lógico de compatibilidad y recomendación (SWI-Prolog) no está "
                "disponible.",
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                code="compatibility_engine_unavailable",
            )

        profile = self._repository.fetch_profile_by_id(request.profile_id)
        if profile is None:
            raise AppError(
                f"El perfil de asesoría '{request.profile_id}' no existe en el catálogo.",
                status_code=status.HTTP_404_NOT_FOUND,
                code="advisor_profile_not_found",
            )
        if not profile.activo:
            raise AppError(
                f"El perfil de asesoría '{profile.nombre}' no está activo.",
                status_code=status.HTTP_400_BAD_REQUEST,
                code="advisor_profile_inactive",
            )

        family_map = self._repository.fetch_families_by_ids([profile.familia_id])
        budget_rules = self._repository.fetch_budget_rules_by_profile_ids([profile.id]).get(
            profile.id, []
        )
        profile_dto = _to_profile_dto(profile, family_map.get(profile.familia_id), budget_rules)
        profile_spec = _to_profile_spec(profile, budget_rules)

        # Load all active products and generic chipset matrix in batch
        active_products = self._repository.fetch_all_active_products_with_specs()
        chipset_rows = self._repository.fetch_chipset_matrix()
        # Reevaluate proposals against the same trusted rows already loaded for this request.
        # Requerying every proposal multiplies network round trips on the remote pooler.
        catalog_snapshot = CatalogEvaluationSnapshot(
            products={product.id: product for product in active_products},
            chipset_rows=chipset_rows,
        )

        # Partition active PC components by canonical role and normalize via 4A pure contract
        candidates_all: dict[ComponentRole, list[PricedCandidateComponent]] = {
            role: [] for role in ComponentRole
        }
        normalized_by_id: dict[str, NormalizedComponent] = {}

        for product in active_products:
            classification = classify_category(
                product.categoria.slug if product.categoria else None,
                product.categoria.nombre if product.categoria else None,
            )
            if not classification.is_pc_component or classification.role is None:
                continue

            raw_eav_rows = _extract_raw_eav_rows(product)
            normalized = build_normalized_component_from_eav(
                product_id=product.id,
                role=classification.role,
                raw_eav_rows=raw_eav_rows,
                quantity=1,
                name=product.nombre,
                certified_evidence=False,
            )
            unit_price = Decimal(product.precio_base).quantize(Decimal("0.01"))
            candidates_all[classification.role].append(
                PricedCandidateComponent(component=normalized, price_pen=unit_price)
            )
            normalized_by_id[str(product.id)] = normalized

        # Descriptive NumPy statistics over the FULL active catalog population by role
        catalog_price_stats = [
            RolePriceStatsDto(
                role=role,
                stats=_to_stats_dto(
                    summarize_numeric_sample(
                        [entry.price_pen for entry in candidates_all[role]],
                        population_scope=f"CATALOGO_ACTIVO_COMPLETO_{role.value}",
                        unit="PEN",
                    )
                ),
            )
            for role in ALL_PC_ROLES
        ]

        # Cap candidates deterministically (no mutation of catalog stats above)
        capped_pools, original_counts, considered_counts, candidates_truncated = (
            cap_candidates_by_role(
                candidates_all,
                max_per_role=self._max_candidates_per_role,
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

        # Run bounded declarative search in SWI-Prolog within remaining global deadline
        remaining_for_search = _remaining_seconds_or_timeout(deadline)
        # Leave time for up to three authoritative evaluations, including SWI-Prolog startup.
        soft_search_limit = max(0.05, remaining_for_search * 0.55)

        prolog_rec = self._run_prolog_recommendation(
            budget_pen=request.budget_pen,
            profile_spec=profile_spec,
            candidates_by_role=capped_pools,
            chipset_matrix=chipset_matrix,
            max_alternatives=request.max_alternatives,
            timeout_seconds=remaining_for_search,
            soft_time_limit_seconds=soft_search_limit,
        )

        # Re-evaluate every returned proposal authoritatively via ConfiguratorService + Prolog
        budget_q = request.budget_pen.quantize(Decimal("0.01"))
        gpu_required = profile_spec.requiere_gpu_dedicada or any(
            r.role == ComponentRole.GPU and r.obligatorio for r in profile_spec.rules
        )
        proposals: list[AdvisorProposalDto] = []
        seen_signatures: set[str] = set()

        for rec in prolog_rec.proposals:
            if rec.signature in seen_signatures:
                continue
            seen_signatures.add(rec.signature)

            eval_items = [
                ConfiguratorItemRequest(
                    product_id=item.product_id,
                    role=item.role,
                    quantity=item.quantity,
                )
                for item in rec.items
            ]
            remaining_for_eval = _remaining_seconds_or_timeout(deadline)
            evaluation = self._configurator_service.evaluate(
                ConfiguratorEvaluateRequest(items=eval_items, budget_pen=budget_q),
                timeout_seconds=remaining_for_eval,
                catalog_snapshot=catalog_snapshot,
            )

            # Defensive server-side verification of every hard invariant
            if evaluation.overall_status == VerificationStatus.INCOMPATIBLE:
                continue
            if evaluation.pricing.total_pen > budget_q:
                continue
            if not evaluation.is_complete:
                continue

            compliance = _build_profile_compliance(
                evaluation=evaluation,
                profile_spec=profile_spec,
                gpu_required=gpu_required,
                normalized_by_id=normalized_by_id,
            )
            if not (
                compliance.ram_compliant
                and compliance.storage_included
                and compliance.all_mandatory_roles_present
                and compliance.video_output_satisfied
                and (not gpu_required or compliance.gpu_included)
            ):
                continue

            allocations = _build_budget_allocations(
                evaluation=evaluation,
                budget_pen=budget_q,
                profile_rules=profile_spec.rules,
            )

            rank_idx = len(proposals) + 1
            label = (
                f"Propuesta verificada #{rank_idx}"
                if evaluation.overall_status == VerificationStatus.VERIFICADA
                else f"Propuesta por verificar #{rank_idx}"
            )
            reasons = _build_selection_reasons(
                evaluation=evaluation,
                compliance=compliance,
                allocations=allocations,
                budget_pen=budget_q,
            )

            proposals.append(
                AdvisorProposalDto(
                    rank=rank_idx,
                    proposal_label=label,
                    selection_items=eval_items,
                    evaluation=evaluation,
                    profile_compliance=compliance,
                    budget_allocations=allocations,
                    selection_reasons=reasons,
                )
            )
            if len(proposals) >= request.max_alternatives:
                break

        # Descriptive NumPy statistics over the RETURNED proposals sample (strictly separate!)
        proposal_totals = [p.evaluation.pricing.total_pen for p in proposals]
        proposals_stats = _to_stats_dto(
            summarize_numeric_sample(
                proposal_totals,
                population_scope="MUESTRA_PROPUESTAS_RETORNADAS",
                unit="PEN",
            )
        )

        elapsed_ms = int((time.monotonic() - started_monotonic) * 1000)
        any_truncated = candidates_truncated or prolog_rec.search_truncated
        outcome, outcome_message = _classify_outcome(
            proposals_count=len(proposals),
            stop_reason=prolog_rec.stop_reason,
            candidates_truncated=candidates_truncated,
            search_truncated=prolog_rec.search_truncated,
            profile_name=profile.nombre,
            budget_pen=budget_q,
        )

        scope_note = (
            "Búsqueda exhaustiva sobre todos los candidatos activos del catálogo."
            if not any_truncated
            else "Búsqueda acotada por límite de candidatos, nodos o tiempo; no demuestra "
            "ausencia de soluciones ni óptimo global fuera del espacio explorado."
        )

        coverage = SearchCoverageDto(
            engine_mode=prolog_rec.engine_mode,
            original_candidates_by_role=original_counts,
            considered_candidates_by_role=considered_counts,
            candidates_truncated=candidates_truncated,
            nodes_explored=prolog_rec.nodes_explored,
            max_nodes=self._max_search_nodes,
            valid_combinations_found=prolog_rec.valid_combinations_found,
            search_truncated=prolog_rec.search_truncated,
            stop_reason=prolog_rec.stop_reason,
            elapsed_ms=elapsed_ms,
            timeout_seconds=self._total_timeout_seconds,
            search_scope_note=scope_note,
        )

        analytics = AdvisorAnalyticsDto(
            catalog_price_stats_by_role=catalog_price_stats,
            proposals_price_stats=proposals_stats,
            limitations=[
                "Las estadísticas NumPy son únicamente descriptivas en PEN (float64 finito) "
                "y nunca se usan para decidir factibilidad monetaria ni para inferir rendimiento.",
                "La población del catálogo completo por rol y la muestra de propuestas devueltas "
                "se reportan por separado sin mezclarse.",
            ],
        )

        return AdvisorRecommendResponse(
            outcome=outcome,
            outcome_message=outcome_message,
            profile=profile_dto,
            budget_pen=budget_q,
            ranking_criteria=list(_RANKING_CRITERIA),
            coverage=coverage,
            proposals=proposals,
            analytics=analytics,
        )

    def _run_prolog_recommendation(
        self,
        *,
        budget_pen: Decimal,
        profile_spec: RecommendationProfileSpec,
        candidates_by_role: dict[ComponentRole, tuple[PricedCandidateComponent, ...]],
        chipset_matrix: list[ChipsetMatrixEntry],
        max_alternatives: int,
        timeout_seconds: float,
        soft_time_limit_seconds: float,
    ) -> PrologRecommendationResult:
        assert self._prolog_engine is not None
        try:
            return self._prolog_engine.recommend_configurations(
                budget_pen=budget_pen,
                profile=profile_spec,
                candidates_by_role=candidates_by_role,
                chipset_matrix=chipset_matrix,
                max_alternatives=max_alternatives,
                max_nodes=self._max_search_nodes,
                timeout_seconds=timeout_seconds,
                soft_time_limit_seconds=soft_time_limit_seconds,
            )
        except PrologPayloadTooLargeError as exc:
            raise AppError(
                "El dominio de candidatos excede el tamaño máximo permitido para el motor lógico.",
                status_code=status.HTTP_400_BAD_REQUEST,
                code="recommendation_payload_too_large",
            ) from exc
        except PrologTimeoutError as exc:
            raise AppError(
                "La búsqueda de recomendaciones excedió el plazo global permitido.",
                status_code=status.HTTP_504_GATEWAY_TIMEOUT,
                code="compatibility_engine_timeout",
            ) from exc
        except PrologEvaluationError as exc:
            raise AppError(
                "El motor lógico SWI-Prolog no pudo completar la búsqueda de recomendaciones.",
                status_code=status.HTTP_502_BAD_GATEWAY,
                code="compatibility_engine_error",
            ) from exc


def _remaining_seconds_or_timeout(deadline: float) -> float:
    remaining = deadline - time.monotonic()
    if remaining <= 0.02:
        raise AppError(
            "La operación de recomendación agotó el plazo global permitido.",
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            code="compatibility_engine_timeout",
        )
    return remaining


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


def _to_family_dto(fam: FamiliaPerfilAsesoria) -> AdvisorFamilyDto:
    return AdvisorFamilyDto(
        id=fam.id,
        codigo=fam.codigo,
        nombre=fam.nombre,
        descripcion=fam.descripcion,
        icono=fam.icono,
        posicion=fam.posicion,
    )


def _resolve_rule_role(raw_code: str) -> ComponentRole | None:
    cleaned = raw_code.strip().upper()
    try:
        return ComponentRole(cleaned)
    except ValueError:
        return classify_category(raw_code, raw_code).role


def _to_profile_dto(
    profile: PerfilAsesoria,
    family: FamiliaPerfilAsesoria | None,
    rules: list[ReglaPresupuestoPerfil],
) -> AdvisorProfileDto:
    rule_dtos: list[AdvisorBudgetRuleDto] = []
    covered_roles: set[ComponentRole] = set()
    for rule in rules:
        role = _resolve_rule_role(rule.tipo_componente_codigo)
        if role is not None:
            covered_roles.add(role)
        rule_dtos.append(
            AdvisorBudgetRuleDto(
                id=rule.id,
                tipo_componente_codigo=rule.tipo_componente_codigo,
                rol_configurador=role,
                porcentaje_min=rule.porcentaje_min,
                porcentaje_max=rule.porcentaje_max,
                obligatorio=bool(rule.obligatorio),
                prioridad=rule.prioridad,
            )
        )

    missing_rule_roles = [role for role in ALL_PC_ROLES if role not in covered_roles]
    return AdvisorProfileDto(
        id=profile.id,
        codigo=profile.codigo,
        nombre=profile.nombre,
        descripcion=profile.descripcion or None,
        familia=_to_family_dto(family) if family is not None else None,
        prioridad_cpu=profile.prioridad_cpu,
        prioridad_gpu=profile.prioridad_gpu,
        ram_minima_gb=profile.ram_minima_gb,
        requiere_gpu_dedicada=bool(profile.requiere_gpu_dedicada),
        presupuesto_sugerido_min=profile.presupuesto_sugerido_min,
        presupuesto_sugerido_max=profile.presupuesto_sugerido_max,
        reglas_presupuesto=rule_dtos,
        missing_budget_rule_roles=missing_rule_roles,
        rules_scope_note=_RULES_SCOPE_NOTE,
    )


def _to_profile_spec(
    profile: PerfilAsesoria,
    rules: list[ReglaPresupuestoPerfil],
) -> RecommendationProfileSpec:
    mapped_rules: list[RecommendationProfileRule] = []
    for rule in rules:
        role = _resolve_rule_role(rule.tipo_componente_codigo)
        if role is None:
            continue
        mapped_rules.append(
            RecommendationProfileRule(
                role=role,
                porcentaje_min=rule.porcentaje_min,
                porcentaje_max=rule.porcentaje_max,
                obligatorio=bool(rule.obligatorio),
                prioridad=int(rule.prioridad) if rule.prioridad is not None else 5,
            )
        )

    return RecommendationProfileSpec(
        profile_id=profile.id,
        codigo=profile.codigo,
        nombre=profile.nombre,
        ram_minima_gb=int(profile.ram_minima_gb),
        requiere_gpu_dedicada=bool(profile.requiere_gpu_dedicada),
        prioridad_cpu=int(profile.prioridad_cpu),
        prioridad_gpu=int(profile.prioridad_gpu),
        rules=tuple(mapped_rules),
    )


def _build_profile_compliance(
    *,
    evaluation: ConfiguratorEvaluateResponse,
    profile_spec: RecommendationProfileSpec,
    gpu_required: bool,
    normalized_by_id: dict[str, NormalizedComponent],
) -> ProfileComplianceDto:
    present_set = set(evaluation.present_roles)
    mandatory_six = {
        ComponentRole.CPU,
        ComponentRole.PLACA,
        ComponentRole.RAM,
        ComponentRole.ALMACENAMIENTO,
        ComponentRole.FUENTE,
        ComponentRole.GABINETE,
    }
    all_mandatory = mandatory_six.issubset(present_set) and (
        not gpu_required or ComponentRole.GPU in present_set
    )

    ram_items = [item for item in evaluation.selected_items if item.role == ComponentRole.RAM]
    ram_total_gb: Decimal | None = Decimal("0")
    if not ram_items:
        ram_total_gb = None
    else:
        for item in ram_items:
            if item.ram_kit_metadata is None or item.ram_kit_metadata.total_capacity_gb is None:
                ram_total_gb = None
                break
            ram_total_gb += item.ram_kit_metadata.total_capacity_gb

    ram_compliant = ram_total_gb is not None and ram_total_gb >= Decimal(profile_spec.ram_minima_gb)

    gpu_included = ComponentRole.GPU in present_set
    video_rule = next((r for r in evaluation.rules if r.rule_code == "VIDEO_OUTPUT"), None)
    video_ok = gpu_included or (
        video_rule is not None and video_rule.logical_conclusion == "COMPATIBLE"
    )

    cpu_item = next(
        (item for item in evaluation.selected_items if item.role == ComponentRole.CPU),
        None,
    )
    cooler_included: bool | None = None
    cooler_note: str | None = None
    if cpu_item is not None:
        norm_cpu = normalized_by_id.get(str(cpu_item.product_id))
        if norm_cpu is not None and "cooler_included" in norm_cpu.attributes:
            raw_cooler = norm_cpu.attributes["cooler_included"].value
            if isinstance(raw_cooler, bool):
                cooler_included = raw_cooler
        if cooler_included is False:
            cooler_note = (
                "La CPU no incluye disipador de fábrica; el catálogo actual no tiene "
                "refrigeración dedicada y su costo adicional no está incluido en el total PEN."
            )
        elif cooler_included is None:
            cooler_note = (
                "No consta si la CPU incluye disipador; confirmar si se requiere refrigeración "
                "adicional fuera del total PEN."
            )

    return ProfileComplianceDto(
        ram_minima_gb_required=profile_spec.ram_minima_gb,
        ram_total_gb_known=ram_total_gb,
        ram_compliant=ram_compliant,
        gpu_required=gpu_required,
        gpu_included=gpu_included,
        video_output_satisfied=video_ok,
        storage_included=ComponentRole.ALMACENAMIENTO in present_set,
        all_mandatory_roles_present=all_mandatory,
        cooler_included_on_cpu=cooler_included,
        cooler_cost_note=cooler_note,
    )


def _build_budget_allocations(
    *,
    evaluation: ConfiguratorEvaluateResponse,
    budget_pen: Decimal,
    profile_rules: tuple[RecommendationProfileRule, ...],
) -> list[RoleBudgetAllocationDto]:
    rules_by_role = {rule.role: rule for rule in profile_rules}
    subtotal_by_role: dict[ComponentRole, Decimal] = {
        role: Decimal("0.00") for role in ALL_PC_ROLES
    }
    present_roles: set[ComponentRole] = set()

    for item in evaluation.selected_items:
        present_roles.add(item.role)
        subtotal_by_role[item.role] = (subtotal_by_role[item.role] + item.subtotal_pen).quantize(
            Decimal("0.01")
        )

    total_pen = evaluation.pricing.total_pen
    allocations: list[RoleBudgetAllocationDto] = []

    for role in ALL_PC_ROLES:
        included = role in present_roles
        sub = subtotal_by_role[role]
        share_total = (
            ((sub * Decimal("100")) / total_pen).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            if total_pen > Decimal("0")
            else Decimal("0.00")
        )
        share_budget = (
            ((sub * Decimal("100")) / budget_pen).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            if budget_pen > Decimal("0")
            else Decimal("0.00")
        )

        rule = rules_by_role.get(role)
        if rule is None:
            allocations.append(
                RoleBudgetAllocationDto(
                    role=role,
                    included=included,
                    subtotal_pen=sub,
                    share_of_total_pct=share_total,
                    share_of_budget_pct=share_budget,
                    allocation_status="SIN_REGLA_CONFIGURADA",
                    note=(
                        "Este rol no tiene rango porcentual configurado en "
                        "reglas_presupuesto_perfil; se incluye por completitud obligatoria."
                    ),
                )
            )
            continue

        if not included and not rule.obligatorio:
            allocations.append(
                RoleBudgetAllocationDto(
                    role=role,
                    included=False,
                    subtotal_pen=Decimal("0.00"),
                    share_of_total_pct=Decimal("0.00"),
                    share_of_budget_pct=Decimal("0.00"),
                    rule_min_pct=rule.porcentaje_min,
                    rule_max_pct=rule.porcentaje_max,
                    rule_obligatorio=rule.obligatorio,
                    rule_prioridad=rule.prioridad,
                    allocation_status="ROL_OPCIONAL_OMITIDO",
                    deviation_pct=None,
                    note=(
                        "Rol opcional según perfil; omitido utilizando gráficos integrados (iGPU)."
                    ),
                )
            )
            continue

        status_val: AllocationRuleStatus = "DENTRO_DE_RANGO"
        deviation: Decimal = Decimal("0.00")
        note = "Dentro del rango porcentual orientativo del perfil."
        if rule.porcentaje_min is not None and share_total < rule.porcentaje_min:
            status_val = "POR_DEBAJO_DEL_MINIMO"
            deviation = (share_total - rule.porcentaje_min).quantize(Decimal("0.01"))
            note = (
                f"Por debajo del mínimo orientativo ({rule.porcentaje_min:.2f} %) "
                f"en {abs(deviation):.2f} puntos porcentuales."
            )
        elif rule.porcentaje_max is not None and share_total > rule.porcentaje_max:
            status_val = "POR_ENCIMA_DEL_MAXIMO"
            deviation = (share_total - rule.porcentaje_max).quantize(Decimal("0.01"))
            note = (
                f"Por encima del máximo orientativo ({rule.porcentaje_max:.2f} %) "
                f"en {deviation:.2f} puntos porcentuales."
            )

        allocations.append(
            RoleBudgetAllocationDto(
                role=role,
                included=included,
                subtotal_pen=sub,
                share_of_total_pct=share_total,
                share_of_budget_pct=share_budget,
                rule_min_pct=rule.porcentaje_min,
                rule_max_pct=rule.porcentaje_max,
                rule_obligatorio=rule.obligatorio,
                rule_prioridad=rule.prioridad,
                allocation_status=status_val,
                deviation_pct=deviation,
                note=note,
            )
        )

    return allocations


def _build_selection_reasons(
    *,
    evaluation: ConfiguratorEvaluateResponse,
    compliance: ProfileComplianceDto,
    allocations: list[RoleBudgetAllocationDto],
    budget_pen: Decimal,
) -> list[str]:
    reasons = [
        f"Total exacto PEN {evaluation.pricing.total_pen:.2f} dentro del presupuesto "
        f"PEN {budget_pen:.2f} (margen restante: PEN {evaluation.pricing.budget_delta_pen:.2f}).",
        f"RAM conocida de {compliance.ram_total_gb_known} GB cumple el mínimo del perfil "
        f"({compliance.ram_minima_gb_required} GB).",
    ]
    if compliance.gpu_included:
        reasons.append("Incluye GPU dedicada y almacenamiento obligatorio sin conflictos Prolog.")
    else:
        reasons.append(
            "Omite GPU dedicada (permitido por el perfil) usando iGPU verificada por la regla "
            "VIDEO_OUTPUT en Prolog e incluye almacenamiento obligatorio."
        )

    in_range = sum(1 for a in allocations if a.allocation_status == "DENTRO_DE_RANGO")
    configured = sum(
        1
        for a in allocations
        if a.allocation_status not in {"SIN_REGLA_CONFIGURADA", "ROL_OPCIONAL_OMITIDO"}
    )
    reasons.append(
        f"Reparto orientativo: {in_range}/{configured} roles con regla configurada dentro de rango."
    )
    if evaluation.conditions:
        reasons.append(
            f"Presenta {len(evaluation.conditions)} condición(es) técnica(s) visible(s) "
            "(propuesta por verificar, no certificada)."
        )
    return reasons


def _to_stats_dto(summary: SampleDescriptiveSummary) -> SampleDescriptiveStatsDto:
    return SampleDescriptiveStatsDto(
        population_scope=summary.population_scope,
        unit=summary.unit,
        status=summary.status,
        total_count=summary.total_count,
        valid_count=summary.valid_count,
        missing_count=summary.missing_count,
        minimum=summary.minimum,
        maximum=summary.maximum,
        mean=summary.mean,
        median=summary.median,
        std_dev=summary.std_dev,
        p25=summary.p25,
        p75=summary.p75,
        note=summary.note,
    )


def _classify_outcome(
    *,
    proposals_count: int,
    stop_reason: str,
    candidates_truncated: bool,
    search_truncated: bool,
    profile_name: str,
    budget_pen: Decimal,
) -> tuple[RecommendationOutcome, str]:
    if stop_reason == "INSUFFICIENT_CATALOG":
        return (
            "CATALOGO_INSUFICIENTE",
            f"El catálogo activo no dispone de al menos un componente en todos los roles "
            f"obligatorios para el perfil '{profile_name}'.",
        )
    if proposals_count > 0:
        if candidates_truncated or search_truncated:
            return (
                "PROPUESTAS_PARCIALES_POR_LIMITE",
                f"Se encontraron {proposals_count} propuesta(s) por verificar dentro de "
                f"PEN {budget_pen:.2f}, pero la búsqueda alcanzó un límite de acotamiento "
                f"({stop_reason}).",
            )
        return (
            "PROPUESTAS_ENCONTRADAS",
            f"Se encontraron {proposals_count} propuesta(s) por verificar para '{profile_name}' "
            f"dentro de PEN {budget_pen:.2f}.",
        )

    if candidates_truncated or search_truncated:
        return (
            "SIN_PROPUESTAS_POR_LIMITE_BUSQUEDA",
            f"No se encontraron propuestas antes de alcanzar el límite de búsqueda "
            f"({stop_reason}); esto no demuestra inexistencia de combinaciones en todo el "
            "catálogo.",
        )

    return (
        "SIN_PROPUESTAS_EN_DOMINIO_EVALUADO",
        f"Búsqueda exhaustiva completada en el dominio activo evaluado sin combinaciones "
        f"compatibles que cumplan el perfil '{profile_name}' dentro de PEN {budget_pen:.2f}.",
    )
