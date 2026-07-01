# Milestone 0 — Production Baseline

Captured on 2026-07-01 from the production host without changing services,
files, configuration, or data.

## Change freeze

Until Milestone 0 passes, only evidence-gathering changes under
`docs/stability/` and read-only tooling under `scripts/stability/` are allowed.
Do not deploy this branch or modify `/var/www/ecomom.in`,
`/var/www/html/honey`, Nginx, systemd, the database, uploads, payments, or
email.

## Verified topology

| Concern | Live source |
| --- | --- |
| Public host | `https://ecomom.in` |
| TLS/static proxy | Nginx on ports 80/443 |
| Static document root | `/var/www/ecomom.in` |
| Commerce API | Gunicorn on `127.0.0.1:5000` |
| Commerce service | `alpine-honey-backend.service` |
| Commerce working tree | `/var/www/html/honey/backend` |
| Commerce entry point | `app:app`, four workers |
| Commerce database | SQLite under the live backend instance directory |
| Public uploads | `/var/www/ecomom.in/uploads` symlinked to `/var/www/html/uploads` |
| SEO API | `ecomom-seo.service` on `127.0.0.1:4001` |
| SEO working tree | `/root/honey/SEO Toolkit` |
| SEO schedules | systemd timers for publishing, sync, maintenance, and generation |

The checked-in `deploy/nginx-ecomom.conf` exactly matches the enabled live
Nginx site. The unused Next.js, Vue, and Docker microservice implementations
are outside the production stability scope.

## Canonical-source policy

- Git is the intended source of truth for storefront, backend, deployment
  configuration, and SEO source.
- Generated SEO pages are build artifacts; the SEO source and generation
  configuration remain canonical.
- The live document roots are deployment targets and must never be edited
  manually after the release process is established.
- Production data, uploads, secrets, and runtime logs are never canonical Git
  content.

## Read-only endpoint baseline

| Journey probe | Status | Bytes | Observed total |
| --- | ---: | ---: | ---: |
| `/` | 200 | 114703 | 0.275 s |
| `/Product_Listing_Page.html` | 200 | 54461 | 0.216 s |
| `/Product_Detail_Page.html` | 200 | 66827 | 0.182 s |
| `/cart.html` | 200 | 56981 | 0.195 s |
| `/login.html` | 200 | 50846 | 0.293 s |
| `/api/health` | 200 | 80 | 0.192 s |
| `/api/products` | 200 | 25142 | 0.279 s |
| `/api/categories` | 200 | 486 | 0.327 s |
| `/api/carousel` | 200 | 1670 | 0.286 s |
| `/api/gst` | 200 | 17 | 0.207 s |
| `/api/shipping-settings` | 200 | 140 | 0.197 s |
| `/robots.txt` | 200 | 63 | 0.149 s |
| `/sitemap.xml` | 200 | 708 | 0.210 s |
| `/blog/` | 200 | 43436 | 0.191 s |

The public JSON envelope keys are:

- health: `status,timestamp,version`
- products: `pagination,products`
- categories: `categories`
- carousel: `images,success`
- GST: `gst_rate`
- shipping: `costs,regions`

## Seven-day evidence

The available Nginx SEO access log contained 2,725 requests: 889 status 200,
2 status 206, 19 status 301, 14 status 304, 1,786 status 400, 2 status 403,
10 status 404, 2 status 405, and 1 status 500. Mean recorded request time was
0.0151 seconds and maximum was 1.654 seconds. This is request evidence, not an
availability measurement; no existing monitor proves the 99.9% SLO.

The backend service reported zero systemd restarts and no error-like journal
lines in the available seven-day journal. The host had 46 GiB disk available,
1.7 GiB memory available, and no swap at capture time.

TLS was valid from 2026-05-28 through 2026-08-26.

## Deployment drift

The following core files match Git:

- `landingPage.html`
- `Product_Listing_Page.html`
- `Product_Detail_Page.html`
- `cart.html`
- `ProductsAdmin.html`
- `transactions.html`
- enabled Nginx site configuration

The following core files do not match Git and block the milestone:

| Artifact | Difference size |
| --- | ---: |
| `login.html` | 6 changed diff lines |
| `static/js/alpine-api.js` | 10 changed diff lines |
| `backend/app.py` | 50 changed diff lines |

The live `login.html` matches historical commit `131e4e3`; the live backend
matches historical commit `7fd2de7`. The backend drift is limited to legacy
Alpine Gold branding, contact text, and fallback secret/database names. The
live API shim differs only in legacy branding/log messages and has no exact
Git-history match. Selecting the live or current Git branding is a product
decision because deploying either choice changes customer-visible text.

The live static tree contains 32,834 files, including manual backups and test
pages. It cannot be declared a reproducible release until these are classified
and the three core drifts are reconciled.

## Gate status: PARTIALLY RESOLVED

The canonical-brand blocker is resolved: Ecomom is authoritative and live
Alpine Gold files are rollback references, not source. Milestone 0 still has
the following stability-program blockers:

1. Static deployment contents are not represented by an immutable manifest.
2. Historical availability is not measured by an independent uptime monitor.
3. Authenticated, checkout, payment-sandbox, admin, upload, and browser-console
   baselines require isolated test identities and sandbox credentials.

Brand-audit work may proceed because it changes no runtime behavior. Production
deployment and destructive compatibility cleanup remain blocked until the
stability-program gates have evidence attached here.
