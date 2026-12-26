# PharmaChange AI — delivery and release plan
**Plan baseline:** 26 December 2026 (accelerated target revised by owner on 26 Dec) · **Owner:** project maintainer · **Status:** proposed backlog; dates are targets, not actual releases.

## Release roadmap
| Version | Target (IST) | Scope | Exit gate |
|---|---|---|---|
| 0.1 | Dec 26 (baseline demo) | Auth, isolated guest, change assessment, local ML, review, audit, simulated invoice; verified public demo | Four CI jobs passed, HTTPS smoke verified at commit 62a7aac. No regulated claim. |
| 0.2 | Dec 28 | Organization onboarding, membership, roles, migrations, tenant boundaries | QA identity/tenant/role negative tests pass; persistent DB migration and restore rehearsed |
| 0.3 | Dec 29 | Product/site/market master data, assignment, draft–submit–triage–review–approval–implementation–close, evidence, history | Legal state transitions, separation of duties, evidence/audit and concurrency tests pass |
| 0.4 | Dec 30 | Evidence and document controls, AI feedback/retrieval, reports and in-app notifications | File and tenant access controls, safe AI abstention, reporting correctness and notifications verified |
| 0.5-beta | Dec 31 | Integrated customer-style demo, usability, security, release and operations readiness | All critical tests pass, approved release record, rollback rehearsal, deployed HTTPS E2E smoke |
| Product walkthrough | Jan 1 | Beginner-friendly Hinglish document and professional English PPT | Verified demo, architecture, QA and local setup |
| Portfolio handover | Jan 2 | Source, release history, Jira traceability, test evidence, operations runbook | All changes inventoried, gaps and limitations disclosed |

Accelerated target dates replace the prior January 2/9/15/18 dates. The owner moved the full portfolio handover to January 2, 2027. Any subsequent work is tracked in an addendum before January 20. Schedule targets are conditional on actual readiness.

No real patient, employer or regulated data, payment processing or external customer emails. Free demo infrastructure is suitable for fictional portfolio use only. Commercial regulated use requires qualified hosting, formal risk assessment and validation, independent QA/business sign-off, identity assurance, retention controls and applicable compliance assessment. Dates may move when gates fail.

## Working agreement
- Jira workflow: backlog → ready → in progress → code review → QA → ready for release → released/closed. Use equivalent available Jira statuses; never mark test or approval successful without evidence.
- Every work item has a story ID, acceptance criteria, priority, target fix version, dependencies and test IDs. Import the [backlog](backlog.md) and [test scripts](test-plan.md); link Jira keys to commits/PRs and CI run URLs. The local IDs are planning identifiers, not actual Jira issue numbers.
- Before implementation: refine story, design risks (especially authorization, persistence and privacy), and define tests. Commit meaningful work to release/feature branches. Merge feature PRs only after review, lint/typecheck, regression and integration gates. Maintain one traceable release PR and promote only complete batches; keep incomplete work off the deployed main branch. A true independent human review is recorded only when performed.
- Current Render configuration auto-deploys main after successful checks. Keep main as the release branch; create release candidates off main, validate the candidate, then merge the release batch to main deliberately. If automatic deploy is disabled later, verify Render configuration and trigger each authorized release manually. Do not claim protected branches or environments are configured without checking. Do not use unverified version tags as release evidence.
- CI candidate gates: Python tests and model reproducibility, Next.js typecheck/build, real Compose PostgreSQL/Redis smoke, hosted image smoke, migration and rollback verification as applicable, dependency and secret scanning. Add missing checks as stories; they are planned, not claimed working.
- Defect triage: critical data exposure, authentication bypass, destructive migration or blocked primary workflow blocks release. Major failures require correction or explicit documented acceptance for a non-critical demo path. No fake test execution or regulatory sign-off.
- Release record: version, scope/issue keys, PR and commit SHA, CI job links and actual outcome, candidate environment, test run evidence, migration/backout, change owner, approval status, deployment timestamp, live URL and smoke result, unresolved defects.
- All existing baseline behavior must remain available. A release is not complete merely because code was merged.

## Deployment runbook
1. Confirm version scope, code SHA, test disposition and release readiness; verify free hosting constraints and secrets are configured separately. Ensure no live customer data is used.
2. Build and validate candidate image using CI; exercise PostgreSQL and Redis in disposable environment. Record image digest if available. Run migration forward against a fresh database and an upgrade rehearsal using synthetic fixture data. Capture rollback compatibility.
3. Before a schema-changing public demo release, make an authorized backup/restore plan and test it using disposable data. Do not export production user records into public logs or source. Prefer additive, backward-compatible migrations; do not deploy if an irreversible change lacks recovery.
4. Merge release PR to main only when gates are green. Render auto-deploys after CI success; observe actual rollout and compare intended SHA/version. Never expose deployment credentials or environment values.
5. Verify HTTPS landing and health, sign-up/login using fictional accounts, guest isolation, authorization rejection, core change submission/review, data persistence and asset integrity; run release-specific scripts. Record actual times, statuses and CI links; monitor health during the agreed rollout window.
6. If failed, halt promotion, investigate and record defect. Roll back via the prior known-good compatible commit or host rollback control if available. For incompatible schema, use the documented migration recovery/restore procedure only after consequence assessment; do not overwrite data blindly. Re-run smoke tests and document reconciliation.
7. Publish release notes and update Jira issue statuses only from confirmed evidence. Keep a known limitations list, audit trail and handover record.

## Required test/release artifacts
- Story and acceptance criteria; development and review evidence; test plan and individual scripts; execution results with expected vs actual, evidence and defects; release notes; deployment plan and rollback; post-deployment smoke; residual risk and handover.

