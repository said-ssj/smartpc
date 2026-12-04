"""Stateless configurator evaluation router under /api/v1/configurator."""

from __future__ import annotations

import threading
from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.v1.routers.catalog import get_catalog_service
from app.core.config import Settings, get_settings
from app.core.database import get_db_session
from app.logic.engine import PrologEngine, create_prolog_engine
from app.repositories.advisor_repository import AdvisorRepository
from app.repositories.configurator_repository import ConfiguratorRepository
from app.schemas.configurator import (
    ConfiguratorCandidatesRequest,
    ConfiguratorCandidatesResponse,
    ConfiguratorEvaluateRequest,
    ConfiguratorEvaluateResponse,
)
from app.services.catalog_service import CatalogService
from app.services.configurator_candidates_service import ConfiguratorCandidatesService
from app.services.configurator_service import ConfiguratorService

router = APIRouter(prefix="/configurator", tags=["configurator"])

_engine_cache_lock = threading.Lock()
_cached_engine_key: tuple[str, str | None] | None = None
_cached_engine: PrologEngine | None = None


def reset_prolog_engine_cache() -> None:
    """Clear cached PrologEngine instance (used in isolated tests)."""
    global _cached_engine_key, _cached_engine
    with _engine_cache_lock:
        _cached_engine_key = None
        _cached_engine = None


def get_prolog_engine(
    settings: Annotated[Settings, Depends(get_settings)],
) -> PrologEngine | None:
    """Provide a cached PrologEngine instance for configurator requests."""
    global _cached_engine_key, _cached_engine
    key = (str(settings.prolog_dir.resolve()), settings.swipl_path)
    with _engine_cache_lock:
        if _cached_engine is None or _cached_engine_key != key:
            _cached_engine = create_prolog_engine(settings)
            _cached_engine_key = key
        return _cached_engine


def get_configurator_service(
    session: Annotated[Session, Depends(get_db_session)],
    prolog_engine: Annotated[PrologEngine | None, Depends(get_prolog_engine)],
) -> ConfiguratorService:
    """Wire Session -> ConfiguratorRepository + PrologEngine -> ConfiguratorService."""
    return ConfiguratorService(
        repository=ConfiguratorRepository(session=session),
        prolog_engine=prolog_engine,
    )


@router.post(
    "/evaluate",
    response_model=ConfiguratorEvaluateResponse,
    summary="Evaluar compatibilidad y presupuesto de una configuración (sin persistencia)",
    description=(
        "Operación sin persistencia que valida roles, cardinalidad y productos activos en "
        "servidor, calcula subtotales/total exactos en PEN con Decimal y delega la evaluación "
        "explicable de compatibilidad al motor SWI-Prolog (Fase 4A). Admite configuraciones "
        "vacías, parciales o completas."
    ),
)
def evaluate_configuration(
    payload: ConfiguratorEvaluateRequest,
    service: Annotated[ConfiguratorService, Depends(get_configurator_service)],
) -> ConfiguratorEvaluateResponse:
    """Evaluate a stateless PC build selection against the real catalog and SWI-Prolog."""
    return service.evaluate(payload)


@router.post("/candidates", response_model=ConfiguratorCandidatesResponse)
def list_candidates(
    payload: ConfiguratorCandidatesRequest,
    session: Annotated[Session, Depends(get_db_session)],
    evaluator: Annotated[ConfiguratorService, Depends(get_configurator_service)],
    catalog: Annotated[CatalogService, Depends(get_catalog_service)],
) -> ConfiguratorCandidatesResponse:
    return ConfiguratorCandidatesService(
        AdvisorRepository(session), catalog, evaluator
    ).list_candidates(payload)
