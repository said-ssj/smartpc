"""Registration, login, refresh and logout. Passwords/tokens never appear in responses."""

import base64
import hashlib
import secrets
from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import JSONResponse

from app.core.account_security import (
    REFRESH_COOKIE,
    SIGNUP_VERIFIER_COOKIE,
    SIGNUP_VERIFIER_PATH,
    AccountIdentity,
    clear_session_cookies,
    require_identity,
    require_trusted_origin,
    secure_session_cookies,
    set_session_cookies,
)
from app.core.exceptions import AppError
from app.integrations.account_gateway import AccountGateway, get_account_gateway
from app.schemas.account import AccountSession, AccountUser, Credentials, EmailConfirmation

router = APIRouter(prefix="/auth", tags=["account"])
Gateway = Annotated[AccountGateway, Depends(get_account_gateway)]


@router.post(
    "/register", response_model=AccountSession, dependencies=[Depends(require_trusted_origin)]
)
def register(payload: Credentials, response: Response, gateway: Gateway) -> AccountSession:
    verifier = secrets.token_urlsafe(48)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest())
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
            "code_challenge": challenge.decode().rstrip("="),
            "code_challenge_method": "s256",
        },
    )
    response.headers["Cache-Control"] = "no-store"
    if result.get("access_token"):
        set_session_cookies(response, result, gateway.settings)
        return AccountSession(user=AccountUser.from_provider(result["user"]))
    response.set_cookie(
        SIGNUP_VERIFIER_COOKIE,
        verifier,
        httponly=True,
        secure=secure_session_cookies(gateway.settings),
        samesite="lax",
        path=SIGNUP_VERIFIER_PATH,
        max_age=3600,
    )
    return AccountSession(message="Revisa tu correo y abre el enlace en este navegador.")


@router.post(
    "/confirm", response_model=AccountSession, dependencies=[Depends(require_trusted_origin)]
)
def confirm(
    payload: EmailConfirmation, request: Request, response: Response, gateway: Gateway
) -> AccountSession:
    verifier = request.cookies.get(SIGNUP_VERIFIER_COOKIE)
    if not verifier:
        raise AppError(
            "Inicia sesión para continuar si ya confirmaste tu correo.",
            status_code=401,
            code="confirmation_browser_mismatch",
        )
    try:
        result = gateway.request(
            "POST",
            "/auth/v1/token",
            params={"grant_type": "pkce"},
            body={"auth_code": payload.auth_code.get_secret_value(), "code_verifier": verifier},
        )
    except AppError as exc:
        if exc.status_code == 401:
            raise AppError(
                "El enlace venció o ya se usó. Si confirmaste tu correo, inicia sesión.",
                status_code=401,
                code="invalid_confirmation_link",
            ) from exc
        raise
    response.delete_cookie(SIGNUP_VERIFIER_COOKIE, path=SIGNUP_VERIFIER_PATH)
    set_session_cookies(response, result, gateway.settings)
    return AccountSession(user=AccountUser.from_provider(result["user"]))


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
