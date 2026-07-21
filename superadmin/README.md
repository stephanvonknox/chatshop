# Super Admin App Factory

This is Layer B: a separate, additive factory for generating tailored Layer A app bundles.

Layer A remains the golden ecommerce app. This factory only writes generated artifacts under `superadmin/generated_apps/`.

## First Milestone Scope

- Curated feature catalog with dependencies.
- Local Super Admin checkbox UI.
- CLI generator for isolated Docker bundles.
- Generated `.env`, `app.config.json`, `docker-compose.yml`, `nginx.conf`, and app README.
- No runtime edits to Layer A yet.

## Run The UI

```bash
python -m superadmin.app
```

Open:

```text
http://127.0.0.1:5055
```

## Generate From CLI

```bash
python -m superadmin.app_factory --app-name "Client Honey Store" --features cart checkout cod_payments admin_products admin_orders --host-port 18080
```

Then:

```bash
cd superadmin/generated_apps/client-honey-store
docker compose up --build -d
```

## Milestone Gates

1. Catalog validates.
2. Invalid features are rejected.
3. Dependencies are auto-enabled.
4. Bundle generation is isolated.
5. Layer A files are not modified.
6. Generated app can be built and smoke-tested.

## Next Gated Milestone

Add Layer A runtime feature enforcement behind safe defaults:

- Backend helper: `feature_enabled("blog")`
- Guard helper: `require_feature("blog")`
- Endpoint: `/api/features`
- Default: all existing Layer A behavior remains enabled unless a generated `app.config.json` is mounted.

