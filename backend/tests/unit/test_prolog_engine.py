"""Unit tests for the decoupled SWI-Prolog bridge (Janus and subprocess modes)."""

import pytest

from app.core.config import get_settings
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
