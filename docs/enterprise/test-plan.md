# Test plan and traceable manual scripts
**Status:** planned, unexecuted unless explicitly documented in verification evidence. Use synthetic accounts and records only. Do not copy customer data or credentials into results.

## Scope and approach
Unit, API/authorization, database migration, browser integration, accessibility/responsiveness, system integration, regression, security and release smoke. Test feature branches in disposable local/CI environments; release candidate uses real PostgreSQL and Redis. Public demo smoke is limited to fictional accounts and records. Validate existing baseline every release: sign-up/login persistence, isolated guests, local AI/abstention, evidence review, audit, simulated billing and health/assets.

Entry criteria: story acceptance criteria reviewed, stable candidate SHA, synthetic fixtures, known environment/config, no missing required dependencies. Exit: all P0 scripts pass; no unresolved critical/high risk defect affecting scope; P1 failures disposition recorded; CI all green; rollback readiness; evidence and release owner decision recorded. Formal regulated validation is out of scope.

## Test scripts
Each row is a manual script. Record date, environment, version/SHA, executor, data aliases, steps actually executed, expected/actual, pass/fail/blocked, evidence link and defect key. Never mark planned tests as passed.

| ID / Story | Preconditions | Steps | Expected |
|---|---|---|---|
| TC-101 / PC-101 | Fresh synthetic account A | Create organization with valid name; reload and sign in again; inspect members | Organization persists; A admin; only allowed org listed |
| TC-102 / PC-101 | Accounts A and B, separate orgs, guest G | A creates case; B/G list, request and update A case using known test ID; A reloads | B/G cannot read or mutate A records; no sensitive detail leaked; A can still read |
| TC-103 / PC-102 | Org A with test admin, requester, reviewer, approver, auditor | Try each allowed action and disallowed action using UI and authenticated API; requester attempts role escalation | Server enforces role matrix; disallowed requests rejected without state changes |
| TC-104 / PC-102 | Reviewer has valid session and membership | Admin revokes reviewer; reviewer tries list and write again using old session; inspect audit | Immediate authorization denial within documented revocation policy; audit actor and before/after state present |
| TC-105 / PC-103 | Synthetic invite for account B | Accept once as B; replay; use wrong identity; try expired token; inspect logs with redaction | Only correct valid invite usable once; rejects other cases; no raw token leakage |
| TC-106 / PC-104 | Disposable pre-upgrade DB with baseline accounts and cases | Backup synthetic fixture; migrate; read prior records; migrate clean DB; rehearse restore on disposable environment | Existing records preserved, constraints present; fresh install passes; restore documented |
| TC-201 / PC-201 | Admin and requester; two orgs | Create master records; duplicate code; requester attempts edit; retire referenced record | Validation, role isolation, preserved reference and audit |
| TC-202 / PC-202 | Requester in org | Create draft; attempt incomplete submit; complete fields; submit; attempt edit and illegal transition | Validation and legal transition enforced; stable ID and audit; no illegal state |
| TC-203 / PC-203 | Reviewer and requester, valid submitted case, external org account | Assign reviewer; add due date/evidence tasks; try external assignment; complete tasks | Scoped assignment, validation, durable state and history; external assignment rejected |
| TC-204 / PC-204 | Assigned eligible reviewer and independent approver | Attempt requester/self approval and approval without required evidence; record rework; complete evidence; authorized decision, implementation and closure | Unauthorized/invalid decisions blocked; reasons and evidence retained; only allowed transitions |
| TC-205 / PC-204 | Two eligible test sessions on same case revision | Both load same revision; first transitions; second submits conflicting stale decision | One valid transition; second conflict; audit matches actual state |
| TC-301 / PC-301 | Synthetic small allowed file; oversized and disallowed file samples | Upload allowed file; add revision; request via foreign org; upload invalid file; inspect metadata | Authorized versioned access only; denied foreign/invalid; filename handled safely |
| TC-302 / PC-302 | Held-out fictional examples from two orgs; low-confidence case | Evaluate model using independent split; request similar cases; submit ambiguous text; record override and review | Reproducible metrics; no unauthorized retrieval; conservative abstention; override kept apart; no regulatory ruling |
| TC-303 / PC-303 | Seed known event counts and CSV formula-like text in two orgs | Filter reports; export as auditor; inspect row counts and escaping; attempt edit | Exact scoped counts, safe export text, auditor cannot mutate |
| TC-304 / PC-304 | Two orgs, pending assigned task | Create task; retry same event; view assigned user's notifications; mark read; log in unrelated account | Correct recipient, no duplicate, read state persists, no cross-org messages |
| TC-401 / PC-401 | Candidate with all scoped features, desktop and mobile | Register synthetic user; create org and members; create, review, approve and close fictional change; inspect history, AI, billing; test guest isolation and mobile UI | Primary flow works and stays isolated; no actual payment; no horizontal overflow; limitations visible |
| TC-402 / PC-402 | Candidate SHA, disposable test env | Run CI, check dependency scan and secrets, restore/migration rehearsal, review failure handling | Required checks succeed, critical/high findings resolved or block release, restore verified |
| TC-403 / PC-402 | Approved candidate, documented known-good version | Deploy using runbook; verify landing/health/assets, synthetic login/guest, core flow and scoped denial; rehearse rollback only in disposable env | Correct version and health; smoke success; backout proven without real data |
| TC-404 / PC-403 | Release candidate and actual evidence | Follow clean setup guide; compare issue keys/versions/commits/CI, tests and release notes; verify remaining risks | Reproducible instructions and truthful traceability; all known gaps documented |

## Execution record template
| Run ID | Test ID | Candidate SHA | Environment | Execution date | Actual result | Status | Evidence/defect |
|---|---|---|---|---|---|---|---|
| TBD | TC-101 | TBD | TBD | Not executed | Not executed | NOT RUN | TBD |

Baseline evidence is separate: [verification log](../verification.md), [CI](https://github.com/Deepak-cell311/Pharmachange-ai/actions/runs/51976950633). This plan does not assert any of the new customer-beta scripts have passed.
