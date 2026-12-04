"""Owner-scoped persistence over PostgREST. Every operation also passes through RLS."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from app.core.account_security import AccountIdentity
from app.core.exceptions import AppError
from app.integrations.account_gateway import AccountGateway
from app.schemas.account import SavedConfiguration, SavedConfigurationInput


class SavedConfigurationRepository:
    def __init__(self, gateway: AccountGateway, identity: AccountIdentity) -> None:
        self.gateway = gateway
        self.identity = identity

    def _request(
        self,
        method: str,
        *,
        config_id: UUID | None = None,
        body: dict[str, Any] | None = None,
        offset: int = 0,
    ) -> list[dict]:
        params = {
            "select": "id,name,selection,created_at,updated_at",
            "user_id": f"eq.{self.identity.user.id}",
        }
        if config_id:
            params["id"] = f"eq.{config_id}"
        if method == "GET" and config_id is None:
            params.update({"order": "updated_at.desc,id.asc", "limit": "20", "offset": str(offset)})
        return self.gateway.request(
            method,
            "/rest/v1/smartpc_configurations",
            token=self.identity.token,
            params=params,
            body=body,
        )

    def list(self, offset: int) -> list[SavedConfiguration]:
        return [
            SavedConfiguration.model_validate(row) for row in self._request("GET", offset=offset)
        ]

    def get(self, config_id: UUID) -> SavedConfiguration:
        return SavedConfiguration.model_validate(
            self._one(self._request("GET", config_id=config_id))
        )

    def create(self, payload: SavedConfigurationInput) -> SavedConfiguration:
        body = payload.model_dump(mode="json")
        body["user_id"] = str(self.identity.user.id)
        return SavedConfiguration.model_validate(self._one(self._request("POST", body=body)))

    def update(self, config_id: UUID, payload: SavedConfigurationInput) -> SavedConfiguration:
        return SavedConfiguration.model_validate(
            self._one(
                self._request("PATCH", config_id=config_id, body=payload.model_dump(mode="json"))
            )
        )

    def delete(self, config_id: UUID) -> None:
        self._one(self._request("DELETE", config_id=config_id))

    @staticmethod
    def _one(rows: list[dict]) -> dict:
        if not rows:
            raise AppError(
                "Configuración no encontrada.", status_code=404, code="configuration_not_found"
            )
        return rows[0]
