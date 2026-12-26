# Free public portfolio deployment (Render + Neon)

This optional profile runs the **same Next.js, FastAPI, local ML and Redis** in one Docker web service; local Compose is the reference multi-service architecture. The backend and Redis bind to loopback only. Render supplies HTTPS and a public URL. Neon supplies persistent PostgreSQL, outside the ephemeral Render filesystem. No payment processor or hosted AI inference is used.

## Setup

1. Create a Neon Free project, use the default database or name it pharmachange, and privately copy the connection string from Connect. Include the provider's SSL parameters. Do not paste it in chat, your README, a commit, or a screenshot.
2. In Render, use New → Blueprint, connect the public GitHub repository and select the repository's `render.yaml`. The blueprint selects the **Free** service plan and generates private signing secrets. Do not select a paid plan or add billing details.
3. Render should prompt for `DATABASE_URL`; paste the Neon connection string directly into its secret environment field. The application accepts standard `postgresql://` URLs and normalizes them for psycopg 3.
4. Apply the blueprint. Deployment trains the two local models in its image, builds the Next.js frontend, and starts Redis, FastAPI and Next.js. Render's external URL is provided automatically. Keep Google OAuth disabled unless you configure your own Google OAuth client and HTTPS callback URL.
5. Verify `https://YOUR-SERVICE.onrender.com/api/health` reports database, cache, and model ready, then open the homepage. Sign in through two separate browser sessions (guest mode); both must get isolated workspaces. Use only fictional samples and test assessment, human review, audit history, and the simulated invoice. For a persistent account, choose Sign up, use a fictional email and unique demo password, sign out and sign back in. Email ownership is not verified; real Google OAuth requires separately configured credentials. A cold free instance may take time to wake.

**Demo only:** each guest sign-in gets a random workspace ID, and each guest may create up to ten assessments. Do not enter confidential/patient/company data. The hosted demo has no regulated authentication, retention, residency/compliance validation, or real payment processing. It is not suitable for production regulated workloads.

**Costs and availability:** Render Free has cold starts and usage limits. Neon Free has compute, storage and transfer limits. Redis is a small volatile local cache; its contents disappear on restart by design. No paid feature is required. Avoid adding a payment method or upgrading without confirmation. Provider quotas and eligibility may change. See the providers' official pricing docs.

## Rollback and troubleshooting

- Review Render Deploy Logs for image build/start errors. The health route returns 503 if PostgreSQL, model, or Redis is not ready.
- Verify Neon URL, SSL requirements, and database connectivity in the provider dashboards, never logs or chat.
- Roll back to an earlier successful Render deployment or revert the GitHub commit; never delete the database as part of a routine rollback.
- Set up a retention/cleanup strategy and rate limiting before widening access beyond a small portfolio audience.
