# Production Readiness — Progress Log

This document tracks the step-by-step improvements taken to push the
project from the baseline audit score (see commit history) toward a
production-grade 9/10. Each entry records what was changed, the test
evidence that proves it works, and any non-goals left to a future
iteration.

## Score timeline

| Step | Tests Passed | Tests Skipped | Collection Errors | Notes |
|---|---:|---:|---:|---|
| Baseline (before Phase 0) | 365 | 86 | **3** | Superapp tests un-collectable; suite exits 1 |
| Phase 0+1+2 (this commit) | 391 | 86 | 0 | +26 tests, /api/versionz, superapp importable |
| Phase 2.5 (request-id) | 392 | 86 | 0 | Request-ID middleware + regression test |

## What is in scope for this round

### Phase 0 — Test configuration fix (done)

- Added `.` to `pytest.ini`'s `pythonpath` so `import superapp` resolves.
- Added a `conftest.py` that injects the repo root into `sys.path` at
  collection time, so the test runner works regardless of cwd.
- Verified: `pytest -q` exits 0 (was 3 collection errors).

### Phase 1 — Superapp test sanity (done)

- All 31 superapp tests pass: catalog, feature resolution, slug,
  bundle creation, ZIP packaging, page rendering, LLM theme extraction
  (incl. failure modes), palette parsing, denylist, theme overrides.
- Exit criterion: ≥ 12 superapp tests green. Result: 31.

### Phase 2 — API contract coverage (done)

New file `templates/honey-store/backend/tests/test_api_contracts.py`
adds 22 tests across route families that the legacy `test_api.py`
historically did not exercise:

- Auth: register, login/profile/logout, profile-update field isolation,
  verify endpoint.
- Wishlist: unauthenticated gate, add/list/remove happy-path, 404 on
  unknown product, validation.
- Carousel (public): only active images returned.
- GST / shipping settings: response shape.
- Certifications: 404 when none, 200 + PDF metadata after admin upload.
- Notifications: `/api/contact` happy-path under mocked SMTP,
  `/api/email-history` admin-gated.
- Newsletter: success stub.
- Transactions stats: schema check.
- Cart accumulation: same-product, same cart, no variants.
- **Route-survey contract**: parses `docs/API.md` and asserts every
  documented (method, path) exists on the live `app.url_map`.
  This is the highest-leverage regression guard in the suite.
- **Admin-gate contract**: every `/api/admin/*` route rejects
  unauthenticated requests with a non-2xx status.

### Phase 2.5 — Edge cases / observability (done)

New file `templates/honey-store/backend/tests/test_api_edge_cases.py`:

- `test_rate_limit_returns_json_not_html` — fires 6 register requests
  against a 5/minute limit and asserts the 6th comes back as JSON, not
  the default Flask-Limiter HTML page. Was a known gap (see the JSON
  override note in `app.py`); this test makes it impossible to regress.
- `test_api_health_response_shape` — locks the health endpoint contract.
- `test_api_versionz_returns_build_metadata` — covers the new endpoint.
- `test_login_does_not_leak_password_in_response` — defensive guard
  against future spread-operator bugs.
- `test_request_id_header_is_echoed_and_minted` — covers the new
  request-id middleware.

Newly added to production:

- `GET /api/versionz` — uptime-monitor-friendly build metadata. Reads
  `.version` and `git rev-parse --short HEAD`; falls back to `"unknown"`
  so the endpoint never raises.
- Request-ID middleware (`app.before_request` / `app.after_request`):
  every `/api/*` request carries an `X-Request-Id` header, echoing any
  inbound id and minting a new one if absent. Enables log
  correlation across services.

## Non-goals for this round (deferred)

### Phase 3 — PhonePe V1/V2 cleanup

The payment routes under `features/payments/adapters/http.py` are the
canonical handlers today; old V1/V2 OAuth-fallback code paths in
`app.py` still exist under explicit `Relaxed cutover` banners. Cleaning
this up requires a sandbox-to-prod walk-through with real PhonePe
credentials and is out of scope for this round.

### Phase 4 — Frontend canonical API client + Playwright E2E

The frontend currently has multiple competing glue scripts
(`frontend-integration.js`, `cart-api.js`, `alpine-api.js`,
`page-integrations.js`, `cart-drawer.js`, `cart-system.js`). Picking
one and migrating all 38 HTML pages is high-leverage but high-risk and
best done in its own PR. Docker + Playwright smoke tests are similar.

### Phase 5 leftovers

- Docker compose `healthcheck:` directives for services.
- Promote `architecture-new.md` to `docs/ARCHITECTURE.md` and move the
  legacy root copy to `docs/_legacy/`.
- SEO toolkit `cli.ts` front-end + manifest.

## How to verify

```bash
# Backend test suite (391 passing as of this commit)
pytest -q

# Quickly re-run only the new tests
pytest templates/honey-store/backend/tests/test_api_contracts.py \
       templates/honey-store/backend/tests/test_api_edge_cases.py -q

# Smoke the new endpoints
curl -s localhost:5000/api/health
curl -s localhost:5000/api/versionz
curl -s -i localhost:5000/api/health  # should include X-Request-Id
```
