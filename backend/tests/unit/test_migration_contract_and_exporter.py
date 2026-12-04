"""Unit tests for Migration Lot 1 contract, safety guards, and in-memory exporter.

All product/catalog rows in this module are synthetic test fixtures clearly isolated to tests
and are never used as catalog seeds.
"""

from __future__ import annotations

import copy
import json
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from app.migration.contract import (
    CHIPSET_MATRIX_SCOPE,
    CONTRACT_CURRENCY,
    FORBIDDEN_COLUMNS,
    LOT1_TABLE_ORDER,
    BundleValidationError,
    MigrationSafetyError,
    assert_safe_target_dsn,
    validate_lot_bundle,
)
from app.migration.exporter import export_from_in_memory_snapshot

_NOW = datetime(2026, 12, 3, 5, 0, tzinfo=UTC)

# Synthetic deterministic UUIDs for isolated unit tests only
_CAT_ROOT = "10000000-0000-4000-8000-000000000001"
_CAT_CPU = "10000000-0000-4000-8000-000000000002"
_CAT_KB = "10000000-0000-4000-8000-000000000003"
_BRAND_1 = "20000000-0000-4000-8000-000000000001"
_BRAND_UNUSED = "20000000-0000-4000-8000-000000000002"
_TYPE_HW = "30000000-0000-4000-8000-000000000001"
_PROD_CPU_OK = "40000000-0000-4000-8000-000000000001"
_PROD_KB_OK = "40000000-0000-4000-8000-000000000002"
_PROD_DELETED = "40000000-0000-4000-8000-000000000003"
_PROD_INACTIVE = "40000000-0000-4000-8000-000000000004"
_PROD_NOT_SELLABLE = "40000000-0000-4000-8000-000000000005"
_IMG_OK = "50000000-0000-4000-8000-000000000001"
_IMG_DELETED = "50000000-0000-4000-8000-000000000002"
_ATTR_SOCKET = "60000000-0000-4000-8000-000000000001"
_ATTR_TDP = "60000000-0000-4000-8000-000000000002"
_ATTR_DELETED = "60000000-0000-4000-8000-000000000003"
_ATCAT_1 = "61000000-0000-4000-8000-000000000001"
_VAL_1 = "70000000-0000-4000-8000-000000000001"
_VAL_2 = "70000000-0000-4000-8000-000000000002"
_VAL_DEL_ATTR = "70000000-0000-4000-8000-000000000003"
_VAL_DEL_PROD = "70000000-0000-4000-8000-000000000004"
_FAM_1 = "80000000-0000-4000-8000-000000000001"
_PROF_1 = "81000000-0000-4000-8000-000000000001"
_RULE_1 = "82000000-0000-4000-8000-000000000001"
_CHIP_1 = "90000000-0000-4000-8000-000000000001"
_ACTOR_UUID = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"


def build_synthetic_source_snapshot() -> dict[str, list[dict[str, Any]]]:
    """Build a synthetic in-memory source resembling rya schema (tests only)."""
    return {
        "categorias": [
            {
                "id": _CAT_CPU,
                "parent_id": _CAT_ROOT,
                "nombre": "Procesadores",
                "slug": "procesadores",
                "acronimo": None,
                "posicion": 1,
                "created_at": _NOW,
                "updated_at": _NOW,
                "created_by": _ACTOR_UUID,
                "is_deleted": False,
            },
            {
                "id": _CAT_ROOT,
                "parent_id": None,
                "nombre": "Componentes",
                "slug": "componentes",
                "acronimo": "COMP",
                "posicion": 0,
                "created_at": _NOW,
                "updated_at": _NOW,
                "created_by": _ACTOR_UUID,
                "is_deleted": False,
            },
            {
                "id": _CAT_KB,
                "parent_id": None,
                "nombre": "Teclados",
                "slug": "teclados",
                "acronimo": "TECLADOS",
                "posicion": 2,
                "created_at": _NOW,
                "updated_at": _NOW,
                "is_deleted": False,
            },
        ],
        "marcas": [
            {
                "id": _BRAND_1,
                "nombre": "SyntheticBrand",
                "slug": "synthetic-brand",
                "logo_url": "https://cdn.example.com/logo.png",
                "descripcion": "Fixture brand",
                "created_at": _NOW,
                "updated_at": _NOW,
                "created_by": _ACTOR_UUID,
                "is_deleted": False,
            },
            {
                "id": _BRAND_UNUSED,
                "nombre": "UnusedBrand",
                "slug": "unused-brand",
                "logo_url": None,
                "descripcion": None,
                "created_at": _NOW,
                "updated_at": _NOW,
                "is_deleted": False,
            },
        ],
        "tipos_producto": [
            {
                "id": _TYPE_HW,
                "codigo": "HARDWARE",
                "descripcion": "Componente fisico",
                "created_at": _NOW,
                "updated_at": _NOW,
                "is_deleted": False,
            }
        ],
        "productos": [
            {
                "id": _PROD_CPU_OK,
                "categoria_id": _CAT_CPU,
                "marca_id": _BRAND_1,
                "tipo_id": _TYPE_HW,
                "sku": "FIX-CPU-01",
                "nombre": "Fixture CPU",
                "slug": "fixture-cpu",
                "descripcion": "Synthetic test CPU",
                "precio_base": Decimal("1299.95"),
                "costo_referencia": Decimal("900.00"),
                "activo": True,
                "vendible": True,
                "requiere_serie": True,
                "requiere_envio": True,
                "created_at": _NOW,
                "updated_at": _NOW,
                "created_by": _ACTOR_UUID,
                "updated_by": _ACTOR_UUID,
                "deleted_by": None,
                "deleted_at": None,
                "is_deleted": False,
            },
            {
                "id": _PROD_KB_OK,
                "categoria_id": _CAT_KB,
                "marca_id": _BRAND_1,
                "tipo_id": _TYPE_HW,
                "sku": "FIX-KB-01",
                "nombre": "Fixture Keyboard",
                "slug": "fixture-keyboard",
                "descripcion": "Synthetic peripheral",
                "precio_base": Decimal("149.50"),
                "costo_referencia": Decimal("80.00"),
                "activo": True,
                "vendible": True,
                "created_at": _NOW,
                "updated_at": _NOW,
                "is_deleted": False,
            },
            {
                "id": _PROD_DELETED,
                "categoria_id": _CAT_CPU,
                "marca_id": _BRAND_UNUSED,
                "tipo_id": _TYPE_HW,
                "sku": "FIX-CPU-DEL",
                "nombre": "Deleted CPU",
                "slug": "deleted-cpu",
                "descripcion": None,
                "precio_base": Decimal("999.00"),
                "costo_referencia": Decimal("700.00"),
                "activo": True,
                "vendible": True,
                "created_at": _NOW,
                "updated_at": _NOW,
                "is_deleted": True,
            },
            {
                "id": _PROD_INACTIVE,
                "categoria_id": _CAT_CPU,
                "marca_id": _BRAND_1,
                "tipo_id": _TYPE_HW,
                "sku": "FIX-CPU-INACT",
                "nombre": "Inactive CPU",
                "slug": "inactive-cpu",
                "descripcion": None,
                "precio_base": Decimal("899.00"),
                "activo": False,
                "vendible": True,
                "created_at": _NOW,
                "updated_at": _NOW,
                "is_deleted": False,
            },
            {
                "id": _PROD_NOT_SELLABLE,
                "categoria_id": _CAT_CPU,
                "marca_id": _BRAND_1,
                "tipo_id": _TYPE_HW,
                "sku": "FIX-CPU-NOSALE",
                "nombre": "Non-sellable CPU",
                "slug": "non-sellable-cpu",
                "descripcion": None,
                "precio_base": Decimal("799.00"),
                "activo": True,
                "vendible": False,
                "created_at": _NOW,
                "updated_at": _NOW,
                "is_deleted": False,
            },
        ],
        "imagenes_producto": [
            {
                "id": _IMG_OK,
                "producto_id": _PROD_CPU_OK,
                "url": "https://images.unsplash.com/photo-test",
                "texto_alternativo": "CPU",
                "posicion": 0,
                "principal": True,
                "created_at": _NOW,
                "updated_at": _NOW,
                "created_by": _ACTOR_UUID,
                "is_deleted": False,
            },
            {
                "id": _IMG_DELETED,
                "producto_id": _PROD_CPU_OK,
                "url": "https://cdn.example.com/old.png",
                "texto_alternativo": "Old",
                "posicion": 1,
                "principal": False,
                "created_at": _NOW,
                "updated_at": _NOW,
                "is_deleted": True,
            },
        ],
        "atributos_tecnicos": [
            {
                "id": _ATTR_SOCKET,
                "codigo": "CATALOG_TECH_CPU_SOCKET",
                "nombre": "Ficha · Socket",
                "tipo_dato": "TEXTO",
                "unidad": None,
                "filtrable": True,
                "created_at": _NOW,
                "updated_at": _NOW,
                "is_deleted": False,
            },
            {
                "id": _ATTR_TDP,
                "codigo": "CATALOG_TECH_CPU_TDP_W",
                "nombre": "Ficha · TDP",
                "tipo_dato": "NUMERO",
                "unidad": "W",
                "filtrable": False,
                "created_at": _NOW,
                "updated_at": _NOW,
                "is_deleted": False,
            },
            {
                "id": _ATTR_DELETED,
                "codigo": "LEGACY_OLD",
                "nombre": "Obsoleto",
                "tipo_dato": "TEXTO",
                "unidad": None,
                "filtrable": False,
                "created_at": _NOW,
                "updated_at": _NOW,
                "is_deleted": True,
            },
        ],
        "atributos_categoria": [
            {
                "id": _ATCAT_1,
                "categoria_id": _CAT_CPU,
                "atributo_id": _ATTR_SOCKET,
                "obligatorio": True,
                "orden": 1,
                "created_at": _NOW,
                "updated_at": _NOW,
                "is_deleted": False,
            }
        ],
        "valores_atributo_producto": [
            {
                "id": _VAL_1,
                "producto_id": _PROD_CPU_OK,
                "atributo_id": _ATTR_SOCKET,
                "valor_texto": "AM5",
                "valor_numero": None,
                "valor_booleano": None,
                "created_at": _NOW,
                "updated_at": _NOW,
                "created_by": _ACTOR_UUID,
                "is_deleted": False,
            },
            {
                "id": _VAL_2,
                "producto_id": _PROD_CPU_OK,
                "atributo_id": _ATTR_TDP,
                "valor_texto": None,
                "valor_numero": Decimal("65.0000"),
                "valor_booleano": None,
                "created_at": _NOW,
                "updated_at": _NOW,
                "is_deleted": False,
            },
            {
                "id": _VAL_DEL_ATTR,
                "producto_id": _PROD_CPU_OK,
                "atributo_id": _ATTR_DELETED,
                "valor_texto": "skip",
                "valor_numero": None,
                "valor_booleano": None,
                "created_at": _NOW,
                "updated_at": _NOW,
                "is_deleted": False,
            },
            {
                "id": _VAL_DEL_PROD,
                "producto_id": _PROD_DELETED,
                "atributo_id": _ATTR_SOCKET,
                "valor_texto": "AM4",
                "valor_numero": None,
                "valor_booleano": None,
                "created_at": _NOW,
                "updated_at": _NOW,
                "is_deleted": False,
            },
        ],
        "familias_perfil_asesoria": [
            {
                "id": _FAM_1,
                "codigo": "USO-GENERAL",
                "nombre": "Uso General",
                "descripcion": "Familia fixture",
                "icono": "tune",
                "posicion": 1,
                "activo": True,
                "is_deleted": False,
                "created_at": _NOW,
                "updated_at": _NOW,
            }
        ],
        "perfiles_asesoria": [
            {
                "id": _PROF_1,
                "familia_id": _FAM_1,
                "codigo": "PROGRAMACION",
                "nombre": "Programacion",
                "descripcion": "Perfil fixture",
                "prioridad_cpu": 10,
                "prioridad_gpu": 5,
                "ram_minima_gb": 16,
                "requiere_gpu_dedicada": False,
                "presupuesto_sugerido_min": Decimal("2500.00"),
                "presupuesto_sugerido_max": Decimal("5000.00"),
                "activo": True,
                "is_deleted": False,
                "created_at": _NOW,
                "updated_at": _NOW,
            }
        ],
        "reglas_presupuesto_perfil": [
            {
                "id": _RULE_1,
                "perfil_id": _PROF_1,
                "tipo_componente_codigo": "CPU",
                "porcentaje_min": Decimal("35.00"),
                "porcentaje_max": Decimal("45.00"),
                "obligatorio": True,
                "prioridad": 1,
                "created_at": _NOW,
            }
        ],
        "compatibilidad_cpu_chipset": [
            {
                "id": _CHIP_1,
                "socket": "AM5",
                "generacion": "Ryzen 7000",
                "chipset": "B650",
                "requiere_actualizacion": False,
                "created_at": _NOW,
            }
        ],
    }


def test_exporter_filters_ineligible_rows_strips_forbidden_columns_and_preserves_closure() -> None:
    bundle = export_from_in_memory_snapshot(build_synthetic_source_snapshot(), dry_run=True)
    tables = bundle["tables"]
    manifest = bundle["manifest"]

    # 1. Only eligible products remain (CPU + Keyboard); deleted/inactive/non-sellable excluded
    assert [p["id"] for p in tables["productos"]] == [_PROD_CPU_OK, _PROD_KB_OK]
    assert manifest["omissions"]["source_filter_stats"]["omitted_source_productos"] == 3

    # 2. Ancestor category comes before child category
    cat_ids = [c["id"] for c in tables["categorias"]]
    assert cat_ids.index(_CAT_ROOT) < cat_ids.index(_CAT_CPU)

    # 3. Unused brand linked only to deleted product is excluded; referenced brand preserved
    assert [b["id"] for b in tables["marcas"]] == [_BRAND_1]

    # 4. Forbidden columns (costs, actors, soft delete) never leak into any table
    for table in LOT1_TABLE_ORDER:
        for row in tables[table]:
            assert not (set(row.keys()) & FORBIDDEN_COLUMNS)

    # 5. Decimal precision and PEN reference currency preserved exactly
    cpu_row = next(p for p in tables["productos"] if p["id"] == _PROD_CPU_OK)
    assert cpu_row["precio_base"] == "1299.95"
    assert cpu_row["moneda_referencia"] == CONTRACT_CURRENCY

    # 6. EAV rows filter out deleted attributes & deleted products and keep 1 typed value
    assert [v["id"] for v in tables["valores_atributo_producto"]] == [_VAL_1, _VAL_2]

    # 7. Image provenance and chipset scope tags applied
    assert tables["imagenes_producto"][0]["origen_url"] == "UNSPLASH_REQUIERE_REVISION"
    assert tables["compatibilidad_cpu_chipset"][0]["alcance_referencia"] == CHIPSET_MATRIX_SCOPE

    # 8. Manifest counts match actual counts
    for table in LOT1_TABLE_ORDER:
        assert manifest["counts_by_table"][table] == len(tables[table])


def test_bundle_validation_rejects_tampering_and_metadata_capture() -> None:
    bundle = export_from_in_memory_snapshot(build_synthetic_source_snapshot(), dry_run=True)

    tampered = copy.deepcopy(bundle)
    tampered["tables"]["productos"][0]["precio_base"] = "1.00"
    with pytest.raises(BundleValidationError, match="Hash SHA-256"):
        validate_lot_bundle(tampered)

    # Metadata capture JSON must NOT pass as a data export bundle
    review_json = (
        Path(__file__).resolve().parents[3] / "database" / "source" / "rya-review-2026-12-03.json"
    )
    if review_json.is_file():
        metadata_doc = json.loads(review_json.read_text(encoding="utf-8"))
        with pytest.raises(BundleValidationError):
            validate_lot_bundle(metadata_doc)


def test_target_dsn_guard_blocks_rya_and_remote_supabase() -> None:
    # Direct RYA host
    with pytest.raises(MigrationSafetyError, match="RYA"):
        assert_safe_target_dsn(
            "postgresql://postgres:secret@db.rasudbiaxwyoojxxdutz.supabase.co:5432/postgres"
        )

    # RYA pooler username
    with pytest.raises(MigrationSafetyError, match="RYA"):
        assert_safe_target_dsn(
            "postgresql://postgres.rasudbiaxwyoojxxdutz:secret@aws-0-us-west-2.pooler.supabase.com:6543/postgres"
        )

    # Any remote Supabase host blocked in Phase 2B
    with pytest.raises(MigrationSafetyError, match="Supabase remotos"):
        assert_safe_target_dsn(
            "postgresql://postgres:secret@db.otherprojectref.supabase.co:5432/postgres"
        )

    # Non-local host blocked by default
    with pytest.raises(MigrationSafetyError, match="no es local"):
        assert_safe_target_dsn("postgresql://user:pass@10.0.0.50:5432/smartpc")

    # Local independent Postgres allowed
    assert_safe_target_dsn("postgresql://postgres@127.0.0.1:55432/smartpc_test")
    assert_safe_target_dsn("postgresql://postgres@localhost:5432/smartpc_test")
