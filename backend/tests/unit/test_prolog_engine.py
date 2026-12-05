"""Unit tests for the decoupled SWI-Prolog bridge (Janus and subprocess modes)."""

from uuid import UUID

import pytest

from app.core.config import get_settings
from app.functional.compatibility_contract import build_normalized_component_from_eav
from app.functional.component_roles import ComponentRole
from app.functional.provenance import VerificationStatus
from app.logic.engine import (
    SubprocessPrologEngine,
    create_prolog_engine,
    detect_swipl_executable,
    probe_prolog_runtime,
)


def test_probe_prolog_runtime_detects_swipl_and_passes_smoke_check() -> None:
    settings = get_settings()
    swipl = detect_swipl_executable(settings.swipl_path)
    if swipl is None:
        pytest.skip("SWI-Prolog executable not installed on this host.")

    status = probe_prolog_runtime(settings)
    assert status.available is True
    assert status.smoke_check_passed is True
    assert status.mode in {"janus", "subprocess"}


def test_active_prolog_engine_executes_isolated_smoke_addition() -> None:
    settings = get_settings()
    engine = create_prolog_engine(settings)
    if engine is None:
        pytest.skip("No SWI-Prolog runtime available on this host.")

    assert engine.verify_engine_ready() is True
    assert engine.verify_smoke_add(17, 25) == 42

    with pytest.raises(TypeError):
        engine.verify_smoke_add("17", 25)  # type: ignore[arg-type]


def test_subprocess_prolog_fallback_executes_safely() -> None:
    settings = get_settings()
    swipl = detect_swipl_executable(settings.swipl_path)
    if swipl is None:
        pytest.skip("SWI-Prolog executable not installed on this host.")

    engine = SubprocessPrologEngine(
        main_pl=settings.prolog_dir / "main.pl",
        swipl_executable=swipl,
    )
    assert engine.mode == "subprocess"
    assert engine.verify_engine_ready() is True
    assert engine.verify_smoke_add(8, 34) == 42


def test_candidate_batch_filters_only_conflicts_involving_the_candidate(monkeypatch) -> None:
    settings = get_settings()
    swipl = detect_swipl_executable(settings.swipl_path)
    if swipl is None:
        pytest.skip("SWI-Prolog executable not installed on this host.")
    engine = SubprocessPrologEngine(settings.prolog_dir / "main.pl", swipl)
    original = engine._run_goal
    calls = []

    def record(goal, **kwargs):
        calls.append(goal)
        return original(goal, **kwargs)

    monkeypatch.setattr(engine, "_run_goal", record)

    def component(number, role, spec, value):
        return build_normalized_component_from_eav(
            product_id=UUID(int=number),
            role=role,
            raw_eav_rows=[{"codigo": spec, "valor_texto": value}],
        )

    cpu_am4 = component(1, ComponentRole.CPU, "CATALOG_TECH_CPU_SOCKET", "AM4")
    cpu_am5 = component(2, ComponentRole.CPU, "CATALOG_TECH_CPU_SOCKET", "AM5")
    board = component(3, ComponentRole.PLACA, "CATALOG_TECH_BOARD_SOCKET", "AM4")
    unrelated = component(4, ComponentRole.GPU, "CATALOG_TECH_GPU_LENGTH", "200")
    assert engine.evaluate_candidates(
        [
            (cpu_am4.product_id, [cpu_am4, board]),
            (cpu_am5.product_id, [cpu_am5, board]),
            (unrelated.product_id, [cpu_am5, board, unrelated]),
        ],
        [],
        timeout_seconds=5,
    ) == [
        VerificationStatus.POR_VERIFICAR,
        VerificationStatus.INCOMPATIBLE,
        VerificationStatus.POR_VERIFICAR,
    ]
    assert calls == ["smartpc_main:evaluate_candidates_stdin_json"]
