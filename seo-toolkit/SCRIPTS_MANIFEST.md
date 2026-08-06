# SEO Toolkit — Scripts Manifest

The `seo-toolkit/` directory currently contains **65 JS files**. The
table below categorizes each script by purpose and production-safety
status, so it's obvious which ones are safe to wire into a production
cron and which are still dev-only or one-off utilities.

**Status legend**

- ✅ **prod-safe** — deterministic, idempotent, covered by tests under
  `seo-toolkit/tests/`. Safe to schedule with `systemd-schedule.js` or
  cron.
- ⚠️ **dev-only** — writes to disk, hits external services, or is a
  one-off generator. Do not schedule in production without reading the
  source.
- 📋 **library** — imported by other scripts; never run directly.
- ❓ **unknown** — needs classification; see "Open questions" at the end.

## Category index

| Category | Count | Typical use |
|---|---:|---|
| Audits & reports | ~10 | One-shot validators / reports |
| Article / content factories | ~10 | Generate and publish articles |
| Programmatic SEO | ~8 | Generate landing pages at scale |
| Operational jobs | ~8 | Sitemaps, sync, image governance |
| Tenant/profile data | ~6 | Per-tenant config |
| Schedulers & log analysis | ~4 | Run on cron or after deploys |
| Helpers / library code | ~6 | Imported by other scripts |
| Tests | ~9 | Already in `seo-toolkit/tests/` |

## Scripts by category

### Audits & reports (run on demand; mostly safe)

| Script | Status | Purpose |
|---|:-:|---|
| `validate-seo.js` | ✅ | Static SEO validator for the live site |
| `live-seo-audit.js` | ✅ | Same as above, full-page scan |
| `audit-pagespeed.js` | ⚠️ | Calls PageSpeed Insights API — rate-limited |
| `geo-audit.js` | ✅ | Geo / locale signal audit |
| `aeo-audit.js` | ✅ | AEO (answer-engine optimization) audit |
| `aeo-artifacts.js` | 📋 | Shared AEO artifact helpers |
| `geo-signals.js` | 📋 | Shared geo-signal helpers |
| `smoke-seo.js` | ✅ | Quick smoke check on a few URLs |
| `preflight.js` | ⚠️ | Pre-deploy guard, may write logs |
| `print-image-scorecard.js` | ✅ | Print-only report |

### Article / content factories (heavy)

| Script | Status | Purpose |
|---|:-:|---|
| `auto-generate-articles.js` | ⚠️ | Generates draft articles, writes to disk |
| `auto-publish-article-backlog.js` | ⚠️ | Auto-publishes from the backlog queue |
| `article-backlog-factory.js` | ⚠️ | Creates backlog entries |
| `article-backlog-ops.js` | 📋 | Backlog helpers |
| `article-image-governance.js` | ⚠️ | Repairs missing/mismatched article images |
| `schedule-article-backlog-rollout.js` | ⚠️ | Wraps rollout in a time-window |
| `publish-article-backlog-batch.js` | ⚠️ | Batched publisher |
| `automated-article-factory.js` | 📋 | Generic factory entry point |
| `automated-article-factory.{generic,ecomom,thanu}.js` | ⚠️ | Tenant-specific factory profiles |
| `maintenance-ledger.js` | 📋 | Records what each run changed |

### Programmatic SEO (pSEO) — landing page generators

| Script | Status | Purpose |
|---|:-:|---|
| `programmatic-seo.js` | ✅ | Validator / runner |
| `programmatic-seo.{generic,ecomom,thanu}.js` | ⚠️ | Tenant-specific pSEO profiles |
| `pseo-config.js` | 📋 | Common config loader |
| `pseo-config.{generic,ecomom,thanu}.js` | 📋 | Tenant-specific config |
| `pseo-governance.js` | ✅ | Rule enforcer (no [config]-shaped URLs, etc.) |
| `pseo-ops.js` | ⚠️ | Page ops: create/update/publish |
| `growth-loop.js` | ❓ | Untouched — needs classification |
| `seo-growth-loop.js` | ❓ | Untouched — needs classification |

### Operational jobs (cron candidates)

| Script | Status | Purpose |
|---|:-:|---|
| `ping-sitemaps.js` | ✅ | Pings search engines with sitemap URLs |
| `sync-search-console.js` | ⚠️ | Pulls GSC data via OAuth (needs token) |
| `sync-article-images.js` | ⚠️ | Reconciles article image refs |
| `sync-host-blog.js` | ⚠️ | Pulls blog content from source-of-truth |
| `google-search-console.js` | ⚠️ | OAuth helper for GSC integration |
| `import-nginx-seo-log.js` | ✅ | Ingest nginx access logs for SEO analysis |
| `verify-{portability,vitals-ingestion}.js` | ✅ | Smoke checks on toolkit portability |
| `static-site.js` | ✅ | Build static snapshot for crawlers |

### Tenant / profile data

| Script | Status | Purpose |
|---|:-:|---|
| `env.js` | 📋 | Loads tenant env vars |
| `tenant-config.js` | 📋 | Resolves tenant configs |
| `profile-data.js` | 📋 | Loads per-tenant profile |
| `profile-data.{generic,ecomom,thanu}.js` | 📋 | Tenant-specific profiles |
| `migrate.js` | ⚠️ | One-off data migration (not for cron) |
| `toolkit-paths.js` | 📋 | Resolves repo-relative paths |

### Schedulers & deploy helpers

| Script | Status | Purpose |
|---|:-:|---|
| `systemd-schedule.js` | ⚠️ | Generates systemd units; dry-run by default |
| `systemd-unit-renderer.js` | 📋 | Renders unit files from templates |
| `render-systemd-units.js` | ⚠️ | Writes `.service` / `.timer` files |
| `run-seo-maintenance.js` | ⚠️ | Top-level driver; runs the full toolkit |

### Helpers / library code (never run directly)

| Script | Status | Purpose |
|---|:-:|---|
| `logger.js` | 📋 | Shared logger |
| `security.js` | 📋 | URL/path sanitation |
| `starter-site.js` | 📋 | Seeds a starter site profile |

## Open questions

1. `growth-loop.js` and `seo-growth-loop.js` — listed but not yet
   classified. Recommend reading their docstrings and adding them
   here.
2. `migrate.js` is one-off; consider moving under
   `seo-toolkit/archive/migrations/` and renaming to make the status
   obvious at a glance.
3. Anything tagged ⚠️ should have a config-driven env guard
   (`NODE_ENV=production` → refuse to run) before being scheduled.

## How to extend

- New script lands in the right category above and inherits the same
  status rules.
- Tests live in `seo-toolkit/tests/<script>.test.js`; CI runs them
  via the npm `test` script.
- Production cron schedule is generated from this table, not from the
  filesystem listing, so a typo can't silently schedule a dev script.
