"""SmartPC FastAPI application entrypoint."""

import logging
from typing import Annotated

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import api_v1_router
from app.api.v1.routers.health import get_health_service
from app.core.config import Settings, get_settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import configure_logging
from app.schemas.health import RootResponse
from app.services.health_service import HealthService

logger = logging.getLogger(__name__)


def create_app(settings: Settings | None = None) -> FastAPI:
    """Application factory for SmartPC FastAPI backend."""
    cfg = settings or get_settings()
    configure_logging(cfg.log_level)

    application = FastAPI(
        title=f"{cfg.app_name} API",
        version=cfg.app_version,
        description=(
            "API base de SmartPC para exploración de componentes, validación de "
            "compatibilidad, recomendación por presupuesto y análisis cuantitativo."
        ),
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    register_exception_handlers(application)

    if settings is not None:
        application.dependency_overrides[get_settings] = lambda: cfg

    @application.get(
        "/",
        response_model=RootResponse,
        tags=["root"],
        summary="Información básica del servicio SmartPC",
    )
    def read_root(
        service: Annotated[HealthService, Depends(get_health_service)],
    ) -> RootResponse:
        return service.get_root_info()

    application.include_router(api_v1_router, prefix=cfg.api_v1_prefix)

    logger.info(
        "Initialized %s v%s in '%s' mode.",
        cfg.app_name,
        cfg.app_version,
        cfg.app_env,
    )
    return application


app = create_app()
