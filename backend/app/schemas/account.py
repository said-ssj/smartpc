"""Public account and saved configuration contracts; no tokens in responses."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, SecretStr, field_validator

from app.schemas.configurator import ConfiguratorEvaluateRequest


class Credentials(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: str = Field(min_length=3, max_length=254)
    password: SecretStr = Field(min_length=10, max_length=128)

    @field_validator("email")
    @classmethod
    def valid_email(cls, value: str) -> str:
        value = value.strip()
        if value.count("@") != 1 or any(c.isspace() for c in value):
            raise ValueError("Ingresa un correo válido.")
        local, domain = value.split("@")
        if not local or "." not in domain or domain.startswith(".") or domain.endswith("."):
            raise ValueError("Ingresa un correo válido.")
        return value


class EmailConfirmation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    auth_code: SecretStr = Field(min_length=1, max_length=256)


class AccountUser(BaseModel):
    id: UUID
    email: str | None = None
    is_admin: bool = False

    @classmethod
    def from_provider(cls, user: dict) -> "AccountUser":
        return cls(
            id=user["id"],
            email=user.get("email"),
            is_admin=(user.get("app_metadata") or {}).get("smartpc_role") == "admin",
        )


class AccountSession(BaseModel):
    user: AccountUser | None = None
    message: str | None = None


class SavedConfigurationInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1, max_length=100)
    selection: ConfiguratorEvaluateRequest

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        value = value.strip()
        if not value or any(ord(c) < 32 for c in value):
            raise ValueError("El nombre no puede estar vacío ni contener controles.")
        return value


class SavedConfiguration(SavedConfigurationInput):
    id: UUID
    created_at: datetime
    updated_at: datetime
