"""Read-only, single-snapshot Lot 1 exporter from RYA-Tech PostgreSQL (rya schema).

Security & safety guarantees:
- Dry-run by default: does NOT write an export file unless --execute is passed.
- Opens an explicit `REPEATABLE READ READ ONLY` transaction on the source database
  so all 12 tables come from one consistent MVCC snapshot and writes are impossible.
- Uses ONLY static, hardcoded SELECT statements with strict column whitelists;
  never accepts arbitrary SQL or free-form identifiers from user input.
- Never invokes mutating RYA SQL functions (e.g. recalcular_configuracion, validar_presupuesto_pc).
- Never prints connection strings, credentials, or personal data.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import psycopg
from psycopg.rows import dict_row

from app.core.config import PROJECT_ROOT
from app.migration.contract import (
    RYA_SOURCE_PROJECT_REF,
    assert_expected_source_dsn,
    build_lot_bundle,
    canonical_json_bytes,
)

# Static, strictly read-only SQL queries operating exclusively on the rya schema.
_SQL_ELIGIBLE_PRODUCT_IDS = """
SELECT p.id
FROM rya.productos AS p
WHERE p.activo = TRUE
  AND p.vendible = TRUE
  AND p.is_deleted = FALSE
ORDER BY p.id
"""

_SQL_OMISSION_COUNTS = """
SELECT
    (SELECT COUNT(*) FROM rya.productos) AS total_productos,
    (
        SELECT COUNT(*)
        FROM rya.productos
        WHERE NOT (activo AND vendible AND NOT is_deleted)
    ) AS omitted_productos,
    (SELECT COUNT(*) FROM rya.valores_atributo_producto) AS total_eav,
    (SELECT COUNT(*) FROM rya.imagenes_producto) AS total_imagenes
"""

_SQL_CATEGORIAS_CLOSURE = """
WITH RECURSIVE seed_cats AS (
    SELECT c.id
    FROM rya.categorias AS c
    WHERE c.is_deleted = FALSE
    UNION
    SELECT p.categoria_id
    FROM rya.productos AS p
    WHERE p.id = ANY(%s::uuid[])
),
cat_tree AS (
    SELECT c.id, c.parent_id
    FROM rya.categorias AS c
    INNER JOIN seed_cats AS s ON s.id = c.id
    WHERE c.is_deleted = FALSE
    UNION
    SELECT parent.id, parent.parent_id
    FROM rya.categorias AS parent
    INNER JOIN cat_tree AS child ON child.parent_id = parent.id
    WHERE parent.is_deleted = FALSE
)
SELECT
    c.id,
    c.parent_id,
    c.nombre,
    c.slug,
    c.acronimo,
    c.posicion,
    c.created_at,
    c.updated_at
FROM rya.categorias AS c
INNER JOIN (SELECT DISTINCT id FROM cat_tree) AS t ON t.id = c.id
ORDER BY c.id
"""

_SQL_MARCAS = """
SELECT DISTINCT
    m.id,
    m.nombre,
    m.slug,
    m.logo_url,
    m.descripcion,
    m.created_at,
    m.updated_at
FROM rya.marcas AS m
INNER JOIN rya.productos AS p ON p.marca_id = m.id
WHERE p.id = ANY(%s::uuid[])
  AND m.is_deleted = FALSE
ORDER BY m.id
"""

_SQL_TIPOS_PRODUCTO = """
SELECT DISTINCT
    tp.id,
    tp.codigo,
    tp.descripcion,
    tp.created_at,
    tp.updated_at
FROM rya.tipos_producto AS tp
INNER JOIN rya.productos AS p ON p.tipo_id = tp.id
WHERE p.id = ANY(%s::uuid[])
  AND tp.is_deleted = FALSE
ORDER BY tp.id
"""

_SQL_PRODUCTOS = """
SELECT
    p.id,
    p.categoria_id,
    p.marca_id,
    p.tipo_id,
    p.sku,
    p.nombre,
    p.slug,
    p.descripcion,
    p.precio_base,
    p.activo,
    p.created_at,
    p.updated_at
FROM rya.productos AS p
WHERE p.id = ANY(%s::uuid[])
ORDER BY p.id
"""

_SQL_IMAGENES_PRODUCTO = """
SELECT
    img.id,
    img.producto_id,
    img.url,
    img.texto_alternativo,
    img.posicion,
    img.principal,
    img.created_at,
    img.updated_at
FROM rya.imagenes_producto AS img
WHERE img.producto_id = ANY(%s::uuid[])
  AND img.is_deleted = FALSE
ORDER BY img.id
"""

_SQL_VALORES_ATRIBUTO = """
SELECT
    v.id,
    v.producto_id,
    v.atributo_id,
    v.valor_texto,
    v.valor_numero,
    v.valor_booleano,
    v.created_at,
    v.updated_at
FROM rya.valores_atributo_producto AS v
INNER JOIN rya.atributos_tecnicos AS a ON a.id = v.atributo_id
WHERE v.producto_id = ANY(%s::uuid[])
  AND v.is_deleted = FALSE
  AND a.is_deleted = FALSE
ORDER BY v.id
"""

_SQL_ATRIBUTOS_CATEGORIA = """
SELECT
    ac.id,
    ac.categoria_id,
    ac.atributo_id,
    ac.obligatorio,
    ac.orden,
    ac.created_at,
    ac.updated_at
FROM rya.atributos_categoria AS ac
INNER JOIN rya.atributos_tecnicos AS a ON a.id = ac.atributo_id
WHERE ac.categoria_id = ANY(%s::uuid[])
  AND ac.is_deleted = FALSE
  AND a.is_deleted = FALSE
ORDER BY ac.id
"""

_SQL_ATRIBUTOS_TECNICOS = """
SELECT
    a.id,
    a.codigo,
    a.nombre,
    a.tipo_dato,
    a.unidad,
    a.filtrable,
    a.created_at,
    a.updated_at
FROM rya.atributos_tecnicos AS a
WHERE a.id = ANY(%s::uuid[])
  AND a.is_deleted = FALSE
ORDER BY a.id
"""

_SQL_FAMILIAS_ASESORIA = """
SELECT
    f.id,
    f.codigo,
    f.nombre,
    f.descripcion,
    f.icono,
    f.posicion,
    f.activo,
    f.created_at,
    f.updated_at
FROM rya.familias_perfil_asesoria AS f
WHERE f.activo = TRUE
  AND f.is_deleted = FALSE
ORDER BY f.id
"""

_SQL_PERFILES_ASESORIA = """
SELECT
    pa.id,
    pa.familia_id,
    pa.codigo,
    pa.nombre,
    pa.descripcion,
    pa.prioridad_cpu,
    pa.prioridad_gpu,
    pa.ram_minima_gb,
    pa.requiere_gpu_dedicada,
    pa.presupuesto_sugerido_min,
    pa.presupuesto_sugerido_max,
    pa.activo,
    pa.created_at,
    pa.updated_at
FROM rya.perfiles_asesoria AS pa
WHERE pa.familia_id = ANY(%s::uuid[])
  AND pa.activo = TRUE
  AND pa.is_deleted = FALSE
ORDER BY pa.id
"""

_SQL_REGLAS_PRESUPUESTO = """
SELECT
    r.id,
    r.perfil_id,
    r.tipo_componente_codigo,
    r.porcentaje_min,
    r.porcentaje_max,
    r.obligatorio,
    r.prioridad,
    r.created_at
FROM rya.reglas_presupuesto_perfil AS r
WHERE r.perfil_id = ANY(%s::uuid[])
ORDER BY r.id
"""

_SQL_COMPAT_CPU_CHIPSET = """
SELECT
    c.id,
    c.socket,
    c.generacion,
    c.chipset,
    c.requiere_actualizacion,
    c.created_at
FROM rya.compatibilidad_cpu_chipset AS c
ORDER BY c.id
"""


def export_from_in_memory_snapshot(
    raw_source: Mapping[str, Sequence[Mapping[str, Any]]],
    *,
    source_ref: str = RYA_SOURCE_PROJECT_REF,
    dry_run: bool = True,
) -> dict[str, Any]:
    """Pure in-memory equivalent of the read-only export filter & dependency closure.

    Used by automated tests with synthetic fixtures to verify filtering, dependency closure,
    forbidden-column stripping, and manifest hashing without remote database credentials.
    """
    all_products = raw_source.get("productos", ())
    eligible_products = [
        row
        for row in all_products
        if row.get("activo") is True
        and row.get("vendible") is True
        and row.get("is_deleted") is False
    ]
    eligible_product_ids = {str(row["id"]) for row in eligible_products}

    # Category ancestor closure
    all_cats_by_id = {
        str(row["id"]): row
        for row in raw_source.get("categorias", ())
        if row.get("is_deleted") is False
    }
    included_cat_ids: set[str] = set(all_cats_by_id.keys())
    for prod in eligible_products:
        curr: str | None = str(prod["categoria_id"])
        seen: set[str] = set()
        while curr is not None and curr not in seen:
            seen.add(curr)
            cat_row = all_cats_by_id.get(curr)
            if cat_row is None:
                break
            included_cat_ids.add(curr)
            parent = cat_row.get("parent_id")
            curr = str(parent) if parent is not None else None

    referenced_brand_ids = {
        str(row["marca_id"]) for row in eligible_products if row.get("marca_id") is not None
    }
    referenced_type_ids = {str(row["tipo_id"]) for row in eligible_products}

    eligible_images = [
        row
        for row in raw_source.get("imagenes_producto", ())
        if str(row["producto_id"]) in eligible_product_ids and row.get("is_deleted") is False
    ]

    live_attrs_by_id = {
        str(row["id"]): row
        for row in raw_source.get("atributos_tecnicos", ())
        if row.get("is_deleted") is False
    }
    eligible_eav = [
        row
        for row in raw_source.get("valores_atributo_producto", ())
        if str(row["producto_id"]) in eligible_product_ids
        and str(row["atributo_id"]) in live_attrs_by_id
        and row.get("is_deleted") is False
    ]
    eligible_attr_cats = [
        row
        for row in raw_source.get("atributos_categoria", ())
        if str(row["categoria_id"]) in included_cat_ids
        and str(row["atributo_id"]) in live_attrs_by_id
        and row.get("is_deleted") is False
    ]
    referenced_attr_ids = {str(row["atributo_id"]) for row in eligible_eav} | {
        str(row["atributo_id"]) for row in eligible_attr_cats
    }

    eligible_families = [
        row
        for row in raw_source.get("familias_perfil_asesoria", ())
        if row.get("activo") is True and row.get("is_deleted") is False
    ]
    family_ids = {str(row["id"]) for row in eligible_families}
    eligible_profiles = [
        row
        for row in raw_source.get("perfiles_asesoria", ())
        if str(row["familia_id"]) in family_ids
        and row.get("activo") is True
        and row.get("is_deleted") is False
    ]
    profile_ids = {str(row["id"]) for row in eligible_profiles}
    eligible_rules = [
        row
        for row in raw_source.get("reglas_presupuesto_perfil", ())
        if str(row["perfil_id"]) in profile_ids
    ]

    filtered_tables: dict[str, Sequence[Mapping[str, Any]]] = {
        "categorias": [all_cats_by_id[cid] for cid in included_cat_ids],
        "marcas": [
            row
            for row in raw_source.get("marcas", ())
            if str(row["id"]) in referenced_brand_ids and row.get("is_deleted") is False
        ],
        "tipos_producto": [
            row
            for row in raw_source.get("tipos_producto", ())
            if str(row["id"]) in referenced_type_ids and row.get("is_deleted") is False
        ],
        "productos": eligible_products,
        "imagenes_producto": eligible_images,
        "atributos_tecnicos": [live_attrs_by_id[aid] for aid in referenced_attr_ids],
        "atributos_categoria": eligible_attr_cats,
        "valores_atributo_producto": eligible_eav,
        "familias_perfil_asesoria": eligible_families,
        "perfiles_asesoria": eligible_profiles,
        "reglas_presupuesto_perfil": eligible_rules,
        "compatibilidad_cpu_chipset": list(raw_source.get("compatibilidad_cpu_chipset", ())),
    }

    omissions = {
        "total_source_productos": len(all_products),
        "omitted_source_productos": len(all_products) - len(eligible_products),
        "total_source_eav": len(raw_source.get("valores_atributo_producto", ())),
        "omitted_source_eav": len(raw_source.get("valores_atributo_producto", ()))
        - len(eligible_eav),
        "total_source_imagenes": len(raw_source.get("imagenes_producto", ())),
        "omitted_source_imagenes": len(raw_source.get("imagenes_producto", ()))
        - len(eligible_images),
    }

    return build_lot_bundle(
        raw_tables=filtered_tables,
        source_ref=source_ref,
        dry_run=dry_run,
        isolation_mode="IN_MEMORY_SNAPSHOT",
        omissions=omissions,
    )


def export_from_postgres(
    source_dsn: str,
    *,
    expected_ref: str = RYA_SOURCE_PROJECT_REF,
    allow_local_fixture: bool = False,
    dry_run: bool = True,
) -> dict[str, Any]:
    """Extract Lot 1 rows from PostgreSQL inside a single REPEATABLE READ READ ONLY transaction."""
    assert_expected_source_dsn(
        source_dsn,
        expected_ref=expected_ref,
        allow_local_fixture=allow_local_fixture,
    )

    with psycopg.connect(source_dsn, autocommit=False, row_factory=dict_row) as conn:
        try:
            with conn.cursor() as cur:
                cur.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")

                cur.execute(_SQL_OMISSION_COUNTS)
                stats_row = cur.fetchone() or {}

                cur.execute(_SQL_ELIGIBLE_PRODUCT_IDS)
                product_ids = [str(row["id"]) for row in cur.fetchall()]

                cur.execute(_SQL_CATEGORIAS_CLOSURE, (product_ids,))
                categorias = cur.fetchall()
                category_ids = [str(row["id"]) for row in categorias]

                cur.execute(_SQL_MARCAS, (product_ids,))
                marcas = cur.fetchall()

                cur.execute(_SQL_TIPOS_PRODUCTO, (product_ids,))
                tipos_producto = cur.fetchall()

                cur.execute(_SQL_PRODUCTOS, (product_ids,))
                productos = cur.fetchall()

                cur.execute(_SQL_IMAGENES_PRODUCTO, (product_ids,))
                imagenes = cur.fetchall()

                cur.execute(_SQL_VALORES_ATRIBUTO, (product_ids,))
                valores_eav = cur.fetchall()

                cur.execute(_SQL_ATRIBUTOS_CATEGORIA, (category_ids,))
                atributos_categoria = cur.fetchall()

                attr_ids = sorted(
                    {str(row["atributo_id"]) for row in valores_eav}
                    | {str(row["atributo_id"]) for row in atributos_categoria}
                )
                cur.execute(_SQL_ATRIBUTOS_TECNICOS, (attr_ids,))
                atributos_tecnicos = cur.fetchall()

                cur.execute(_SQL_FAMILIAS_ASESORIA)
                familias = cur.fetchall()
                family_ids = [str(row["id"]) for row in familias]

                cur.execute(_SQL_PERFILES_ASESORIA, (family_ids,))
                perfiles = cur.fetchall()
                profile_ids = [str(row["id"]) for row in perfiles]

                cur.execute(_SQL_REGLAS_PRESUPUESTO, (profile_ids,))
                reglas = cur.fetchall()

                cur.execute(_SQL_COMPAT_CPU_CHIPSET)
                chipsets = cur.fetchall()
        finally:
            # Read-only transaction always finishes cleanly with rollback.
            conn.rollback()

    omissions = {
        "total_source_productos": int(stats_row.get("total_productos", 0)),
        "omitted_source_productos": int(stats_row.get("omitted_productos", 0)),
        "total_source_eav": int(stats_row.get("total_eav", 0)),
        "omitted_source_eav": int(stats_row.get("total_eav", 0)) - len(valores_eav),
        "total_source_imagenes": int(stats_row.get("total_imagenes", 0)),
        "omitted_source_imagenes": int(stats_row.get("total_imagenes", 0)) - len(imagenes),
    }

    return build_lot_bundle(
        raw_tables={
            "categorias": categorias,
            "marcas": marcas,
            "tipos_producto": tipos_producto,
            "productos": productos,
            "imagenes_producto": imagenes,
            "atributos_tecnicos": atributos_tecnicos,
            "atributos_categoria": atributos_categoria,
            "valores_atributo_producto": valores_eav,
            "familias_perfil_asesoria": familias,
            "perfiles_asesoria": perfiles,
            "reglas_presupuesto_perfil": reglas,
            "compatibilidad_cpu_chipset": chipsets,
        },
        source_ref=expected_ref,
        dry_run=dry_run,
        isolation_mode="REPEATABLE READ READ ONLY",
        omissions=omissions,
    )


def write_bundle_file(bundle: Mapping[str, Any], output_path: Path) -> Path:
    """Persist a validated export bundle JSON to a Git-ignored local directory."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_bytes(canonical_json_bytes(bundle))
    return output_path


def _default_output_path() -> Path:
    stamp = datetime.now(UTC).strftime("%Y%m%d-%H%M%SZ")
    return PROJECT_ROOT / "database" / "backups" / f"rya-lot1-export-{stamp}.json"


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Exportador solo lectura de SmartPC (Fase 2B) para el primer lote del esquema rya. "
            "Ejecuta dry-run por defecto sin escribir archivos."
        )
    )
    parser.add_argument(
        "--source-dsn",
        default=os.environ.get("RYA_READONLY_DATABASE_URL", ""),
        help="DSN PostgreSQL de solo lectura (por defecto lee RYA_READONLY_DATABASE_URL).",
    )
    parser.add_argument(
        "--expected-ref",
        default=RYA_SOURCE_PROJECT_REF,
        help=f"Ref esperado del proyecto origen (por defecto: {RYA_SOURCE_PROJECT_REF}).",
    )
    parser.add_argument(
        "--allow-local-fixture",
        action="store_true",
        help="Permite leer desde un PostgreSQL local (127.0.0.1/localhost) en pruebas.",
    )
    parser.add_argument(
        "--execute",
        action="store_true",
        help="Persiste el archivo de exportación JSON. Sin esta bandera solo ejecuta dry-run.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Ruta del archivo JSON de salida (por defecto en database/backups/, excluido de Git).",
    )
    args = parser.parse_args(argv)

    dry_run = not args.execute
    bundle = export_from_postgres(
        args.source_dsn,
        expected_ref=args.expected_ref,
        allow_local_fixture=args.allow_local_fixture,
        dry_run=dry_run,
    )

    manifest = bundle["manifest"]
    if args.execute:
        target_path = args.output or _default_output_path()
        written = write_bundle_file(bundle, target_path)
        manifest_summary = {**manifest, "written_file": str(written)}
    else:
        manifest_summary = {**manifest, "written_file": None}

    print(json.dumps(manifest_summary, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
