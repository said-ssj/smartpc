"""Health check router for API v1."""

from typing import Annotated

from fastapi import APIRouter, Depends

from app.core.config import Settings, get_settings
from app.repositories.system_repository import SystemRepository
from app.schemas.health import HealthResponse
from app.services.health_service import HealthService

router = APIRouter(tags=["health"])


def get_health_service(
    settings: Annotated[Settings, Depends(get_settings)],
) -> HealthService:
    """Dependency provider wiring SystemRepository into HealthService."""
    repository = SystemRepository(settings=settings)
    return HealthService(settings=settings, repository=repository)


@router.get(
    "/health",
    response_model=HealthResponse,
    summary="Verificar estado básico del backend",
    description=(
        "Devuelve el estado operativo del servicio sin exigir conexión "
        "activa a PostgreSQL ni a Supabase."
    ),
)
def read_health(
    service: Annotated[HealthService, Depends(get_health_service)],
) -> HealthResponse:
    """Return operational status of SmartPC backend."""
    return service.get_health()
