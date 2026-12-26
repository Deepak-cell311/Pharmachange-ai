# Architecture and trust boundaries

```mermaid
flowchart LR
    U[Customer browser] -->|HTTPS in production| W[Next.js UI and BFF]
    W <-->|OIDC| G[Google identity provider]
    W -->|Signed 60-second identity; private network| API[FastAPI service]
    API --> DB[(PostgreSQL)]
    API --> R[(Redis TTL cache)]
    API --> M[Local TF-IDF and logistic classifiers]
    T[Synthetic training pipeline] --> M
    H[Human reviewer] --> U
```

The browser never receives the API service signing secret. Requests hit a narrowly
allowed server-side proxy; its signed claim binds them to a stable authenticated
subject. The API derives workspace identity from that claim, not a caller-supplied
workspace ID. Workspace boundaries are checked in all read and review queries.

Redis stores model results under a model-versioned hash of normalized input for
15 minutes. It contains suggestions and template checklist, not input text or
account details. Cache unavailability falls back to local inference and does not
prevent work. PostgreSQL owns durable changes, audit events and invoice history.
The local SQLite mode exists for development/testing only.

## Data relationships

- Workspace 1:N changes, audit events, invoices.
- Change stores the original model result and human-selected review function separately.
- Audit stores timestamp, action and details for the workspace.
- Invoices record simulated integer paise, currency, reference and simulated status.

## Threat model and limitations

Consider forged identities, cross-tenant access, malformed input, XSS, CSRF,
credential leakage and model overconfidence. The browser proxy checks POST origin
and JSON, Auth.js handles OAuth and session cookies, the API verifies HMAC and
expiration and validates inputs, React escapes rendered text, and the database is
not published by Compose. The demo user is shared and must never be exposed on the
internet.

This is a demonstrator, not a validated GxP computer system. It has no immutable
regulated audit trail, e-signature, enterprise SSO, configurable multi-user RBAC,
product-specific validated model, retention controls or live payment processor.
Before a real deployment: independent security review, approvals and segregation
of duties, controlled migrations, backups/restore testing, TLS, rotation of
secrets, monitoring, incident recovery, accessibility testing, validated SOPs,
audits and any applicable legal/quality/regulatory review.
