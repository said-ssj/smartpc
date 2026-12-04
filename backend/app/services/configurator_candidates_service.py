"""Filter prospective selections using the existing Prolog evaluator, before pagination."""

import math
import time

from app.core.exceptions import AppError
from app.functional.component_roles import ComponentRole, classify_category
from app.functional.provenance import VerificationStatus
from app.repositories.advisor_repository import AdvisorRepository
from app.repositories.configurator_repository import CatalogEvaluationSnapshot
from app.schemas.catalog import PaginationMetaDto
from app.schemas.configurator import (
    MAX_CONFIGURATOR_ITEMS,
    MAX_RAM_KITS,
    MAX_STORAGE_UNITS,
    SINGLE_SLOT_ROLES,
    ConfiguratorCandidateDto,
    ConfiguratorCandidatesRequest,
    ConfiguratorCandidatesResponse,
    ConfiguratorEvaluateRequest,
    ConfiguratorItemRequest,
)
from app.services.catalog_service import CatalogService
from app.services.configurator_service import ConfiguratorService


class ConfiguratorCandidatesService:
    def __init__(
        self, repository: AdvisorRepository, catalog: CatalogService, evaluator: ConfiguratorService
    ) -> None:
        self.repository = repository
        self.catalog = catalog
        self.evaluator = evaluator

    def list_candidates(
        self, request: ConfiguratorCandidatesRequest
    ) -> ConfiguratorCandidatesResponse:
        deadline = time.monotonic() + 10
        products = self.repository.fetch_all_active_products_with_specs()
        snapshot = CatalogEvaluationSnapshot(
            products={p.id: p for p in products},
            chipset_rows=self.repository.fetch_chipset_matrix(),
        )
        # Validate the original selection too; invalid IDs/roles/cardinality must not be ignored.
        self.evaluator.evaluate(
            ConfiguratorEvaluateRequest(items=request.items),
            catalog_snapshot=snapshot,
            timeout_seconds=self._remaining(deadline),
        )
        visible: list[ConfiguratorCandidateDto] = []
        hidden = 0
        needle = request.q.strip().casefold()
        for product in products:
            role = classify_category(product.categoria.slug, product.categoria.nombre).role
            if role != request.role:
                continue
            if (
                needle
                and needle
                not in " ".join(
                    (product.nombre, product.sku, product.marca.nombre if product.marca else "")
                ).casefold()
            ):
                continue
            if role in SINGLE_SLOT_ROLES:
                items = [i for i in request.items if i.role != role]
                items.append(ConfiguratorItemRequest(product_id=product.id, role=role))
            else:
                limit = MAX_RAM_KITS if role == ComponentRole.RAM else MAX_STORAGE_UNITS
                if sum(i.quantity for i in request.items if i.role == role) >= limit:
                    continue
                items = [
                    i.model_copy(update={"quantity": i.quantity + 1})
                    if i.product_id == product.id
                    else i
                    for i in request.items
                ]
                if not any(i.product_id == product.id for i in request.items):
                    items.append(ConfiguratorItemRequest(product_id=product.id, role=role))
            if len(items) > MAX_CONFIGURATOR_ITEMS:
                continue
            evaluation = self.evaluator.evaluate(
                ConfiguratorEvaluateRequest(items=items),
                catalog_snapshot=snapshot,
                timeout_seconds=self._remaining(deadline),
            )
            # An unrelated conflict in an imported draft must not hide every candidate.
            relevant = [r for r in evaluation.rules if str(product.id) in r.component_ids]
            if any(
                r.status == VerificationStatus.INCOMPATIBLE or r.logical_conclusion == "CONFLICTO"
                for r in relevant
            ):
                hidden += 1
                continue
            verdict = (
                VerificationStatus.CONDICIONAL
                if any(r.status == VerificationStatus.CONDICIONAL for r in relevant)
                else VerificationStatus.POR_VERIFICAR
            )
            card = self.catalog.to_product_list_item(
                product, has_sheet=bool(product.valores_atributo)
            )
            visible.append(
                ConfiguratorCandidateDto(**card.model_dump(), compatibility_status=verdict)
            )
        reverse = request.sort in ("price_desc", "name_desc", "newest")
        if request.sort.startswith("price"):
            visible.sort(key=lambda p: (p.precio_base, str(p.id)), reverse=reverse)
        elif request.sort == "newest":
            dates = {p.id: p.created_at for p in products}
            visible.sort(key=lambda p: (dates[p.id], str(p.id)), reverse=True)
        else:
            visible.sort(key=lambda p: (p.nombre.casefold(), str(p.id)), reverse=reverse)
        total = len(visible)
        start = (request.page - 1) * request.page_size
        return ConfiguratorCandidatesResponse(
            items=visible[start : start + request.page_size],
            sort=request.sort,
            hidden_incompatible_count=hidden,
            pagination=PaginationMetaDto(
                page=request.page,
                page_size=request.page_size,
                total_items=total,
                total_pages=math.ceil(total / request.page_size),
                has_next=start + request.page_size < total,
                has_prev=request.page > 1,
            ),
        )

    @staticmethod
    def _remaining(deadline: float) -> float:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise AppError(
                "No se pudo completar el filtro de compatibilidad. Reintenta.",
                status_code=504,
                code="compatibility_engine_timeout",
            )
        return remaining
