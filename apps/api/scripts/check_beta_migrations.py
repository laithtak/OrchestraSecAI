"""Rehearse fresh and staged Beta upgrades on disposable local CI databases."""

import os
import subprocess
from uuid import uuid4

from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

PATHS = {
    "fresh": (),
    "artifact_first": ("008_grc_artifact_retention",),
    "catalog_first": ("007_grc_catalog_drafts",),
    "vector_first": ("008_grc_artifact_vectors",),
}


def schema_signature(url: str) -> tuple[tuple, tuple, tuple]:
    engine = create_engine(make_url(url).set(drivername="postgresql+psycopg2"))
    with engine.connect() as connection:
        columns = tuple(
            connection.execute(
                text("""
            SELECT table_name, column_name, data_type, udt_name, is_nullable, column_default
            FROM information_schema.columns
            WHERE table_schema = 'public' AND table_name <> 'alembic_version'
            ORDER BY table_name, ordinal_position
        """)
            ).all()
        )
        constraints = tuple(
            connection.execute(
                text("""
            SELECT c.relname, p.conname, pg_get_constraintdef(p.oid)
            FROM pg_constraint AS p
            JOIN pg_class AS c ON c.oid = p.conrelid
            JOIN pg_namespace AS n ON n.oid = c.relnamespace
            WHERE n.nspname = 'public' AND c.relname <> 'alembic_version'
            ORDER BY c.relname, p.conname
        """)
            ).all()
        )
        indexes = tuple(
            connection.execute(
                text("""
            SELECT tablename, indexname, indexdef FROM pg_indexes
            WHERE schemaname = 'public' AND tablename <> 'alembic_version'
            ORDER BY tablename, indexname
        """)
            ).all()
        )
        heads = tuple(connection.execute(text("SELECT version_num FROM alembic_version")).scalars())
        if heads != ("013_grc_risk_register",):
            raise RuntimeError(f"Unexpected migration heads: {heads}")
    engine.dispose()
    return columns, constraints, indexes


def main() -> None:
    raw = os.environ["DATABASE_URL_SYNC"]
    url = make_url(raw)
    if os.environ.get("CI") != "true" or url.host not in {"localhost", "127.0.0.1"}:
        raise RuntimeError("This rehearsal runs only against local CI PostgreSQL")
    admin = create_engine(
        url.set(database="postgres", drivername="postgresql+psycopg2"),
        isolation_level="AUTOCOMMIT",
    )
    signatures = {}
    for label, stages in PATHS.items():
        name = f"osc_beta_migration_{uuid4().hex[:12]}"
        database = url.set(database=name)
        async_database = database.set(drivername="postgresql+asyncpg")
        env = {
            **os.environ,
            "DATABASE_URL": async_database.render_as_string(hide_password=False),
            "DATABASE_URL_SYNC": database.render_as_string(hide_password=False),
            "APP_ENV": "test",
        }
        with admin.connect() as connection:
            connection.execute(text(f'CREATE DATABASE "{name}"'))
        try:
            for target in (*stages, "head"):
                completed = subprocess.run(
                    ["alembic", "upgrade", target],
                    env=env,
                    capture_output=True,
                    text=True,
                    check=False,
                    timeout=120,
                )
                if completed.returncode:
                    raise RuntimeError(f"{label} -> {target}: {completed.stderr[-3000:]}")
            signatures[label] = schema_signature(env["DATABASE_URL_SYNC"])
            print(f"{label}: one head and {len(signatures[label][0])} columns")
        finally:
            with admin.connect() as connection:
                connection.execute(text(f'DROP DATABASE "{name}" WITH (FORCE)'))
    admin.dispose()
    baseline = signatures["fresh"]
    for label, signature in signatures.items():
        if signature != baseline:
            raise RuntimeError(f"{label} schema diverges from fresh installation")
    print("All Beta migration paths converge on equivalent schemas")


if __name__ == "__main__":
    main()
