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
