"""Authenticated CRUD for selections; current catalog data is evaluated on demand."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response

from app.api.v1.routers.configurator import get_configurator_service
from app.core.account_security import AccountIdentity, require_identity, require_trusted_origin
from app.integrations.account_gateway import AccountGateway, get_account_gateway
from app.repositories.saved_configuration_repository import SavedConfigurationRepository
from app.schemas.account import SavedConfiguration, SavedConfigurationInput
from app.schemas.configurator import ConfiguratorEvaluateResponse
from app.services.configurator_service import ConfiguratorService
from app.services.saved_configuration_service import SavedConfigurationService

router = APIRouter(prefix="/configurations", tags=["saved-configurations"])


def get_saved_repository(
    identity: Annotated[AccountIdentity, Depends(require_identity)],
    gateway: Annotated[AccountGateway, Depends(get_account_gateway)],
    response: Response,
) -> SavedConfigurationRepository:
    response.headers["Cache-Control"] = "no-store"
    return SavedConfigurationRepository(gateway, identity)


Repository = Annotated[SavedConfigurationRepository, Depends(get_saved_repository)]
Evaluator = Annotated[ConfiguratorService, Depends(get_configurator_service)]


def get_saved_service(repository: Repository) -> SavedConfigurationService:
    return SavedConfigurationService(repository)


Service = Annotated[SavedConfigurationService, Depends(get_saved_service)]


@router.get("", response_model=list[SavedConfiguration])
def list_saved(service: Service, offset: int = Query(default=0, ge=0, le=100000)):
    return service.list(offset)


@router.get("/{config_id}", response_model=SavedConfiguration)
def get_saved(config_id: UUID, service: Service):
    return service.get(config_id)


@router.post(
    "",
    response_model=SavedConfiguration,
    status_code=201,
    dependencies=[Depends(require_trusted_origin)],
)
def create_saved(payload: SavedConfigurationInput, service: Service, evaluator: Evaluator):
    return service.create(payload, evaluator)


@router.put(
    "/{config_id}",
    response_model=SavedConfiguration,
    dependencies=[Depends(require_trusted_origin)],
)
def update_saved(
    config_id: UUID, payload: SavedConfigurationInput, service: Service, evaluator: Evaluator
):
    return service.update(config_id, payload, evaluator)


@router.delete("/{config_id}", status_code=204, dependencies=[Depends(require_trusted_origin)])
def delete_saved(config_id: UUID, service: Service) -> Response:
    service.delete(config_id)
    return Response(status_code=204, headers={"Cache-Control": "no-store"})


@router.post(
    "/{config_id}/evaluate",
    response_model=ConfiguratorEvaluateResponse,
    dependencies=[Depends(require_trusted_origin)],
)
def evaluate_saved(config_id: UUID, service: Service, evaluator: Evaluator):
    return service.evaluate(config_id, evaluator)
