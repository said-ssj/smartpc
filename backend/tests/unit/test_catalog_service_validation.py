"""Unit tests for catalog service filter validation, private DTO isolation, and 503 guard."""

from __future__ import annotations

from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.database import reset_engine
from app.core.exceptions import AppError
from app.functional.technical_dictionary import (
    is_private_attribute_code,
    is_public_filter_code,
)
from app.main import create_app
from app.services.catalog_service import CatalogService


def test_private_attribute_codes_are_blocked_while_public_memory_types_remain_allowed() -> None:
    private_codes = (
        "CATALOG_TECH_TYPE",
        "CATALOG_TECH_STATUS",
        "CATALOG_TECH_SOURCE",
        "CATALOG_TECH_BOARD_INTERNAL_NOTES",
        "CATALOG_TECH_MOUSE_INTERNAL_NOTES",
        "CATALOG_TECH_CPU_POWER_NOTES",
        "CATALOG_TECH_GPU_POWER_NOTES",
        "CATALOG_TECH_MOUSE_VARIANT_NOTES",
    )
    for code in private_codes:
        assert is_private_attribute_code(code) is True
        assert is_public_filter_code(code) is False

    public_type_codes = (
        "CATALOG_TECH_BOARD_MEMORY_TYPE",
        "CATALOG_TECH_CPU_MEMORY_TYPE",
        "CATALOG_TECH_GPU_MEMORY_TYPE",
        "CATALOG_TECH_RAM_MEMORY_TYPE",
        "CATALOG_TECH_STORAGE_DRIVE_TYPE",
    )
    for code in public_type_codes:
        assert is_private_attribute_code(code) is False
        assert is_public_filter_code(code) is True


def test_catalog_service_rejects_invalid_ranges_and_forbidden_attribute_filters() -> None:
    service = CatalogService(repository=None)  # type: ignore[arg-type]

    with pytest.raises(AppError) as exc_price:
        service.list_products(min_price=Decimal("500.00"), max_price=Decimal("200.00"))
    assert exc_price.value.code == "invalid_price_range"

    with pytest.raises(AppError) as exc_internal:
        service.list_products(attr_text=["CATALOG_TECH_MOUSE_INTERNAL_NOTES:secret"])
    assert exc_internal.value.code == "forbidden_attribute_filter"

    with pytest.raises(AppError) as exc_variant:
        service.list_products(attr_text=["CATALOG_TECH_MOUSE_VARIANT_NOTES:edition"])
    assert exc_variant.value.code == "forbidden_attribute_filter"

    with pytest.raises(AppError) as exc_type:
        service.list_products(attr_min=["CATALOG_TECH_CPU_SOCKET:10"])
    assert exc_type.value.code == "invalid_attribute_filter_type"

    with pytest.raises(AppError) as exc_num_range:
        service.list_products(
            attr_min=["CATALOG_TECH_CPU_CORES:16"],
            attr_max=["CATALOG_TECH_CPU_CORES:8"],
        )
    assert exc_num_range.value.code == "invalid_attribute_range"


def test_catalog_endpoints_return_503_when_database_url_is_not_configured() -> None:
    reset_engine()
    settings = Settings(_env_file=None, APP_ENV="test", DATABASE_URL=None)
    app = create_app(settings=settings)
    client = TestClient(app)

    health_resp = client.get("/api/v1/health")
    assert health_resp.status_code == 200

    catalog_resp = client.get("/api/v1/catalog/products")
    assert catalog_resp.status_code == 503
    assert catalog_resp.json()["error"]["code"] == "service_not_configured"
