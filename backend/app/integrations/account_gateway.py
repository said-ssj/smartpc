"""Per-request Supabase Auth/Data API gateway, using only the user's JWT and public key."""

from collections.abc import Iterator
from typing import Annotated, Any

import httpx
from fastapi import Depends

from app.core.config import Settings, get_settings
from app.core.exceptions import AppError, ServiceNotConfiguredError


class AccountGateway:
    def __init__(self, settings: Settings, client: httpx.Client) -> None:
        if not settings.is_supabase_configured:
            raise ServiceNotConfiguredError("account")
        self.settings = settings
        self.client = client

    def request(
        self,
        method: str,
        path: str,
        *,
        token: str | None = None,
        body: dict[str, Any] | None = None,
        params: dict[str, str] | None = None,
    ) -> Any:
        headers = {"apikey": self.settings.supabase_publishable_key or ""}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        if path.startswith("/rest/"):
            headers["Prefer"] = "return=representation"
        try:
            response = self.client.request(
                method,
                f"{self.settings.supabase_url}{path}",
                headers=headers,
                json=body,
                params=params,
            )
        except httpx.RequestError as exc:
            raise AppError(
                "Servicio de cuentas no disponible.", status_code=503, code="account_unavailable"
            ) from exc
        if response.is_error:
            if response.status_code == 429:
                raise AppError(
                    "Demasiados intentos. Espera antes de reintentar.",
                    status_code=429,
                    code="account_rate_limited",
                )
            if response.status_code >= 500:
                raise AppError(
                    "Servicio de cuentas no disponible.",
                    status_code=503,
                    code="account_unavailable",
                )
            if path.startswith("/auth/"):
                raise AppError(
                    "Credenciales no válidas, correo sin confirmar o sesión vencida.",
                    status_code=401,
                    code="authentication_required",
                )
            raise AppError(
                "No se pudo guardar la configuración.",
                status_code=400,
                code="configuration_storage_error",
            )
        return response.json() if response.content else None


def get_account_gateway(
    settings: Annotated[Settings, Depends(get_settings)],
) -> Iterator[AccountGateway]:
    with httpx.Client(timeout=10.0, follow_redirects=False) as client:
        yield AccountGateway(settings, client)
