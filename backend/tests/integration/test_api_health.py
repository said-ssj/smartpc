"""Integration tests for FastAPI root, health, OpenAPI docs, and CORS."""

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app


def _build_test_client() -> TestClient:
    settings = Settings(
        _env_file=None,
        APP_ENV="test",
        DATABASE_URL=None,
        SUPABASE_URL=None,
        CORS_ORIGINS=["http://localhost:4200"],
    )
    app = create_app(settings=settings)
    return TestClient(app)


def test_root_endpoint_returns_service_metadata() -> None:
    client = _build_test_client()
    response = client.get("/")

    assert response.status_code == 200
    payload = response.json()
    assert payload["service"] == "SmartPC"
    assert payload["status"] == "online"
    assert payload["health_url"] == "/api/v1/health"
    assert payload["docs_url"] == "/docs"


def test_health_endpoint_works_without_supabase_credentials() -> None:
    client = _build_test_client()
    response = client.get("/api/v1/health")

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["service"] == "SmartPC"
    assert payload["subsystems"]["api"]["status"] == "ready"
    assert payload["subsystems"]["database"]["status"] == "pending_configuration"
    assert payload["subsystems"]["supabase"]["status"] == "pending_configuration"
    assert payload["subsystems"]["analytics"]["status"] == "ready"


def test_openapi_and_swagger_ui_are_served() -> None:
    client = _build_test_client()

    openapi_response = client.get("/openapi.json")
    assert openapi_response.status_code == 200
    assert "/api/v1/health" in openapi_response.json()["paths"]

    docs_response = client.get("/docs")
    assert docs_response.status_code == 200
    assert "Swagger UI" in docs_response.text


def test_cors_allows_local_angular_origin() -> None:
    client = _build_test_client()
    response = client.options(
        "/api/v1/health",
        headers={
            "Origin": "http://localhost:4200",
            "Access-Control-Request-Method": "GET",
        },
    )

    assert response.status_code == 200
    assert response.headers.get("access-control-allow-origin") == "http://localhost:4200"
