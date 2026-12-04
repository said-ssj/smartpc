"""Stateless budget advisor & analytics router under /api/v1/advisor (Phase 5A)."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.v1.routers.configurator import get_configurator_service, get_prolog_engine
from app.core.database import get_db_session
from app.logic.engine import PrologEngine
from app.repositories.advisor_repository import AdvisorRepository
from app.schemas.advisor import (
    AdvisorProfilesResponse,
    AdvisorRecommendRequest,
    AdvisorRecommendResponse,
)
from app.services.advisor_service import AdvisorService
from app.services.configurator_service import ConfiguratorService

router = APIRouter(prefix="/advisor", tags=["advisor"])


def get_advisor_service(
    session: Annotated[Session, Depends(get_db_session)],
    configurator_service: Annotated[ConfiguratorService, Depends(get_configurator_service)],
    prolog_engine: Annotated[PrologEngine | None, Depends(get_prolog_engine)],
) -> AdvisorService:
    """Wire Session + ConfiguratorService + PrologEngine into AdvisorService."""
    return AdvisorService(
        repository=AdvisorRepository(session=session),
        configurator_service=configurator_service,
        prolog_engine=prolog_engine,
    )


@router.get(
    "/profiles",
    response_model=AdvisorProfilesResponse,
    summary="Listar perfiles de asesoría y reglas orientativas de presupuesto",
    description=(
        "Devuelve las familias activas, perfiles activos (preservando nombres y códigos exactos "
        "desde BD) y sus reglas orientativas de reparto presupuestario, informando los roles "
        "sin regla configurada (como ALMACENAMIENTO)."
    ),
)
def list_advisor_profiles(
    service: Annotated[AdvisorService, Depends(get_advisor_service)],
) -> AdvisorProfilesResponse:
    """List active advisory profiles and their orientative budget rules."""
    return service.list_profiles()


@router.post(
    "/recommend",
    response_model=AdvisorRecommendResponse,
    summary="Generar propuestas por perfil y presupuesto PEN (sin persistencia)",
    description=(
        "Operación sin persistencia que ejecuta búsqueda declarativa acotada en SWI-Prolog "
        "sobre productos activos del catálogo, recalcula totales exactos en PEN con Decimal, "
        "reevalúa compatibilidad con ConfiguratorService y adjunta estadísticas descriptivas "
        "NumPy separando catálogo completo y muestra de propuestas."
    ),
)
def recommend_by_budget(
    payload: AdvisorRecommendRequest,
    service: Annotated[AdvisorService, Depends(get_advisor_service)],
) -> AdvisorRecommendResponse:
    """Recommend up to 3 explainable PC configurations within an exact PEN budget."""
    return service.recommend(payload)
