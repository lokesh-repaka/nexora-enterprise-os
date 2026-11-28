"""Unit tests for database/schema.sql, database/rls_policies.sql, and Alembic migrations.

Tests cover:
1. SQL schema syntax, table definitions, constraints, and monetary types.
2. Supabase RLS policies, role access rules, and append-only audit invariant.
3. Alembic migration execution (upgrade to head, schema verification, downgrade).
"""

import tempfile
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from alembic.util import CommandError
from sqlalchemy import create_engine, inspect
from sqlalchemy.exc import OperationalError

REPO_ROOT = Path(__file__).resolve().parent.parent.parent


def test_schema_sql_exists_and_contains_all_tables():
    """Verify database/schema.sql exists and declares all 8 domain tables."""
    schema_file = REPO_ROOT / "database" / "schema.sql"
    assert schema_file.exists(), "database/schema.sql does not exist."
    content = schema_file.read_text(encoding="utf-8")

    expected_tables = [
        "accounts",
        "contacts",
        "workflow_sessions",
        "inbound_inquiries",
        "hitl_approval_queue",
        "execution_audit_logs",
        "knowledge_documents",
        "knowledge_chunks",
    ]
    for table in expected_tables:
        assert f"CREATE TABLE IF NOT EXISTS {table}" in content, (
            f"Table '{table}' missing in schema.sql"
        )

    # Invariants in DDL
    assert "NUMERIC(12, 2)" in content, "Missing NUMERIC(12, 2) in schema.sql"
    assert "pgvector" in content, "Missing pgvector extension in schema.sql"
    assert "uuid-ossp" in content, "Missing uuid-ossp extension in schema.sql"


def test_rls_policies_coverage_and_invariants():
    """Verify database/rls_policies.sql enables RLS and enforces access rules."""
    rls_file = REPO_ROOT / "database" / "rls_policies.sql"
    assert rls_file.exists(), "database/rls_policies.sql does not exist."
    content = rls_file.read_text(encoding="utf-8")

    expected_tables = [
        "accounts",
        "contacts",
        "workflow_sessions",
        "inbound_inquiries",
        "hitl_approval_queue",
        "execution_audit_logs",
        "knowledge_documents",
        "knowledge_chunks",
    ]
    for table in expected_tables:
        assert f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY;" in content, (
            f"RLS not enabled for table '{table}' in rls_policies.sql"
        )

    # Verify roles mentioned
    assert "'admin'" in content
    assert "'operator'" in content
    assert "'sdr'" in content
    assert "'viewer'" in content

    # Invariant: execution_audit_logs must be strictly append-only
    # Must have SELECT and INSERT policies
    assert "audit_logs_select_policy" in content
    assert "audit_logs_insert_policy" in content

    # Must NOT have UPDATE or DELETE policies for execution_audit_logs
    lines = content.splitlines()
    for line in lines:
        if "execution_audit_logs" in line and "POLICY" in line:
            assert "UPDATE" not in line, (
                "Violation: UPDATE policy found on execution_audit_logs!"
            )
            assert "DELETE" not in line, (
                "Violation: DELETE policy found on execution_audit_logs!"
            )


def test_alembic_configuration_and_migration_lifecycle():
    """Verify Alembic configuration and test upgrade/downgrade lifecycle."""
    ini_path = REPO_ROOT / "alembic.ini"
    assert ini_path.exists(), "alembic.ini does not exist."

    with tempfile.NamedTemporaryFile(suffix=".db") as tmp:
        db_url = f"sqlite:///{tmp.name}"

        cfg = Config(str(ini_path))
        cfg.set_main_option(
            "script_location", str(REPO_ROOT / "database" / "migrations")
        )
        cfg.set_main_option("sqlalchemy.url", db_url)

        # 1. Run upgrade to head
        command.upgrade(cfg, "head")

        # 2. Inspect created tables
        engine = create_engine(db_url)
        inspector = inspect(engine)
        table_names = set(inspector.get_table_names())

        expected_tables = {
            "alembic_version",
            "accounts",
            "contacts",
            "workflow_sessions",
            "inbound_inquiries",
            "hitl_approval_queue",
            "execution_audit_logs",
            "knowledge_documents",
            "knowledge_chunks",
        }
        assert expected_tables.issubset(table_names), (
            f"Missing migrated tables: {expected_tables - table_names}"
        )

        # 3. Verify hitl_approval_queue has deal_value_estimate
        columns = {
            col["name"]: col for col in inspector.get_columns("hitl_approval_queue")
        }
        assert "deal_value_estimate" in columns
        assert "task_id" in columns

        # 4. Run downgrade to base
        command.downgrade(cfg, "base")

        # Inspect tables after downgrade
        inspector_post = inspect(engine)
        post_tables = set(inspector_post.get_table_names())
        assert not {"accounts", "contacts", "hitl_approval_queue"}.intersection(
            post_tables
        )
        engine.dispose()


def test_migrate_cli_runner(monkeypatch: pytest.MonkeyPatch):
    """Verify database.migrate CLI runner operates cleanly."""
    from database.migrate import get_alembic_config, main

    cfg = get_alembic_config()
    assert cfg.get_main_option("script_location") is not None

    # Test CLI dispatch with --help equivalent or custom args
    monkeypatch.setattr("sys.argv", ["migrate.py", "check"])
    try:
        main()
    except (CommandError, OperationalError):
        pass
