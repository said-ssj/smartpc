"""Comprehensive unit, security, parity, and real-lot tests for Phase 4A compatibility engine."""

from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from decimal import Decimal
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

import pytest

from app.core.config import get_settings
from app.functional.compatibility_contract import (
    ChipsetMatrixEntry,
    CompatibilityEvaluationResult,
    NormalizedAttributeDatum,
    NormalizedComponent,
    RuleEvaluation,
    build_normalized_component_from_eav,
    classify_storage_bus,
    normalize_chipset_token,
    normalize_cpu_generation_token,
    normalize_form_factor_tokens,
    normalize_memory_type_tokens,
    normalize_socket_token,
    serialize_evaluation_payload,
)
from app.functional.component_roles import ComponentRole, classify_category
from app.functional.provenance import DataOrigin, VerificationStatus
from app.logic.engine import (
    MAX_EVALUATION_COMPONENTS,
    JanusPrologEngine,
    PrologEngine,
    PrologEvaluationError,
    PrologPayloadTooLargeError,
    PrologTimeoutError,
    SubprocessPrologEngine,
    create_prolog_engine,
    detect_swipl_executable,
)

# ---------------------------------------------------------------------------
# Helpers for isolated synthetic test fixtures
# ---------------------------------------------------------------------------


def _datum(
    key: str,
    value: Any,
    *,
    unit: str | None = None,
    certified: bool = False,
) -> NormalizedAttributeDatum:
    status = VerificationStatus.VERIFICADA if certified else VerificationStatus.POR_VERIFICAR
    origin = (
        DataOrigin.EVIDENCIA_NORMALIZADA_CUARENTENA
        if certified
        else DataOrigin.CATALOGO_COMERCIAL_EAV
    )
    return NormalizedAttributeDatum(
        key=key,
        value=value,
        unit=unit,
        original_value=value if not isinstance(value, tuple) else ", ".join(value),
        original_unit=unit,
        data_origin=origin,
        review_status=status,
    )


def _comp(
    role: ComponentRole,
    attrs: dict[str, Any] | None = None,
    *,
    quantity: int = 1,
    certified: bool = False,
    product_id: UUID | None = None,
) -> NormalizedComponent:
    status = VerificationStatus.VERIFICADA if certified else VerificationStatus.POR_VERIFICAR
    origin = (
        DataOrigin.EVIDENCIA_NORMALIZADA_CUARENTENA
        if certified
        else DataOrigin.CATALOGO_COMERCIAL_EAV
    )
    normalized_attrs = {
        key: _datum(key, val, certified=certified) for key, val in (attrs or {}).items()
    }
    return NormalizedComponent(
        product_id=product_id or uuid4(),
        role=role,
        quantity=quantity,
        review_status=status,
        data_origin=origin,
        attributes=normalized_attrs,
    )


def test_power_summary_quantities_missing_values_and_psu_are_not_conflated() -> None:
    from app.services.configurator_service import build_power_summary

    parts = [
        _comp(ComponentRole.CPU, {"max_w": 89, "tdp_w": 65, "igpu": True}),
        _comp(ComponentRole.PLACA, {"estimated_w": 30}),
        _comp(ComponentRole.RAM, {"power_w": 5}, quantity=2),
        _comp(ComponentRole.ALMACENAMIENTO, {"power_w": 4}, quantity=2),
        _comp(ComponentRole.FUENTE, {"continuous_w": 650}),
    ]
    summary = build_power_summary(parts)
    assert summary.known_load_w == Decimal("137")
    assert summary.total_load_w == Decimal("137")
    assert summary.psu_continuous_w == Decimal("650")
    partial = build_power_summary([_comp(ComponentRole.CPU, {"tdp_w": 65, "igpu": True})])
    assert partial.known_load_w == 0
    assert partial.total_load_w is None
    assert partial.missing_components == ["CPU"]
    assert ComponentRole.GPU not in partial.missing_roles
    assert ComponentRole.RAM in partial.missing_roles


def _rule_by_code(result: CompatibilityEvaluationResult, code: str) -> RuleEvaluation:
    matches = [rule for rule in result.rules if rule.rule_code == code]
    assert len(matches) == 1, f"Expected exactly 1 rule '{code}', got {len(matches)}"
    return matches[0]


@pytest.fixture(scope="module")
def janus_engine() -> JanusPrologEngine:
    settings = get_settings()
    swipl = detect_swipl_executable(settings.swipl_path)
    try:
        return JanusPrologEngine(main_pl=settings.prolog_dir / "main.pl", swipl_executable=swipl)
    except Exception as exc:  # noqa: BLE001
        pytest.skip(f"janus_swi unavailable on this host: {exc}")


@pytest.fixture(scope="module")
def subprocess_engine() -> SubprocessPrologEngine:
    settings = get_settings()
    swipl = detect_swipl_executable(settings.swipl_path)
    if swipl is None:
        pytest.skip("SWI-Prolog executable unavailable on this host.")
    return SubprocessPrologEngine(
        main_pl=settings.prolog_dir / "main.pl",
        swipl_executable=swipl,
    )


@pytest.fixture(scope="module")
def active_engine() -> PrologEngine:
    engine = create_prolog_engine(get_settings())
    if engine is None:
        pytest.skip("No SWI-Prolog runtime available on this host.")
    return engine


# ---------------------------------------------------------------------------
# 1. Pure Normalization & Contract Tests
# ---------------------------------------------------------------------------


def test_pure_token_normalizers_prevent_substring_and_format_collisions() -> None:
    assert normalize_socket_token(" lga 1700 ") == "LGA1700"
    assert normalize_socket_token("am5") == "AM5"
    assert normalize_socket_token("   ") is None

    assert normalize_cpu_generation_token("Intel 12th Gen") == "INTEL 12"
    assert normalize_cpu_generation_token("Intel 14") == "INTEL 14"
    assert normalize_cpu_generation_token("Intel Core 14th Gen") == "INTEL 14"
    assert normalize_cpu_generation_token("Ryzen 5000") == "RYZEN 5000"
    assert normalize_cpu_generation_token("Ryzen 7000") == "RYZEN 7000"

    assert normalize_chipset_token("AMD B650") == "B650"
    assert normalize_chipset_token("Intel Z790") == "Z790"
    assert normalize_chipset_token("B550") == "B550"

    assert normalize_memory_type_tokens("DDR4 / DDR5") == ("DDR4", "DDR5")
    assert normalize_memory_type_tokens("DDR5 / DDR4") == ("DDR5", "DDR4")

    # Critical regression check: Micro-ATX must NEVER match ATX.
    assert normalize_form_factor_tokens("Micro-ATX") == ("MICRO-ATX",)
    assert normalize_form_factor_tokens("E-ATX (hasta 280mm), ATX, Micro-ATX, Mini-ITX") == (
        "E-ATX",
        "ATX",
        "MICRO-ATX",
        "MINI-ITX",
    )
    assert normalize_form_factor_tokens("Mini-ITX") == ("MINI-ITX",)

    assert classify_storage_bus("M.2 2280", "PCIe 4.0 x4 NVMe 1.4") == "M2"
    assert classify_storage_bus("2.5 pulgadas", "SATA III 6Gb/s") == "SATA"
    assert classify_storage_bus("3.5 pulgadas", None) == "SATA"
    assert classify_storage_bus(None, None) is None


def test_build_normalized_component_from_eav_strips_private_notes_and_separates_power() -> None:
    pid = uuid4()
    rows = [
        {"codigo": "CATALOG_TECH_STATUS", "valor_texto": "COMPLETO_CATALOGO_PENDIENTE_REVISION"},
        {"codigo": "CATALOG_TECH_CPU_INTERNAL_NOTES", "valor_texto": "secret internal review note"},
        {"codigo": "CATALOG_TECH_CPU_POWER_NOTES", "valor_texto": "internal watt note"},
        {"codigo": "CATALOG_TECH_CPU_SOCKET", "valor_texto": "LGA1700"},
        {"codigo": "CATALOG_TECH_CPU_GENERACION", "valor_texto": "Intel 14th Gen"},
        {"codigo": "CATALOG_TECH_CPU_MEMORY_TYPE", "valor_texto": "DDR5 / DDR4"},
        {"codigo": "CATALOG_TECH_CPU_TDP_W", "valor_numero": Decimal("65"), "unidad": "W"},
        {"codigo": "CATALOG_TECH_CPU_BASE_W", "valor_numero": Decimal("65"), "unidad": "W"},
        {"codigo": "CATALOG_TECH_CPU_IGPU", "valor_booleano": True},
        {"codigo": "CATALOG_TECH_CPU_COOLER_INCLUDED", "valor_booleano": False},
    ]
    comp = build_normalized_component_from_eav(
        product_id=pid,
        role=ComponentRole.CPU,
        raw_eav_rows=rows,
        name="Test CPU",
    )

    assert comp.review_status == VerificationStatus.POR_VERIFICAR
    assert comp.data_origin == DataOrigin.CATALOGO_COMERCIAL_EAV
    assert "internal_notes" not in comp.attributes
    assert "power_notes" not in comp.attributes
    assert comp.attributes["socket"].value == "LGA1700"
    assert comp.attributes["generacion"].value == "INTEL 14"
    assert comp.attributes["memory_type"].value == ("DDR5", "DDR4")

    # TDP / base_w MUST NOT bleed into cpu_max_w when max_w is absent.
    payload = serialize_evaluation_payload([comp])
    serialized = payload["components"][0]
    assert serialized["cpu_max_w"] is None
    assert serialized["certified"] is False
    assert serialized["memory_types"] == ["DDR5", "DDR4"]


# ---------------------------------------------------------------------------
# 2. Core Compatibility Rules, 4-State Semantics & Evidence Separation
# ---------------------------------------------------------------------------


def test_empty_and_partial_configurations_report_missing_roles_and_omitted_rules(
    active_engine: PrologEngine,
) -> None:
    empty = active_engine.evaluate_compatibility([])
    assert empty.overall_status == VerificationStatus.POR_VERIFICAR
    assert empty.is_complete is False
    assert len(empty.missing_roles) == 7
    assert len(empty.omitted_rules) == 19
    assert len(empty.rules) == 1
    assert empty.rules[0].rule_code == "CONFIGURATION_EMPTY"

    # Partial: only CPU + RAM (certified)
    cpu = _comp(
        ComponentRole.CPU,
        {"socket": "AM5", "memory_type": ("DDR5",), "igpu": True, "cooler_included": True},
        certified=True,
    )
    ram = _comp(ComponentRole.RAM, {"memory_type": "DDR5"}, certified=True)
    partial = active_engine.evaluate_compatibility([cpu, ram])
    assert partial.overall_status == VerificationStatus.VERIFICADA
    assert partial.is_complete is False
    assert partial.present_roles == ("CPU", "RAM")
    assert "PLACA" in partial.missing_roles
    assert "CPU_BOARD_SOCKET" in partial.omitted_rules
    assert _rule_by_code(partial, "RAM_CPU_TYPE").status == VerificationStatus.VERIFICADA


def test_full_range_of_physical_and_capacity_conflicts(active_engine: PrologEngine) -> None:
    cpu = _comp(
        ComponentRole.CPU,
        {
            "socket": "AM5",
            "generacion": "RYZEN 7000",
            "memory_type": ("DDR5",),
            "max_w": Decimal("170"),
            "igpu": False,
            "cooler_included": False,
        },
    )
    board = _comp(
        ComponentRole.PLACA,
        {
            "socket": "LGA1700",
            "chipset": "B760",
            "memory_type": "DDR4",
            "memory_max_gb": Decimal("64"),
            "memory_slots": Decimal("2"),
            "m2_slots": Decimal("1"),
            "sata_ports": Decimal("2"),
            "form_factor": "ATX",
            "estimated_w": Decimal("60"),
        },
    )
    ram = _comp(
        ComponentRole.RAM,
        {
            "memory_type": "DDR5",
            "capacity_gb": Decimal("64"),
            "modules": Decimal("2"),
            "power_w": Decimal("10"),
        },
        quantity=2,  # 128 GB > 64 GB, 4 modules > 2 slots
    )
    nvme = _comp(
        ComponentRole.ALMACENAMIENTO,
        {"form_factor": "M.2 2280", "interface": "PCIe 4.0 NVMe", "power_w": Decimal("8")},
        quantity=2,  # 2 > 1 M.2 slot
    )
    sata = _comp(
        ComponentRole.ALMACENAMIENTO,
        {"form_factor": "2.5 pulgadas", "interface": "SATA III", "power_w": Decimal("5")},
        quantity=3,  # 3 > 2 SATA ports
    )
    gpu = _comp(
        ComponentRole.GPU,
        {
            "length_mm": Decimal("360"),
            "board_w": Decimal("320"),
            "recommended_psu_w": Decimal("750"),
        },
    )
    psu = _comp(
        ComponentRole.FUENTE,
        {"continuous_w": Decimal("500"), "length_mm": Decimal("180"), "form_factor": "ATX"},
    )
    case = _comp(
        ComponentRole.GABINETE,
        {
            "form_factor": ("MICRO-ATX", "MINI-ITX"),  # No ATX!
            "gpu_max_length_mm": Decimal("320"),
            "psu_max_length_mm": Decimal("160"),
        },
    )

    res = active_engine.evaluate_compatibility([cpu, board, ram, nvme, sata, gpu, psu, case])
    assert res.overall_status == VerificationStatus.INCOMPATIBLE
    assert res.is_complete is True

    expected_conflicts = (
        "CPU_BOARD_SOCKET",
        "RAM_BOARD_TYPE",
        "RAM_BOARD_CAPACITY",
        "RAM_BOARD_SLOTS",
        "STORAGE_BOARD_M2_SLOTS",
        "STORAGE_BOARD_SATA_PORTS",
        "CASE_BOARD_FORM_FACTOR",
        "CASE_GPU_LENGTH",
        "CASE_PSU_LENGTH",
        "PSU_GPU_RECOMMENDED_W",
        "PSU_POWER_HEADROOM",
    )
    for code in expected_conflicts:
        rule = _rule_by_code(res, code)
        assert rule.status == VerificationStatus.INCOMPATIBLE, f"{code} should be INCOMPATIBLE"
        assert rule.logical_conclusion == "CONFLICTO"
        assert rule.evidence_quality == "COMERCIAL_POR_VERIFICAR"

    # Conditions (cooler missing) must still be preserved even under global INCOMPATIBLE.
    assert _rule_by_code(res, "CPU_COOLER_INCLUDED").status == VerificationStatus.CONDICIONAL
    assert len(res.conditions) >= 1


def test_complete_igpu_build_without_gpu_is_complete_and_condicional_headroom_works(
    active_engine: PrologEngine,
) -> None:
    cpu = _comp(
        ComponentRole.CPU,
        {
            "socket": "AM5",
            "generacion": "RYZEN 7000",
            "memory_type": ("DDR5",),
            "max_w": Decimal("120"),
            "igpu": True,
            "cooler_included": True,
        },
        certified=True,
    )
    board = _comp(
        ComponentRole.PLACA,
        {
            "socket": "AM5",
            "chipset": "B650",
            "memory_type": "DDR5",
            "memory_max_gb": Decimal("128"),
            "memory_slots": Decimal("4"),
            "memory_oc_mts": Decimal("6400"),
            "m2_slots": Decimal("2"),
            "sata_ports": Decimal("4"),
            "form_factor": "MICRO-ATX",
            "estimated_w": Decimal("60"),
        },
        certified=True,
    )
    ram = _comp(
        ComponentRole.RAM,
        {
            "memory_type": "DDR5",
            "capacity_gb": Decimal("32"),
            "modules": Decimal("2"),
            "speed_mts": Decimal("6800"),  # Exceeds board memory_oc_mts -> CONDICIONAL
            "power_w": Decimal("10"),
        },
        certified=True,
    )
    storage = _comp(
        ComponentRole.ALMACENAMIENTO,
        {"form_factor": "M.2 2280", "interface": "PCIe 4.0 NVMe", "power_w": Decimal("10")},
        certified=True,
    )
    psu = _comp(
        ComponentRole.FUENTE,
        {
            "continuous_w": Decimal("220"),  # 200W load -> 1.10x (< 1.25x) -> CONDICIONAL
            "length_mm": Decimal("140"),
            "form_factor": "ATX",
        },
        certified=True,
    )
    case = _comp(
        ComponentRole.GABINETE,
        {
            "form_factor": ("ATX", "MICRO-ATX"),
            "psu_max_length_mm": Decimal("180"),
            "psu_form_factor": ("ATX",),
        },
        certified=True,
    )
    matrix = [ChipsetMatrixEntry("AM5", "Ryzen 7000", "B650", requiere_actualizacion=True)]

    res = active_engine.evaluate_compatibility([cpu, board, ram, storage, psu, case], matrix)
    assert res.is_complete is True
    assert res.missing_roles == ("GPU",)
    assert _rule_by_code(res, "RAM_BOARD_OC_SPEED").status == VerificationStatus.CONDICIONAL
    assert _rule_by_code(res, "PSU_POWER_HEADROOM").status == VerificationStatus.CONDICIONAL
    assert _rule_by_code(res, "CPU_BOARD_CHIPSET_MATRIX").status == VerificationStatus.CONDICIONAL
    assert _rule_by_code(res, "CASE_PSU_FORM_FACTOR").status == VerificationStatus.VERIFICADA
    # Every rule is VERIFICADA or CONDICIONAL -> overall must be CONDICIONAL!
    assert res.overall_status == VerificationStatus.CONDICIONAL
    assert len(res.conditions) >= 3


# ---------------------------------------------------------------------------
# 3. Semantic Parity: JanusPrologEngine vs SubprocessPrologEngine
# ---------------------------------------------------------------------------


def test_janus_and_subprocess_engines_produce_identical_semantic_results(
    janus_engine: JanusPrologEngine,
    subprocess_engine: SubprocessPrologEngine,
) -> None:
    cpu = _comp(
        ComponentRole.CPU,
        {
            "socket": "AM4",
            "generacion": "RYZEN 5000",
            "memory_type": ("DDR4",),
            "max_w": Decimal("88"),
            "igpu": False,
            "cooler_included": False,
        },
    )
    board = _comp(
        ComponentRole.PLACA,
        {
            "socket": "AM4",
            "chipset": "B550",
            "memory_type": "DDR4",
            "memory_max_gb": Decimal("128"),
            "memory_slots": Decimal("4"),
            "m2_slots": Decimal("2"),
            "sata_ports": Decimal("4"),
            "form_factor": "MICRO-ATX",
        },
    )
    ram = _comp(
        ComponentRole.RAM,
        {
            "memory_type": "DDR4",
            "capacity_gb": Decimal("16"),
            "modules": Decimal("2"),
            "speed_mts": Decimal("3200"),
            "power_w": Decimal("6"),
        },
    )
    psu = _comp(
        ComponentRole.FUENTE,
        {"continuous_w": Decimal("650"), "length_mm": Decimal("140"), "form_factor": "ATX"},
    )
    matrix = [ChipsetMatrixEntry("AM4", "Ryzen 5000", "B550", requiere_actualizacion=True)]

    scenarios: list[tuple[list[NormalizedComponent], list[ChipsetMatrixEntry]]] = [
        ([], []),
        ([cpu, board, ram, psu], matrix),
        ([cpu, _comp(ComponentRole.PLACA, {"socket": "LGA1700", "chipset": "B760"})], []),
    ]

    for components, mat in scenarios:
        janus_res = janus_engine.evaluate_compatibility(components, mat)
        sub_res = subprocess_engine.evaluate_compatibility(components, mat)
        assert janus_res.engine_mode == "janus"
        assert sub_res.engine_mode == "subprocess"
        assert replace(janus_res, engine_mode="normalized") == replace(
            sub_res, engine_mode="normalized"
        )


# ---------------------------------------------------------------------------
# 4. Isolation, Zero Contamination & Concurrency
# ---------------------------------------------------------------------------


def test_zero_contamination_between_interleaved_and_concurrent_evaluations(
    active_engine: PrologEngine,
) -> None:
    conflict_pair = [
        _comp(ComponentRole.CPU, {"socket": "AM5", "igpu": True, "cooler_included": True}),
        _comp(ComponentRole.PLACA, {"socket": "LGA1700", "chipset": "B760"}),
    ]
    clean_certified_pair = [
        _comp(
            ComponentRole.CPU,
            {"socket": "AM5", "memory_type": ("DDR5",), "igpu": True, "cooler_included": True},
            certified=True,
        ),
        _comp(ComponentRole.RAM, {"memory_type": "DDR5"}, certified=True),
    ]

    def _run(index: int) -> tuple[int, VerificationStatus]:
        if index % 2 == 0:
            res = active_engine.evaluate_compatibility(conflict_pair)
        else:
            res = active_engine.evaluate_compatibility(clean_certified_pair)
        return index, res.overall_status

    with ThreadPoolExecutor(max_workers=4) as pool:
        outcomes = list(pool.map(_run, range(12)))

    for idx, status in outcomes:
        expected = (
            VerificationStatus.INCOMPATIBLE if idx % 2 == 0 else VerificationStatus.VERIFICADA
        )
        assert status == expected


# ---------------------------------------------------------------------------
# 5. Security: Malicious Inputs as Inert Data, Payload Limits & Timeouts
# ---------------------------------------------------------------------------


def test_malicious_prolog_syntax_payloads_are_treated_as_inert_data(
    janus_engine: JanusPrologEngine,
    subprocess_engine: SubprocessPrologEngine,
) -> None:
    injection_cpu = _comp(
        ComponentRole.CPU,
        {
            "socket": "AM5'), halt(99), write('pwned",
            "generacion": "RYZEN 7000'). assertz(pwned(1)).",
            "igpu": True,
            "cooler_included": True,
        },
    )
    injection_board = _comp(
        ComponentRole.PLACA,
        {
            "socket": "LGA1700; shell('echo hacked')",
            "chipset": "B760), fail, (",
        },
    )

    for engine in (janus_engine, subprocess_engine):
        res = engine.evaluate_compatibility([injection_cpu, injection_board])
        assert res.overall_status == VerificationStatus.INCOMPATIBLE
        socket_rule = _rule_by_code(res, "CPU_BOARD_SOCKET")
        assert socket_rule.logical_conclusion == "CONFLICTO"
        assert engine.verify_engine_ready() is True


def test_payload_size_and_timeout_guards(
    active_engine: PrologEngine,
    tmp_path: Path,
) -> None:
    too_many = [_comp(ComponentRole.RAM) for _ in range(MAX_EVALUATION_COMPONENTS + 1)]
    with pytest.raises(PrologPayloadTooLargeError):
        active_engine.evaluate_compatibility(too_many)

    huge_attr = _comp(ComponentRole.CPU, {"socket": "A" * 300_000})
    with pytest.raises(PrologPayloadTooLargeError):
        active_engine.evaluate_compatibility([huge_attr])

    with pytest.raises(ValueError):
        active_engine.evaluate_compatibility([], timeout_seconds=0)

    with pytest.raises(ValueError):
        active_engine.evaluate_compatibility([], timeout_seconds=99.0)

    # Real subprocess timeout test using an isolated slow temp Prolog file
    swipl = detect_swipl_executable(get_settings().swipl_path)
    if swipl is not None:
        slow_pl = tmp_path / "slow_main.pl"
        slow_pl.write_text(
            ":- module(smartpc_main, [evaluate_stdin_json/0]).\n"
            "evaluate_stdin_json :- sleep(3), writeln('{}').\n",
            encoding="utf-8",
        )
        slow_engine = SubprocessPrologEngine(main_pl=slow_pl, swipl_executable=swipl)
        with pytest.raises(PrologTimeoutError):
            slow_engine.evaluate_compatibility([], timeout_seconds=0.2)

        broken_pl = tmp_path / "broken_main.pl"
        broken_pl.write_text(
            ":- module(smartpc_main, [evaluate_stdin_json/0]).\n"
            "evaluate_stdin_json :- writeln('not-valid-json').\n",
            encoding="utf-8",
        )
        broken_engine = SubprocessPrologEngine(main_pl=broken_pl, swipl_executable=swipl)
        with pytest.raises(PrologEvaluationError):
            broken_engine.evaluate_compatibility([], timeout_seconds=2.0)


# ---------------------------------------------------------------------------
# 6. Real Lot 1 Adaptation Test (65 PC Components + 100 Chipset Rows)
# ---------------------------------------------------------------------------


def test_real_lot1_catalog_adaptation_never_certifies_commercial_sheets_and_flags_conflicts(
    active_engine: PrologEngine,
) -> None:
    repo_root = Path(__file__).resolve().parents[3]
    backup_path = repo_root / "database" / "backups" / "rya-lot1-real-20261203.json"
    if not backup_path.is_file():
        pytest.skip("Local Lot 1 real backup JSON not present on this host.")

    bundle = json.loads(backup_path.read_text(encoding="utf-8"))
    tables = bundle["tables"]

    cat_by_id = {row["id"]: row for row in tables["categorias"]}
    attr_by_id = {row["id"]: row for row in tables["atributos_tecnicos"]}
    eav_by_product: dict[str, list[dict[str, Any]]] = {}
    for row in tables["valores_atributo_producto"]:
        attr_def = attr_by_id[row["atributo_id"]]
        eav_by_product.setdefault(row["producto_id"], []).append(
            {
                "codigo": attr_def["codigo"],
                "unidad": attr_def.get("unidad"),
                "valor_texto": row.get("valor_texto"),
                "valor_numero": row.get("valor_numero"),
                "valor_booleano": row.get("valor_booleano"),
            }
        )

    by_role: dict[ComponentRole, list[NormalizedComponent]] = {r: [] for r in ComponentRole}
    for prod in tables["productos"]:
        if not prod.get("activo", True):
            continue
        cat = cat_by_id[prod["categoria_id"]]
        role = classify_category(cat.get("slug"), cat.get("nombre")).role
        if role is None:
            continue
        norm = build_normalized_component_from_eav(
            product_id=UUID(prod["id"]),
            role=role,
            raw_eav_rows=eav_by_product.get(prod["id"], ()),
            name=prod["nombre"],
        )
        # Private notes must never leak into normalized attributes
        for forbidden in ("internal_notes", "power_notes", "variant_notes", "status", "source"):
            assert forbidden not in norm.attributes
        by_role[role].append(norm)

    total_pc = sum(len(items) for items in by_role.values())
    assert total_pc == 65

    chipset_matrix = [
        ChipsetMatrixEntry(
            socket=row["socket"],
            generacion=row["generacion"],
            chipset=row["chipset"],
            requiere_actualizacion=bool(row.get("requiere_actualizacion", False)),
        )
        for row in tables["compatibilidad_cpu_chipset"]
    ]
    assert len(chipset_matrix) == 100

    # 1) Pick a real compatible AM5 build from Lot 1
    am5_cpu = next(c for c in by_role[ComponentRole.CPU] if c.attributes["socket"].value == "AM5")
    am5_board = next(
        b for b in by_role[ComponentRole.PLACA] if b.attributes["socket"].value == "AM5"
    )
    ddr5_ram = next(
        r for r in by_role[ComponentRole.RAM] if r.attributes["memory_type"].value == "DDR5"
    )
    nvme = next(
        s
        for s in by_role[ComponentRole.ALMACENAMIENTO]
        if classify_storage_bus(
            str(s.attributes["form_factor"].value),
            str(s.attributes["interface"].value),
        )
        == "M2"
    )
    gpu = by_role[ComponentRole.GPU][0]
    psu = max(
        by_role[ComponentRole.FUENTE],
        key=lambda p: Decimal(str(p.attributes["continuous_w"].value)),
    )
    case = max(
        by_role[ComponentRole.GABINETE],
        key=lambda g: Decimal(str(g.attributes["gpu_max_length_mm"].value)),
    )

    real_build_res = active_engine.evaluate_compatibility(
        [am5_cpu, am5_board, ddr5_ram, nvme, gpu, psu, case],
        chipset_matrix,
    )
    assert real_build_res.is_complete is True
    assert real_build_res.overall_status == VerificationStatus.POR_VERIFICAR
    assert all(rule.status != VerificationStatus.VERIFICADA for rule in real_build_res.rules)

    socket_rule = _rule_by_code(real_build_res, "CPU_BOARD_SOCKET")
    assert socket_rule.logical_conclusion == "COMPATIBLE"
    assert socket_rule.status == VerificationStatus.POR_VERIFICAR
    assert socket_rule.evidence_quality == "COMERCIAL_POR_VERIFICAR"

    chipset_rule = _rule_by_code(real_build_res, "CPU_BOARD_CHIPSET_MATRIX")
    assert chipset_rule.evidence_quality == "MATRIZ_GENERICA_CHIPSET"
    assert chipset_rule.logical_conclusion in {"COMPATIBLE", "CONDICIONAL"}
    assert chipset_rule.status in {
        VerificationStatus.POR_VERIFICAR,
        VerificationStatus.CONDICIONAL,
    }

    for non_eval_code in (
        "CPU_BOARD_EXACT_BIOS",
        "CASE_PSU_FORM_FACTOR",
        "PSU_GPU_POWER_CONNECTORS",
    ):
        rule = _rule_by_code(real_build_res, non_eval_code)
        assert rule.logical_conclusion == "NO_EVALUABLE"
        assert rule.status == VerificationStatus.POR_VERIFICAR
        assert len(rule.missing_data) >= 1

    # 2) Pick a real socket mismatch from Lot 1 (AM5 CPU + LGA1700 board)
    lga1700_board = next(
        b for b in by_role[ComponentRole.PLACA] if b.attributes["socket"].value == "LGA1700"
    )
    mismatch_res = active_engine.evaluate_compatibility([am5_cpu, lga1700_board], chipset_matrix)
    assert mismatch_res.overall_status == VerificationStatus.INCOMPATIBLE
    mismatch_socket_rule = _rule_by_code(mismatch_res, "CPU_BOARD_SOCKET")
    assert mismatch_socket_rule.logical_conclusion == "CONFLICTO"
    assert mismatch_socket_rule.status == VerificationStatus.INCOMPATIBLE
    assert "catalogo comercial" in mismatch_socket_rule.explanation.lower()
