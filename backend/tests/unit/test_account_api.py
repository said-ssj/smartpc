"""Account boundary tests using a deterministic Auth/Data API transport, not real users."""

import json
from unittest.mock import Mock
from uuid import UUID

import httpx
import pytest
from fastapi.testclient import TestClient

from app.api.v1.routers.configurator import get_configurator_service
from app.core.config import Settings
from app.core.exceptions import AppError
from app.integrations.account_gateway import AccountGateway, get_account_gateway
from app.main import create_app

USER_A = "00000000-0000-0000-0000-000000000001"
USER_B = "00000000-0000-0000-0000-000000000002"
CONFIG_ID = "00000000-0000-0000-0000-000000000003"
HEADERS = {"Origin": "http://localhost:4201", "X-SmartPC-Request": "1"}


@pytest.fixture
def account_client():
    settings = Settings(
        _env_file=None,
        APP_ENV="test",
        SUPABASE_URL="https://example.test",
        SUPABASE_PUBLISHABLE_KEY="public-test",
        DATABASE_URL=None,
        CORS_ORIGINS=["http://localhost:4201"],
    )
    rows = {}

    def transport(request: httpx.Request):
        path = request.url.path
        body = json.loads(request.content) if request.content else {}
        token = request.headers.get("authorization", "").removeprefix("Bearer ")
        owner = USER_A if token in {"access-a", "access-new"} else USER_B
        if path == "/auth/v1/signup":
            assert body["code_challenge_method"] == "s256"
            assert len(body["code_challenge"]) == 43
            return httpx.Response(200, json={"user": {"id": USER_A}})
        if path == "/auth/v1/token" and request.url.params["grant_type"] == "pkce":
            if body != {"auth_code": "confirmation-code", "code_verifier": "signup-verifier"}:
                return httpx.Response(403, json={"code": "otp_expired"})
            return httpx.Response(
                200,
                json={
                    "access_token": "access-new",
                    "refresh_token": "refresh-new",
                    "expires_in": 300,
                    "user": {"id": USER_A, "email": "owner@example.test"},
                },
            )
        if path == "/auth/v1/token":
            if body.get("password") == "wrong-password":
                return httpx.Response(400, json={"error": "private provider error"})
            return httpx.Response(
                200,
                json={
                    "access_token": "access-new",
                    "refresh_token": "refresh-new",
                    "expires_in": 300,
                    "user": {"id": USER_A, "email": "owner@example.test"},
                },
            )
        if path == "/auth/v1/user":
            if token == "expired":
                return httpx.Response(401, json={})
            return httpx.Response(
                200,
                json={
                    "id": owner,
                    "email": "owner@example.test",
                    "app_metadata": {"smartpc_role": "admin"} if token == "admin-test" else {},
                    "user_metadata": {"smartpc_role": "admin"},
                },
            )
        if path == "/auth/v1/logout":
            return httpx.Response(204)
        if path == "/rest/v1/smartpc_configurations":
            assert request.url.params["user_id"] == f"eq.{owner}"
            if request.method == "POST":
                assert body["user_id"] == owner
                rows[CONFIG_ID] = {
                    **body,
                    "id": CONFIG_ID,
                    "created_at": "2026-12-03T00:00:00Z",
                    "updated_at": "2026-12-03T00:00:00Z",
                }
                return httpx.Response(
                    201, json=[{k: v for k, v in rows[CONFIG_ID].items() if k != "user_id"}]
                )
            row = rows.get(CONFIG_ID)
            result = [row] if row and row["user_id"] == owner else []
            if request.method == "PATCH" and result:
                row.update(body)
            if request.method == "DELETE" and result:
                del rows[CONFIG_ID]
            return httpx.Response(
                200, json=[{k: v for k, v in row.items() if k != "user_id"} for row in result]
            )
        raise AssertionError(path)

    app = create_app(settings)
    with httpx.Client(transport=httpx.MockTransport(transport)) as client:
        gateway = AccountGateway(settings, client)
        app.dependency_overrides[get_account_gateway] = lambda: gateway
        evaluator = Mock()
        app.dependency_overrides[get_configurator_service] = lambda: evaluator
        with TestClient(app) as api:
            yield api, evaluator


def test_admin_checks_provider_role_and_csrf(account_client):
    api, _ = account_client
    assert api.get("/api/v1/admin/access").status_code == 401
    api.cookies.set("smartpc_access", "access-a")
    assert api.get("/api/v1/admin/access").status_code == 403
    assert api.get("/api/v1/admin/dashboard").status_code == 403
    api.cookies.set("smartpc_access", "admin-test")
    assert api.get("/api/v1/admin/access").status_code == 200
    assert api.post("/api/v1/admin/products", json={}).status_code == 403
    assert api.post("/api/v1/admin/products", json={}, headers=HEADERS).status_code == 422


def test_login_refresh_and_logout_use_httponly_cookies_without_token_response(account_client):
    api, _ = account_client
    response = api.post(
        "/api/v1/auth/login",
        headers=HEADERS,
        json={"email": "owner@example.test", "password": "long-password"},
    )
    assert response.status_code == 200
    assert response.json()["user"]["id"] == USER_A
    assert "access_token" not in response.text and "refresh_token" not in response.text
    assert all("HttpOnly" in value for value in response.headers.get_list("set-cookie"))
    assert api.get("/api/v1/auth/session").status_code == 200
    assert api.post("/api/v1/auth/refresh", headers=HEADERS).status_code == 200
    assert api.post("/api/v1/auth/logout", headers=HEADERS).status_code == 200
    assert api.get("/api/v1/auth/session").status_code == 401


def test_registration_requires_confirmation_and_never_invents_authenticated_session(account_client):
    api, _ = account_client
    response = api.post(
        "/api/v1/auth/register",
        headers=HEADERS,
        json={"email": "owner@example.test", "password": "long-password"},
    )
    assert response.status_code == 200 and response.json()["user"] is None
    (cookie,) = response.headers.get_list("set-cookie")
    assert cookie.startswith("smartpc_signup_verifier=") and "HttpOnly" in cookie


def test_confirmation_sets_session_and_rejects_invalid_or_cross_origin_links(account_client):
    api, _ = account_client
    data = {"auth_code": "confirmation-code"}
    assert api.post("/api/v1/auth/confirm", json=data).status_code == 403
    assert api.post("/api/v1/auth/confirm", headers=HEADERS, json=data).status_code == 401
    api.cookies.set("smartpc_signup_verifier", "signup-verifier", path="/api/v1/auth/confirm")
    expired = api.post("/api/v1/auth/confirm", headers=HEADERS, json={"auth_code": "expired-code"})
    assert expired.status_code == 401
    assert expired.json()["error"]["code"] == "invalid_confirmation_link"
    assert not expired.headers.get_list("set-cookie")
    confirmed = api.post("/api/v1/auth/confirm", headers=HEADERS, json=data)
    assert confirmed.status_code == 200
    assert confirmed.json()["user"]["id"] == USER_A
    assert len(confirmed.headers.get_list("set-cookie")) == 3
    assert "access_token" not in confirmed.text and "refresh_token" not in confirmed.text


def test_csrf_and_invalid_password_do_not_leak_credentials(account_client):
    api, _ = account_client
    data = {"email": "owner@example.test", "password": "wrong-password"}
    assert api.post("/api/v1/auth/login", json=data).status_code == 403
    assert (
        api.post(
            "/api/v1/auth/login", headers={**HEADERS, "Origin": "https://evil.test"}, json=data
        ).status_code
        == 403
    )
    response = api.post("/api/v1/auth/login", headers=HEADERS, json=data)
    assert response.status_code == 401 and "private provider error" not in response.text
    response = api.post(
        "/api/v1/auth/login", headers=HEADERS, json={"email": "invalid", "password": "sensitive"}
    )
    assert response.status_code == 422 and "sensitive" not in response.text


def test_saved_crud_and_cross_owner_not_found(account_client):
    api, evaluator = account_client
    assert api.get("/api/v1/configurations").status_code == 401
    api.cookies.set("smartpc_access", "access-a", path="/api/v1")
    payload = {"name": "Mi PC", "selection": {"items": [], "budget_pen": "3500.00"}}
    assert (
        api.post(
            "/api/v1/configurations", headers=HEADERS, json={**payload, "user_id": USER_B}
        ).status_code
        == 422
    )
    response = api.post("/api/v1/configurations", headers=HEADERS, json=payload)
    assert response.status_code == 201
    evaluator.evaluate.assert_called_once()
    assert len(api.get("/api/v1/configurations").json()) == 1
    url = f"/api/v1/configurations/{CONFIG_ID}"
    api.cookies.set("smartpc_access", "access-b", path="/api/v1")
    assert api.get(url).status_code == 404
    assert api.put(url, headers=HEADERS, json=payload).status_code == 404
    assert api.delete(url, headers=HEADERS).status_code == 404
    api.cookies.set("smartpc_access", "access-a", path="/api/v1")
    assert (
        api.put(url, headers=HEADERS, json={**payload, "name": "PC actualizada"}).status_code == 200
    )
    assert api.delete(url, headers=HEADERS).status_code == 204
    assert api.get(url).status_code == 404


def test_configuration_payload_does_not_accept_client_prices():
    from pydantic import ValidationError

    from app.schemas.account import SavedConfigurationInput

    with pytest.raises(ValidationError):
        SavedConfigurationInput(name="PC", selection={"items": [], "total_pen": "0.01"})
    assert UUID(USER_A)


def test_logout_clears_local_cookies_even_if_provider_is_unreachable(account_client, monkeypatch):
    api, _ = account_client
    gateway = api.app.dependency_overrides[get_account_gateway]()

    def unavailable(*_args, **_kwargs):
        raise AppError("Provider unavailable", status_code=503, code="account_unavailable")

    monkeypatch.setattr(gateway, "request", unavailable)
    api.cookies.set("smartpc_access", "access-a", path="/api/v1")
    response = api.post("/api/v1/auth/logout", headers=HEADERS)
    assert response.status_code == 200
    assert "local" in response.json()["message"]
    assert all("Max-Age=0" in cookie for cookie in response.headers.get_list("set-cookie"))
