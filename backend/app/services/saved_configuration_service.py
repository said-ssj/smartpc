"""Saved selection use cases. All updates are validated against the current catalog/motor."""

from uuid import UUID

from app.repositories.saved_configuration_repository import SavedConfigurationRepository
from app.schemas.account import SavedConfigurationInput
from app.services.configurator_service import ConfiguratorService


class SavedConfigurationService:
    def __init__(self, repository: SavedConfigurationRepository) -> None:
        self.repository = repository

    def list(self, offset: int):
        return self.repository.list(offset)

    def get(self, config_id: UUID):
        return self.repository.get(config_id)

    def delete(self, config_id: UUID) -> None:
        self.repository.delete(config_id)

    def create(self, payload: SavedConfigurationInput, evaluator: ConfiguratorService):
        evaluator.evaluate(payload.selection)
        return self.repository.create(payload)

    def update(
        self, config_id: UUID, payload: SavedConfigurationInput, evaluator: ConfiguratorService
    ):
        self.repository.get(config_id)
        evaluator.evaluate(payload.selection)
        return self.repository.update(config_id, payload)

    def evaluate(self, config_id: UUID, evaluator: ConfiguratorService):
        return evaluator.evaluate(self.repository.get(config_id).selection)
