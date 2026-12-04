"""Safe, idempotent, parameterized local PostgreSQL importer for SmartPC Lot 1.

Security & safety guarantees:
- Requires explicit target DSN and rejects RYA project ref/host before connecting.
- Rejects non-local hosts by default (Phase 2B local verification boundary).
- Validates bundle manifest, SHA-256 digests, FK closure, forbidden columns, EAV typing,
  and exact Decimal prices before touching PostgreSQL.
- Dry-run by default: when --execute is NOT set, performs full validation and (if DB schema
  is reachable) executes the upserts inside a transaction followed by explicit ROLLBACK so
  zero rows are persisted.
- Real execution (--execute) runs in a single atomic transaction using idempotent
  `ON CONFLICT (id) DO UPDATE` statements in strict dependency order; never deletes
  unrelated rows and never duplicates rows on repeat runs.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from typing import Any

import psycopg
from psycopg.rows import dict_row

from app.core.config import PROJECT_ROOT
from app.migration.contract import (
    LOT1_TABLE_ORDER,
    TARGET_COLUMNS,
    assert_safe_target_dsn,
    validate_lot_bundle,
)

DEFAULT_MIGRATION_SQL = (
    PROJECT_ROOT / "database" / "migrations" / "20261203020000_create_smartpc_catalog_lot1.sql"
)

# Static, strictly parameterized upsert statements for each Lot 1 table in schema smartpc.
_UPSERT_SQL: dict[str, str] = {}
for _table in LOT1_TABLE_ORDER:
    _cols = TARGET_COLUMNS[_table]
    _col_list = ", ".join(_cols)
    _placeholders = ", ".join(f"%({c})s" for c in _cols)
    _update_cols = [c for c in _cols if c != "id"]
    _set_clause = ", ".join(f"{c} = EXCLUDED.{c}" for c in _update_cols)
    _UPSERT_SQL[_table] = (
        f"INSERT INTO smartpc.{_table} ({_col_list}) "
        f"VALUES ({_placeholders}) "
        f"ON CONFLICT (id) DO UPDATE SET {_set_clause}"
    )

_COUNT_SQL: dict[str, str] = {
    table: f"SELECT COUNT(*) AS cnt FROM smartpc.{table}" for table in LOT1_TABLE_ORDER
}


@dataclass(frozen=True, slots=True)
class ImportReport:
    """Result summary produced after dry-run or committed local import."""

    dry_run: bool
    persisted: bool
    schema_applied: bool
    bundle_sha256: str
    manifest_counts: dict[str, int]
    processed_counts: dict[str, int]
    target_counts_after: dict[str, int]

    def to_dict(self) -> dict[str, Any]:
        return {
            "dry_run": self.dry_run,
            "persisted": self.persisted,
            "schema_applied": self.schema_applied,
            "bundle_sha256": self.bundle_sha256,
            "manifest_counts": self.manifest_counts,
            "processed_counts": self.processed_counts,
            "target_counts_after": self.target_counts_after,
        }


def _coerce_row_params(table: str, row: Mapping[str, Any]) -> dict[str, Any]:
    """Convert canonical JSON string decimals back to Python Decimal for Psycopg."""
    params = dict(row)
    decimal_cols = {
        "precio_base",
        "valor_numero",
        "presupuesto_sugerido_min",
        "presupuesto_sugerido_max",
        "porcentaje_min",
        "porcentaje_max",
    }
    for col in decimal_cols:
        if col in params and params[col] is not None and not isinstance(params[col], Decimal):
            params[col] = Decimal(str(params[col]))
    return params


def apply_schema_migration(
    target_dsn: str,
    *,
    migration_sql_path: Path = DEFAULT_MIGRATION_SQL,
    allow_non_local: bool = False,
) -> None:
    """Apply the additive SmartPC Lot 1 migration SQL to a verified safe local PostgreSQL target."""
    assert_safe_target_dsn(target_dsn, allow_non_local=allow_non_local)
    sql_text = migration_sql_path.read_text(encoding="utf-8")
    uncommented = "\n".join(
        line for line in sql_text.splitlines() if not line.lstrip().startswith("--")
    )
    if re.search(r"\b(DROP|TRUNCATE)\b", uncommented, flags=re.IGNORECASE):
        raise ValueError(
            "La migración contiene instrucciones DROP/TRUNCATE no permitidas en Fase 2B."
        )

    with psycopg.connect(target_dsn, autocommit=True) as conn, conn.cursor() as cur:
        cur.execute(sql_text)


def load_bundle_file(bundle_path: Path) -> dict[str, Any]:
    """Read and validate an exported Lot 1 JSON bundle from disk."""
    raw = json.loads(bundle_path.read_text(encoding="utf-8"))
    validate_lot_bundle(raw)
    return raw


def import_lot_bundle(
    bundle: Mapping[str, Any],
    *,
    target_dsn: str,
    dry_run: bool = True,
    apply_schema: bool = False,
    migration_sql_path: Path = DEFAULT_MIGRATION_SQL,
    allow_non_local: bool = False,
) -> ImportReport:
    """Import a validated Lot 1 bundle into an independent PostgreSQL target.

    When dry_run=True:
    - Never applies persistent DDL and always calls conn.rollback() after executing
      the parameterized upserts inside a transaction.
    When dry_run=False:
    - Optionally applies the additive schema migration, upserts all 12 tables in dependency
      order inside a single atomic transaction, commits, and verifies row counts.
    """
    assert_safe_target_dsn(target_dsn, allow_non_local=allow_non_local)
    validate_lot_bundle(bundle)

    manifest = bundle["manifest"]
    tables = bundle["tables"]

    schema_applied = False
    if apply_schema and not dry_run:
        apply_schema_migration(
            target_dsn,
            migration_sql_path=migration_sql_path,
            allow_non_local=allow_non_local,
        )
        schema_applied = True

    processed_counts: dict[str, int] = {}
    target_counts_after: dict[str, int] = {}

    with psycopg.connect(target_dsn, autocommit=False, row_factory=dict_row) as conn:
        try:
            with conn.cursor() as cur:
                for table in LOT1_TABLE_ORDER:
                    rows = tables[table]
                    sql = _UPSERT_SQL[table]
                    for row in rows:
                        cur.execute(sql, _coerce_row_params(table, row))
                    processed_counts[table] = len(rows)

                for table in LOT1_TABLE_ORDER:
                    cur.execute(_COUNT_SQL[table])
                    count_row = cur.fetchone()
                    target_counts_after[table] = int(count_row["cnt"]) if count_row else 0

            if dry_run:
                conn.rollback()
            else:
                conn.commit()
        except Exception:
            conn.rollback()
            raise

    return ImportReport(
        dry_run=dry_run,
        persisted=not dry_run,
        schema_applied=schema_applied,
        bundle_sha256=str(manifest["bundle_sha256"]),
        manifest_counts={t: int(manifest["counts_by_table"][t]) for t in LOT1_TABLE_ORDER},
        processed_counts=processed_counts,
        target_counts_after=target_counts_after,
    )


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Importador seguro e idempotente para SmartPC (Fase 2B). "
            "Ejecuta dry-run con ROLLBACK por defecto; requiere --execute para persistir."
        )
    )
    parser.add_argument(
        "--bundle",
        type=Path,
        required=True,
        help="Ruta del archivo JSON exportado y validado con manifiesto.",
    )
    parser.add_argument(
        "--target-dsn",
        default=os.environ.get("SMARTPC_LOCAL_DATABASE_URL", ""),
        help="DSN PostgreSQL local destino (por defecto lee SMARTPC_LOCAL_DATABASE_URL).",
    )
    parser.add_argument(
        "--apply-schema",
        action="store_true",
        help="Aplica la migración aditiva del esquema smartpc (solo con --execute).",
    )
    parser.add_argument(
        "--execute",
        action="store_true",
        help="Confirma la transacción en destino local. Sin esta bandera hace ROLLBACK.",
    )
    args = parser.parse_args(argv)

    bundle = load_bundle_file(args.bundle)
    report = import_lot_bundle(
        bundle,
        target_dsn=args.target_dsn,
        dry_run=not args.execute,
        apply_schema=args.apply_schema,
    )
    print(json.dumps(report.to_dict(), indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
