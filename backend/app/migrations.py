"""Versioned, additive PostgreSQL/SQLite schema upgrades for the portfolio demo.

Only known schema revisions may be adopted. A transaction-level lock makes
startup safe when two application instances try to migrate the same database.
There is intentionally no automatic downgrade or destructive repair.
"""
from sqlalchemy import Column, DateTime, Integer, MetaData, String, Table, inspect, select, text
from .migration_schema import Base as Frozen
from .db import engine, utcnow

revisions = (
    (1, "personal-baseline", ("accounts","workspaces","changes","audit_events","invoices")),
    (2, "organization-memberships", ("organizations","organization_memberships")),
    (3, "account-bound-invitations", ("organization_invitations",)),
)
LATEST = revisions[-1][0]
metadata=MetaData()
history=Table("schema_revisions",metadata,
    Column("version",Integer,primary_key=True),
    Column("name",String(100),nullable=False),
    Column("applied_at",DateTime(timezone=True),nullable=False))
known_tables={name for _,_,names in revisions for name in names}

def validate_table(conn, table):
    """Reject drift rather than silently 'fixing' or stamping an unknown schema."""
    inspector=inspect(conn)
    expected={c.name:c for c in table.columns}
    actual={c["name"]:c for c in inspector.get_columns(table.name)}
    if set(expected)!=set(actual):
        raise RuntimeError(f"Schema drift: column set differs for {table.name}")
    for name,column in expected.items():
        got=actual[name]
        if bool(got["nullable"])!=column.nullable or got["type"].compile(dialect=conn.dialect).upper()!=column.type.compile(dialect=conn.dialect).upper():
            raise RuntimeError(f"Schema drift: type/nullability mismatch for {table.name}.{name}")
    if tuple(inspector.get_pk_constraint(table.name)["constrained_columns"])!=tuple(c.name for c in table.primary_key.columns):
        raise RuntimeError(f"Schema drift: primary key mismatch for {table.name}")
    indexes={(i["name"],tuple(i["column_names"]),bool(i["unique"])) for i in inspector.get_indexes(table.name)}
    for index in table.indexes:
        if (index.name,tuple(c.name for c in index.columns),bool(index.unique)) not in indexes:
            raise RuntimeError(f"Schema drift: missing index {index.name}")
    from sqlalchemy import UniqueConstraint, CheckConstraint
    unique={tuple(i["column_names"]) for i in inspector.get_unique_constraints(table.name)}
    unique|={cols for _,cols,is_unique in indexes if is_unique}
    expected_unique={tuple(c.name for c in con.columns) for con in table.constraints if isinstance(con,UniqueConstraint)}
    if not expected_unique<=unique:
        raise RuntimeError(f"Schema drift: missing unique constraint for {table.name}")
    checks={c["name"] for c in inspector.get_check_constraints(table.name)}
    if not {c.name for c in table.constraints if isinstance(c,CheckConstraint)}<=checks:
        raise RuntimeError(f"Schema drift: missing check constraint for {table.name}")
    expected_fk={(tuple(e.parent.name for e in fk.elements),fk.referred_table.name,tuple(e.column.name for e in fk.elements)) for fk in table.foreign_key_constraints}
    actual_fk={(tuple(fk["constrained_columns"]),fk["referred_table"],tuple(fk["referred_columns"])) for fk in inspector.get_foreign_keys(table.name)}
    if expected_fk!=actual_fk:
        raise RuntimeError(f"Schema drift: foreign key mismatch for {table.name}")

def migrate(db_engine=engine):
    with db_engine.connect() as conn:
        if conn.dialect.name=="postgresql":
            conn.execute(text("SET LOCAL lock_timeout = '15s'"))
            conn.execute(text("SELECT pg_advisory_xact_lock(820260027)"))
        elif conn.dialect.name=="sqlite":
            conn.exec_driver_sql("BEGIN IMMEDIATE")
        else:
            raise RuntimeError("Unsupported database engine")
        try:
            tables=set(inspect(conn).get_table_names())
            existing=tables & known_tables
            old_prefix=set()
            if history.name not in tables:
                # Recognize only a complete historical prefix, not a partially
                # created database. Check every legacy table before stamping.
                matching=[0] if not existing else []
                prefix=set()
                for number,_,names in revisions:
                    prefix.update(names)
                    if existing==prefix: matching.append(number)
                if len(matching)!=1:
                    raise RuntimeError("Unversioned schema is not a recognized complete revision; restore or review manually")
                legacy=matching[0]
                for number,_,names in revisions[:legacy]:
                    for name in names: validate_table(conn,Frozen.metadata.tables[name])
                history.create(conn)
                for number,label,names in revisions[:legacy]:
                    conn.execute(history.insert().values(version=number,name=label,applied_at=utcnow()))
            else:
                validate_table(conn,history)
            rows=conn.execute(select(history.c.version,history.c.name).order_by(history.c.version)).all()
            expected=[(number,label) for number,label,_ in revisions[:len(rows)]]
            if rows!=expected:
                raise RuntimeError("Unsupported or non-contiguous schema revision history")
            for _,_,names in revisions[:len(rows)]: old_prefix.update(names)
            if existing!=old_prefix and not (not rows and not existing):
                raise RuntimeError("Tables do not match recorded schema revision")
            for name in old_prefix:
                validate_table(conn,Frozen.metadata.tables[name])
            for number,label,names in revisions[len(rows):]:
                for name in names:
                    table=Frozen.metadata.tables[name]
                    table.create(conn)
                    validate_table(conn,table)
                conn.execute(history.insert().values(version=number,name=label,applied_at=utcnow()))
            conn.commit()
            return LATEST
        except Exception:
            conn.rollback()
            raise

def current_revision(db_engine=engine):
    with db_engine.connect() as conn:
        return conn.execute(select(history.c.version).order_by(history.c.version.desc()).limit(1)).scalar_one_or_none()

if __name__=="__main__":
    print(f"Database schema revision {migrate()} ready")
