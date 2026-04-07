# SEO Toolkit Runtime

Portable SEO, blog, pSEO, AEO, and GEO runtime rooted entirely inside this folder.

This toolkit provides:

- a Node/Express API for blog and admin workflows
- a PostgreSQL-backed content store
- canonical static rendering for blog, service, location, about, and editorial pages
- autonomous SEO maintenance, metrics sync, AEO + GEO artifacts, and report-card APIs
- portable systemd unit rendering from the toolkit folder itself
- a generated starter site scaffold for fresh repos, with optional custom template override

## Requirements

- Node.js 18+
- PostgreSQL 13+

## Quick Start

1. Copy the environment file:

```bash
cp .env.example .env
```

2. Set the minimum required values:

- `DATABASE_URL`
- `SITE_ORIGIN`
- `ALLOWED_ORIGIN`
- `SEO_TOOLKIT_PROFILE` (`generic` by default, `thanu` for this deployment)
- `SEO_TOOLKIT_BRAND_NAME`
- `SEO_TOOLKIT_CONTACT_EMAIL`
- `SEO_TOOLKIT_CONTACT_PHONE`

3. Install dependencies:

```bash
npm install
```

4. Bootstrap a portable site root and rendered systemd units:

```bash
npm run bootstrap:portable
```

5. Start the runtime:

```bash
npm start
```

## Tenant Config

The toolkit is multi-tenant through environment variables, not hardcoded repo assumptions.

Core identity:

- `SEO_TOOLKIT_PROFILE` to select the built-in content model
- `SEO_TOOLKIT_BRAND_NAME`
- `SEO_TOOLKIT_BRAND_DESCRIPTOR`
- `SEO_TOOLKIT_BRAND_FOCUS_AREAS`
- `SEO_TOOLKIT_BRAND_LOGO_PATH`
- `SEO_TOOLKIT_BRAND_ICON_PATH`

Contact and location:

- `SEO_TOOLKIT_CONTACT_EMAIL`
- `SEO_TOOLKIT_CONTACT_PHONE`
- `SEO_TOOLKIT_OFFICE_ADDRESS_LINE1`
- `SEO_TOOLKIT_OFFICE_ADDRESS_LINE2`
- `SEO_TOOLKIT_PRIMARY_CITY`
- `SEO_TOOLKIT_PRIMARY_LOCATION_SLUG`
- `SEO_TOOLKIT_REGION_NAME`
- `SEO_TOOLKIT_POSTAL_CODE`
- `SEO_TOOLKIT_COUNTRY_CODE`
- `SEO_TOOLKIT_COUNTRY_NAME`
- `SEO_TOOLKIT_SERVICE_AREA`
- `SEO_TOOLKIT_OFFICE_LABEL`
- `SEO_TOOLKIT_EDITORIAL_DESK_LABEL`

Trust and history:

- `SEO_TOOLKIT_FOUNDED_YEAR`
- `SEO_TOOLKIT_DOMAIN_REGISTERED_ON`
- `SEO_TOOLKIT_PRIMARY_HREFLANG`
- `SEO_TOOLKIT_CONTENT_LANGUAGE`
- `SEO_TOOLKIT_ORGANIZATION_SCHEMA_TYPE`

Runtime paths:

- `SITE_ROOT` to publish into an external web root
- `SEO_TOOLKIT_SITE_TEMPLATE_ROOT` if you want to bypass the generated starter scaffold with your own template
- `SEO_TOOLKIT_SYSTEMD_OUTPUT_DIR` for rendered unit output
- `SEO_TOOLKIT_SERVICE_PREFIX`, `SEO_TOOLKIT_SERVICE_USER`, `SEO_TOOLKIT_SERVICE_GROUP` for portable unit names and service ownership
- `SEO_NGINX_LOG_PATH` for crawl-log import

## Portability Notes

- The toolkit no longer depends on `../data/...`; taxonomy now lives in `data/pseo/` inside this folder.
- The default scaffold is generated from tenant config, so a fresh repo does not inherit another site’s HTML.
- The default runtime profile is now neutral and industry-agnostic; this repo pins `SEO_TOOLKIT_PROFILE=thanu` to keep the live content model.
- Portable systemd units are rendered with this folder as `WorkingDirectory` and with `SITE_ROOT` explicitly injected.
- Custom templates are still supported by setting `SEO_TOOLKIT_SITE_TEMPLATE_ROOT`.

## Commands

```bash
npm run bootstrap:portable
npm run verify:portable
npm run seed:site-root
npm run render:systemd
npm run preflight
npm run validate:seo
npm run smoke:seo
npm run audit:live-seo
npm run audit:aeo
npm run audit:pagespeed
npm run maintain:seo
npm run sync:search-console
npm run generate:auto-articles
npm run seed:article-backlog -- --target=10000
npm run schedule:article-backlog -- --start=2026-03-12
npm run publish:article-backlog -- --phase=pilot --count=100
npm test
```

## Endpoints

- `GET /health`
- `GET /health/seo`
- `GET /api/posts`
- `GET /api/posts/:id`
- `POST /api/posts`
- `PUT /api/posts/:id`
- `DELETE /api/posts/:id`
- `POST /api/posts/import`
- `GET /api/article-backlog/stats`
- `GET /api/article-backlog`
- `GET /api/article-backlog/rollout`
- `GET /api/article-backlog/topic-publish-history`
- `POST /api/article-backlog/:id/review`
- `POST /api/article-backlog/topic-publish`
- `GET /api/seo/report-card`
- `GET /admin/seo`

## Current Deployment Notes

This repo still contains compatibility symlinks and current-production assets for the live Thanu deployment, but the portability path is now the toolkit folder itself plus environment configuration.

## Portability Verification

Run `npm run verify:portable` to prove the toolkit can be copied to a temp directory without `node_modules`, install cleanly there, bootstrap a generic tenant, render a site, and emit systemd units without leaking tenant-specific production branding.
