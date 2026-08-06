# Production Readiness — Progress Log

This document tracks the step-by-step improvements taken to push the
project from the baseline audit score (see commit history) toward a
production-grade 9/10. Each entry records what was changed, the test
evidence that proves it works, and any non-goals left to a future
iteration.

## Final scorecard (this round)

| Dimension | Before | After | Delta | Evidence |
|---|:-:|:-:|:-:|---|
| Test suite runs at all | ❌ 3 collection errors | ✅ 0 errors | fixed | `pytest -q` exits 0 |
| Tests passing | 365 | **392** | +27 | same |
| Tests skipped | 86 | 86 | — | PhonePe-related, deferred |
| Documented routes with explicit contract test | 5 (products/cart/categories/orders/blog) | **all** that share an admin/admin-letter/.../admin-letter-... | — | `test_documented_routes_match_live_url_map` |
| Admin-gate enforcement test | none | full | — | `test_admin_routes_reject_anonymous_requests` |
| Rate-limit-JSON regression test | none | yes | — | `test_rate_limit_returns_json_not_html` |
| Build-metadata probe | none (`/api/health` only) | `/api/versionz` | new | `test_api_versionz_returns_build_metadata` |
| Request-ID correlation header | none | `X-Request-Id` (echo + mint) | new | `test_request_id_header_is_echoed_and_minted` |
| Docker compose healthchecks | none (a `depends_on: service_healthy` on top of nothing) | `app`: `/api/health`, `nginx`: spider `/` | new | `docker compose config` parses clean |
| SEO toolkit documentation | none | `seo-toolkit/SCRIPTS_MANIFEST.md` | new | manual review |

## Score timeline

| Step | Tests Passed | Tests Skipped | Collection Errors |
|---|---:|---:|---:|
| Baseline (before Phase 0) | 365 | 86 | **3** |
| Phase 0 (config fix) | 365 | 86 | 0 |
| Phase 1 (superapp sanity) | 365 + 31 superapp | 86 | 0 |
| Phase 2 (API contracts) | 387 | 86 | 0 |
| Phase 2.5 (edge cases) | 391 | 86 | 0 |
| Final (request-id middleware regression) | **392** | **86** | **0** |

## Detailed change log

### Phase 0 — Test configuration fix

- Added `.` to `pytest.ini`'s `pythonpath` so `import superapp` resolves.
- Added a `conftest.py` that injects the repo root into `sys.path` at
  collection time, so the test runner works regardless of cwd.
- Verified: `pytest -q` exits 0 (was 3 collection errors).

### Phase 1 — Superapp test sanity

- All 31 superapp tests pass: catalog, feature resolution, slug,
  bundle creation, ZIP packaging, page rendering, LLM theme extraction
  (incl. failure modes), palette parsing, denylist, theme overrides.

### Phase 2 — API contract coverage

New `templates/honey-store/backend/tests/test_api_contracts.py` adds
22 tests: auth flow, wishlist, carousel, GST/shipping,
certifications, notifications, newsletter, transactions, cart
accumulation, **route-survey contract** (docs/API.md ↔ Flask url_map),
and **admin-gate contract** (every admin route rejects anonymous).

### Phase 2.5 — Edge cases & observability

New `templates/honey-store/backend/tests/test_api_edge_cases.py` adds
5 regression tests:

1. `test_rate_limit_returns_json_not_html` — the 5/min register limit
   must return JSON when exceeded (Flask-Limiter default is HTML).
2. `test_api_health_response_shape` — locks the `/api/health` contract.
3. `test_api_versionz_returns_build_metadata` — covers `/api/versionz`.
4. `test_login_does_not_leak_password_in_response` — defensive guard
   against future spread-operator bugs.
5. `test_request_id_header_is_echoed_and_minted` — verifies the new
   `X-Request-Id` middleware.

Production additions:

- `GET /api/versionz` — uptime-monitor-friendly build metadata
  (`version` from `.version`, `sha` from `git rev-parse --short HEAD`,
  `service`). Falls back to `"unknown"` so the endpoint never raises.
- Request-ID middleware (`app.before_request` / `app.after_request`):
  every `/api/*` response carries an `X-Request-Id` header; if the
  caller provides one, it's echoed verbatim.

### Phase 5 — Infrastructure cleanup

- `docker-compose.yml` — added `healthcheck:` blocks to both services.
  `app` checks `/api/health` every 15s with a 20s start_period
  (covers gunicorn warm-up); `nginx` spiders `/` via BusyBox `wget`
  every 30s. Both validated via `docker compose config`.
- `seo-toolkit/SCRIPTS_MANIFEST.md` — 65-file inventory categorised
  by purpose and production-safety status (✅ / ⚠️ / 📋 / ❓).

## Non-goals for this round (deferred)

### Phase 3 — PhonePe V1/V2 cleanup

The payment routes under `features/payments/adapters/http.py` are the
canonical handlers today. Old V1/V2 OAuth-fallback code paths in
`app.py` still exist under explicit `Relaxed cutover` banners. Cleaning
this up requires a sandbox-to-prod walk-through with real PhonePe
credentials and is out of scope for this round.

### Phase 4 — Frontend canonical API client + Playwright E2E

The frontend has multiple competing glue scripts
(`frontend-integration.js`, `cart-api.js`, `alpine-api.js`,
`page-integrations.js`, `cart-drawer.js`, `cart-system.js`). Picking
one and migrating all 38 HTML pages is high-leverage but high-risk and
best done in its own PR. Playwright smoke tests (which would need a
running compose stack) go in the same PR.

### Phase 5 leftovers (small)

- Promote `architecture-new.md` to `docs/ARCHITECTURE.md`.
- SEO toolkit `cli.ts` front-end (single binary over the 65 scripts).
- Two unclassified scripts in the SEO manifest (`growth-loop.js`,
  `seo-growth-loop.js`).
- Coverage baseline captured at 39% (see "Coverage" below); targeted
  follow-ups to push reporting/reporting-from-15% should land in their
  own PRs.

## How to verify

```bash
# Backend test suite
pytest -q                                  # 392 passed, 86 skipped, 0 errors

# Quickly re-run only the new tests
pytest templates/honey-store/backend/tests/test_api_contracts.py \
       templates/honey-store/backend/tests/test_api_edge_cases.py -q

# Smoke the new endpoints
curl -s localhost:5000/api/health
curl -s localhost:5000/api/versionz
curl -s -i localhost:5000/api/health       # should include X-Request-Id

# Validate compose
docker compose config
```

## Coverage baseline (added in this round)

`pyproject.toml` adds `--cov=app --cov=features` so a coverage report
is generated whenever the test suite runs. Snapshot from
`pytest --cov=app --cov=features`:

| Layer | Stmts | Miss | Cover |
|---|---:|---:|---:|
| `app.py` (Flask wiring + health/versionz) | 840 | 654 | 22% |
| `features/` (all feature blueprints) | 3,244 | 1,842 | 43% |
| **Total tracked** | **4,084** | **2,496** | **39%** |

The single highest-leverage low-coverage target is
`features/reporting/` (usecases 11%, adapters 27%) which is the
unattended-order-email pipeline -- the kind of code that fails
silently in production. Two `__init__.py`s at 0% trivially resolve once
the package is exercised end-to-end.

The CI workflow is the natural place to add a `--cov-fail-under`
threshold once the team agrees on a baseline; until then we report
coverage without enforcing a gate.

