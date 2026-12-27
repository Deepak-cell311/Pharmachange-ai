"""Synthetic upgrade/restore fixture; never use against the hosted database."""
import sys
import hashlib, json
from concurrent.futures import ThreadPoolExecutor
from sqlalchemy import inspect, select, insert
from sqlalchemy.orm import Session
from .db import engine, utcnow
from .migration_schema import Base as Frozen
from .migrations import revisions, migrate, current_revision, LATEST

SUBJECT="account:00000000-0000-4000-8000-000000000001"
ACCOUNT_ID=SUBJECT.split(":",1)[1]
ALLOWED_DB={"pharma_rehearsal","pharma_rehearsal_restore"}

def seed_legacy(db_engine):
    """Create the exact v0.1 table set and deterministic fictional records."""
    with db_engine.begin() as conn:
        if inspect(conn).get_table_names():
            raise RuntimeError("Rehearsal seed requires an empty disposable database")
        for name in revisions[0][2]:
            Frozen.metadata.tables[name].create(conn)
        def put(table_name,**values):
            conn.execute(insert(Frozen.metadata.tables[table_name]).values(**values))
        now=utcnow()
        put("accounts",id=ACCOUNT_ID,email="migration@example.invalid",name="Fictional QA",password_hash="test-fixture-not-a-login",created_at=now)
        put("workspaces",id=17,subject=SUBJECT,email="migration@example.invalid",name="Fictional QA",plan="demo",created_at=now)
        put("changes",id=21,workspace_id=17,title="Fictional legacy change",product="Demo tablet",market="Fictional market",description="Legacy synthetic evidence for migration test only.",area="Manufacturing",priority="Routine",prediction={"model_version":"synthetic-v1"},evidence=[{"label":"Fictional checklist","done":True}],status="Evidence ready",reviewer_note="Preserve me",created_at=now,updated_at=now)
        put("audit_events",id=31,workspace_id=17,change_id=21,action="change.reviewed",detail={"actor":SUBJECT},created_at=now)
        put("invoices",id=41,workspace_id=17,reference="DEMO-PRO-001",amount_paise=499900,currency="INR",status="Simulated",created_at=now)

def read_legacy(db_engine):
    with db_engine.connect() as conn:
        return {name:[dict(row) for row in conn.execute(select(Frozen.metadata.tables[name])).mappings()] for name in revisions[0][2]}

def verify_upgrade(db_engine):
    before=read_legacy(db_engine)
    assert before["accounts"][0]["id"]==ACCOUNT_ID
    assert before["workspaces"][0]["subject"]==SUBJECT
    assert before["changes"][0]["reviewer_note"]=="Preserve me"
    assert before["audit_events"][0]["change_id"]==21
    assert before["invoices"][0]["amount_paise"]==499900
    with ThreadPoolExecutor(max_workers=2) as pool:
        assert list(pool.map(lambda _:migrate(db_engine),range(2)))==[LATEST,LATEST]
    assert migrate(db_engine)==LATEST
    assert current_revision(db_engine)==LATEST
    assert read_legacy(db_engine)==before
    # Old app metadata and normal reads remain compatible after the additive upgrade.
    from .db import Account,Workspace,Change,Audit,Invoice
    with Session(db_engine) as db:
        assert db.get(Account,ACCOUNT_ID).email=="migration@example.invalid"
        assert db.get(Workspace,17).subject==SUBJECT
        assert db.get(Change,21).status=="Evidence ready"
        assert db.get(Audit,31).detail["actor"]==SUBJECT
        assert db.get(Invoice,41).currency=="INR"
    return hashlib.sha256(json.dumps(before,sort_keys=True,default=str).encode()).hexdigest()

def main():
    if engine.dialect.name!="postgresql" or engine.url.host!="postgres" or engine.url.database not in ALLOWED_DB:
        raise SystemExit("Rehearsal only allowed against dedicated Compose postgres fixture databases")
    if len(sys.argv)!=2 or sys.argv[1] not in ("seed","verify"):
        raise SystemExit("Usage: python -m app.migration_rehearsal seed|verify")
    if sys.argv[1]=="seed": seed_legacy(engine)
    else: print("fixture_sha256="+verify_upgrade(engine))
    print("Synthetic PostgreSQL rehearsal "+sys.argv[1]+" passed")

if __name__=="__main__": main()
