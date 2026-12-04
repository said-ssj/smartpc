"""Execute the exact migration on an isolated PostgreSQL and prove two-user RLS isolation."""

import subprocess
from pathlib import Path
from uuid import uuid4

import psycopg
import pytest
from psycopg.types.json import Jsonb
from tests.integration.test_catalog_api_real_lot import _find_pg_tool, _pick_free_port

from app.core.config import PROJECT_ROOT


def test_saved_configurations_rls_two_owners(tmp_path: Path):
    initdb, pg_ctl = _find_pg_tool("initdb"), _find_pg_tool("pg_ctl")
    if not initdb or not pg_ctl:
        pytest.skip("PostgreSQL local binaries unavailable")
    port = _pick_free_port()
    data = tmp_path / "pg"
    subprocess.run(
        [str(initdb), "-D", str(data), "-U", "postgres", "-A", "trust"],
        check=True,
        capture_output=True,
    )
    subprocess.run(
        [
            str(pg_ctl),
            "-D",
            str(data),
            "-l",
            str(tmp_path / "pg.log"),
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
    owner_a, owner_b = uuid4(), uuid4()
    selection = Jsonb({"items": [], "budget_pen": "3500.00"})
    try:
        with psycopg.connect(
            f"postgresql://postgres@127.0.0.1:{port}/postgres", autocommit=True
        ) as admin:
            admin.execute("""
                create role anon; create role service_role; create role authenticated;
                create schema auth;
                create table auth.users(id uuid primary key);
                create function auth.uid() returns uuid language sql stable as
                $$ select nullif(current_setting('request.jwt.claim.sub', true),'')::uuid $$;
                grant usage on schema auth to authenticated;
                grant execute on function auth.uid() to authenticated;
                create role account_test login nosuperuser nocreatedb nocreaterole nobypassrls
                    in role authenticated;
            """)
            admin.execute("insert into auth.users values (%s),(%s)", (owner_a, owner_b))
            admin.execute(
                (
                    PROJECT_ROOT / "database/migrations/20261204034721_saved_configurations.sql"
                ).read_text(encoding="utf-8")
            )
        with psycopg.connect(
            f"postgresql://account_test@127.0.0.1:{port}/postgres", autocommit=True
        ) as reader:
            reader.execute("select set_config('request.jwt.claim.sub', %s, false)", (str(owner_a),))
            row_id = reader.execute(
                """insert into public.smartpc_configurations
                (user_id,name,selection) values (%s,'PC',%s) returning id""",
                (owner_a, selection),
            ).fetchone()[0]
            with pytest.raises(psycopg.errors.InsufficientPrivilege):
                reader.execute(
                    """insert into public.smartpc_configurations
                    (user_id,name,selection) values (%s,'other',%s)""",
                    (owner_b, selection),
                )
            reader.execute("select set_config('request.jwt.claim.sub', %s, false)", (str(owner_b),))
            assert (
                reader.execute("select count(*) from public.smartpc_configurations").fetchone()[0]
                == 0
            )
            assert (
                reader.execute(
                    "update public.smartpc_configurations set name='stolen' where id=%s", (row_id,)
                ).rowcount
                == 0
            )
            assert (
                reader.execute(
                    "delete from public.smartpc_configurations where id=%s", (row_id,)
                ).rowcount
                == 0
            )
            reader.execute("select set_config('request.jwt.claim.sub', %s, false)", (str(owner_a),))
            with pytest.raises(psycopg.errors.InsufficientPrivilege):
                reader.execute(
                    "update public.smartpc_configurations set user_id=%s where id=%s",
                    (owner_b, row_id),
                )
            assert (
                reader.execute(
                    "update public.smartpc_configurations set name='mine' where id=%s", (row_id,)
                ).rowcount
                == 1
            )
            assert (
                reader.execute(
                    "delete from public.smartpc_configurations where id=%s", (row_id,)
                ).rowcount
                == 1
            )
    finally:
        subprocess.run(
            [str(pg_ctl), "-D", str(data), "stop", "-m", "immediate", "-w"],
            check=False,
            capture_output=True,
        )
