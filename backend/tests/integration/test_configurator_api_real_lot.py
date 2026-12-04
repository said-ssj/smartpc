"""Integration tests for POST /api/v1/configurator/evaluate against PostgreSQL 17 + RLS + Prolog.

Runs against an isolated local PostgreSQL 17 cluster enforcing RLS with a non-superuser login
inheriting smartpc_catalog_reader, executing the REAL SWI-Prolog compatibility engine (no mocks).
"""

from __future__ import annotations

import json
import shutil
import socket
import subprocess
from collections.abc import Generator
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

import psycopg
import pytest
from fastapi.testclient import TestClient
from tests.unit.test_migration_contract_and_exporter import build_synthetic_source_snapshot

from app.api.v1.routers.configurator import reset_prolog_engine_cache
from app.core.config import PROJECT_ROOT, Settings
from app.core.database import reset_engine
from app.logic.engine import detect_swipl_executable
from app.main import create_app
from app.migration.exporter import export_from_in_memory_snapshot
from app.migration.importer import apply_schema_migration, import_lot_bundle, load_bundle_file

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
def configurator_api_env(
    tmp_path_factory: pytest.TempPathFactory,
) -> Generator[tuple[TestClient, str, bool], None, None]:
    initdb = _find_pg_tool("initdb")
    pg_ctl = _find_pg_tool("pg_ctl")
    if initdb is None or pg_ctl is None:
        pytest.skip("Local PostgreSQL initdb/pg_ctl binaries not available on this host.")
    if detect_swipl_executable() is None:
        pytest.skip("SWI-Prolog executable not available on this host.")

    data_dir = tmp_path_factory.mktemp("pg17_smartpc_configurator_api")
    log_file = data_dir.parent / "pg17_smartpc_configurator_api.log"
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
    admin_db_dsn = f"postgresql://postgres@127.0.0.1:{port}/smartpc_config_test"
    reader_db_dsn = f"postgresql://smartpc_config_reader@127.0.0.1:{port}/smartpc_config_test"

    try:
        with psycopg.connect(admin_root_dsn, autocommit=True) as conn, conn.cursor() as cur:
            cur.execute("CREATE DATABASE smartpc_config_test")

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
                CREATE ROLE smartpc_config_reader LOGIN NOSUPERUSER NOCREATEDB
                    NOCREATEROLE NOBYPASSRLS;
                GRANT smartpc_catalog_reader TO smartpc_config_reader;
                """
            )

        using_real_lot = _REAL_LOT1_BUNDLE.is_file()
        if using_real_lot:
            bundle = load_bundle_file(_REAL_LOT1_BUNDLE)
        else:
            bundle = export_from_in_memory_snapshot(
                build_synthetic_source_snapshot(),
                dry_run=False,
            )

        import_lot_bundle(bundle, target_dsn=admin_db_dsn, dry_run=False)

        # Insert 1 inactive product in the isolated test DB to verify 400 product_inactive
        inactive_id = str(uuid4())
        with psycopg.connect(admin_db_dsn, autocommit=True) as conn, conn.cursor() as cur:
            cur.execute(
                """
                SELECT p.categoria_id, p.tipo_id, p.marca_id
                FROM smartpc.productos p
                JOIN smartpc.categorias c ON c.id = p.categoria_id
                WHERE c.slug = 'procesadores'
                LIMIT 1
                """
            )
            cat_id, tipo_id, marca_id = cur.fetchone()  # type: ignore[misc]
            cur.execute(
                """
                INSERT INTO smartpc.productos (
                    id, categoria_id, marca_id, tipo_id, sku, nombre, slug,
                    descripcion, precio_base, moneda_referencia, activo, created_at, updated_at
                )
                VALUES (
                    %s, %s, %s, %s, 'INACTIVE-CPU-TEST', 'CPU Inactiva Test', 'cpu-inactiva-test',
                    'Producto inactivo para prueba 4B', 999.99, 'PEN', false, NOW(), NOW()
                )
                """,
                (inactive_id, cat_id, marca_id, tipo_id),
            )

        reset_engine()
        reset_prolog_engine_cache()
        test_settings = Settings(
            _env_file=None,
            APP_ENV="test",
            DATABASE_URL=reader_db_dsn,
        )
        app = create_app(settings=test_settings)
        with TestClient(app) as client:
            yield client, inactive_id, using_real_lot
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


def test_empty_partial_complete_conflict_and_decimal_pricing_against_real_lot_and_prolog(
    configurator_api_env: tuple[TestClient, str, bool],
) -> None:
    client, inactive_id, using_real_lot = configurator_api_env

    # 1. Empty configuration
    empty_resp = client.post("/api/v1/configurator/evaluate", json={"items": []})
    assert empty_resp.status_code == 200
    empty_body = empty_resp.json()
    assert empty_body["overall_status"] == "POR_VERIFICAR"
    assert empty_body["is_complete"] is False
    assert len(empty_body["missing_roles"]) == 7
    assert empty_body["pricing"]["total_pen"] == "0.00"
    assert empty_body["rules"][0]["rule_code"] == "CONFIGURATION_EMPTY"

    # Fetch real products via public catalog API to pick valid IDs
    products_by_role: dict[str, list[dict[str, object]]] = {}
    for role in ("CPU", "PLACA", "RAM", "ALMACENAMIENTO", "GPU", "FUENTE", "GABINETE"):
        r = client.get(
            "/api/v1/catalog/products",
            params={"role": role, "only_pc_components": "true", "page_size": 50},
        )
        assert r.status_code == 200
        products_by_role[role] = r.json()["items"]

    # 2. Error cases: non-existent UUID, inactive product, peripheral, wrong role
    r_missing = client.post(
        "/api/v1/configurator/evaluate",
        json={"items": [{"product_id": str(uuid4()), "role": "CPU", "quantity": 1}]},
    )
    assert r_missing.status_code == 404
    assert r_missing.json()["error"]["code"] == "configurator_product_not_found"

    r_inactive = client.post(
        "/api/v1/configurator/evaluate",
        json={"items": [{"product_id": inactive_id, "role": "CPU", "quantity": 1}]},
    )
    assert r_inactive.status_code == 400
    assert r_inactive.json()["error"]["code"] == "product_inactive"

    cpu_item = products_by_role["CPU"][0]
    r_wrong_role = client.post(
        "/api/v1/configurator/evaluate",
        json={"items": [{"product_id": cpu_item["id"], "role": "GPU", "quantity": 1}]},
    )
    assert r_wrong_role.status_code == 400
    assert r_wrong_role.json()["error"]["code"] == "product_role_mismatch"

    # Find a peripheral (if present in lot)
    all_prods = client.get("/api/v1/catalog/products", params={"page_size": 100}).json()["items"]
    peripheral = next(
        (p for p in all_prods if not p["categoria"]["es_componente_pc"]),
        None,
    )
    if peripheral is not None:
        r_periph = client.post(
            "/api/v1/configurator/evaluate",
            json={"items": [{"product_id": peripheral["id"], "role": "CPU", "quantity": 1}]},
        )
        assert r_periph.status_code == 400
        assert r_periph.json()["error"]["code"] == "peripheral_not_allowed"

    if not using_real_lot:
        return

    # Helper to inspect socket/memory_type via detail endpoint
    def _detail(pid: str) -> dict[str, object]:
        res = client.get(f"/api/v1/catalog/products/{pid}")
        assert res.status_code == 200
        return res.json()

    def _attr(detail: dict[str, object], code: str) -> object | None:
        for item in detail["ficha_tecnica"]["atributos"]:  # type: ignore[index]
            if item["codigo"] == code:
                return item["valor_normalizado"]
        return None

    am5_cpu = next(
        p
        for p in products_by_role["CPU"]
        if _attr(_detail(str(p["id"])), "CATALOG_TECH_CPU_SOCKET") == "AM5"
    )
    am5_board = next(
        p
        for p in products_by_role["PLACA"]
        if _attr(_detail(str(p["id"])), "CATALOG_TECH_BOARD_SOCKET") == "AM5"
    )
    lga1700_board = next(
        p
        for p in products_by_role["PLACA"]
        if _attr(_detail(str(p["id"])), "CATALOG_TECH_BOARD_SOCKET") == "LGA1700"
    )
    ddr5_ram = next(
        p
        for p in products_by_role["RAM"]
        if _attr(_detail(str(p["id"])), "CATALOG_TECH_RAM_MEMORY_TYPE") == "DDR5"
    )
    storage = products_by_role["ALMACENAMIENTO"][0]
    gpu = products_by_role["GPU"][0]
    psu = max(products_by_role["FUENTE"], key=lambda p: Decimal(str(p["precio_base"])))
    case = max(products_by_role["GABINETE"], key=lambda p: Decimal(str(p["precio_base"])))

    # 3. Partial build (AM5 CPU + AM5 board)
    partial_resp = client.post(
        "/api/v1/configurator/evaluate",
        json={
            "items": [
                {"product_id": am5_cpu["id"], "role": "CPU", "quantity": 1},
                {"product_id": am5_board["id"], "role": "PLACA", "quantity": 1},
            ]
        },
    )
    assert partial_resp.status_code == 200
    partial_body = partial_resp.json()
    assert partial_body["overall_status"] == "POR_VERIFICAR"
    assert partial_body["is_complete"] is False
    assert set(partial_body["present_roles"]) == {"CPU", "PLACA"}
    assert len(partial_body["missing_roles"]) == 5
    expected_partial_total = Decimal(str(am5_cpu["precio_base"])) + Decimal(
        str(am5_board["precio_base"])
    )
    assert partial_body["pricing"]["total_pen"] == f"{expected_partial_total:.2f}"

    # 4. Complete 7-role build with RAM quantity=2 kits and budget check
    ram_detail = _detail(str(ddr5_ram["id"]))
    kit_gb = Decimal(str(_attr(ram_detail, "CATALOG_TECH_RAM_CAPACITY_GB")))
    kit_mods = int(Decimal(str(_attr(ram_detail, "CATALOG_TECH_RAM_MODULES"))))

    complete_items = [
        {"product_id": am5_cpu["id"], "role": "CPU", "quantity": 1},
        {"product_id": am5_board["id"], "role": "PLACA", "quantity": 1},
        {"product_id": ddr5_ram["id"], "role": "RAM", "quantity": 2},
        {"product_id": storage["id"], "role": "ALMACENAMIENTO", "quantity": 1},
        {"product_id": gpu["id"], "role": "GPU", "quantity": 1},
        {"product_id": psu["id"], "role": "FUENTE", "quantity": 1},
        {"product_id": case["id"], "role": "GABINETE", "quantity": 1},
    ]
    expected_total = (
        Decimal(str(am5_cpu["precio_base"]))
        + Decimal(str(am5_board["precio_base"]))
        + Decimal(str(ddr5_ram["precio_base"])) * 2
        + Decimal(str(storage["precio_base"]))
        + Decimal(str(gpu["precio_base"]))
        + Decimal(str(psu["precio_base"]))
        + Decimal(str(case["precio_base"]))
    )
    budget = expected_total - Decimal("10.00")

    complete_resp = client.post(
        "/api/v1/configurator/evaluate",
        json={"items": complete_items, "budget_pen": f"{budget:.2f}"},
    )
    assert complete_resp.status_code == 200
    body = complete_resp.json()
    assert body["is_complete"] is True
    assert body["overall_status"] == "POR_VERIFICAR"
    assert all(rule["status"] != "VERIFICADA" for rule in body["rules"])

    # Exact Decimal total and 10.00 PEN excess
    assert body["pricing"]["total_pen"] == f"{expected_total:.2f}"
    assert body["pricing"]["within_budget"] is False
    assert body["pricing"]["budget_excess_pen"] == "10.00"
    assert body["pricing"]["budget_delta_pen"] == "-10.00"

    # RAM kit capacity MUST be kit_gb * 2 (never double-multiplied by modules!)
    ram_selected = next(i for i in body["selected_items"] if i["role"] == "RAM")
    assert Decimal(ram_selected["ram_kit_metadata"]["kit_capacity_gb"]) == kit_gb
    assert Decimal(ram_selected["ram_kit_metadata"]["total_capacity_gb"]) == kit_gb * 2
    assert ram_selected["ram_kit_metadata"]["modules_per_kit"] == kit_mods
    assert ram_selected["ram_kit_metadata"]["total_modules"] == kit_mods * 2

    # Ensure zero private/internal notes or metadata leak anywhere in serialized response
    serialized_response = json.dumps(body).lower()
    for forbidden in ("internal_notes", "power_notes", "variant_notes", "catalog_tech_status"):
        assert forbidden not in serialized_response

    # 5. Real socket conflict (AM5 CPU + LGA1700 board)
    conflict_resp = client.post(
        "/api/v1/configurator/evaluate",
        json={
            "items": [
                {"product_id": am5_cpu["id"], "role": "CPU", "quantity": 1},
                {"product_id": lga1700_board["id"], "role": "PLACA", "quantity": 1},
            ]
        },
    )
    assert conflict_resp.status_code == 200
    conflict_body = conflict_resp.json()
    assert conflict_body["overall_status"] == "INCOMPATIBLE"
    socket_rule = next(r for r in conflict_body["rules"] if r["rule_code"] == "CPU_BOARD_SOCKET")
    assert socket_rule["status"] == "INCOMPATIBLE"
    assert socket_rule["logical_conclusion"] == "CONFLICTO"


def test_candidates_filter_conflicts_before_pagination_and_retain_unverified(
    configurator_api_env: tuple[TestClient, str, bool],
) -> None:
    client, _, using_real = configurator_api_env
    if not using_real:
        pytest.skip("This regression uses the real AM4/Intel catalog snapshot.")
    boards = client.get(
        "/api/v1/catalog/products", params={"role": "PLACA", "page_size": 100}
    ).json()["items"]
    board = next(p for p in boards if p["nombre"] == "ASRock B550M-HDV")
    selected = [{"product_id": board["id"], "role": "PLACA", "quantity": 1}]
    response = client.post(
        "/api/v1/configurator/candidates",
        json={
            "role": "CPU",
            "items": selected,
            "page_size": 1,
        },
    )
    assert response.status_code == 200, response.text
    first = response.json()
    assert first["hidden_incompatible_count"] > 0
    assert first["pagination"]["total_items"] > 0
    items = []
    for page in range(1, first["pagination"]["total_pages"] + 1):
        res = client.post(
            "/api/v1/configurator/candidates",
            json={
                "role": "CPU",
                "items": selected,
                "page_size": 1,
                "page": page,
            },
        )
        assert res.status_code == 200
        items.extend(res.json()["items"])
    assert len({p["id"] for p in items}) == first["pagination"]["total_items"]
    assert all("Intel" not in p["nombre"] for p in items)
    assert all(p["compatibility_status"] in {"POR_VERIFICAR", "CONDICIONAL"} for p in items)
    # Clearing the board must restore Intel options; no selection cache is shared.
    cleared = client.post("/api/v1/configurator/candidates", json={"role": "CPU", "page_size": 100})
    assert any("Intel" in p["nombre"] for p in cleared.json()["items"])
    assert cleared.json()["hidden_incompatible_count"] == 0
    # Search and pagination count only eligible choices.
    empty = client.post(
        "/api/v1/configurator/candidates", json={"role": "CPU", "items": selected, "q": "Intel"}
    )
    assert empty.json()["pagination"]["total_items"] == 0
    assert empty.json()["items"] == []
    tampered = client.post(
        "/api/v1/configurator/candidates",
        json={
            "role": "CPU",
            "items": [{"product_id": board["id"], "role": "CPU"}],
        },
    )
    assert tampered.status_code == 400
