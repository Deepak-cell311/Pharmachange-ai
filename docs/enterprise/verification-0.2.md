# Release 0.2 candidate verification — December 26, 2026

## PCA-5 — organization workspace foundation

**Candidate feature, not deployed.** Implementation creates a separate organization workspace and owner admin membership atomically; membership is checked server-side against the authenticated subject for each scoped request. Personal records are not moved or visible in organization scope. The frontend signs the selected workspace ID through its trusted proxy and resets dashboard state on switching. Guests cannot create or select an organization. Audit records include authenticated actor IDs; prediction cache keys include workspace ID to avoid cross-tenant cache-hit disclosure. Initial role action checks exist for admin, requester, reviewer, approver and auditor; user membership administration and invitations are not implemented yet.

### Executed local evidence
- Python pytest: 12 passed, including organization create/list persistence, personal vs organization isolation, unauthorized/guest org read/write/audit/billing denial, malformed scope claims, same-text cross-tenant cache isolation, admin role and audit actor. Initial role permissions and revocation were tested on synthetic DB-seeded membership records (not a complete membership-management flow).
- Next.js TypeScript typecheck and production build: passed.
- Local production-build HTTP test: real credential registration/login in separate browser-cookie sessions; guest isolation; organization creation and re-selection; scoped assessment persistence; outsider access denied. Local SQLite and absent Redis exercised the cache fallback. The hosted smoke script has an equivalent new test and retains mandatory actual Redis/PostgreSQL health checks in CI.
- Local Chromium: actual signup, organization creation, fictional assessment, switch personal and organization views, page reload persistence, mobile width at 390px and guest UI verified.
- No public demo rollout yet. Release candidate PR awaits further implementation, real Docker/PostgreSQL/Redis CI evidence and full release QA.

### Jira QA disposition
- PCA-20 (TC-101): local synthetic execution passed; candidate CI/hosted rerun still required.
- PCA-21 (TC-102): local synthetic API and HTTP scope-denial and isolation passed; candidate CI/hosted rerun still required.
- PCA-22/23: preliminary role checks with seeded records; full membership admin/revocation user flow remains unexecuted.
- PCA-24/25: not executed. Invitation and versioned migration work are still pending.
- PCA-39: release gate remains open; no approval or deployment.

Do not mark all release scripts passed merely because this checkpoint succeeded. Run the full planned tests on the integrated candidate; record actual evidence and disposition.

## December 27 — PCA-6/7 team management candidate

Prior 0.2 organization candidate `76b4cb7` passed all four CI jobs ([run 51985598810](https://github.com/Deepak-cell311/Pharmachange-ai/actions/runs/51985598810)). New candidate adds persistent invitations and membership administration. An administrator receives a one-time 256-bit random token; only its SHA-256 hash is stored. It expires after 24 hours and is bound to the intended signed-in account reference (not an unverified email). No token appears in team history or audit records. Share manually and privately. No mail is sent. Organization-row locking serializes membership mutations and invitation acceptance; authorization is re-read under the lock. Demoting/revoking an admin invalidates their pending invitations; admins cannot edit their own role. The backend enforces role checks, actor and before/after audit, tenant scope and quotas. Access revocation applies to subsequent requests; already-rendered information cannot be recalled. Google OAuth remains optional; actual email verification and recovery are out of scope for the public demo.

Tests: local Python suite 13 passed (valid, wrong identity, guest, replay, expiry, pending revocation, cross-tenant revocation, no raw token in audit/history, role escalation denial, member revocation, issuer demotion). Hosted smoke extends real session tests to invitations, concurrent acceptance on PostgreSQL, role change and immediate revocation. New candidate CI pending; migration and release gate remain open.

Actual local production build: TypeScript and Next.js build passed; HTTP over real login/session cookies passed guest, personal, organization, invitation, role and revocation flows using SQLite, with Redis-health gate bypassed **only in the temporary local test script** and concurrent acceptance tested sequentially there. The checked-in CI script requires real PostgreSQL/Redis and races the same invitation through two independent sessions. Chromium at 390px width successfully performed two real signups, create organization, issue token, accept as reviewer, revoke via UI and confirm membership disappears on reload. A duplicate React sibling key found in initial browser testing was fixed and the full browser flow rerun successfully. No public deployment yet.

## December 27 — PCA-8 controlled database schema/recovery

Prior team candidate 8c275a6: [all four CI jobs passed](https://github.com/Deepak-cell311/Pharmachange-ai/actions/runs/52007726516), including two-session PostgreSQL invite acceptance. New candidate adds immutable schema definitions for revisions 001–003, transactional migration history, SQLite/PostgreSQL locking, legacy prefix validation, constraint/index checks and refusal of unknown/partial/drifted schemas. Health reports schema_version=3. No destructive automatic downgrade. See [migration and recovery](migration-recovery.md).

Local 19 pytest passed, including 6 migration tests: fresh/idempotent install and ORM schema parity, legacy snapshot/restore and ORM data preservation, concurrent migration, drift/partial rejection, unknown future history rejection, role constraint. Earlier baseline and team API regression tests rerun. CI now rehearses real PostgreSQL pg_dump/pg_restore on two disposable fictional databases and compares fixture hashes; pending candidate results. No public database backup, deployment or regulated sign-off has been performed.

Actual local process test: started production Next.js build and FastAPI against the unversioned legacy fixture; startup upgraded to revision 3, direct authenticated API returned the previous reviewer note, and real HTTP signup/login/guest/org/invite/revoke regression passed. Local readiness used backend health directly (SQLite/Redis fallback); hosted CI retains required real PostgreSQL and Redis health. TypeScript and Next.js production build passed.
