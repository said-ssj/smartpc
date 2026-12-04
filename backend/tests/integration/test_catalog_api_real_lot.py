"""Integration tests for /api/v1/catalog against an isolated local PostgreSQL 17 cluster.

When database/backups/rya-lot1-real-20261203.json is present locally, runs against the full
real 111-product Lot 1 export under RLS with a non-superuser login inheriting
smartpc_catalog_reader. Never connects to RYA or remote Supabase.
"""

from __future__ import annotations

import shutil
import socket
import subprocess
from collections.abc import Generator
from decimal import Decimal
from pathlib import Path

import psycopg
import pytest
from fastapi.testclient import TestClient
from tests.unit.test_migration_contract_and_exporter import build_synthetic_source_snapshot

from app.core.config import PROJECT_ROOT, Settings, get_settings
from app.core.database import reset_engine
from app.functional.technical_dictionary import is_private_attribute_code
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
def catalog_api_env(
    tmp_path_factory: pytest.TempPathFactory,
) -> Generator[tuple[TestClient, bool], None, None]:
    initdb = _find_pg_tool("initdb")
    pg_ctl = _find_pg_tool("pg_ctl")
    if initdb is None or pg_ctl is None:
        pytest.skip("Local PostgreSQL initdb/pg_ctl binaries not available on this host.")

    data_dir = tmp_path_factory.mktemp("pg17_smartpc_catalog_api")
    log_file = data_dir.parent / "pg17_smartpc_catalog_api.log"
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
    admin_db_dsn = f"postgresql://postgres@127.0.0.1:{port}/smartpc_catalog_test"
    reader_db_dsn = f"postgresql://smartpc_app_test@127.0.0.1:{port}/smartpc_catalog_test"

    try:
        with psycopg.connect(admin_root_dsn, autocommit=True) as conn, conn.cursor() as cur:
            cur.execute("CREATE DATABASE smartpc_catalog_test")

        # 1. Apply Lot 1 schema migration
        apply_schema_migration(admin_db_dsn)

        # 2. Apply RLS + smartpc_catalog_reader security migration and non-superuser test login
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
            if _SECURITY_MIGRATION.is_file():
                cur.execute(_SECURITY_MIGRATION.read_text(encoding="utf-8"))
            cur.execute(
                """
                CREATE ROLE smartpc_app_test LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS
                IN ROLE smartpc_catalog_reader
                """
            )

        # 3. Load real validated Lot 1 bundle if available locally, else isolated synthetic fixture
        using_real_bundle = _REAL_LOT1_BUNDLE.is_file()
        bundle = (
            load_bundle_file(_REAL_LOT1_BUNDLE)
            if using_real_bundle
            else export_from_in_memory_snapshot(build_synthetic_source_snapshot(), dry_run=False)
        )
        import_lot_bundle(bundle, target_dsn=admin_db_dsn, dry_run=False)

        # 4. Boot FastAPI using the restricted read-only login (under RLS)
        reset_engine()
        migration = PROJECT_ROOT / "database/migrations/20261204071521_admin_catalog_writer.sql"
        with psycopg.connect(admin_db_dsn, autocommit=True) as conn:
            conn.execute(migration.read_text(encoding="utf-8"))
            conn.execute("CREATE ROLE smartpc_test_writer LOGIN IN ROLE smartpc_catalog_writer")
        writer = f"postgresql://smartpc_test_writer@127.0.0.1:{port}/smartpc_catalog_test"
        settings = Settings(
            _env_file=None,
            APP_ENV="test",
            DATABASE_URL=reader_db_dsn,
            ADMIN_DATABASE_URL=writer,
        )
        app = create_app(settings=settings)
        app.dependency_overrides[get_settings] = lambda: settings
        client = TestClient(app)

        yield client, using_real_bundle
    finally:
        reset_engine()
        subprocess.run(
            [str(pg_ctl), "-D", str(data_dir), "stop", "-m", "immediate", "-w"],
            check=False,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )


def test_categories_brands_and_public_filters_endpoints(
    catalog_api_env: tuple[TestClient, bool],
) -> None:
    client, using_real_bundle = catalog_api_env

    cat_resp = client.get("/api/v1/catalog/categories")
    assert cat_resp.status_code == 200
    cat_data = cat_resp.json()

    brand_resp = client.get("/api/v1/catalog/brands")
    assert brand_resp.status_code == 200
    brand_data = brand_resp.json()

    filter_resp = client.get("/api/v1/catalog/filters")
    assert filter_resp.status_code == 200
    filter_data = filter_resp.json()

    # No private/internal/metadata attribute may ever appear in public filter facets
    for facet in filter_data["facets"]:
        assert not is_private_attribute_code(facet["codigo"])

    if using_real_bundle:
        assert cat_data["total"] == 14
        assert sum(c["productos_activos"] for c in cat_data["items"]) == 111
        pc_count = sum(c["productos_activos"] for c in cat_data["items"] if c["es_componente_pc"])
        assert pc_count == 65
        assert brand_data["total"] == 38

        cpu_filters = client.get("/api/v1/catalog/filters", params={"category": "procesadores"})
        assert cpu_filters.status_code == 200
        cpu_codes = {f["codigo"] for f in cpu_filters.json()["facets"]}
        assert "CATALOG_TECH_CPU_SOCKET" in cpu_codes
        assert "CATALOG_TECH_CPU_POWER_NOTES" not in cpu_codes


def test_stable_pagination_sorting_and_filtering_on_products(
    catalog_api_env: tuple[TestClient, bool],
) -> None:
    client, using_real_bundle = catalog_api_env

    # Walk all pages with page_size=20 and verify zero duplicates and exact total match
    seen_ids: list[str] = []
    page = 1
    total_expected: int | None = None
    while True:
        resp = client.get(
            "/api/v1/catalog/products",
            params={"page": page, "page_size": 20, "sort": "price_asc"},
        )
        assert resp.status_code == 200
        payload = resp.json()
        if total_expected is None:
            total_expected = payload["pagination"]["total_items"]
        seen_ids.extend(item["id"] for item in payload["items"])
        if not payload["pagination"]["has_next"]:
            break
        page += 1

    assert total_expected is not None
    assert len(seen_ids) == total_expected
    assert len(set(seen_ids)) == total_expected

    if using_real_bundle:
        assert total_expected == 111

        # Verify role filter & only_pc_components filter
        pc_resp = client.get(
            "/api/v1/catalog/products", params={"only_pc_components": "true", "page_size": 100}
        )
        assert pc_resp.status_code == 200
        assert pc_resp.json()["pagination"]["total_items"] == 65

        periph_resp = client.get(
            "/api/v1/catalog/products", params={"only_pc_components": "false", "page_size": 100}
        )
        assert periph_resp.status_code == 200
        assert periph_resp.json()["pagination"]["total_items"] == 46

        cpu_resp = client.get("/api/v1/catalog/products", params={"role": "CPU"})
        assert cpu_resp.status_code == 200
        assert cpu_resp.json()["pagination"]["total_items"] == 14

        # Verify Decimal price range filter
        price_resp = client.get(
            "/api/v1/catalog/products",
            params={"min_price": "500.00", "max_price": "1500.00", "sort": "price_desc"},
        )
        assert price_resp.status_code == 200
        prices = [Decimal(item["precio_base"]) for item in price_resp.json()["items"]]
        assert all(Decimal("500.00") <= p <= Decimal("1500.00") for p in prices)
        assert prices == sorted(prices, reverse=True)

        # Verify typed technical filter
        igpu_resp = client.get(
            "/api/v1/catalog/products",
            params={"category": "procesadores", "attr_bool": "CATALOG_TECH_CPU_IGPU:true"},
        )
        assert igpu_resp.status_code == 200
        assert igpu_resp.json()["pagination"]["total_items"] >= 1


def test_seeded_shuffle_is_stable_across_pages_and_page_sizes(
    catalog_api_env: tuple[TestClient, bool],
) -> None:
    client, _ = catalog_api_env
    query = {"sort": "random", "seed": 321, "page_size": 12}
    first = client.get("/api/v1/catalog/products", params=query)
    assert first.status_code == 200
    ids = [p["id"] for p in first.json()["items"]]
    repeated = client.get("/api/v1/catalog/products", params=query).json()
    assert ids == [p["id"] for p in repeated["items"]]
    second = client.get("/api/v1/catalog/products", params={**query, "page": 2}).json()
    second_ids = [p["id"] for p in second["items"]]
    assert not set(ids) & set(second_ids)
    larger = client.get("/api/v1/catalog/products", params={**query, "page_size": 24}).json()
    assert ids + second_ids == [p["id"] for p in larger["items"]]
    if len(ids) > 3:
        changed = client.get("/api/v1/catalog/products", params={**query, "seed": 654}).json()
        assert ids != [p["id"] for p in changed["items"]]


def test_product_detail_isolates_private_notes_and_handles_incomplete_sheets(
    catalog_api_env: tuple[TestClient, bool],
) -> None:
    client, using_real_bundle = catalog_api_env

    # Reject invalid filter & invalid sort via API
    bad_filter = client.get(
        "/api/v1/catalog/products",
        params={"attr_text": "CATALOG_TECH_MOUSE_INTERNAL_NOTES:x"},
    )
    assert bad_filter.status_code == 400
    assert bad_filter.json()["error"]["code"] == "forbidden_attribute_filter"

    bad_sort = client.get("/api/v1/catalog/products", params={"sort": "precio_base; DROP TABLE"})
    assert bad_sort.status_code == 422

    # 404 on unknown slug
    missing = client.get("/api/v1/catalog/products/slug-que-no-existe")
    assert missing.status_code == 404
    assert missing.json()["error"]["code"] == "product_not_found"

    # Inspect products with and without EAV sheets
    all_prods = client.get("/api/v1/catalog/products", params={"page_size": 100}).json()["items"]
    assert len(all_prods) >= 2

    with_sheet = next(p for p in all_prods if p["tiene_ficha_tecnica"])
    detail_by_slug = client.get(f"/api/v1/catalog/products/{with_sheet['slug']}")
    assert detail_by_slug.status_code == 200
    detail = detail_by_slug.json()

    # Lookup by UUID returns identical product
    detail_by_id = client.get(f"/api/v1/catalog/products/{with_sheet['id']}")
    assert detail_by_id.status_code == 200
    assert detail_by_id.json()["id"] == detail["id"]

    # Commercial sheet stays POR_VERIFICAR and never exposes private notes/metadata
    assert detail["ficha_tecnica"]["estado_revision"] == "POR_VERIFICAR"
    assert detail["ficha_tecnica"]["total_atributos"] > 0
    for attr in detail["ficha_tecnica"]["atributos"]:
        assert not is_private_attribute_code(attr["codigo"])

    if using_real_bundle:
        # Specifically verify mouse products (which have INTERNAL_NOTES & VARIANT_NOTES in DB)
        mice = client.get("/api/v1/catalog/products", params={"category": "mouse"}).json()["items"]
        assert len(mice) == 3
        for mouse in mice:
            m_detail = client.get(f"/api/v1/catalog/products/{mouse['slug']}").json()
            codes = {a["codigo"] for a in m_detail["ficha_tecnica"]["atributos"]}
            assert "CATALOG_TECH_MOUSE_INTERNAL_NOTES" not in codes
            assert "CATALOG_TECH_MOUSE_VARIANT_NOTES" not in codes
            assert "CATALOG_TECH_STATUS" not in codes
            assert "CATALOG_TECH_SOURCE" not in codes
            assert "CATALOG_TECH_TYPE" not in codes

        # Verify a peripheral with NO EAV sheet returns honest SIN_FICHA without invented data
        keyboards = client.get("/api/v1/catalog/products", params={"category": "teclados"}).json()[
            "items"
        ]
        assert len(keyboards) == 15
        kb_detail = client.get(f"/api/v1/catalog/products/{keyboards[0]['slug']}").json()
        assert kb_detail["ficha_tecnica"]["estado_revision"] == "SIN_FICHA"
        assert kb_detail["ficha_tecnica"]["total_atributos"] == 0
        assert kb_detail["ficha_tecnica"]["atributos"] == []


def test_admin_writes_appear_in_catalog(catalog_api_env):
    from uuid import UUID

    from app.core.account_security import AccountIdentity, require_admin
    from app.schemas.account import AccountUser

    client, _ = catalog_api_env
    client.app.dependency_overrides[require_admin] = lambda: AccountIdentity(
        AccountUser(id=UUID(int=1)),
        "test",
        is_admin=True,
    )
    headers = {"Origin": "http://localhost:4201", "X-SmartPC-Request": "1"}
    try:
        metadata = client.get("/api/v1/admin/lookups").json()
        cpu = next(c for c in metadata["categories"] if c["rol"] == "CPU")
        payload = {
            "nombre": "Processor administrative test",
            "sku": "TEST-ADMIN-CPU",
            "categoria_id": cpu["id"],
            "tipo_id": metadata["types"][0]["id"],
            "precio_base": "90.25",
            "estado": "Por verificar",
            "specs": {"CATALOG_TECH_CPU_SOCKET": "AM4"},
        }
        response = client.post("/api/v1/admin/products", json=payload, headers=headers)
        assert response.status_code == 201, response.text
        product_id = response.json()["id"]
        product = client.get(f"/api/v1/catalog/products/{product_id}").json()
        assert product["precio_base"] == "90.25"
        assert product["ficha_tecnica"]["estado_revision"] == "POR_VERIFICAR"
        payload.update(estado="Verificada", fuente_verificacion="https://example.test/manual")
        invalid = client.put(f"/api/v1/admin/products/{product_id}", json=payload, headers=headers)
        assert invalid.status_code == 422
        payload["specs"].update(CATALOG_TECH_CPU_CORES="6", CATALOG_TECH_CPU_THREADS="12")
        verified = client.put(f"/api/v1/admin/products/{product_id}", json=payload, headers=headers)
        assert verified.status_code == 200, verified.text
        assert client.get(f"/api/v1/admin/products/{product_id}").json()["estado"] == "Verificada"
        assert (
            "example.test/manual" not in client.get(f"/api/v1/catalog/products/{product_id}").text
        )
        payload["activo"] = False
        updated = client.put(f"/api/v1/admin/products/{product_id}", json=payload, headers=headers)
        assert updated.status_code == 200, updated.text
        assert client.get(f"/api/v1/catalog/products/{product_id}").status_code == 404
        assert client.get(f"/api/v1/admin/products/{product_id}").json()["activo"] is False
        profile = {
            "nombre": "Perfil de prueba",
            "codigo": "TEST-ADMIN",
            "familia_id": metadata["families"][0]["id"],
            "ram_minima_gb": 16,
            "reglas": [{"tipo_componente_codigo": "CPU", "porcentaje_min": "15.50"}],
        }
        created = client.post("/api/v1/admin/profiles", json=profile, headers=headers)
        assert created.status_code == 201, created.text
        profile_id = created.json()["id"]
        profile["reglas"][0]["porcentaje_min"] = "20.00"
        updated = client.put(f"/api/v1/admin/profiles/{profile_id}", json=profile, headers=headers)
        assert updated.status_code == 200, updated.text
        rows = client.get("/api/v1/admin/profiles").json()
        stored = next(row for row in rows if row["id"] == profile_id)
        assert len(stored["reglas"]) == 1
        assert float(stored["reglas"][0]["porcentaje_min"]) == 20
    finally:
        del client.app.dependency_overrides[require_admin]
