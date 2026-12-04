"""Validated identities and CSRF protection for HttpOnly cookie authentication."""

from dataclasses import dataclass, field
from typing import Annotated

from fastapi import Depends, Request, Response

from app.core.config import Settings, get_settings
from app.core.exceptions import AppError
from app.integrations.account_gateway import AccountGateway, get_account_gateway
from app.schemas.account import AccountUser

ACCESS_COOKIE = "smartpc_access"
REFRESH_COOKIE = "smartpc_refresh"
SIGNUP_VERIFIER_COOKIE = "smartpc_signup_verifier"
SIGNUP_VERIFIER_PATH = "/api/v1/auth/confirm"


def require_trusted_origin(
    request: Request,
    settings: Annotated[Settings, Depends(get_settings)],
) -> None:
    if (
        request.headers.get("origin") not in settings.cors_origins
        or request.headers.get("x-smartpc-request") != "1"
    ):
        raise AppError("Origen de solicitud no permitido.", status_code=403, code="csrf_rejected")


def secure_session_cookies(settings: Settings) -> bool:
    return settings.app_env not in {"development", "test"}


def set_session_cookies(response: Response, session: dict, settings: Settings) -> None:
    response.headers["Cache-Control"] = "no-store"
    secure = secure_session_cookies(settings)
    response.set_cookie(
        ACCESS_COOKIE,
        session["access_token"],
        httponly=True,
        secure=secure,
        samesite="lax",
        path="/api/v1",
        max_age=int(session.get("expires_in", 3600)),
    )
    response.set_cookie(
        REFRESH_COOKIE,
        session["refresh_token"],
        httponly=True,
        secure=secure,
        samesite="lax",
        path="/api/v1/auth",
        max_age=60 * 60 * 24 * 7,
    )


def clear_session_cookies(response: Response) -> None:
    response.delete_cookie(ACCESS_COOKIE, path="/api/v1")
    response.delete_cookie(REFRESH_COOKIE, path="/api/v1/auth")
    response.headers["Cache-Control"] = "no-store"


@dataclass(frozen=True)
class AccountIdentity:
    user: AccountUser
    token: str = field(repr=False)
    is_admin: bool = False


def require_identity(
    request: Request,
    gateway: Annotated[AccountGateway, Depends(get_account_gateway)],
) -> AccountIdentity:
    token = request.cookies.get(ACCESS_COOKIE)
    if not token:
        raise AppError(
            "Inicia sesión para continuar.", status_code=401, code="authentication_required"
        )
    # Auth server validates JWT; never trust decoded claims or user_metadata as identity.
    user = gateway.request("GET", "/auth/v1/user", token=token)
    account = AccountUser.from_provider(user)
    return AccountIdentity(account, token, account.is_admin)


def require_admin(
    identity: Annotated[AccountIdentity, Depends(require_identity)],
) -> AccountIdentity:
    if not identity.is_admin:
        raise AppError(
            "Acceso reservado a administradores.", status_code=403, code="admin_required"
        )
    return identity
