"""Migration Lot 1 contract, whitelists, safety guards, and bundle validation.

See ADR 0002: docs/decisions/0002-phase2b-reduced-schema-and-migration-contract.md
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any
from urllib.parse import urlparse

from app.functional.provenance import (
    classify_image_url,
    extract_single_eav_value,
    to_exact_decimal,
)

EXPORTER_VERSION = "1.0.0"
MANIFEST_TYPE = "smartpc_catalog_lot1_export"
RYA_SOURCE_PROJECT_REF = "rasudbiaxwyoojxxdutz"
SOURCE_SCHEMA = "rya"
TARGET_SCHEMA = "smartpc"
CONTRACT_CURRENCY = "PEN"
CHIPSET_MATRIX_SCOPE = "MATRIZ_GENERICA_CHIPSET"

LOT1_TABLE_ORDER: tuple[str, ...] = (
    "categorias",
    "marcas",
    "tipos_producto",
    "productos",
    "imagenes_producto",
    "atributos_tecnicos",
    "atributos_categoria",
    "valores_atributo_producto",
    "familias_perfil_asesoria",
    "perfiles_asesoria",
    "reglas_presupuesto_perfil",
    "compatibilidad_cpu_chipset",
)

# Exact columns permitted to be extracted from rya.* (strict whitelist).
ALLOWED_SOURCE_COLUMNS: dict[str, tuple[str, ...]] = {
    "categorias": (
        "id",
        "parent_id",
        "nombre",
        "slug",
        "acronimo",
        "posicion",
        "created_at",
        "updated_at",
    ),
    "marcas": (
        "id",
        "nombre",
        "slug",
        "logo_url",
        "descripcion",
        "created_at",
        "updated_at",
    ),
    "tipos_producto": (
        "id",
        "codigo",
        "descripcion",
        "created_at",
        "updated_at",
    ),
    "productos": (
        "id",
        "categoria_id",
        "marca_id",
        "tipo_id",
        "sku",
        "nombre",
        "slug",
        "descripcion",
        "precio_base",
        "activo",
        "created_at",
        "updated_at",
    ),
    "imagenes_producto": (
        "id",
        "producto_id",
        "url",
        "texto_alternativo",
        "posicion",
        "principal",
        "created_at",
        "updated_at",
    ),
    "atributos_tecnicos": (
        "id",
        "codigo",
        "nombre",
        "tipo_dato",
        "unidad",
        "filtrable",
        "created_at",
        "updated_at",
    ),
    "atributos_categoria": (
        "id",
        "categoria_id",
        "atributo_id",
        "obligatorio",
        "orden",
        "created_at",
        "updated_at",
    ),
    "valores_atributo_producto": (
        "id",
        "producto_id",
        "atributo_id",
        "valor_texto",
        "valor_numero",
        "valor_booleano",
        "created_at",
        "updated_at",
    ),
    "familias_perfil_asesoria": (
        "id",
        "codigo",
        "nombre",
        "descripcion",
        "icono",
        "posicion",
        "activo",
        "created_at",
        "updated_at",
    ),
    "perfiles_asesoria": (
        "id",
        "familia_id",
        "codigo",
        "nombre",
        "descripcion",
        "prioridad_cpu",
        "prioridad_gpu",
        "ram_minima_gb",
        "requiere_gpu_dedicada",
        "presupuesto_sugerido_min",
        "presupuesto_sugerido_max",
        "activo",
        "created_at",
        "updated_at",
    ),
    "reglas_presupuesto_perfil": (
        "id",
        "perfil_id",
        "tipo_componente_codigo",
        "porcentaje_min",
        "porcentaje_max",
        "obligatorio",
        "prioridad",
        "created_at",
    ),
    "compatibilidad_cpu_chipset": (
        "id",
        "socket",
        "generacion",
        "chipset",
        "requiere_actualizacion",
        "created_at",
    ),
}

# Exact columns inserted into smartpc.* (adds explicit provenance/contract metadata).
TARGET_COLUMNS: dict[str, tuple[str, ...]] = {
    **ALLOWED_SOURCE_COLUMNS,
    "productos": (
        *ALLOWED_SOURCE_COLUMNS["productos"],
        "moneda_referencia",
    ),
    "imagenes_producto": (
        *ALLOWED_SOURCE_COLUMNS["imagenes_producto"],
        "origen_url",
    ),
    "compatibilidad_cpu_chipset": (
        *ALLOWED_SOURCE_COLUMNS["compatibilidad_cpu_chipset"],
        "alcance_referencia",
        "origen_esquema",
    ),
}

# Columns that must NEVER appear in exported bundles or target writes.
FORBIDDEN_COLUMNS: frozenset[str] = frozenset(
    {
        "costo_referencia",
        "created_by",
        "updated_by",
        "deleted_by",
        "deleted_at",
        "is_deleted",
        "vendible",
        "requiere_serie",
        "requiere_envio",
        "usuario_id",
        "email",
        "telefono",
        "direccion",
        "password",
        "password_hash",
    }
)

# Reference baseline from 2026-12-03 review (used only for drift reporting, never forced).
BASELINE_2026_12_03_COUNTS: dict[str, int] = {
    "categorias": 14,
    "productos": 111,
    "imagenes_producto": 179,
    "valores_atributo_producto": 938,
    "familias_perfil_asesoria": 2,
    "perfiles_asesoria": 3,
    "reglas_presupuesto_perfil": 18,
    "compatibilidad_cpu_chipset": 100,
}

QUARANTINED_TABLES: tuple[str, ...] = (
    "public.*",
    "rya.especificaciones_cpu",
    "rya.cpu_soporte_memoria",
    "rya.revisiones_placa",
    "rya.versiones_bios",
    "rya.compatibilidad_cpu_placa",
    "rya.evidencias_dato_producto",
    "rya.fuentes_tecnicas",
    "rya.benchmarks_cpu",
)

EXCLUDED_PRIVATE_AND_COMMERCE_DOMAINS: tuple[str, ...] = (
    "usuarios/roles/permisos/sesiones_usuario/recuperaciones_cuenta/intentos_acceso",
    "carritos/items_carrito/pedidos/detalle_pedido/historial_estados_pedido",
    "pagos/clientes_pago/intentos_pago/transacciones_pago/reembolsos/metodos_pago",
    "envios/historial_envios/tarifas_envio/transportistas/direcciones_usuario",
    "existencias/almacenes/movimientos_inventario/reservas_stock/comprobantes",
    "configuraciones_pc/componentes_configuracion/favoritos/tickets_soporte/mensajes_ticket",
)

_LOCAL_HOSTS: frozenset[str] = frozenset({"127.0.0.1", "localhost", "::1"})


class MigrationSafetyError(ValueError):
    """Raised when a migration target/source violates safety boundaries."""


class BundleValidationError(ValueError):
    """Raised when an exported Lot 1 bundle fails schema, provenance, or integrity checks."""


def assert_safe_target_dsn(target_dsn: str, *, allow_non_local: bool = False) -> None:
    """Strictly reject RYA as a write target and require a local destination by default."""
    if not target_dsn or not target_dsn.strip():
        raise MigrationSafetyError(
            "Se requiere una cadena de conexión destino explícita (--target-dsn)."
        )

    lowered = target_dsn.lower()
    if RYA_SOURCE_PROJECT_REF in lowered:
        raise MigrationSafetyError(
            f"Destino rechazado: la conexión apunta al proyecto origen RYA "
            f"('{RYA_SOURCE_PROJECT_REF}'). Nunca se permite escribir en RYA."
        )

    parsed = urlparse(target_dsn.strip())
    if parsed.scheme not in {"postgresql", "postgres", "postgresql+psycopg"}:
        raise MigrationSafetyError(
            f"Esquema DSN no soportado para destino PostgreSQL: '{parsed.scheme}'."
        )

    host = (parsed.hostname or "").lower()
    if not host:
        raise MigrationSafetyError("El DSN destino debe incluir un host explícito.")

    if RYA_SOURCE_PROJECT_REF in host or host.endswith(".supabase.co"):
        if RYA_SOURCE_PROJECT_REF in host:
            raise MigrationSafetyError(
                "Destino rechazado: el host pertenece al proyecto origen RYA."
            )
        if not allow_non_local:
            raise MigrationSafetyError(
                "Destino rechazado: no se permiten hosts Supabase remotos sin autorización "
                "explícita de una fase posterior."
            )

    if not allow_non_local and host not in _LOCAL_HOSTS:
        raise MigrationSafetyError(
            f"Destino rechazado: el host '{host}' no es local (127.0.0.1 / localhost). "
            "En Fase 2B solo se permite importar en un PostgreSQL local independiente."
        )


def assert_expected_source_dsn(
    source_dsn: str,
    *,
    expected_ref: str = RYA_SOURCE_PROJECT_REF,
    allow_local_fixture: bool = False,
) -> None:
    """Verify the read-only source DSN targets the expected RYA ref (or explicit local fixture)."""
    if not source_dsn or not source_dsn.strip():
        raise MigrationSafetyError("Se requiere un DSN de origen para ejecutar la extracción.")

    parsed = urlparse(source_dsn.strip())
    if parsed.scheme not in {"postgresql", "postgres", "postgresql+psycopg"}:
        raise MigrationSafetyError(f"Esquema DSN de origen inválido: '{parsed.scheme}'.")

    host = (parsed.hostname or "").lower()
    if allow_local_fixture and host in _LOCAL_HOSTS:
        return

    if expected_ref.lower() not in source_dsn.lower():
        raise MigrationSafetyError(
            f"Origen rechazado: el DSN no corresponde al ref esperado '{expected_ref}'. "
            "Para pruebas contra un PostgreSQL local de fixtures usa allow_local_fixture=True."
        )


def _json_default(obj: Any) -> Any:
    if isinstance(obj, Decimal):
        return format(obj, "f")
    if isinstance(obj, datetime):
        return obj.astimezone(UTC).isoformat()
    raise TypeError(f"Object of type {type(obj).__name__} is not JSON serializable")


def canonical_json_bytes(payload: Any) -> bytes:
    """Serialize data deterministically to UTF-8 JSON bytes for stable SHA-256 hashing."""
    text = json.dumps(
        payload,
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
        default=_json_default,
    )
    return text.encode("utf-8")


def compute_sha256(payload: Any) -> str:
    """Return hex SHA-256 digest of a canonical JSON payload."""
    return hashlib.sha256(canonical_json_bytes(payload)).hexdigest()


def _normalize_timestamp(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        dt = value if value.tzinfo is not None else value.replace(tzinfo=UTC)
        return dt.astimezone(UTC).isoformat()
    if isinstance(value, str):
        return value.strip() or None
    raise BundleValidationError(f"Timestamp inválido: {value!r}")


def _normalize_decimal_str(
    value: Any, *, field_name: str, require_positive: bool = False
) -> str | None:
    if value is None:
        return None
    if isinstance(value, float):
        raise BundleValidationError(
            f"El campo '{field_name}' no acepta float binario; usa Decimal o cadena exacta."
        )
    dec = to_exact_decimal(value)
    if dec is None:
        return None
    if require_positive and dec <= Decimal("0"):
        raise BundleValidationError(f"El campo '{field_name}' debe ser mayor que cero ({dec}).")
    return format(dec, "f")


def order_categories_topologically(
    rows: Sequence[Mapping[str, Any]],
) -> list[dict[str, Any]]:
    """Order category rows root-to-leaf so self-referencing parent_id FKs always succeed."""
    by_id = {str(r["id"]): dict(r) for r in rows}
    ordered: list[dict[str, Any]] = []
    visited: set[str] = set()
    visiting: set[str] = set()

    def visit(cat_id: str) -> None:
        if cat_id in visited:
            return
        if cat_id in visiting:
            raise BundleValidationError(
                f"Ciclo detectado en la jerarquía de categorías (id={cat_id})."
            )
        visiting.add(cat_id)
        row = by_id[cat_id]
        parent_id = row.get("parent_id")
        if parent_id is not None:
            parent_str = str(parent_id)
            if parent_str not in by_id:
                raise BundleValidationError(
                    f"Categoría '{cat_id}' referencia parent_id ausente del lote: '{parent_str}'."
                )
            visit(parent_str)
        visiting.remove(cat_id)
        visited.add(cat_id)
        ordered.append(row)

    for cat_id in sorted(by_id.keys()):
        visit(cat_id)
    return ordered


def sanitize_table_rows(
    table: str,
    raw_rows: Sequence[Mapping[str, Any]],
) -> list[dict[str, Any]]:
    """Project raw source rows onto the exact target whitelist with strict validation."""
    if table not in ALLOWED_SOURCE_COLUMNS:
        raise BundleValidationError(f"Tabla no permitida en el primer lote: '{table}'.")

    allowed_src = ALLOWED_SOURCE_COLUMNS[table]
    sanitized: list[dict[str, Any]] = []

    for row in raw_rows:
        # Never allow forbidden columns to survive even if present in raw input dicts.
        projected: dict[str, Any] = {}
        for col in allowed_src:
            if col in FORBIDDEN_COLUMNS:
                raise BundleValidationError(f"Columna prohibida en lista blanca: '{col}'.")
            val = row.get(col)
            if col in {
                "id",
                "parent_id",
                "categoria_id",
                "marca_id",
                "tipo_id",
                "producto_id",
                "atributo_id",
                "familia_id",
                "perfil_id",
            }:
                projected[col] = str(val) if val is not None else None
            elif col in {"created_at", "updated_at"}:
                projected[col] = _normalize_timestamp(val)
            elif col == "precio_base":
                projected[col] = _normalize_decimal_str(
                    val, field_name="productos.precio_base", require_positive=True
                )
            elif col in {
                "valor_numero",
                "presupuesto_sugerido_min",
                "presupuesto_sugerido_max",
                "porcentaje_min",
                "porcentaje_max",
            }:
                projected[col] = _normalize_decimal_str(val, field_name=f"{table}.{col}")
            else:
                projected[col] = val

        # Table-specific contract enrichments & checks
        if table == "productos":
            if projected["precio_base"] is None:
                raise BundleValidationError("productos.precio_base no puede ser NULL.")
            projected["moneda_referencia"] = CONTRACT_CURRENCY

        elif table == "imagenes_producto":
            url = projected.get("url")
            if not isinstance(url, str) or not url.lower().startswith("https://"):
                raise BundleValidationError(f"imagenes_producto.url debe usar HTTPS: {url!r}")
            projected["origen_url"] = classify_image_url(url).value

        elif table == "atributos_tecnicos":
            if projected.get("tipo_dato") not in {"TEXTO", "NUMERO", "BOOLEANO"}:
                raise BundleValidationError(
                    f"atributos_tecnicos.tipo_dato inválido: {projected.get('tipo_dato')!r}"
                )

        elif table == "valores_atributo_producto":
            extract_single_eav_value(
                valor_texto=projected.get("valor_texto"),
                valor_numero=projected.get("valor_numero"),
                valor_booleano=projected.get("valor_booleano"),
            )

        elif table == "compatibilidad_cpu_chipset":
            projected["alcance_referencia"] = CHIPSET_MATRIX_SCOPE
            projected["origen_esquema"] = SOURCE_SCHEMA

        sanitized.append(projected)

    if table == "categorias":
        return order_categories_topologically(sanitized)

    return sorted(sanitized, key=lambda item: str(item["id"]))


def build_lot_bundle(
    *,
    raw_tables: Mapping[str, Sequence[Mapping[str, Any]]],
    source_ref: str = RYA_SOURCE_PROJECT_REF,
    dry_run: bool = True,
    isolation_mode: str = "REPEATABLE READ READ ONLY",
    omissions: Mapping[str, Any] | None = None,
    exported_at_utc: str | None = None,
) -> dict[str, Any]:
    """Build a complete, validated Lot 1 export bundle with manifest and SHA-256 digests."""
    tables_out: dict[str, list[dict[str, Any]]] = {}
    counts_by_table: dict[str, int] = {}
    sha256_by_table: dict[str, str] = {}

    for table in LOT1_TABLE_ORDER:
        rows = sanitize_table_rows(table, raw_tables.get(table, ()))
        tables_out[table] = rows
        counts_by_table[table] = len(rows)
        sha256_by_table[table] = compute_sha256(rows)

    baseline_diff: dict[str, dict[str, int]] = {}
    for table, baseline_count in BASELINE_2026_12_03_COUNTS.items():
        actual = counts_by_table[table]
        baseline_diff[table] = {
            "baseline_2026_12_03": baseline_count,
            "exported": actual,
            "delta": actual - baseline_count,
        }

    bundle_sha256 = compute_sha256(tables_out)

    manifest = {
        "manifest_type": MANIFEST_TYPE,
        "exporter_version": EXPORTER_VERSION,
        "exported_at_utc": exported_at_utc or datetime.now(UTC).isoformat(),
        "source_ref": source_ref,
        "source_schema": SOURCE_SCHEMA,
        "target_schema": TARGET_SCHEMA,
        "isolation_mode": isolation_mode,
        "dry_run": dry_run,
        "contract_currency": CONTRACT_CURRENCY,
        "currency_note": (
            "Moneda de referencia derivada de la lógica Java de RYA-Tech (PEN); "
            "rya.productos no posee columna de moneda."
        ),
        "table_order": list(LOT1_TABLE_ORDER),
        "counts_by_table": counts_by_table,
        "baseline_2026_12_03_diff": baseline_diff,
        "sha256_by_table": sha256_by_table,
        "bundle_sha256": bundle_sha256,
        "omissions": {
            "quarantined_tables": list(QUARANTINED_TABLES),
            "excluded_private_and_commerce_domains": list(EXCLUDED_PRIVATE_AND_COMMERCE_DOMAINS),
            "excluded_columns": sorted(FORBIDDEN_COLUMNS),
            "source_filter_stats": dict(omissions or {}),
        },
    }

    bundle = {
        "manifest": manifest,
        "tables": tables_out,
    }
    validate_lot_bundle(bundle)
    return bundle


def validate_lot_bundle(bundle: Mapping[str, Any]) -> None:
    """Validate structure, manifest integrity, forbidden columns, EAV typing, and FK closure."""
    manifest = bundle.get("manifest")
    tables = bundle.get("tables")
    if not isinstance(manifest, Mapping) or not isinstance(tables, Mapping):
        raise BundleValidationError("El paquete debe contener las secciones 'manifest' y 'tables'.")

    if manifest.get("manifest_type") != MANIFEST_TYPE:
        raise BundleValidationError(
            f"Tipo de manifiesto inválido: {manifest.get('manifest_type')!r} "
            f"(no confundir captura de metadatos con exportación de datos)."
        )

    # Verify table completeness, counts, forbidden columns, and per-table hashes
    for table in LOT1_TABLE_ORDER:
        if table not in tables or not isinstance(tables[table], list):
            raise BundleValidationError(f"Falta la tabla requerida '{table}' en 'tables'.")

        rows = tables[table]
        expected_cols = set(TARGET_COLUMNS[table])
        for idx, row in enumerate(rows):
            if not isinstance(row, Mapping):
                raise BundleValidationError(f"Fila inválida en {table}[{idx}].")
            row_keys = set(row.keys())
            forbidden_found = row_keys & FORBIDDEN_COLUMNS
            if forbidden_found:
                raise BundleValidationError(
                    f"Columnas prohibidas detectadas en {table}[{idx}]: {sorted(forbidden_found)}"
                )
            if row_keys != expected_cols:
                raise BundleValidationError(
                    f"Columnas inesperadas en {table}[{idx}]: "
                    f"faltantes={sorted(expected_cols - row_keys)}, "
                    f"sobrantes={sorted(row_keys - expected_cols)}"
                )

            if table == "productos":
                price = to_exact_decimal(row["precio_base"])
                if price is None or price <= Decimal("0"):
                    raise BundleValidationError(f"Precio inválido en productos[{idx}]: {price}")
                if row["moneda_referencia"] != CONTRACT_CURRENCY:
                    raise BundleValidationError(
                        f"Moneda inesperada en productos[{idx}]: {row['moneda_referencia']!r}"
                    )
            elif table == "valores_atributo_producto":
                extract_single_eav_value(
                    valor_texto=row["valor_texto"],
                    valor_numero=row["valor_numero"],
                    valor_booleano=row["valor_booleano"],
                )
            elif (
                table == "compatibilidad_cpu_chipset"
                and row["alcance_referencia"] != CHIPSET_MATRIX_SCOPE
            ):
                raise BundleValidationError(
                    f"alcance_referencia inválido en compatibilidad_cpu_chipset[{idx}]"
                )

        if manifest.get("counts_by_table", {}).get(table) != len(rows):
            raise BundleValidationError(
                f"Conteo inconsistente para '{table}': manifiesto="
                f"{manifest.get('counts_by_table', {}).get(table)}, real={len(rows)}."
            )

        actual_hash = compute_sha256(rows)
        if manifest.get("sha256_by_table", {}).get(table) != actual_hash:
            raise BundleValidationError(f"Hash SHA-256 inconsistente para la tabla '{table}'.")

    expected_bundle_hash = compute_sha256({t: tables[t] for t in LOT1_TABLE_ORDER})
    if manifest.get("bundle_sha256") != expected_bundle_hash:
        raise BundleValidationError("Hash SHA-256 global del paquete inconsistente.")

    # Foreign-key referential closure checks across all 12 tables
    cat_ids = {row["id"] for row in tables["categorias"]}
    brand_ids = {row["id"] for row in tables["marcas"]}
    type_ids = {row["id"] for row in tables["tipos_producto"]}
    prod_ids = {row["id"] for row in tables["productos"]}
    attr_ids = {row["id"] for row in tables["atributos_tecnicos"]}
    fam_ids = {row["id"] for row in tables["familias_perfil_asesoria"]}
    prof_ids = {row["id"] for row in tables["perfiles_asesoria"]}

    for row in tables["categorias"]:
        if row["parent_id"] is not None and row["parent_id"] not in cat_ids:
            raise BundleValidationError(f"FK rota en categorias.parent_id={row['parent_id']}")
    for row in tables["productos"]:
        if row["categoria_id"] not in cat_ids:
            raise BundleValidationError(f"FK rota en productos.categoria_id={row['categoria_id']}")
        if row["marca_id"] is not None and row["marca_id"] not in brand_ids:
            raise BundleValidationError(f"FK rota en productos.marca_id={row['marca_id']}")
        if row["tipo_id"] not in type_ids:
            raise BundleValidationError(f"FK rota en productos.tipo_id={row['tipo_id']}")
    for row in tables["imagenes_producto"]:
        if row["producto_id"] not in prod_ids:
            raise BundleValidationError(
                f"FK rota en imagenes_producto.producto_id={row['producto_id']}"
            )
    for row in tables["atributos_categoria"]:
        if row["categoria_id"] not in cat_ids or row["atributo_id"] not in attr_ids:
            raise BundleValidationError(f"FK rota en atributos_categoria.id={row['id']}")
    for row in tables["valores_atributo_producto"]:
        if row["producto_id"] not in prod_ids or row["atributo_id"] not in attr_ids:
            raise BundleValidationError(f"FK rota en valores_atributo_producto.id={row['id']}")
    for row in tables["perfiles_asesoria"]:
        if row["familia_id"] not in fam_ids:
            raise BundleValidationError(
                f"FK rota en perfiles_asesoria.familia_id={row['familia_id']}"
            )
    for row in tables["reglas_presupuesto_perfil"]:
        if row["perfil_id"] not in prof_ids:
            raise BundleValidationError(
                f"FK rota en reglas_presupuesto_perfil.perfil_id={row['perfil_id']}"
            )
