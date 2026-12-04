"""Unit and HTTP contract tests for Phase 4B configurator API validation and failure modes."""

from __future__ import annotations

from collections.abc import Generator, Mapping, Sequence
from decimal import Decimal
from types import SimpleNamespace
from typing import Any
from uuid import UUID, uuid4

from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from app.api.v1.routers.configurator import get_configurator_service, get_prolog_engine
from app.core.config import Settings
from app.core.database import get_db_session, reset_engine
from app.functional.compatibility_contract import (
    ChipsetMatrixEntry,
    CompatibilityEvaluationResult,
    NormalizedComponent,
)
from app.functional.component_roles import ComponentRole
from app.functional.recommendation_contract import (
    PricedCandidateComponent,
    PrologRecommendationResult,
    RecommendationProfileSpec,
)
from app.logic.engine import (
    PrologEngine,
    PrologEvaluationError,
    PrologMode,
    PrologTimeoutError,
)
from app.main import create_app
from app.schemas.configurator import ConfiguratorEvaluateRequest, ConfiguratorItemRequest
from app.services.configurator_service import (
    ConfiguratorService,
    _build_pricing_summary,
    _build_ram_kit_metadata,
)


class _DummyRepository:
    def __init__(self, products: dict[UUID, Any] | None = None) -> None:
        self._products = products or {}

    def fetch_products_by_ids(self, product_ids: Sequence[UUID]) -> dict[UUID, Any]:
        return {pid: self._products[pid] for pid in product_ids if pid in self._products}

    def fetch_chipset_matrix(self) -> list[Any]:
        return []


class _FailingPrologEngine(PrologEngine):
    def __init__(self, exc: Exception) -> None:
        self._exc = exc

    @property
    def mode(self) -> PrologMode:
        return "janus"

    def verify_engine_ready(self) -> bool:
        return True

    def verify_smoke_add(self, left: int, right: int) -> int:
        return left + right

    def evaluate_compatibility(
        self,
        components: Sequence[NormalizedComponent],
        chipset_matrix: Sequence[ChipsetMatrixEntry] = (),
        *,
        timeout_seconds: float = 3.0,
    ) -> CompatibilityEvaluationResult:
        raise self._exc

    def recommend_configurations(
        self,
        *,
        budget_pen: Decimal,
        profile: RecommendationProfileSpec,
        candidates_by_role: Mapping[ComponentRole, Sequence[PricedCandidateComponent]],
        chipset_matrix: Sequence[ChipsetMatrixEntry] = (),
        max_alternatives: int = 3,
        max_nodes: int = 15000,
        timeout_seconds: float = 5.0,
        soft_time_limit_seconds: float | None = None,
    ) -> PrologRecommendationResult:
        raise self._exc


def test_configurator_returns_503_service_not_configured_when_database_url_missing() -> None:
    reset_engine()
    settings = Settings(_env_file=None, APP_ENV="test", DATABASE_URL=None)
    app = create_app(settings=settings)
    client = TestClient(app)

    resp = client.post("/api/v1/configurator/evaluate", json={"items": []})
    assert resp.status_code == 503
    assert resp.json()["error"]["code"] == "service_not_configured"


def test_configurator_returns_distinct_503_database_unavailable_without_leaking_sql() -> None:
    settings = Settings(_env_file=None, APP_ENV="test", DATABASE_URL=None)
    app = create_app(settings=settings)

    def _broken_db() -> Generator[Any, None, None]:
        raise OperationalError(
            "SELECT * FROM smartpc.productos WHERE secret_dsn='postgres://user:pass@host'",
            {},
            Exception("connection refused"),
        )
        yield  # pragma: no cover

    app.dependency_overrides[get_db_session] = _broken_db
    client = TestClient(app)

    resp = client.post("/api/v1/configurator/evaluate", json={"items": []})
    assert resp.status_code == 503
    body = resp.json()
    assert body["error"]["code"] == "database_unavailable"
    assert "smartpc.productos" not in body["error"]["message"]
    assert "postgres://" not in body["error"]["message"]


def test_configurator_returns_distinct_errors_for_prolog_unavailable_timeout_and_failure() -> None:
    settings = Settings(_env_file=None, APP_ENV="test", DATABASE_URL=None)

    def _make_client(engine: PrologEngine | None) -> TestClient:
        app = create_app(settings=settings)
        app.dependency_overrides[get_configurator_service] = lambda: ConfiguratorService(
            repository=_DummyRepository(),  # type: ignore[arg-type]
            prolog_engine=engine,
        )
        app.dependency_overrides[get_prolog_engine] = lambda: engine
        return TestClient(app)

    # 1. Engine unavailable -> 503 compatibility_engine_unavailable
    r_unavail = _make_client(None).post("/api/v1/configurator/evaluate", json={"items": []})
    assert r_unavail.status_code == 503
    assert r_unavail.json()["error"]["code"] == "compatibility_engine_unavailable"

    # 2. Engine timeout -> 504 compatibility_engine_timeout
    r_timeout = _make_client(_FailingPrologEngine(PrologTimeoutError("timed out"))).post(
        "/api/v1/configurator/evaluate", json={"items": []}
    )
    assert r_timeout.status_code == 504
    assert r_timeout.json()["error"]["code"] == "compatibility_engine_timeout"

    # 3. Engine runtime failure -> 502 compatibility_engine_error (NEVER compatible/200!)
    r_err = _make_client(_FailingPrologEngine(PrologEvaluationError("internal prolog boom"))).post(
        "/api/v1/configurator/evaluate", json={"items": []}
    )
    assert r_err.status_code == 502
    assert r_err.json()["error"]["code"] == "compatibility_engine_error"
    assert "boom" not in r_err.json()["error"]["message"]


def test_configurator_rejects_manipulated_client_fields_invalid_uuid_and_cardinality() -> None:
    settings = Settings(_env_file=None, APP_ENV="test", DATABASE_URL=None)
    app = create_app(settings=settings)
    app.dependency_overrides[get_configurator_service] = lambda: ConfiguratorService(
        repository=_DummyRepository(),  # type: ignore[arg-type]
        prolog_engine=None,
    )
    client = TestClient(app)

    # Manipulated extra price field -> 422
    r_extra = client.post(
        "/api/v1/configurator/evaluate",
        json={
            "items": [
                {
                    "product_id": str(uuid4()),
                    "role": "CPU",
                    "quantity": 1,
                    "unit_price_pen": "0.01",
                }
            ]
        },
    )
    assert r_extra.status_code == 422

    # Invalid UUID -> 422
    r_uuid = client.post(
        "/api/v1/configurator/evaluate",
        json={"items": [{"product_id": "not-a-uuid", "role": "CPU", "quantity": 1}]},
    )
    assert r_uuid.status_code == 422

    # Negative budget -> 422
    r_budget = client.post(
        "/api/v1/configurator/evaluate",
        json={"items": [], "budget_pen": "-100.00"},
    )
    assert r_budget.status_code == 422

    # Duplicate product_id -> 400 duplicate_product_id
    dup_id = str(uuid4())
    r_dup = client.post(
        "/api/v1/configurator/evaluate",
        json={
            "items": [
                {"product_id": dup_id, "role": "RAM", "quantity": 1},
                {"product_id": dup_id, "role": "RAM", "quantity": 1},
            ]
        },
    )
    assert r_dup.status_code == 400
    assert r_dup.json()["error"]["code"] == "duplicate_product_id"

    # Two CPUs -> 400 role_cardinality_exceeded
    r_two_cpu = client.post(
        "/api/v1/configurator/evaluate",
        json={
            "items": [
                {"product_id": str(uuid4()), "role": "CPU", "quantity": 1},
                {"product_id": str(uuid4()), "role": "CPU", "quantity": 1},
            ]
        },
    )
    assert r_two_cpu.status_code == 400
    assert r_two_cpu.json()["error"]["code"] == "role_cardinality_exceeded"

    # CPU with quantity=2 -> 400 invalid_role_quantity
    r_cpu_qty = client.post(
        "/api/v1/configurator/evaluate",
        json={"items": [{"product_id": str(uuid4()), "role": "CPU", "quantity": 2}]},
    )
    assert r_cpu_qty.status_code == 400
    assert r_cpu_qty.json()["error"]["code"] == "invalid_role_quantity"

    # RAM total kits > 4 -> 400 role_cardinality_exceeded
    r_ram_over = client.post(
        "/api/v1/configurator/evaluate",
        json={
            "items": [
                {"product_id": str(uuid4()), "role": "RAM", "quantity": 3},
                {"product_id": str(uuid4()), "role": "RAM", "quantity": 2},
            ]
        },
    )
    assert r_ram_over.status_code == 400
    assert r_ram_over.json()["error"]["code"] == "role_cardinality_exceeded"


def test_exact_decimal_budget_boundary_and_ram_kit_metadata_limitation() -> None:
    # Exact Decimal boundary (0.10 + 0.20 == 0.30, zero float drift)
    subtotal = Decimal("0.10") + Decimal("0.20")
    exact_fit = _build_pricing_summary(
        subtotal_pen=subtotal,
        total_units=2,
        budget_pen=Decimal("0.30"),
    )
    assert exact_fit.within_budget is True
    assert exact_fit.budget_delta_pen == Decimal("0.00")
    assert exact_fit.budget_excess_pen == Decimal("0.00")

    over_by_one_cent = _build_pricing_summary(
        subtotal_pen=Decimal("2500.01"),
        total_units=5,
        budget_pen=Decimal("2500.00"),
    )
    assert over_by_one_cent.within_budget is False
    assert over_by_one_cent.budget_delta_pen == Decimal("-0.01")
    assert over_by_one_cent.budget_excess_pen == Decimal("0.01")

    # RAM kit with missing modules metadata informs limitation explicitly
    ram_incomplete = NormalizedComponent(
        product_id=uuid4(),
        role=ComponentRole.RAM,
        quantity=2,
        name="Kit RAM Sin Modulos",
        attributes={},
    )
    meta = _build_ram_kit_metadata(ram_incomplete, quantity=2)
    assert meta.modules_per_kit is None
    assert meta.kit_capacity_gb is None
    assert meta.limitation_note is not None
    assert "no registra" in meta.limitation_note

    # RAM kit with 32 GB (2x16 GB) and quantity=2 -> 64 GB total (NOT 128 GB!) and 4 modules
    ram_complete = NormalizedComponent(
        product_id=uuid4(),
        role=ComponentRole.RAM,
        quantity=2,
        name="Kit 32GB (2x16GB)",
        attributes={
            "capacity_gb": SimpleNamespace(value=Decimal("32")),  # type: ignore[dict-item]
            "modules": SimpleNamespace(value=Decimal("2")),  # type: ignore[dict-item]
        },
    )
    meta_ok = _build_ram_kit_metadata(ram_complete, quantity=2)
    assert meta_ok.kit_capacity_gb == Decimal("32")
    assert meta_ok.modules_per_kit == 2
    assert meta_ok.total_capacity_gb == Decimal("64")
    assert meta_ok.total_modules == 4
    assert meta_ok.limitation_note is None

    # Smoke check Pydantic request accepts valid partial items
    req = ConfiguratorEvaluateRequest(
        items=[ConfiguratorItemRequest(product_id=uuid4(), role=ComponentRole.CPU, quantity=1)],
        budget_pen=Decimal("3500.00"),
    )
    assert req.budget_pen == Decimal("3500.00")
