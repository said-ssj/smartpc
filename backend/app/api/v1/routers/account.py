"""Registration, login, refresh and logout. Passwords/tokens never appear in responses."""

from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import JSONResponse

from app.core.account_security import (
    REFRESH_COOKIE,
    AccountIdentity,
    clear_session_cookies,
    require_identity,
    require_trusted_origin,
    set_session_cookies,
)
from app.core.exceptions import AppError
from app.integrations.account_gateway import AccountGateway, get_account_gateway
from app.schemas.account import AccountSession, AccountUser, Credentials

router = APIRouter(prefix="/auth", tags=["account"])
Gateway = Annotated[AccountGateway, Depends(get_account_gateway)]


@router.post(
    "/register", response_model=AccountSession, dependencies=[Depends(require_trusted_origin)]
)
def register(payload: Credentials, response: Response, gateway: Gateway) -> AccountSession:
    result = gateway.request(
        "POST",
        "/auth/v1/signup",
        **(
            {"params": {"redirect_to": gateway.settings.auth_email_redirect_url}}
            if gateway.settings.auth_email_redirect_url
            else {}
        ),
        body={
            "email": payload.email,
            "password": payload.password.get_secret_value(),
        },
    )
    response.headers["Cache-Control"] = "no-store"
    if result.get("access_token"):
        set_session_cookies(response, result, gateway.settings)
        return AccountSession(user=AccountUser.from_provider(result["user"]))
    return AccountSession(message="Revisa tu correo para confirmar el registro y luego ingresa.")


@router.post(
    "/login", response_model=AccountSession, dependencies=[Depends(require_trusted_origin)]
)
def login(payload: Credentials, response: Response, gateway: Gateway) -> AccountSession:
    result = gateway.request(
        "POST",
        "/auth/v1/token",
        params={"grant_type": "password"},
        body={"email": payload.email, "password": payload.password.get_secret_value()},
    )
    set_session_cookies(response, result, gateway.settings)
    return AccountSession(user=AccountUser.from_provider(result["user"]))


@router.get("/session", response_model=AccountSession)
def session(
    response: Response, identity: Annotated[AccountIdentity, Depends(require_identity)]
) -> AccountSession:
    response.headers["Cache-Control"] = "no-store"
    return AccountSession(user=identity.user)


@router.post(
    "/refresh", response_model=AccountSession, dependencies=[Depends(require_trusted_origin)]
)
def refresh(request: Request, response: Response, gateway: Gateway) -> AccountSession:
    token = request.cookies.get(REFRESH_COOKIE)
    if not token:
        raise AppError(
            "Inicia sesión para continuar.", status_code=401, code="authentication_required"
        )
    result = gateway.request(
        "POST",
        "/auth/v1/token",
        params={"grant_type": "refresh_token"},
        body={"refresh_token": token},
    )
    set_session_cookies(response, result, gateway.settings)
    return AccountSession(user=AccountUser.from_provider(result["user"]))


@router.post("/logout", dependencies=[Depends(require_trusted_origin)])
def logout(request: Request, gateway: Gateway) -> Response:
    message = "Sesión cerrada en este navegador."
    token = request.cookies.get("smartpc_access")
    if token:
        try:
            gateway.request("POST", "/auth/v1/logout", token=token, params={"scope": "local"})
        except AppError as exc:
            if exc.status_code != 401:
                message = (
                    "Sesión local cerrada. El proveedor no pudo revocar la sesión remota; "
                    "sus tokens dejarán de servir al vencer."
                )
    response = JSONResponse({"user": None, "message": message})
    clear_session_cookies(response)
    return response
