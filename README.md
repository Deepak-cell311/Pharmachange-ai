# PharmaChange AI

**[Open the live portfolio demo](https://pharmachange-ai.onrender.com)** · [GitHub validation](https://github.com/Deepak-cell311/Pharmachange-ai/actions/runs/51974770564) · [Screenshot fallback](docs/screenshots/dashboard.png)

The free instance may take a moment to wake. Use fictional information and a unique password for demonstrations.

**AI-assisted pharmaceutical change-impact triage & submission-readiness workspace**

A customer-oriented full-stack SaaS prototype for regulatory affairs, quality systems, supply chain, manufacturing and quality control teams. Built for an engineering portfolio using fictional scenarios, never employer or client data.

> This product is an educational proof of concept. It does not determine legal/regulatory filing requirements, approve changes, authorize batch release or establish GxP compliance. A qualified human makes the assessment. No live payments or medical data are processed.

## The problem

A planned manufacturing, labeling, testing, supplier, or quality-process change can require input from several departments. Unstructured requests create back-and-forth, missing evidence and inconsistent assignment. Customers need a repeatable way to collect information, suggest a responsible function, record decisions and see which evidence is missing.

**PharmaChange AI** turns a free-text change request into a structured review workspace: two self-trained classifiers suggest a primary reviewer function and relative review urgency; an evidence checklist prompts a human to validate the result; a persistent record captures the original suggestion, reviewer edits, and timestamped activity. The system does not issue regulatory instructions.

## What the customer can do

| Feature | Behavior | Implementation |
| --- | --- | --- |
| Sign up / sign in | Register with email and a unique password or sign in to a persistent account. Google OAuth is optional; guest sessions allow a fresh walkthrough. | NextAuth credentials/Google OAuth, salted scrypt password hashes, signed JWT sessions, first-use provisioning in FastAPI |
| Customer dashboard | Total, ongoing, evidence-ready and urgent-review changes; recent cases. | Next.js responsive dashboard with FastAPI data |
| Change intake | Enter a title, affected product, fictional market and detailed description; select a sample to try the product. | Validated JSON API and PostgreSQL records |
| AI function routing | Classify into Manufacturing, QC, Regulatory Affairs, Supply Chain, Quality Systems; abstain on low confidence. | Locally trained TF-IDF + logistic regression |
| AI urgency suggestion | Classify review urgency as Routine, Elevated, or Urgent review; low confidence requires manual review. | Separate locally trained text classifier |
| Evidence readiness | Track a function-specific evidence checklist and reviewer comments. Evidence-ready status requires checked items and a human-selected function. | Persistent checklist, API validation, review status transition |
| Audit history | Change creation, reviewer decisions and demo billing are recorded with timestamps. | Postgres audit_events; application-level history, not tamper-proof regulated audit |
| AI evaluation | View class labels, held-out synthetic metrics and confusion matrices. | Training report exposed through authenticated API |
| Subscription | Simulate a SaaS plan upgrade with a persistent invoice ledger. | Integer paise, currency, unique reference and simulated status in Postgres. No actual gateway or card storage. |
| Tenant data isolation | A customer cannot retrieve or review another workspace's cases. | Server-derived subject, workspace-scoped DB queries; tested |
| Organization workspaces (release candidate 0.2) | Persistent account owners can create a separate fictional organization, switch between personal and organization records, and retain admin membership. Guest organization access is denied. | Membership-scoped authorization on every request; organization data and prediction cache separately scoped; no implicit transfer. Member invitations, role management and versioned additive migrations are on the 0.2 candidate; integrated release validation remains pending. |
| Team access (release candidate 0.2) | Admin assigns one of five roles via a 24-hour, single-use account-bound token, changes or revokes access. | Token hash only, atomic acceptance, signed account subject, role rechecked server-side, audit before/after. No email delivery or email ownership verification. |
| Cache | Same workspace and normalized text/model version can reuse prediction briefly; no persistent raw-text cache. | Redis TTL cache, fallback to model inference if unavailable |

## Product screenshots

These are captured from a working local browser demo using fictional data.

![Customer dashboard](docs/screenshots/dashboard.png)

![Change review](docs/screenshots/assessment.png)

More: [login](docs/screenshots/login.png) · [model evaluation](docs/screenshots/model.png).

## Demo flow

1. Open the [public demo](https://pharmachange-ai.onrender.com) or start Compose. Choose **Continue as guest** for a fresh isolated public workspace, or **Sign up** with a fictional email and unique demonstration password, then **Sign in** to return to the same saved account.
2. Open **New assessment** and choose **Use fictional example**.
3. Submit the change; inspect the function, urgency, model score and suggested checklist.
4. Select the actual review function, check evidence items and record a reviewer note.
5. Save the decision. "Evidence ready" is a workspace workflow status, not a regulatory approval.
6. Open **Audit trail** to see the actions. Open **AI model** to inspect the evaluation.
7. Open **Billing** and simulate a plan upgrade; the invoice is recorded once and no money is charged.

## Architecture

```mermaid
flowchart LR
    Browser --> Next[Next.js dashboard and secure proxy]
    Next <-->|OAuth sign-in| Google[Google]
    Next -->|short-lived HMAC identity| API[Python FastAPI]
    API --> Postgres[(PostgreSQL)]
    API --> Redis[(Redis cache)]
    API --> ML[Local trained ML models]
    Synth[Synthetic scenario templates] -->|train locally| ML
```

| Layer | Stack | Role |
| --- | --- | --- |
| UI + backend-for-frontend | Next.js 16, React 19, TypeScript | UI, Google authentication and server proxy |
| Service | Python 3.12, FastAPI, Pydantic | Validation, classification, scoped APIs and review logic |
| Persistence | PostgreSQL 17, SQLAlchemy, psycopg | Customers, cases, audit, demo payments |
| Cache | Redis 7 | 15-minute prediction cache, optional for resilience |
| ML | scikit-learn, TF-IDF, logistic regression, joblib | Two locally trained, reproducible models; no AI API |
| DevOps | Docker, Compose, GitHub Actions, GHCR | Build, health checks, regression tests, manual release and deployment |

Full design and security notes: [docs/architecture.md](docs/architecture.md).

## Run locally (recommended)

**Prerequisites:** Docker Engine/Desktop with Docker Compose v2, Python 3 (only for generating configuration), and Git.

```bash
git clone https://github.com/Deepak-cell311/Pharmachange-ai.git
cd Pharmachange-ai
python scripts/init-env.py
docker compose up --build -d --wait
docker compose ps
```

Visit **http://localhost:3000**. The generated `.env` enables a local shared demo account and creates random credentials. The frontend listens on localhost; PostgreSQL, Redis and FastAPI remain on the Compose private network. Never expose demo mode publicly. To stop:

```bash
docker compose down
# Optional destructive reset of fictional data only:
# docker compose down -v
```

### Windows PowerShell quickstart

Install Git, Python 3.12, and Docker Desktop with the WSL 2 Linux-container backend. Start Docker Desktop and wait until the engine is ready. From PowerShell:

```powershell
git --version
py -3.12 --version
docker version
docker compose version
git clone https://github.com/Deepak-cell311/Pharmachange-ai.git
Set-Location Pharmachange-ai
py -3.12 scripts/init-env.py
docker compose up --build -d --wait
docker compose ps
Invoke-RestMethod http://localhost:3000/api/health
Start-Process http://localhost:3000
```

If already cloned, use your existing folder instead. If `.env` exists, skip initialization; it preserves the credentials. Do not print or commit `.env`. Health should report database and cache true and a model version; release 0.2 candidate also reports schema_version 3. Register a fictional user with a unique password and log in again to verify persistence; the local demo button uses a shared account, not isolated hosted guests. On the 0.2 candidate only, create an organization, register a second fictional user, copy their account reference from **Join an organization**, issue an invitation as the admin and accept it as the second user. Check role restrictions and revocation. No emails are sent.

### WSL (Ubuntu) quickstart

Enable Docker Desktop's WSL integration for your distribution, start it, then open Ubuntu. Use Linux home storage (not a Windows-mounted directory) for faster development.

```bash
sudo apt update
sudo apt install -y git python3
docker version
docker compose version
git clone https://github.com/Deepak-cell311/Pharmachange-ai.git
cd Pharmachange-ai
python3 scripts/init-env.py
docker compose up --build -d --wait
docker compose ps
curl -fsS http://localhost:3000/api/health
```

Open http://localhost:3000 in your Windows browser. PostgreSQL and Redis are configured by Compose; no extra host installation, port exposure or hosted account is required.

### Local checks and troubleshooting

```bash
docker compose logs --tail=100 backend frontend
docker compose exec postgres pg_isready -U pharma -d pharmachange
docker compose exec redis redis-cli ping
docker compose down
```

- Docker daemon unavailable: start Docker Desktop; confirm Linux containers and WSL integration. Run `docker version` again.
- Port 3000 already in use: stop the conflicting app or deliberately adjust the port mapping and matching NEXTAUTH_URL before recreating the frontend.
- Database authentication fails: retain the original generated PostgreSQL password for an existing volume; never regenerate credentials blindly. Inspect logs without sharing secrets.
- A failed health check: inspect backend and postgres logs first; Redis should reply PONG. For a test-only SQLite setup, cache failure is allowed; it is not the supported full-stack profile.
- `docker compose down` keeps data. **Do not** run `docker compose down -v` unless deliberately deleting all local fictional database records. Never run it against a customer or hosted database.

The Compose profile is validated on Linux CI. Windows and WSL instructions are command-checked against the repository; native Windows/WSL execution has not yet been verified.

### Google sign-in and sign-up

Create your own Google OAuth 2.0 web application credentials in Google Cloud Console. Configure an authorized redirect URI exactly matching `http://localhost:3000/api/auth/callback/google`. Add OAuth consent-screen test users as necessary. Put the client ID and client secret into your local `.env` (never Git). Set `DEMO_MODE=false` to disable demo login.

```dotenv
GOOGLE_CLIENT_ID=your-own-client-id
GOOGLE_CLIENT_SECRET=your-own-client-secret
NEXTAUTH_URL=http://localhost:3000
DEMO_MODE=false
```

Recreate the frontend: `docker compose up -d --force-recreate frontend`. For a real host use HTTPS, a canonical `NEXTAUTH_URL` and the matching Google callback URL. Keep the signing and session secrets distinct. OAuth configuration requires your own Google credentials; do not post them or use real customer identities in the portfolio.

### Development without Docker

Docker is the intended product deployment. SQLite is supported solely for local testing/development. A Redis server is optional in SQLite mode; cache failures fall back automatically.

**Terminal 1** (Python):

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r backend/requirements-dev.txt
cd backend
python -m app.ml
export SERVICE_SECRET=$(python -c 'import secrets;print(secrets.token_hex(32))')
echo "Copy this local-only secret into Terminal 2: $SERVICE_SECRET"
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

**Terminal 2** (Node 24):

```bash
cd frontend
npm ci
export NEXTAUTH_URL=http://localhost:3000
export NEXTAUTH_SECRET=$(python -c 'import secrets;print(secrets.token_hex(32))')
export SERVICE_SECRET='<same local secret from Terminal 1>'
export BACKEND_URL=http://127.0.0.1:8000
export DEMO_MODE=true
npm run dev
```

In Windows PowerShell, use `.venv\Scripts\Activate.ps1` and `$env:VARIABLE = "value"` instead of Bash `export`. Do not commit generated environment files.

## How the AI is trained

1. **Data generation:** `backend/app/ml.py` creates fictional change scenarios across five review functions and three urgency classes using seeded, deterministic templates. No patient records, company examples, downloaded proprietary material or AI-generated external inference API.
2. **Split:** Hold out entire change scenario groups and separate urgency phrase templates. The test set contains only the intersections of held-out groups and phrases. Mixed partitions are omitted to avoid overlap.
3. **Feature extraction:** TF-IDF word/bigram and character n-gram features, fitted on training data only.
4. **Training:** A separate multiclass logistic regression for each target (review function and urgency).
5. **Evaluation:** Macro-F1, per-class precision/recall and confusion matrices are saved to `backend/artifacts/metrics.json`; inspect the model evaluation page.
6. **Serialization:** Joblib packages models produced locally by this training routine. Do not load arbitrary third-party model files (pickle serialization can execute code).
7. **Inference:** The trained local models output ranked labels. A conservative score threshold can cause abstention, requiring manual triage; all results require human review.
8. **Feedback:** The human-selected function and reviewer note are stored separately from the model prediction. Future datasets can be created from explicitly approved, de-identified feedback, with independent held-out evaluation. Automatic retraining on customer inputs is intentionally disabled.

Run the training and evaluation independently:

```bash
cd backend
python -m app.ml
cat artifacts/metrics.json
```

**Important:** The metrics describe synthetic held-out templates, not real-world effectiveness. The data is intentionally small and simplified. Probabilities are not calibrated; recommendations are not regulatory classifications. For real use, obtain authorized, representative reviewed examples, predefine evaluation, calibration, performance thresholds, drift monitoring, change control, model versioning, human oversight and independent validation.

**Initial synthetic evaluation:** the generated dataset contains 900 examples, with 540 training rows and 45 doubly-held-out test rows; 315 mixed rows are excluded. Macro F1 is approximately 0.65 for function and 0.52 for urgency. These results demonstrate that the system works but the models are not accurate enough for unsupervised operational decisions. A human review is required.

## API surface

Requests through the frontend proxy use the signed server identity. The backend is private within Compose. OpenAPI docs in local development are available at http://localhost:8000/docs; authenticated endpoints still require valid service identity.

| Method | Route | Purpose |
| --- | --- | --- |
| GET | /health | Readiness, model version, DB and cache status |
| GET | /v1/me | Provision or retrieve customer workspace |
| GET | /v1/team/identity | Copy own persistent account reference |
| GET | /v1/team | Admin-only team list and redacted invitation history |
| POST | /v1/team/invite, /v1/team/accept | Create and accept account-bound invitations |
| POST | /v1/team/member, /v1/team/revoke-invite | Change/revoke membership and revoke pending invitation |
| GET | /v1/changes | List workspace changes |
| POST | /v1/changes | Create and classify a change |
| POST | /v1/changes/{id}/review | Store evidence and human review |
| GET | /v1/audit | List workspace audit events |
| GET | /v1/model | Read synthetic evaluation report |
| GET | /v1/billing | Get demo subscription and invoices |
| POST | /v1/billing/demo-upgrade | Record an idempotent demo upgrade |

Review `backend/app/db.py` for the relational schema. SQLite and Postgres share SQLAlchemy models. Release 0.2 uses a versioned, additive schema runner rather than startup create_all; see [migration and recovery](docs/enterprise/migration-recovery.md).

## Testing

```bash
cd backend
python -m app.ml
python -m pytest -q
cd ../frontend
npm ci
npm run typecheck
npm run build
```

Tests exercise health, invalid/expired identities, workspace isolation, classifier generation, cache path, required evidence, audit entries, input validation, billing idempotency, and low-confidence handling. The automated Python regression suite uses an isolated temporary SQLite database and in-memory Redis test double. The Compose job separately exercises real PostgreSQL and Redis readiness. Google account sign-in requires the owner's OAuth credentials and consent; it cannot be verified with fabricated credentials.

### Integrated browser QA (release candidate 0.2)

Hosted-smoke CI runs a real Chromium browser against a disposable full-stack instance. The five role sessions verify signup, organization ownership, invitation acceptance, authorized UI/API actions, denied cross-tenant requests, sign-out/re-login, demotion and revocation, audit and token redaction. The script refuses public URLs. For a disposable local profile only, install the pinned QA dependency with `python -m pip install playwright==1.62.0`, then `python -m playwright install chromium`; set SMOKE_BASE to the disposable hosted-style profile URL (fresh guest enabled) and run `python scripts/qa-browser-0.2.py`. It creates synthetic test records; do not use it with real customer data or your own hosted app.

## CI/CD

**CI:** `.github/workflows/ci.yml` on pull requests and pushes to main runs training, backend regression tests, frontend type checking/build, and a disposable Compose stack smoke check with PostgreSQL and Redis. A metrics artifact is saved for inspection.

**CD release path:** after passing CI, a maintainer manually starts **Build release images** and supplies a version tag such as `v0.1.0`. It builds both containers and publishes tagged images to GitHub Container Registry using GitHub's scoped workflow token. The job is restricted to main. No cloud credentials are needed; nothing is deployed automatically.

**Deploy to a Docker host** (only on an approved environment; use TLS and disable demo auth if accessible externally):

```bash
python scripts/init-env.py  # first deployment only
export IMAGE_PREFIX=ghcr.io/deepak-cell311/pharmachange-ai
export RELEASE_TAG=v0.1.0
# Authenticate with GHCR if the release images are private.
bash scripts/deploy-release.sh
```

Rollback by choosing the preceding verified release tag and rerunning the deployment script. 0.2 schema revisions are additive and compatible with the previous personal-workspace app; leave new tables intact during application rollback. Review recovery plan and verify backups before schema changes. Never use `docker compose down -v` on live data.

## Database migrations and recovery

Release 0.2 runs three explicit schema revisions under a database transaction lock, validates recognized legacy schema before adopting it, and records applied revisions in `schema_revisions`. Existing personal records are untouched. Startup refuses partial, drifted or unknown schema versions instead of attempting destructive fixes. Check `schema_version` in /api/health; candidate expected value is 3. SQLite tests cover fresh install, upgrades, backup/restore, concurrent migration and drift refusal; CI additionally rehearses a real PostgreSQL dump/restore on disposable synthetic databases. See [operator runbook](docs/enterprise/migration-recovery.md).

## Operational runbook

| Symptom | First check | Response |
| --- | --- | --- |
| Frontend 503 | `docker compose ps`, backend logs; service secret match | Restore backend readiness and verify the service signing configuration. |
| Google sign-in fails | Exact authorized callback URL, client ID, consent config | Correct local OAuth settings; do not share credentials. |
| DB unavailable | PostgreSQL health, storage, connection configuration | Resolve the underlying failure and verify readiness before allowing writes. |
| Redis unavailable | `docker compose exec redis redis-cli ping` | Inference continues uncached; restore the cache and check latency. |
| Model fails to load | Backend build logs and versioned training report | Build a fresh artifact via the local training pipeline; never download untrusted joblib files. |
| Incorrect suggestion | Original prediction and reviewer note | Human corrects the function; log safe feedback and evaluate before retraining. |

## Repository layout

```text
pharmachange-ai/
├── frontend/               Next.js UI, authentication, API proxy
├── backend/
│   ├── app/                FastAPI service, DB schema, training and inference
│   ├── artifacts/          Evaluation report, regenerated model (not committed)
│   └── tests/              Regression test suite
├── docs/                   Architecture and security design
├── scripts/                Local credential generation and release deployment
├── .github/workflows/      CI and manual container release
├── compose.yaml            Local customer-product stack
├── compose.release.yaml    Release image override
└── README.md               Product and engineering guide
```

## Next steps for enterprise pilots

- Verify backup/restore and expand reviewed migration controls; finish release validation of customer organizations, users and roles.
- Build configurable evidence rules with qualified subject-matter experts, version control and reviewer segregation.
- Enable TLS, centralized logs/metrics, alerting, rate limits, immutable audit controls, security scans and secret rotation.
- Train/calibrate models on authorized, representative and de-identified records with independent validation.
- Integrate with a permitted regulatory/quality system via an approved connector, never by copying company information.
- Integrate a real payment gateway only if necessary with its tokenized checkout and verified webhooks; do not store card data.
- Conduct formal security, privacy, quality and regulatory assessments before using it in a regulated workflow.

## Project limitations and status

This repository is a **portfolio prototype**, not an approved commercial pharma system. The checklist templates are illustrative and cannot establish submission readiness, compliance or legal obligations. The live 0.1 app models personal workspaces; release candidate 0.2 adds separate organization workspaces and team access, not yet publicly deployed; the audit history is database-backed but not immutable; invoices are simulated; Redis is on an isolated local network without password/TLS; Email/password accounts work with persistent password hashes, but email ownership verification, account recovery, multi-factor auth and enterprise account management are not yet implemented. Google sign-in needs OAuth setup. Documentation distinguishes locally verified behavior from anything requiring a CI runner, Docker, OAuth credentials or a real deployment. See the [verification log](docs/verification.md).

### Shareable cloud demo hosting

[![Deploy to Render](https://render.com/images/deploy-to-render-button.svg)](https://render.com/deploy?repo=https://github.com/Deepak-cell311/Pharmachange-ai)

See [the free Render + Neon deployment guide](docs/hosting.md). The single-service Docker profile exposes only Next.js publicly, retains PostgreSQL and Redis, and separates guest sessions. No credentials are committed. The original Docker Compose stack remains the reference deployment for local development.

### Account authentication

Email and password registration creates a persistent account in PostgreSQL. Passwords are processed with salted scrypt (N=32768, r=8, p=3) and are never returned or stored in plaintext. NextAuth signs the session and the backend scopes its records to the account's UUID. Redis-backed attempt limits are enforced in the public demo; a guest gets a new isolated workspace on every sign-in. Email ownership is unverified in this beta; use fictional emails and unique demo passwords only. Google OAuth remains opt-in with your own credentials. No password recovery or verified customer identity is claimed.
