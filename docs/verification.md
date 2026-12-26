# Verification log: December 26, 2026

- Backend: offline training completed; eight independent pytest regression tests passed.
- Frontend: TypeScript type-check and optimized Next.js production build passed.
- Local full-stack HTTP integration: demo sign-in, authenticated proxy, create case, review, audit and simulated billing succeeded; unauthenticated and foreign-origin requests rejected.
- Browser integration: actual Chromium session verified the local demo sign-in, case creation, model result, human evidence review, audit, simulated invoice and model evaluation screen. Screenshots are captured from this fictional-data run.
- Database for local tests: SQLite; cache mocked for cache-match test, optional cache fallback tested by local server without Redis.
- Not yet verified: Docker Compose on a machine with Docker, connected PostgreSQL and Redis runtime, GitHub Actions, real Google OAuth sign-in, production deployment. CI includes a Compose smoke test to verify DB/cache readiness.
- The held-out synthetic evaluation is not production evidence. The current classifiers have material accuracy limitations. No automated regulatory determination is permitted.

See the README and training report for reproducibility and limitations.

## Hosting profile update

- Initial main CI succeeded on December 26: all three original jobs, including the real Docker Compose smoke, PostgreSQL and Redis.
- Nine backend tests passed after adding guest quotas/isolation; frontend typecheck and production build passed.
- Local HTTP test used two independent public-demo credential sessions. The first created an assessment; the second could neither list nor review it.
- New hosted image smoke job checks actual PostgreSQL, local Redis, health, and guest workspace separation on GitHub Actions. Cloud-provider deployment remains unverified until the actual Render service is healthy.
