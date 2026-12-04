"""Real PostgreSQL 17 integration test for read-only export, schema DDL, and idempotent import.

Spins up a completely isolated, non-admin ephemeral PostgreSQL 17 cluster using initdb/pg_ctl
on an unused localhost port (never touching port 5432 or any remote Supabase project),
tests export_from_postgres + SQL migration + dry-run rollback + idempotent double import,
and cleanly stops and removes the temporary cluster on teardown.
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
from psycopg.rows import dict_row
from tests.unit.test_migration_contract_and_exporter import (
    _ATTR_SOCKET,
    _CAT_CPU,
    _CAT_ROOT,
    _PROD_CPU_OK,
    build_synthetic_source_snapshot,
)

from app.migration.contract import LOT1_TABLE_ORDER
from app.migration.exporter import export_from_postgres, write_bundle_file
from app.migration.importer import apply_schema_migration, import_lot_bundle, load_bundle_file

_PG17_BIN = Path(r"C:\Program Files\PostgreSQL\17\bin")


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


def _seed_ephemeral_rya_source(source_dsn: str) -> None:
    """Create a minimal synthetic rya schema on the ephemeral local cluster to test exporter SQL."""
    ddl = """
    CREATE SCHEMA rya;
    CREATE TABLE rya.categorias (
        id uuid PRIMARY KEY,
        parent_id uuid REFERENCES rya.categorias(id),
        nombre varchar NOT NULL,
        slug varchar NOT NULL UNIQUE,
        acronimo varchar,
        posicion int NOT NULL DEFAULT 0,
        created_at timestamptz NOT NULL DEFAULT now(),
        created_by uuid,
        updated_at timestamptz NOT NULL DEFAULT now(),
        updated_by uuid,
        deleted_at timestamptz,
        deleted_by uuid,
        is_deleted boolean NOT NULL DEFAULT false
    );
    CREATE TABLE rya.marcas (
        id uuid PRIMARY KEY,
        nombre varchar NOT NULL UNIQUE,
        slug varchar NOT NULL UNIQUE,
        logo_url text,
        descripcion text,
        created_at timestamptz NOT NULL DEFAULT now(),
        created_by uuid,
        updated_at timestamptz NOT NULL DEFAULT now(),
        is_deleted boolean NOT NULL DEFAULT false
    );
    CREATE TABLE rya.tipos_producto (
        id uuid PRIMARY KEY,
        codigo varchar NOT NULL UNIQUE,
        descripcion text,
        created_at timestamptz NOT NULL DEFAULT now(),
        updated_at timestamptz NOT NULL DEFAULT now(),
        is_deleted boolean NOT NULL DEFAULT false
    );
    CREATE TABLE rya.productos (
        id uuid PRIMARY KEY,
        categoria_id uuid NOT NULL REFERENCES rya.categorias(id),
        marca_id uuid REFERENCES rya.marcas(id),
        tipo_id uuid NOT NULL REFERENCES rya.tipos_producto(id),
        sku varchar NOT NULL UNIQUE,
        nombre varchar NOT NULL,
        slug varchar NOT NULL UNIQUE,
        descripcion text,
        precio_base numeric NOT NULL,
        costo_referencia numeric,
        activo boolean NOT NULL DEFAULT true,
        vendible boolean NOT NULL DEFAULT true,
        requiere_serie boolean NOT NULL DEFAULT false,
        requiere_envio boolean NOT NULL DEFAULT true,
        created_at timestamptz NOT NULL DEFAULT now(),
        created_by uuid,
        updated_at timestamptz NOT NULL DEFAULT now(),
        updated_by uuid,
        deleted_at timestamptz,
        deleted_by uuid,
        is_deleted boolean NOT NULL DEFAULT false
    );
    CREATE TABLE rya.imagenes_producto (
        id uuid PRIMARY KEY,
        producto_id uuid NOT NULL REFERENCES rya.productos(id),
        url text NOT NULL,
        texto_alternativo varchar,
        posicion int NOT NULL DEFAULT 0,
        principal boolean NOT NULL DEFAULT false,
        created_at timestamptz NOT NULL DEFAULT now(),
        created_by uuid,
        updated_at timestamptz NOT NULL DEFAULT now(),
        is_deleted boolean NOT NULL DEFAULT false
    );
    CREATE TABLE rya.atributos_tecnicos (
        id uuid PRIMARY KEY,
        codigo varchar NOT NULL UNIQUE,
        nombre varchar NOT NULL,
        tipo_dato varchar NOT NULL,
        unidad varchar,
        filtrable boolean NOT NULL DEFAULT true,
        created_at timestamptz NOT NULL DEFAULT now(),
        updated_at timestamptz NOT NULL DEFAULT now(),
        is_deleted boolean NOT NULL DEFAULT false
    );
    CREATE TABLE rya.atributos_categoria (
        id uuid PRIMARY KEY,
        categoria_id uuid NOT NULL REFERENCES rya.categorias(id),
        atributo_id uuid NOT NULL REFERENCES rya.atributos_tecnicos(id),
        obligatorio boolean NOT NULL DEFAULT false,
        orden int NOT NULL DEFAULT 0,
        created_at timestamptz NOT NULL DEFAULT now(),
        updated_at timestamptz NOT NULL DEFAULT now(),
        is_deleted boolean NOT NULL DEFAULT false
    );
    CREATE TABLE rya.valores_atributo_producto (
        id uuid PRIMARY KEY,
        producto_id uuid NOT NULL REFERENCES rya.productos(id),
        atributo_id uuid NOT NULL REFERENCES rya.atributos_tecnicos(id),
        valor_texto varchar,
        valor_numero numeric,
        valor_booleano boolean,
        created_at timestamptz NOT NULL DEFAULT now(),
        created_by uuid,
        updated_at timestamptz NOT NULL DEFAULT now(),
        is_deleted boolean NOT NULL DEFAULT false
    );
    CREATE TABLE rya.familias_perfil_asesoria (
        id uuid PRIMARY KEY,
        codigo varchar NOT NULL UNIQUE,
        nombre varchar NOT NULL,
        descripcion text,
        icono varchar,
        posicion int NOT NULL DEFAULT 0,
        activo boolean NOT NULL DEFAULT true,
        is_deleted boolean NOT NULL DEFAULT false,
        created_at timestamptz NOT NULL DEFAULT now(),
        updated_at timestamptz NOT NULL DEFAULT now()
    );
    CREATE TABLE rya.perfiles_asesoria (
        id uuid PRIMARY KEY,
        familia_id uuid NOT NULL REFERENCES rya.familias_perfil_asesoria(id),
        codigo varchar NOT NULL UNIQUE,
        nombre varchar NOT NULL,
        descripcion text,
        prioridad_cpu int NOT NULL DEFAULT 5,
        prioridad_gpu int NOT NULL DEFAULT 5,
        ram_minima_gb int NOT NULL DEFAULT 8,
        requiere_gpu_dedicada boolean NOT NULL DEFAULT false,
        presupuesto_sugerido_min numeric,
        presupuesto_sugerido_max numeric,
        activo boolean NOT NULL DEFAULT true,
        is_deleted boolean NOT NULL DEFAULT false,
        created_at timestamptz NOT NULL DEFAULT now(),
        updated_at timestamptz NOT NULL DEFAULT now()
    );
    CREATE TABLE rya.reglas_presupuesto_perfil (
        id uuid PRIMARY KEY,
        perfil_id uuid NOT NULL REFERENCES rya.perfiles_asesoria(id),
        tipo_componente_codigo varchar NOT NULL,
        porcentaje_min numeric,
        porcentaje_max numeric,
        obligatorio boolean NOT NULL DEFAULT true,
        prioridad int,
        created_at timestamptz NOT NULL DEFAULT now()
    );
    CREATE TABLE rya.compatibilidad_cpu_chipset (
        id uuid PRIMARY KEY,
        socket varchar NOT NULL,
        generacion varchar NOT NULL,
        chipset varchar NOT NULL,
        requiere_actualizacion boolean NOT NULL DEFAULT false,
        created_at timestamptz NOT NULL DEFAULT now()
    );
    """
    snap = build_synthetic_source_snapshot()
    # Ensure parent category inserted first in source
    cats_ordered = sorted(snap["categorias"], key=lambda r: r["parent_id"] is not None)

    with psycopg.connect(source_dsn, autocommit=True) as conn, conn.cursor() as cur:
        cur.execute(ddl)
        for row in cats_ordered:
            cur.execute(
                """
                INSERT INTO rya.categorias (
                    id, parent_id, nombre, slug, acronimo, posicion,
                    created_at, created_by, updated_at, is_deleted
                )
                VALUES (
                    %(id)s, %(parent_id)s, %(nombre)s, %(slug)s, %(acronimo)s, %(posicion)s,
                    %(created_at)s, %(created_by)s, %(updated_at)s, %(is_deleted)s
                )
                """,
                {**row, "created_by": row.get("created_by")},
            )
        for row in snap["marcas"]:
            cur.execute(
                """
                INSERT INTO rya.marcas (
                    id, nombre, slug, logo_url, descripcion,
                    created_at, created_by, updated_at, is_deleted
                )
                VALUES (
                    %(id)s, %(nombre)s, %(slug)s, %(logo_url)s, %(descripcion)s,
                    %(created_at)s, %(created_by)s, %(updated_at)s, %(is_deleted)s
                )
                """,
                {**row, "created_by": row.get("created_by")},
            )
        for row in snap["tipos_producto"]:
            cur.execute(
                """
                INSERT INTO rya.tipos_producto (
                    id, codigo, descripcion, created_at, updated_at, is_deleted
                )
                VALUES (
                    %(id)s, %(codigo)s, %(descripcion)s,
                    %(created_at)s, %(updated_at)s, %(is_deleted)s
                )
                """,
                row,
            )
        for row in snap["productos"]:
            cur.execute(
                """
                INSERT INTO rya.productos (
                    id, categoria_id, marca_id, tipo_id, sku, nombre, slug, descripcion,
                    precio_base, costo_referencia, activo, vendible,
                    created_at, created_by, updated_at, is_deleted
                )
                VALUES (
                    %(id)s, %(categoria_id)s, %(marca_id)s, %(tipo_id)s, %(sku)s, %(nombre)s,
                    %(slug)s, %(descripcion)s, %(precio_base)s, %(costo_referencia)s,
                    %(activo)s, %(vendible)s, %(created_at)s, %(created_by)s,
                    %(updated_at)s, %(is_deleted)s
                )
                """,
                {
                    **row,
                    "costo_referencia": row.get("costo_referencia"),
                    "created_by": row.get("created_by"),
                },
            )
        for row in snap["imagenes_producto"]:
            cur.execute(
                """
                INSERT INTO rya.imagenes_producto (
                    id, producto_id, url, texto_alternativo, posicion, principal,
                    created_at, created_by, updated_at, is_deleted
                )
                VALUES (
                    %(id)s, %(producto_id)s, %(url)s, %(texto_alternativo)s, %(posicion)s,
                    %(principal)s, %(created_at)s, %(created_by)s, %(updated_at)s, %(is_deleted)s
                )
                """,
                {**row, "created_by": row.get("created_by")},
            )
        for row in snap["atributos_tecnicos"]:
            cur.execute(
                """
                INSERT INTO rya.atributos_tecnicos (
                    id, codigo, nombre, tipo_dato, unidad, filtrable,
                    created_at, updated_at, is_deleted
                )
                VALUES (
                    %(id)s, %(codigo)s, %(nombre)s, %(tipo_dato)s, %(unidad)s,
                    %(filtrable)s, %(created_at)s, %(updated_at)s, %(is_deleted)s
                )
                """,
                row,
            )
        for row in snap["atributos_categoria"]:
            cur.execute(
                """
                INSERT INTO rya.atributos_categoria (
                    id, categoria_id, atributo_id, obligatorio, orden,
                    created_at, updated_at, is_deleted
                )
                VALUES (
                    %(id)s, %(categoria_id)s, %(atributo_id)s, %(obligatorio)s, %(orden)s,
                    %(created_at)s, %(updated_at)s, %(is_deleted)s
                )
                """,
                row,
            )
        for row in snap["valores_atributo_producto"]:
            cur.execute(
                """
                INSERT INTO rya.valores_atributo_producto (
                    id, producto_id, atributo_id, valor_texto, valor_numero, valor_booleano,
                    created_at, created_by, updated_at, is_deleted
                )
                VALUES (
                    %(id)s, %(producto_id)s, %(atributo_id)s, %(valor_texto)s, %(valor_numero)s,
                    %(valor_booleano)s, %(created_at)s, %(created_by)s,
                    %(updated_at)s, %(is_deleted)s
                )
                """,
                {**row, "created_by": row.get("created_by")},
            )
        for row in snap["familias_perfil_asesoria"]:
            cur.execute(
                """
                INSERT INTO rya.familias_perfil_asesoria (
                    id, codigo, nombre, descripcion, icono, posicion,
                    activo, is_deleted, created_at, updated_at
                )
                VALUES (
                    %(id)s, %(codigo)s, %(nombre)s, %(descripcion)s, %(icono)s, %(posicion)s,
                    %(activo)s, %(is_deleted)s, %(created_at)s, %(updated_at)s
                )
                """,
                row,
            )
        for row in snap["perfiles_asesoria"]:
            cur.execute(
                """
                INSERT INTO rya.perfiles_asesoria (
                    id, familia_id, codigo, nombre, descripcion, prioridad_cpu, prioridad_gpu,
                    ram_minima_gb, requiere_gpu_dedicada, presupuesto_sugerido_min,
                    presupuesto_sugerido_max, activo, is_deleted, created_at, updated_at
                )
                VALUES (
                    %(id)s, %(familia_id)s, %(codigo)s, %(nombre)s, %(descripcion)s,
                    %(prioridad_cpu)s, %(prioridad_gpu)s, %(ram_minima_gb)s,
                    %(requiere_gpu_dedicada)s, %(presupuesto_sugerido_min)s,
                    %(presupuesto_sugerido_max)s, %(activo)s, %(is_deleted)s,
                    %(created_at)s, %(updated_at)s
                )
                """,
                row,
            )
        for row in snap["reglas_presupuesto_perfil"]:
            cur.execute(
                """
                INSERT INTO rya.reglas_presupuesto_perfil
                    (id, perfil_id, tipo_componente_codigo, porcentaje_min, porcentaje_max,
                     obligatorio, prioridad, created_at)
                VALUES
                    (%(id)s, %(perfil_id)s, %(tipo_componente_codigo)s, %(porcentaje_min)s,
                     %(porcentaje_max)s, %(obligatorio)s, %(prioridad)s, %(created_at)s)
                """,
                row,
            )
        for row in snap["compatibilidad_cpu_chipset"]:
            cur.execute(
                """
                INSERT INTO rya.compatibilidad_cpu_chipset
                    (id, socket, generacion, chipset, requiere_actualizacion, created_at)
                VALUES
                    (%(id)s, %(socket)s, %(generacion)s, %(chipset)s,
                     %(requiere_actualizacion)s, %(created_at)s)
                """,
                row,
            )


@pytest.fixture(scope="module")
def ephemeral_pg_dsns(
    tmp_path_factory: pytest.TempPathFactory,
) -> Generator[tuple[str, str], None, None]:
    initdb = _find_pg_tool("initdb")
    pg_ctl = _find_pg_tool("pg_ctl")
    if initdb is None or pg_ctl is None:
        pytest.skip("Local PostgreSQL initdb/pg_ctl binaries not available on this host.")

    data_dir = tmp_path_factory.mktemp("pg17_smartpc_cluster")
    log_file = data_dir.parent / "pg17_smartpc.log"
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

    admin_dsn = f"postgresql://postgres@127.0.0.1:{port}/postgres"
    source_dsn = f"postgresql://postgres@127.0.0.1:{port}/rya_fixture_source"
    target_dsn = f"postgresql://postgres@127.0.0.1:{port}/smartpc_local_target"

    try:
        with psycopg.connect(admin_dsn, autocommit=True) as conn, conn.cursor() as cur:
            cur.execute("CREATE DATABASE rya_fixture_source")
            cur.execute("CREATE DATABASE smartpc_local_target")

        _seed_ephemeral_rya_source(source_dsn)
        yield source_dsn, target_dsn
    finally:
        subprocess.run(
            [str(pg_ctl), "-D", str(data_dir), "stop", "-m", "immediate", "-w"],
            check=False,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )


def test_end_to_end_local_postgres_export_migration_dry_run_and_idempotent_import(
    ephemeral_pg_dsns: tuple[str, str],
    tmp_path: Path,
) -> None:
    source_dsn, target_dsn = ephemeral_pg_dsns

    # 1. Read-only single-snapshot export from ephemeral rya source
    bundle = export_from_postgres(
        source_dsn,
        expected_ref="local_fixture",
        allow_local_fixture=True,
        dry_run=False,
    )
    bundle_file = write_bundle_file(bundle, tmp_path / "lot1-fixture-export.json")
    reloaded = load_bundle_file(bundle_file)

    assert reloaded["manifest"]["counts_by_table"]["productos"] == 2
    assert reloaded["manifest"]["counts_by_table"]["valores_atributo_producto"] == 2

    # 2. Apply additive migration SQL to independent target DB
    apply_schema_migration(target_dsn)

    # 3. Dry-run import must rollback and persist ZERO rows
    dry_report = import_lot_bundle(reloaded, target_dsn=target_dsn, dry_run=True)
    assert dry_report.dry_run is True
    assert dry_report.persisted is False
    assert dry_report.processed_counts["productos"] == 2

    with psycopg.connect(target_dsn, row_factory=dict_row) as conn, conn.cursor() as cur:
        cur.execute("SELECT COUNT(*) AS cnt FROM smartpc.productos")
        row = cur.fetchone()
        assert row is not None and row["cnt"] == 0

    # 4. Real import (1st run) persists exact manifest counts and exact Decimal price
    first_report = import_lot_bundle(reloaded, target_dsn=target_dsn, dry_run=False)
    assert first_report.persisted is True
    for table in LOT1_TABLE_ORDER:
        assert (
            first_report.target_counts_after[table]
            == reloaded["manifest"]["counts_by_table"][table]
        )

    with psycopg.connect(target_dsn, row_factory=dict_row) as conn, conn.cursor() as cur:
        cur.execute(
            "SELECT precio_base, moneda_referencia FROM smartpc.productos WHERE id = %s",
            (_PROD_CPU_OK,),
        )
        prod = cur.fetchone()
        assert prod is not None
        assert prod["precio_base"] == Decimal("1299.95")
        assert prod["moneda_referencia"] == "PEN"

        # Add an unrelated brand row to verify 2nd load does NOT delete unrelated data
        cur.execute(
            """
            INSERT INTO smartpc.marcas (id, nombre, slug)
            VALUES ('29999999-0000-4000-8000-000000000099', 'LocalExtraBrand', 'local-extra-brand')
            """
        )
        conn.commit()

    # 5. Real import (2nd run) is idempotent: no duplicates, unrelated row preserved
    second_report = import_lot_bundle(reloaded, target_dsn=target_dsn, dry_run=False)
    assert second_report.target_counts_after["productos"] == 2
    assert second_report.target_counts_after["marcas"] == 2  # 1 imported + 1 unrelated preserved

    # 6. Verify PostgreSQL enforces category cycle trigger and EAV single-value CHECK
    with psycopg.connect(target_dsn) as conn:
        with (
            pytest.raises(psycopg.errors.RaiseException, match="Ciclo de categorías"),
            conn.cursor() as cur,
        ):
            cur.execute(
                "UPDATE smartpc.categorias SET parent_id = %s WHERE id = %s",
                (_CAT_CPU, _CAT_ROOT),
            )
        conn.rollback()

        with pytest.raises(psycopg.errors.CheckViolation), conn.cursor() as cur:
            cur.execute(
                """
                    INSERT INTO smartpc.valores_atributo_producto
                        (id, producto_id, atributo_id, valor_texto, valor_numero, valor_booleano)
                    VALUES
                        ('79999999-0000-4000-8000-000000000099', %s, %s, 'AM5', 65, NULL)
                    """,
                (_PROD_CPU_OK, _ATTR_SOCKET),
            )
        conn.rollback()
