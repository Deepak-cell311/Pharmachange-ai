# Release 0.2 — database migration, backup and recovery (PCA-8 / PCA-25)

**Scope:** fictional portfolio application. Do not export hosted user records or credentials into GitHub, CI artifacts, Notion or public logs. This is not a validated regulated migration procedure.

## Schema revisions

| Revision | Purpose | Change type |
|---|---|---|
| 001 personal-baseline | accounts, personal workspaces, change records, audit events, invoices | original schema; adopt only if known legacy shape matches |
| 002 organization-memberships | separate organization and membership tables, foreign keys, indexes, role constraint | additive |
| 003 account-bound-invitations | invitation table, hashed unique token, expiry, role and consumption/revocation fields | additive |

The independent frozen schema definitions in `backend/app/migration_schema.py` are historical; future developers must add an explicit new revision rather than changing old definitions. The runner `backend/app/migrations.py` uses transaction-level PostgreSQL advisory locking (SQLite BEGIN IMMEDIATE for development), validates tables, column types/nullability, primary keys, foreign keys and expected indexes/constraint names, applies only missing revisions, and writes the history in the same transaction. It never drops or rewrites existing business records. Known complete unversioned 0.1 or 0.2 prefix can be stamped after validation; unknown history or structural drift stops startup. Constraint-name checks do not prove arbitrary existing check expressions are equivalent; independent schema review remains necessary before a real customer deployment.

Expected public readiness for this candidate: /api/health includes database=true, cache=true, model and schema_version=3. The legacy live release does not expose schema_version. Do not promote merely because startup succeeded.

## Pre-deployment operator checklist

1. Confirm release PR, exact commit, 4 CI jobs, QA disposition, allowed scope and known-good previous main commit. The hosted app uses a dedicated free Neon PostgreSQL database and Render auto-deploys main after successful checks.
2. Verify available Neon point-in-time recovery/backup or branch capability in the account before deployment. Record recoverable timestamp and scope privately. If direct snapshot or restore capability is unavailable, stop and resolve the recovery plan; do not export actual user data to public tooling. Do not upgrade a paid service without authorization.
3. For a permitted self-hosted environment, use a private encrypted provider snapshot or `pg_dump --format=custom --file=/secure/location/backup.dump DATABASE_NAME` with credentials supplied securely by environment or credential store; ensure access controls, retention, checksum, and restore verification in an isolated target. Avoid credentials in command history, logs, source or copied terminal transcripts.
4. Rehearse upgrade and restore using disposable fictional data. The Compose job creates two dedicated databases, seeds the original 0.1 tables and fixture, dumps to a restricted runner-temp file, runs concurrent migration + repeat migration, restores into an empty database, upgrades there, verifies old records via ORM and compares fixture hashes. The temporary dump is removed; disposable databases are removed with the CI Compose volume. No actual hosted DB is touched.
5. Merge only after release gates and authorized recovery plan are satisfied. Confirm the intended commit deployed; inspect status, readiness/schema version, login/persistence, guest isolation, organization creation, invitation acceptance and access revocation. Record failure and stop if any critical step fails.

## Backout

- First roll back app code to the prior verified 0.1 version (62a7aac), using the hosting service rollback or a new revert commit with normal CI. The additive tables deliberately stay in place. Older app queries are personal-workspace scoped and do not depend on the new columns/tables.
- Do not delete new organization tables or run a downgrade automatically. Records created by 0.2 will not be visible in 0.1 until 0.2 is restored; this is an availability/visibility limitation, not permission to erase records.
- If startup reports drift or unsupported history, investigate schema and restore only to an isolated separate target first. If data restoration is actually needed, freeze writes, evaluate loss of post-snapshot data, compare row counts and integrity, obtain explicit approval before replacing live records, and reconcile changes. Application rollback is preferred over destructive database restore.
- Never run `docker compose down -v` against any shared or live database.

## Repeat local tests

```bash
cd backend
python -m pytest -q tests/test_migrations.py
python -m pytest -q
```

To see the real PostgreSQL rehearsal, inspect the CI step **Rehearse additive migration and PostgreSQL backup/restore**. It uses fixture-specific host and database names and refuses production URLs. Local SQLite tests do not replace real PostgreSQL evidence.

## Status

This is a candidate runbook. Local fresh install, upgrade, backup restore, drift refusal, concurrent migrations and check constraint tests passed. PostgreSQL CI evidence and public release signoff are separate. No live snapshot or restore has been performed.
