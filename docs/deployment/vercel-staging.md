# Vercel staging: same-origin manual-entry API proxy

The Frontend calls `/api/*`. Vercel rewrites API requests to `frontend/api/index.js`,
which imports server-only code from `frontend/server/api-proxy.js`.
The gateway secret is never imported by the React application.

## Required access protection (before use)

1. Create/configure the Vercel project without adding the gateway secret first.
2. Security → Deployment Protection → Vercel Authentication → **All Deployments**.
   Protect preview, production, generated URLs, custom domains and `/api/*`.
   Do not add public exceptions or share protection bypass URLs/tokens.
3. Confirm an incognito visitor without project access cannot retrieve the SPA
   or call `/api/sessions`. Protection is a Vercel project setting, NOT enabled by
   `vercel.json` or by the proxy code. A public proxy would expose the gated API.
4. Only then add server variables and deploy the approved revision. If the
   dashboard cannot enable this protection on the existing plan, stop; do not
   upgrade or expose an unprotected proxy.

Vercel announcement (September 2026):
https://vercel.com/changelog/protect-production-deployments-for-free-on-every-plan

## Project configuration

| Setting | Value |
| --- | --- |
| Repository branch | `deploy/staging-readiness`, approved commit only |
| Root Directory | `frontend` |
| Framework Preset | Vite |
| Node.js | 22.x |
| Install Command | `npm ci` |
| Build Command | `npm run build` |
| Output Directory | `dist` |
| Config File | `frontend/vercel.json` (relative to repository) |

Keep the project separate from any real-user production project. No merge to
`main` is required to test an approved Preview deployment.

## Environment variables

Set these for each deployment environment being used (Preview and/or Production):

| Variable | Value |
| --- | --- |
| `BACKEND_API_ORIGIN` | `https://nutriplan-backend-staging.up.railway.app` |
| `STAGING_ACCESS_TOKEN` | Exact existing Railway gateway secret; server-only, sensitive |
| `VITE_API_URL` | Remove old HTTPS value; omit or set `/api` |

Do not add database credentials, `VITE_*TOKEN`, `VITE_*SECRET`, or actual secrets
to Git. Re-deploy after changing variables. The proxy validates HTTPS origin
without credentials, path, query or fragment, and a 43–256 character URL-safe token.
It fails closed with 503 on missing/invalid config. Backend variables and MySQL
permissions do not change. Keep Railway's staging gate enabled.

## Limits and local use

- Explicit route/method allow-list for manual meals, household/session/profile,
  consent, catalog, assessments and menu planning. `/dev`, docs, `/meals/analyze`
  and unknown routes are denied; no AI upload through this proxy.
- JSON request bodies only, maximum 64 KiB (including chunked requests).
- Maximum upstream response 2 MiB; whole request deadline 15 seconds;
  Vercel Function maxDuration 20 seconds. No retries or upstream redirects.
- Only bearer authorization and JSON content headers are forwarded, plus the
  server gateway token. Cookies, client gateway headers, forwarded IP headers,
  and upstream Set-Cookie/Location are not forwarded. Responses are no-store.
- Cross-origin browser calls are rejected. This is not a replacement for Vercel
  Deployment Protection, tester identity or Backend session ownership checks.
- `npm run dev` still uses Vite's LOCAL proxy to `DEV_API_TARGET` (default
  `http://127.0.0.1:8000`). It does not use the Vercel handler or attach the gateway
  secret. Do not point this local-only proxy at gated staging expecting auth.
- Vite preview serves the compiled SPA only; it does not emulate Vercel Functions.

## Acceptance on the actual protected deployment (not yet executed)

- Unauthenticated/unauthorized visitor: both SPA and `/api/sessions` are denied
  by Vercel Authentication, not served successfully.
- Authorized tester: create session/household, add a synthetic member, obtain
  consent, search catalog, manually create/assess a meal; confirm/reload history.
- DevTools: requests are same-origin `/api/*`; session bearer is present when
  required, but the staging gateway token is absent from requests and responses.
- `/api/dev/reset`, `/api/meals/analyze`, wrong methods and oversized JSON fail.
- Missing/incorrect server secret does not fabricate success; upstream 403 stays 403.
- Direct Railway business API without the gateway secret stays 403; health GET
  remains available. Never use health/personal data from real people for testing.
- Deep-link SPA reload works and API responses are not rewritten to index.html.

Local unit tests use isolated fetch fixtures, not a live Railway/MySQL connection.
Local browser tests cover SPA navigation, same-origin API URL and network failure;
they do not certify Vercel routing, platform protection or Railway integration.

## Local verification — 2026-12-04, uncommitted working tree

Environment: Windows, Node 20.20.2, npm 10.8.2. Node 22/Linux CI has not been run
for these changes. Build/browser/test processes required execution outside the
restricted sandbox after `spawn EPERM` failures; no cloud/database was contacted.

| Check | Actual result |
| --- | --- |
| `npm test` | PASS, 17 tests (4 API client + 13 proxy/security) |
| `npm run build` | PASS |
| `npm run test:e2e` | PASS, 3 Chromium tests, 14.1 seconds |
| Build with isolated server env sentinels; inspect compiled client assets | PASS: token, upstream sentinel and gateway header absent |
| Build with cross-origin `VITE_API_URL` | PASS negative test: rejected |
| Build with fake `VITE_STAGING_ACCESS_TOKEN` | PASS negative test: rejected |
| Editor diagnostics for proxy/entry/config/security tests | No errors |
| Vercel deployment routing, protection and Railway business flow | NOT_RUN |

Ready for review and subsequent approved CI/Preview deployment; not accepted for
public/unprotected use. There is no newly committed or pushed SHA for this change.
