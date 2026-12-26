# Verification log: December 26, 2026

- Backend: offline training completed; eight independent pytest regression tests passed.
- Frontend: TypeScript type-check and optimized Next.js production build passed.
- Local full-stack HTTP integration: demo sign-in, authenticated proxy, create case, review, audit and simulated billing succeeded; unauthenticated and foreign-origin requests rejected.
- Browser integration: actual Chromium session verified the local demo sign-in, case creation, model result, human evidence review, audit, simulated invoice and model evaluation screen. Screenshots are captured from this fictional-data run.
- Database for local tests: SQLite; cache mocked for cache-match test, optional cache fallback tested by local server without Redis.
- At this initial local checkpoint Docker, PostgreSQL, Redis, GitHub Actions and live deployment were not yet verified. See the subsequent verified results below.
- The held-out synthetic evaluation is not production evidence. The current classifiers have material accuracy limitations. No automated regulatory determination is permitted.

See the README and training report for reproducibility and limitations.

## Hosting profile update

- Initial main CI succeeded on December 26: all three original jobs, including the real Docker Compose smoke, PostgreSQL and Redis.
- Nine backend tests passed after adding guest quotas/isolation; frontend typecheck and production build passed.
- Local HTTP test used two independent public-demo credential sessions. The first created an assessment; the second could neither list nor review it.
- New hosted image smoke job checks actual PostgreSQL, local Redis, health, and guest workspace separation on GitHub Actions. The first hosted image workflow failed on a transient startup connection reset, corrected in the next commit.

## Verified live deployment

- [Corrected CI](https://github.com/Deepak-cell311/Pharmachange-ai/actions/runs/51974770564) on commit 32cd3a8 passed Python, frontend, Compose smoke and hosted-image smoke within 512 MB.
- Separately, [live Render demo](https://pharmachange-ai.onrender.com) returned healthy PostgreSQL, Redis and local model status. HTTPS smoke exercised independent guest isolation, fictional assessments, evidence review, audit history, model metrics and simulated invoices.
- Real Google OAuth, real payments, qualified regulated production and actual customer data are outside verified scope.

## Account feature checkpoint

- Ten backend tests passed locally, including account creation, salted password storage, login, duplicate rejection and service-only authorization. Frontend typecheck and production build passed. Local HTTP sessions demonstrated sign-up, account login after a separate browser session, persisted assessment and isolation from guest. Hosted smoke now also tests registered account flows; verify CI and actual deployment before marking this release live.
