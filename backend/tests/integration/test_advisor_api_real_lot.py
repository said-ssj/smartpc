"""Integration tests for /api/v1/advisor against isolated PostgreSQL 17 + RLS + real Prolog.

Runs with a non-superuser read-only login inheriting smartpc_catalog_reader and executes the
REAL SWI-Prolog compatibility and recommendation rules over the real Lot 1 catalog export.
"""

from __future__ import annotations

import json
import shutil
import socket
import subprocess
from collections.abc import Generator
from decimal import Decimal
from pathlib import Path
from typing import Annotated
from uuid import uuid4

import psycopg
import pytest
from fastapi import Depends
from fastapi.testclient import TestClient
from sqlalchemy import Engine, event
from sqlalchemy.orm import Session
from tests.unit.test_migration_contract_and_exporter import build_synthetic_source_snapshot

from app.api.v1.routers.advisor import get_advisor_service
from app.api.v1.routers.configurator import (
    get_configurator_service,
    get_prolog_engine,
    reset_prolog_engine_cache,
)
from app.core.config import PROJECT_ROOT, Settings
from app.core.database import get_db_session, reset_engine
from app.logic.engine import PrologEngine, detect_swipl_executable
from app.main import create_app
from app.migration.exporter import export_from_in_memory_snapshot
from app.migration.importer import apply_schema_migration, import_lot_bundle, load_bundle_file
from app.repositories.advisor_repository import AdvisorRepository
from app.services.advisor_service import AdvisorService
from app.services.configurator_service import ConfiguratorService

_PG17_BIN = Path(r"C:\Program Files\PostgreSQL\17\bin")
_REAL_LOT1_BUNDLE = PROJECT_ROOT / "database" / "backups" / "rya-lot1-real-20261203.json"
_SECURITY_MIGRATION = (
    PROJECT_ROOT / "database" / "migrations" / "20261203151213_secure_smartpc_catalog_access.sql"
)


def _find_pg_tool(name: str) -> Path | None:
    exe = _PG17_BIN / f"{name}.exe"
    if exe.is_file():
        return exe
    found = shutil.which(name)
    return Path(found) if found else None


def _pick_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


@pytest.fixture(scope="module")
def advisor_api_env(
    tmp_path_factory: pytest.TempPathFactory,
) -> Generator[tuple[TestClient, object, str, bool], None, None]:
    initdb = _find_pg_tool("initdb")
    pg_ctl = _find_pg_tool("pg_ctl")
    if initdb is None or pg_ctl is None:
        pytest.skip("Local PostgreSQL initdb/pg_ctl binaries not available on this host.")
    if detect_swipl_executable() is None:
        pytest.skip("SWI-Prolog executable not available on this host.")

    data_dir = tmp_path_factory.mktemp("pg17_smartpc_advisor_api")
    log_file = data_dir.parent / "pg17_smartpc_advisor_api.log"
    port = _pick_free_port()

    subprocess.run(
        [
            str(initdb),
            "-D",
            str(data_dir),
            "-U",
            "postgres",
            "-A",
            "trust",
            "-E",
            "UTF8",
            "--no-locale",
        ],
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    subprocess.run(
        [
            str(pg_ctl),
            "-D",
            str(data_dir),
            "-l",
            str(log_file),
            "-o",
            f"-h 127.0.0.1 -p {port}",
            "start",
            "-w",
        ],
        check=True,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    admin_root_dsn = f"postgresql://postgres@127.0.0.1:{port}/postgres"
    admin_db_dsn = f"postgresql://postgres@127.0.0.1:{port}/smartpc_advisor_test"
    reader_db_dsn = f"postgresql://smartpc_advisor_reader@127.0.0.1:{port}/smartpc_advisor_test"

    try:
        with psycopg.connect(admin_root_dsn, autocommit=True) as conn, conn.cursor() as cur:
            cur.execute("CREATE DATABASE smartpc_advisor_test")

        apply_schema_migration(admin_db_dsn)

        with psycopg.connect(admin_db_dsn, autocommit=True) as conn, conn.cursor() as cur:
            for stub_role in ("anon", "authenticated", "service_role"):
                cur.execute(
                    f"""
                    DO $$
                    BEGIN
                        IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = '{stub_role}') THEN
                            CREATE ROLE {stub_role} NOLOGIN;
                        END IF;
                    END $$;
                    """
                )
            cur.execute(_SECURITY_MIGRATION.read_text(encoding="utf-8"))
            cur.execute(
                """
                CREATE ROLE smartpc_advisor_reader LOGIN NOSUPERUSER NOCREATEDB
                    NOCREATEROLE NOBYPASSRLS;
                GRANT smartpc_catalog_reader TO smartpc_advisor_reader;
                """
            )

        using_real_lot = _REAL_LOT1_BUNDLE.is_file()
        bundle = (
            load_bundle_file(_REAL_LOT1_BUNDLE)
            if using_real_lot
            else export_from_in_memory_snapshot(build_synthetic_source_snapshot(), dry_run=False)
        )
        import_lot_bundle(bundle, target_dsn=admin_db_dsn, dry_run=False)

        # Insert 1 inactive profile in isolated test DB to test 400 advisor_profile_inactive
        inactive_profile_id = str(uuid4())
        with psycopg.connect(admin_db_dsn, autocommit=True) as conn, conn.cursor() as cur:
            cur.execute("SELECT id FROM smartpc.familias_perfil_asesoria LIMIT 1")
            row = cur.fetchone()
            if row is not None:
                cur.execute(
                    """
                    INSERT INTO smartpc.perfiles_asesoria (
                        id, familia_id, codigo, nombre, descripcion,
                        prioridad_cpu, prioridad_gpu, ram_minima_gb,
                        requiere_gpu_dedicada, activo, created_at, updated_at
                    )
                    VALUES (
                        %s, %s, 'INACTIVO-TEST', 'Perfil Inactivo Test', 'Test',
                        5, 5, 16, false, false, NOW(), NOW()
                    )
                    """,
                    (inactive_profile_id, row[0]),
                )

        reset_engine()
        reset_prolog_engine_cache()
        test_settings = Settings(_env_file=None, APP_ENV="test", DATABASE_URL=reader_db_dsn)
        app = create_app(settings=test_settings)
        with TestClient(app) as client:
            yield client, app, inactive_profile_id, using_real_lot
    finally:
        reset_engine()
        reset_prolog_engine_cache()
        subprocess.run(
            [str(pg_ctl), "-D", str(data_dir), "stop", "-m", "fast", "-w"],
            check=False,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )


def test_advisor_profiles_recommendations_reevaluation_truncation_and_analytics(
    advisor_api_env: tuple[TestClient, object, str, bool],
) -> None:
    client, app, inactive_profile_id, using_real_lot = advisor_api_env

    # 1. GET /api/v1/advisor/profiles
    prof_resp = client.get("/api/v1/advisor/profiles")
    assert prof_resp.status_code == 200
    prof_body = prof_resp.json()

    # Unknown and inactive profiles
    r_missing = client.post(
        "/api/v1/advisor/recommend",
        json={"profile_id": str(uuid4()), "budget_pen": "3500.00"},
    )
    assert r_missing.status_code == 404
    assert r_missing.json()["error"]["code"] == "advisor_profile_not_found"

    r_inactive = client.post(
        "/api/v1/advisor/recommend",
        json={"profile_id": inactive_profile_id, "budget_pen": "3500.00"},
    )
    assert r_inactive.status_code == 400
    assert r_inactive.json()["error"]["code"] == "advisor_profile_inactive"

    if not using_real_lot:
        return

    assert prof_body["total"] == 3
    codes = {p["codigo"] for p in prof_body["profiles"]}
    assert codes == {"PROGRAMACIÓN", "GAMING-CASUAL", "EDICIÓN-DE-VIDEO"}
    for profile in prof_body["profiles"]:
        assert profile["missing_budget_rule_roles"] == ["ALMACENAMIENTO"]

    by_code = {p["codigo"]: p for p in prof_body["profiles"]}
    prog_id = by_code["PROGRAMACIÓN"]["id"]
    gaming_id = by_code["GAMING-CASUAL"]["id"]

    # 2. Viable PROGRAMACIÓN budget (3500.00 PEN) -> allows iGPU without forcing GPU
    queries: list[str] = []

    def count_query(_conn, _cursor, statement, _parameters, _context, _many):
        queries.append(statement)

    event.listen(Engine, "before_cursor_execute", count_query)
    try:
        rec_prog = client.post(
            "/api/v1/advisor/recommend",
            json={"profile_id": prog_id, "budget_pen": "3500.00", "max_alternatives": 3},
        )
    finally:
        event.remove(Engine, "before_cursor_execute", count_query)
    # Remote latency grows with round trips: proposals must share the request catalog load.
    assert len(queries) <= 15
    assert rec_prog.status_code == 200
    prog_body = rec_prog.json()
    assert prog_body["outcome"] == "PROPUESTAS_ENCONTRADAS"
    assert len(prog_body["proposals"]) >= 1
    assert prog_body["coverage"]["candidates_truncated"] is False
    assert prog_body["coverage"]["search_truncated"] is False

    # Every proposal must include ALMACENAMIENTO, satisfy budget/RAM, have zero conflicts,
    # never claim VERIFICADA on commercial sheets, and match direct /configurator/evaluate!
    for prop in prog_body["proposals"]:
        assert prop["proposal_label"].startswith("Propuesta por verificar #")
        assert prop["evaluation"]["overall_status"] != "INCOMPATIBLE"
        assert prop["evaluation"]["overall_status"] != "VERIFICADA"
        assert Decimal(prop["evaluation"]["pricing"]["total_pen"]) <= Decimal("3500.00")
        assert prop["profile_compliance"]["storage_included"] is True
        assert prop["profile_compliance"]["ram_compliant"] is True
        assert Decimal(prop["profile_compliance"]["ram_total_gb_known"]) >= Decimal("16")

        storage_alloc = next(a for a in prop["budget_allocations"] if a["role"] == "ALMACENAMIENTO")
        assert storage_alloc["included"] is True
        assert storage_alloc["allocation_status"] == "SIN_REGLA_CONFIGURADA"
        assert storage_alloc["rule_min_pct"] is None
        assert storage_alloc["rule_max_pct"] is None

        # Cross-check with live /api/v1/configurator/evaluate endpoint (no mocks!)
        recheck = client.post(
            "/api/v1/configurator/evaluate",
            json={"items": prop["selection_items"], "budget_pen": "3500.00"},
        )
        assert recheck.status_code == 200
        recheck_body = recheck.json()
        assert recheck_body["overall_status"] == prop["evaluation"]["overall_status"]
        assert recheck_body["pricing"]["total_pen"] == prop["evaluation"]["pricing"]["total_pen"]

    # Check reproducibility (second identical call yields identical signatures/order)
    rec_prog_2 = client.post(
        "/api/v1/advisor/recommend",
        json={"profile_id": prog_id, "budget_pen": "3500.00", "max_alternatives": 3},
    )
    assert [p["selection_items"] for p in rec_prog_2.json()["proposals"]] == [
        p["selection_items"] for p in prog_body["proposals"]
    ]

    # 3. Viable GAMING-CASUAL budget (4500.00 PEN) -> MUST include GPU and storage
    rec_gaming = client.post(
        "/api/v1/advisor/recommend",
        json={"profile_id": gaming_id, "budget_pen": "4500.00", "max_alternatives": 3},
    )
    assert rec_gaming.status_code == 200
    gaming_body = rec_gaming.json()
    assert gaming_body["outcome"] in {
        "PROPUESTAS_ENCONTRADAS",
        "PROPUESTAS_PARCIALES_POR_LIMITE",
    }
    if gaming_body["outcome"] == "PROPUESTAS_PARCIALES_POR_LIMITE":
        assert (
            gaming_body["coverage"]["search_truncated"]
            or gaming_body["coverage"]["candidates_truncated"]
        )
    assert len(gaming_body["proposals"]) >= 1
    for prop in gaming_body["proposals"]:
        assert prop["profile_compliance"]["gpu_required"] is True
        assert prop["profile_compliance"]["gpu_included"] is True
        assert prop["profile_compliance"]["storage_included"] is True
        assert Decimal(prop["evaluation"]["pricing"]["total_pen"]) <= Decimal("4500.00")

    # 4. Infeasible budget (500.00 PEN) -> proved empty in evaluated domain, analytics separate
    rec_low = client.post(
        "/api/v1/advisor/recommend",
        json={"profile_id": gaming_id, "budget_pen": "500.00", "max_alternatives": 3},
    )
    assert rec_low.status_code == 200
    low_body = rec_low.json()
    assert low_body["outcome"] == "SIN_PROPUESTAS_EN_DOMINIO_EVALUADO"
    assert low_body["proposals"] == []
    assert low_body["coverage"]["search_truncated"] is False
    assert low_body["analytics"]["proposals_price_stats"]["status"] == "MUESTRA_VACIA"
    assert len(low_body["analytics"]["catalog_price_stats_by_role"]) == 7
    cpu_stats = next(
        s for s in low_body["analytics"]["catalog_price_stats_by_role"] if s["role"] == "CPU"
    )
    assert cpu_stats["stats"]["valid_count"] == 14

    # 5. Truncated search (max_search_nodes=3) -> honest truncated outcome
    def _truncated_advisor_service(
        session: Annotated[Session, Depends(get_db_session)],
        cfg_service: Annotated[ConfiguratorService, Depends(get_configurator_service)],
        prolog_engine: Annotated[PrologEngine | None, Depends(get_prolog_engine)],
    ) -> AdvisorService:
        return AdvisorService(
            repository=AdvisorRepository(session=session),
            configurator_service=cfg_service,
            prolog_engine=prolog_engine,
            max_search_nodes=3,
        )

    app.dependency_overrides[get_advisor_service] = _truncated_advisor_service  # type: ignore[attr-defined]
    try:
        rec_trunc = client.post(
            "/api/v1/advisor/recommend",
            json={"profile_id": gaming_id, "budget_pen": "4500.00", "max_alternatives": 3},
        )
        assert rec_trunc.status_code == 200
        trunc_body = rec_trunc.json()
        assert trunc_body["outcome"] == "SIN_PROPUESTAS_POR_LIMITE_BUSQUEDA"
        assert trunc_body["coverage"]["search_truncated"] is True
        assert trunc_body["coverage"]["stop_reason"] == "MAX_NODES_REACHED"
        assert "no demuestra inexistencia" in trunc_body["outcome_message"].lower()
    finally:
        app.dependency_overrides.pop(get_advisor_service, None)  # type: ignore[attr-defined]

    # 6. Zero private notes or internal metadata leaked in JSON responses
    serialized = json.dumps(gaming_body).lower()
    for forbidden in ("internal_notes", "power_notes", "variant_notes", "catalog_tech_status"):
        assert forbidden not in serialized
