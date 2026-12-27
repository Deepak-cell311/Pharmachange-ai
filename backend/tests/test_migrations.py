import sqlite3
from concurrent.futures import ThreadPoolExecutor
from sqlalchemy import create_engine, inspect, select, text
from sqlalchemy.exc import IntegrityError
import pytest
from app.migrations import migrate,current_revision,LATEST,history,validate_table
from app.migration_rehearsal import seed_legacy,read_legacy,verify_upgrade
from app.db import Base

def dbfile(tmp_path,name):
    return create_engine(f"sqlite:///{tmp_path/name}")

def test_fresh_and_idempotent_schema(tmp_path):
    engine=dbfile(tmp_path,"fresh.db")
    assert migrate(engine)==LATEST
    with engine.connect() as conn:
        assert set(inspect(conn).get_table_names())==set(Base.metadata.tables)|{"schema_revisions"}
        for table in Base.metadata.tables.values(): validate_table(conn,table)
        before=conn.execute(select(history)).all()
    assert migrate(engine)==LATEST
    with engine.connect() as conn:
        assert conn.execute(select(history)).all()==before
    engine.dispose()

def test_upgrade_legacy_backup_and_restore(tmp_path):
    legacy=dbfile(tmp_path,"legacy.db")
    seed_legacy(legacy)
    before=read_legacy(legacy)
    assert "schema_revisions" not in inspect(legacy).get_table_names()
    with sqlite3.connect(tmp_path/"legacy.db") as src, sqlite3.connect(tmp_path/"backup.db") as dest:
        src.backup(dest)
    verify_upgrade(legacy)
    assert current_revision(legacy)==LATEST
    assert read_legacy(legacy)==before
    restored=dbfile(tmp_path,"restored.db")
    with sqlite3.connect(tmp_path/"backup.db") as src, sqlite3.connect(tmp_path/"restored.db") as dest:
        src.backup(dest)
    assert read_legacy(restored)==before
    verify_upgrade(restored)
    assert read_legacy(restored)==before
    # Backward-compatible read/write against the expanded schema, no downgrade.
    with legacy.begin() as conn:
        conn.execute(text("UPDATE changes SET reviewer_note='Old application write' WHERE id=21"))
    assert read_legacy(legacy)["changes"][0]["reviewer_note"]=="Old application write"
    legacy.dispose(); restored.dispose()

def test_concurrent_migration_serialized(tmp_path):
    engine=dbfile(tmp_path,"race.db")
    with ThreadPoolExecutor(max_workers=2) as pool:
        assert list(pool.map(lambda _:migrate(engine),range(2)))==[LATEST,LATEST]
    engine.dispose()

def test_partial_or_drifted_schema_refused(tmp_path):
    engine=dbfile(tmp_path,"drift.db")
    with engine.begin() as conn:
        conn.execute(text("CREATE TABLE accounts (id VARCHAR(36) PRIMARY KEY)"))
    with pytest.raises(RuntimeError,match="not a recognized"): migrate(engine)
    assert inspect(engine).get_table_names()==["accounts"]
    engine.dispose()
    other=dbfile(tmp_path,"index-drift.db")
    seed_legacy(other)
    with other.begin() as conn: conn.execute(text("DROP INDEX ix_accounts_email"))
    with pytest.raises(RuntimeError,match="missing index"): migrate(other)
    assert "schema_revisions" not in inspect(other).get_table_names()
    other.dispose()

def test_unknown_future_revision_refused_without_mutation(tmp_path):
    engine=dbfile(tmp_path,"future.db")
    migrate(engine)
    with engine.begin() as conn:
        conn.execute(history.insert().values(version=99,name="unknown",applied_at=__import__('datetime').datetime.now()))
    with pytest.raises(RuntimeError,match="Unsupported"): migrate(engine)
    assert current_revision(engine)==99
    engine.dispose()

def test_constraints_enforced_on_fresh_schema(tmp_path):
    engine=dbfile(tmp_path,"constraints.db")
    migrate(engine)
    with pytest.raises(IntegrityError):
        with engine.begin() as conn:
            conn.execute(text("INSERT INTO organization_memberships(workspace_id,subject,role,created_at) VALUES (1,'test','superuser','2026-12-27')"))
    engine.dispose()
