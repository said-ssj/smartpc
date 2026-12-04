"""Unit, concurrency, parity, NumPy, and API contract tests for Phase 5A advisor."""

from __future__ import annotations

import threading
import time
from collections.abc import Generator, Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from decimal import Decimal
from typing import Any
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from app.analytics.recommendation_stats import summarize_numeric_sample
from app.api.v1.routers.advisor import get_advisor_service
from app.api.v1.routers.configurator import get_prolog_engine
from app.core.config import Settings, get_settings
from app.core.database import get_db_session, reset_engine
from app.functional.compatibility_contract import (
    ChipsetMatrixEntry,
    CompatibilityEvaluationResult,
    NormalizedAttributeDatum,
    NormalizedComponent,
)
from app.functional.component_roles import ComponentRole
from app.functional.provenance import DataOrigin, VerificationStatus
from app.functional.recommendation_contract import (
    PricedCandidateComponent,
    PrologRecommendationResult,
    RecommendationProfileRule,
    RecommendationProfileSpec,
    cap_candidates_by_role,
    decimal_pen_to_cents,
    percent_to_basis_points,
)
from app.logic.engine import (
    JanusPrologEngine,
    PrologEngine,
    PrologEvaluationError,
    PrologMode,
    PrologTimeoutError,
    SubprocessPrologEngine,
    detect_swipl_executable,
)
from app.main import create_app
from app.services.advisor_service import AdvisorService
from app.services.configurator_service import ConfiguratorService


def _datum(key: str, value: Any) -> NormalizedAttributeDatum:
    return NormalizedAttributeDatum(
        key=key,
        value=value,
        unit=None,
        original_value=value if not isinstance(value, tuple) else ", ".join(value),
        original_unit=None,
        data_origin=DataOrigin.CATALOGO_COMERCIAL_EAV,
        review_status=VerificationStatus.POR_VERIFICAR,
    )


def _cand(
    role: ComponentRole,
    price_pen: str,
    attrs: dict[str, Any],
    *,
    pid: UUID | None = None,
) -> PricedCandidateComponent:
    comp = NormalizedComponent(
        product_id=pid or uuid4(),
        role=role,
        quantity=1,
        review_status=VerificationStatus.POR_VERIFICAR,
        data_origin=DataOrigin.CATALOGO_COMERCIAL_EAV,
        attributes={k: _datum(k, v) for k, v in attrs.items()},
    )
    return PricedCandidateComponent(component=comp, price_pen=Decimal(price_pen))


def _small_domain() -> tuple[
    dict[ComponentRole, list[PricedCandidateComponent]],
    RecommendationProfileSpec,
    list[ChipsetMatrixEntry],
]:
    cpu_id = UUID("11111111-1111-4111-8111-111111111101")
    board_id = UUID("22222222-2222-4222-8222-222222222201")
    ram_id = UUID("33333333-3333-4333-8333-333333333301")
    ssd_id = UUID("44444444-4444-4444-8444-444444444401")
    gpu_id = UUID("55555555-5555-4555-8555-555555555501")
    psu_id = UUID("66666666-6666-4666-8666-666666666601")
    case_id = UUID("77777777-7777-4777-8777-777777777701")

    pools: dict[ComponentRole, list[PricedCandidateComponent]] = {
        ComponentRole.CPU: [
            _cand(
                ComponentRole.CPU,
                "800.00",
                {
                    "socket": "AM5",
                    "generacion": "RYZEN 7000",
                    "memory_type": ("DDR5",),
                    "igpu": True,
                    "cooler_included": True,
                    "max_w": Decimal("88"),
                },
                pid=cpu_id,
            )
        ],
        ComponentRole.PLACA: [
            _cand(
                ComponentRole.PLACA,
                "600.00",
                {
                    "socket": "AM5",
                    "chipset": "B650",
                    "memory_type": "DDR5",
                    "memory_max_gb": Decimal("128"),
                    "memory_slots": Decimal("4"),
                    "m2_slots": Decimal("2"),
                    "sata_ports": Decimal("4"),
                    "form_factor": "MICRO-ATX",
                    "estimated_w": Decimal("50"),
                },
                pid=board_id,
            )
        ],
        ComponentRole.RAM: [
            _cand(
                ComponentRole.RAM,
                "300.00",
                {
                    "memory_type": "DDR5",
                    "capacity_gb": Decimal("16"),
                    "modules": Decimal("2"),
                    "power_w": Decimal("6"),
                },
                pid=ram_id,
            )
        ],
        ComponentRole.ALMACENAMIENTO: [
            _cand(
                ComponentRole.ALMACENAMIENTO,
                "250.00",
                {
                    "form_factor": "M.2 2280",
                    "interface": "PCIe 4.0 NVMe",
                    "power_w": Decimal("5"),
                },
                pid=ssd_id,
            )
        ],
        ComponentRole.GPU: [
            _cand(
                ComponentRole.GPU,
                "1400.00",
                {
                    "length_mm": Decimal("240"),
                    "board_w": Decimal("115"),
                    "recommended_psu_w": Decimal("550"),
                },
                pid=gpu_id,
            )
        ],
        ComponentRole.FUENTE: [
            _cand(
                ComponentRole.FUENTE,
                "250.00",
                {"continuous_w": Decimal("650"), "length_mm": Decimal("140"), "form_factor": "ATX"},
                pid=psu_id,
            )
        ],
        ComponentRole.GABINETE: [
            _cand(
                ComponentRole.GABINETE,
                "300.00",
                {
                    "form_factor": ("ATX", "MICRO-ATX"),
                    "gpu_max_length_mm": Decimal("350"),
                    "psu_max_length_mm": Decimal("180"),
                },
                pid=case_id,
            )
        ],
    }
    profile = RecommendationProfileSpec(
        profile_id=uuid4(),
        codigo="PROGRAMACIÓN",
        nombre="Programación",
        ram_minima_gb=16,
        requiere_gpu_dedicada=False,
        prioridad_cpu=10,
        prioridad_gpu=5,
        rules=(
            RecommendationProfileRule(
                role=ComponentRole.CPU,
                porcentaje_min=Decimal("35.00"),
                porcentaje_max=Decimal("45.00"),
                obligatorio=True,
                prioridad=1,
            ),
            RecommendationProfileRule(
                role=ComponentRole.GPU,
                porcentaje_min=Decimal("15.00"),
                porcentaje_max=Decimal("25.00"),
                obligatorio=False,
                prioridad=3,
            ),
        ),
    )
    matrix = [ChipsetMatrixEntry("AM5", "Ryzen 7000", "B650", requiere_actualizacion=False)]
    return pools, profile, matrix


@pytest.fixture(scope="module")
def janus_engine() -> JanusPrologEngine:
    settings = get_settings()
    swipl = detect_swipl_executable(settings.swipl_path)
    try:
        return JanusPrologEngine(main_pl=settings.prolog_dir / "main.pl", swipl_executable=swipl)
    except Exception as exc:  # noqa: BLE001
        pytest.skip(f"janus_swi unavailable: {exc}")


@pytest.fixture(scope="module")
def subprocess_engine() -> SubprocessPrologEngine:
    settings = get_settings()
    swipl = detect_swipl_executable(settings.swipl_path)
    if swipl is None:
        pytest.skip("SWI-Prolog executable unavailable.")
    return SubprocessPrologEngine(main_pl=settings.prolog_dir / "main.pl", swipl_executable=swipl)


# ---------------------------------------------------------------------------
# 1. NumPy Descriptive Statistics & Pure Functional Contracts
# ---------------------------------------------------------------------------


def test_numpy_descriptive_stats_handles_empty_singular_constant_and_missing() -> None:
    empty = summarize_numeric_sample([], population_scope="MUESTRA_PROPUESTAS_RETORNADAS")
    assert empty.status == "MUESTRA_VACIA"
    assert empty.valid_count == 0
    assert empty.minimum is None
    assert empty.std_dev is None

    singular = summarize_numeric_sample(
        [Decimal("1299.50")], population_scope="MUESTRA_PROPUESTAS_RETORNADAS"
    )
    assert singular.status == "MUESTRA_SINGULAR"
    assert singular.valid_count == 1
    assert singular.minimum == 1299.5
    assert singular.maximum == 1299.5
    assert singular.std_dev == 0.0

    constant = summarize_numeric_sample(
        [Decimal("500.00"), Decimal("500.00"), Decimal("500.00")],
        population_scope="CATALOGO_ACTIVO_COMPLETO_FUENTE",
    )
    assert constant.status == "MUESTRA_CONSTANTE"
    assert constant.std_dev == 0.0

    raw_list: list[Decimal | float | None] = [
        Decimal("100.00"),
        None,
        Decimal("300.00"),
        float("nan"),
        Decimal("500.00"),
    ]
    snapshot = list(raw_list)
    normal = summarize_numeric_sample(raw_list, population_scope="CATALOGO_ACTIVO_COMPLETO_RAM")
    assert raw_list == snapshot  # Never mutates input
    assert normal.status == "OK"
    assert normal.total_count == 5
    assert normal.valid_count == 3
    assert normal.missing_count == 2
    assert normal.minimum == 100.0
    assert normal.maximum == 500.0
    assert normal.mean == 300.0
    assert normal.median == 300.0


def test_exact_integer_cents_and_non_mutating_candidate_cap() -> None:
    assert decimal_pen_to_cents(Decimal("2499.99")) == 249_999
    assert decimal_pen_to_cents(Decimal("0.10")) + decimal_pen_to_cents(Decimal("0.20")) == 30
    assert percent_to_basis_points(Decimal("35.50")) == 3550
    assert percent_to_basis_points(None) is None

    pools, _, _ = _small_domain()
    # Add 3 storages with unsorted prices to verify deterministic sort + cap
    pools[ComponentRole.ALMACENAMIENTO] = [
        _cand(ComponentRole.ALMACENAMIENTO, "500.00", {"form_factor": "M.2 2280"}),
        _cand(ComponentRole.ALMACENAMIENTO, "200.00", {"form_factor": "M.2 2280"}),
        _cand(ComponentRole.ALMACENAMIENTO, "350.00", {"form_factor": "M.2 2280"}),
    ]
    orig_order = [c.price_pen for c in pools[ComponentRole.ALMACENAMIENTO]]

    capped, orig_counts, cons_counts, truncated = cap_candidates_by_role(pools, max_per_role=2)
    assert [c.price_pen for c in pools[ComponentRole.ALMACENAMIENTO]] == orig_order
    assert truncated is True
    assert orig_counts["ALMACENAMIENTO"] == 3
    assert cons_counts["ALMACENAMIENTO"] == 2
    assert [c.price_pen for c in capped[ComponentRole.ALMACENAMIENTO]] == [
        Decimal("200.00"),
        Decimal("350.00"),
    ]


# ---------------------------------------------------------------------------
# 2. Prolog Recommendation Parity, Determinism, Exact Budget & Truncation
# ---------------------------------------------------------------------------


def test_recommendation_janus_and_subprocess_parity_exact_budget_and_truncation(
    janus_engine: JanusPrologEngine,
    subprocess_engine: SubprocessPrologEngine,
) -> None:
    pools, profile, matrix = _small_domain()

    # 1. Exact minimum without GPU = 2500.00 PEN
    res_j = janus_engine.recommend_configurations(
        budget_pen=Decimal("2500.00"),
        profile=profile,
        candidates_by_role=pools,
        chipset_matrix=matrix,
    )
    res_s = subprocess_engine.recommend_configurations(
        budget_pen=Decimal("2500.00"),
        profile=profile,
        candidates_by_role=pools,
        chipset_matrix=matrix,
    )
    assert res_j.engine_mode == "janus"
    assert res_s.engine_mode == "subprocess"
    assert replace(res_j, engine_mode="x") == replace(res_s, engine_mode="x")
    assert len(res_j.proposals) == 1
    assert res_j.proposals[0].total_cents == 250_000
    assert res_j.stop_reason == "EXHAUSTED"
    assert res_j.search_truncated is False

    # 2. 0.01 PEN under minimum (2499.99 PEN) -> proved infeasible in evaluated domain
    res_under = janus_engine.recommend_configurations(
        budget_pen=Decimal("2499.99"),
        profile=profile,
        candidates_by_role=pools,
        chipset_matrix=matrix,
    )
    assert res_under.proposals == ()
    assert res_under.stop_reason == "EXHAUSTED"
    assert res_under.search_truncated is False

    # 3. Node truncation reported cleanly
    res_trunc = janus_engine.recommend_configurations(
        budget_pen=Decimal("4500.00"),
        profile=profile,
        candidates_by_role=pools,
        chipset_matrix=matrix,
        max_nodes=2,
    )
    assert res_trunc.search_truncated is True
    assert res_trunc.stop_reason == "MAX_NODES_REACHED"


# ---------------------------------------------------------------------------
# 3. Janus RLock Bounded Wait & Concurrency With /configurator/evaluate
# ---------------------------------------------------------------------------


def test_janus_lock_wait_respects_global_timeout_and_concurrent_calls_stay_isolated(
    janus_engine: JanusPrologEngine,
) -> None:
    pools, profile, matrix = _small_domain()
    lock_acquired = threading.Event()
    release_lock = threading.Event()

    def _hold_lock() -> None:
        assert janus_engine._lock.acquire(timeout=2.0)  # noqa: SLF001
        try:
            lock_acquired.set()
            release_lock.wait(timeout=2.0)
        finally:
            janus_engine._lock.release()  # noqa: SLF001

    holder = threading.Thread(target=_hold_lock)
    holder.start()
    try:
        assert lock_acquired.wait(timeout=1.0)
        t0 = time.monotonic()
        with pytest.raises(PrologTimeoutError):
            janus_engine.evaluate_compatibility([], timeout_seconds=0.12)
        elapsed_eval = time.monotonic() - t0
        assert elapsed_eval < 0.8

        with pytest.raises(PrologTimeoutError):
            janus_engine.recommend_configurations(
                budget_pen=Decimal("3000.00"),
                profile=profile,
                candidates_by_role=pools,
                chipset_matrix=matrix,
                timeout_seconds=0.12,
            )
    finally:
        release_lock.set()
        holder.join(timeout=2.0)

    # Concurrent interleaved recommendations + compatibility evaluations -> zero contamination
    def _worker(i: int) -> bool:
        if i % 2 == 0:
            rec = janus_engine.recommend_configurations(
                budget_pen=Decimal("2500.00"),
                profile=profile,
                candidates_by_role=pools,
                chipset_matrix=matrix,
            )
            return len(rec.proposals) == 1 and rec.proposals[0].total_cents == 250_000
        ev = janus_engine.evaluate_compatibility([])
        return ev.overall_status == VerificationStatus.POR_VERIFICAR and not ev.is_complete

    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(_worker, range(10)))
    assert all(results)


# ---------------------------------------------------------------------------
# 4. API Validation & Differentiated Error Codes
# ---------------------------------------------------------------------------


class _DummyAdvisorRepo:
    def fetch_profile_by_id(self, profile_id: UUID) -> Any:
        return None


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


def test_advisor_api_differentiates_unconfigured_db_unavailable_engine_and_validation() -> None:
    reset_engine()
    settings = Settings(_env_file=None, APP_ENV="test", DATABASE_URL=None)

    # 1. Missing DATABASE_URL -> 503 service_not_configured
    client_no_db = TestClient(create_app(settings=settings))
    r_prof = client_no_db.get("/api/v1/advisor/profiles")
    assert r_prof.status_code == 503
    assert r_prof.json()["error"]["code"] == "service_not_configured"

    # 2. Unreachable DB -> 503 database_unavailable without leaking SQL/DSN
    app_broken_db = create_app(settings=settings)

    def _broken_db() -> Generator[Any, None, None]:
        raise OperationalError(
            "SELECT * FROM smartpc.perfiles_asesoria",
            {},
            Exception("connection refused"),
        )
        yield  # pragma: no cover

    app_broken_db.dependency_overrides[get_db_session] = _broken_db
    r_db_down = TestClient(app_broken_db).get("/api/v1/advisor/profiles")
    assert r_db_down.status_code == 503
    assert r_db_down.json()["error"]["code"] == "database_unavailable"
    assert "perfiles_asesoria" not in r_db_down.json()["error"]["message"]

    # 3. Engine unavailable -> 503 compatibility_engine_unavailable (NEVER 0 proposals!)
    app_no_engine = create_app(settings=settings)
    app_no_engine.dependency_overrides[get_advisor_service] = lambda: AdvisorService(
        repository=_DummyAdvisorRepo(),  # type: ignore[arg-type]
        configurator_service=ConfiguratorService(
            repository=_DummyAdvisorRepo(),  # type: ignore[arg-type]
            prolog_engine=None,
        ),
        prolog_engine=None,
    )
    app_no_engine.dependency_overrides[get_prolog_engine] = lambda: None
    client_no_engine = TestClient(app_no_engine)

    r_unavail = client_no_engine.post(
        "/api/v1/advisor/recommend",
        json={"profile_id": str(uuid4()), "budget_pen": "3500.00", "max_alternatives": 3},
    )
    assert r_unavail.status_code == 503
    assert r_unavail.json()["error"]["code"] == "compatibility_engine_unavailable"

    # 4. Validation: extra manipulated fields, missing budget, negative budget, max_alternatives=4
    for bad_payload in (
        {
            "profile_id": str(uuid4()),
            "budget_pen": "3500.00",
            "score": 100,
        },
        {"profile_id": str(uuid4())},
        {"profile_id": str(uuid4()), "budget_pen": "0.00"},
        {"profile_id": str(uuid4()), "budget_pen": "-500.00"},
        {"profile_id": str(uuid4()), "budget_pen": "3500.00", "max_alternatives": 4},
        {"profile_id": "invalid-uuid", "budget_pen": "3500.00"},
    ):
        r_bad = client_no_engine.post("/api/v1/advisor/recommend", json=bad_payload)
        assert r_bad.status_code == 422

    # 5. Direct timeout/error mapping in AdvisorService._run_prolog_recommendation
    svc_timeout = AdvisorService(
        repository=_DummyAdvisorRepo(),  # type: ignore[arg-type]
        configurator_service=ConfiguratorService(
            repository=_DummyAdvisorRepo(),  # type: ignore[arg-type]
            prolog_engine=_FailingPrologEngine(PrologTimeoutError("t")),
        ),
        prolog_engine=_FailingPrologEngine(PrologTimeoutError("t")),
    )
    pools, profile, matrix = _small_domain()
    capped, _, _, _ = cap_candidates_by_role(pools)
    with pytest.raises(Exception) as exc_info:
        svc_timeout._run_prolog_recommendation(  # noqa: SLF001
            budget_pen=Decimal("3000.00"),
            profile_spec=profile,
            candidates_by_role=capped,
            chipset_matrix=matrix,
            max_alternatives=3,
            timeout_seconds=1.0,
            soft_time_limit_seconds=0.8,
        )
    assert getattr(exc_info.value, "status_code", None) == 504
    assert getattr(exc_info.value, "code", None) == "compatibility_engine_timeout"

    svc_err = AdvisorService(
        repository=_DummyAdvisorRepo(),  # type: ignore[arg-type]
        configurator_service=ConfiguratorService(
            repository=_DummyAdvisorRepo(),  # type: ignore[arg-type]
            prolog_engine=_FailingPrologEngine(PrologEvaluationError("boom")),
        ),
        prolog_engine=_FailingPrologEngine(PrologEvaluationError("boom")),
    )
    with pytest.raises(Exception) as exc_err:
        svc_err._run_prolog_recommendation(  # noqa: SLF001
            budget_pen=Decimal("3000.00"),
            profile_spec=profile,
            candidates_by_role=capped,
            chipset_matrix=matrix,
            max_alternatives=3,
            timeout_seconds=1.0,
            soft_time_limit_seconds=0.8,
        )
    assert getattr(exc_err.value, "status_code", None) == 502
    assert getattr(exc_err.value, "code", None) == "compatibility_engine_error"
