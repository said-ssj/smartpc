"""Health check application service."""

from datetime import UTC, datetime

from app.core.config import Settings
from app.repositories.system_repository import SystemRepository
from app.schemas.health import HealthResponse, RootResponse, SubsystemHealth


class HealthService:
    """Coordinates system readiness checks without requiring Supabase credentials."""

    def __init__(self, settings: Settings, repository: SystemRepository) -> None:
        self._settings = settings
        self._repository = repository

    def get_root_info(self) -> RootResponse:
        return RootResponse(
            service=self._settings.app_name,
            version=self._settings.app_version,
            environment=self._settings.app_env,
            docs_url="/docs",
            health_url=f"{self._settings.api_v1_prefix}/health",
        )

    def get_health(self) -> HealthResponse:
        db_configured = self._repository.is_database_configured()
        supabase_configured = self._repository.is_supabase_configured()
        prolog_status = self._repository.get_prolog_status()

        subsystems: dict[str, SubsystemHealth] = {
            "api": SubsystemHealth(
                configured=True,
                status="ready",
                detail="FastAPI backend is running.",
            ),
            "database": SubsystemHealth(
                configured=db_configured,
                status="ready" if db_configured else "pending_configuration",
                detail=(
                    "DATABASE_URL is configured (lazy connection)."
                    if db_configured
                    else "Pending RYA-Tech schema migration and DATABASE_URL configuration."
                ),
            ),
            "supabase": SubsystemHealth(
                configured=supabase_configured,
                status="ready" if supabase_configured else "pending_configuration",
                detail=(
                    "Supabase credentials are configured (lazy client)."
                    if supabase_configured
                    else "Pending independent Supabase project configuration."
                ),
            ),
            "prolog": SubsystemHealth(
                configured=prolog_status.available,
                status="available" if prolog_status.smoke_check_passed else "unavailable",
                detail=prolog_status.detail,
            ),
            "analytics": SubsystemHealth(
                configured=True,
                status="ready",
                detail="NumPy analytics module available.",
            ),
        }

        return HealthResponse(
            status="ok",
            service=self._settings.app_name,
            version=self._settings.app_version,
            environment=self._settings.app_env,
            timestamp=datetime.now(UTC),
            subsystems=subsystems,
        )
