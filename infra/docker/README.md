# Docker setup

A containerized version of the app for local development / CI use. This
is **not** how production currently runs (that's bare gunicorn + systemd
+ nginx directly on the server, see `deploy/deploy-ecomom.sh` and the
notes in `docs/archive/deploy-configs/`) - this exists as a parallel,
optional way to run the stack, and doesn't change anything about the
live deployment.

## Layout

- `templates/honey-store/backend/Dockerfile` - the Flask app, run with
  gunicorn (same command production uses:
  `gunicorn -w 4 -b 0.0.0.0:5000 app:app`)
- `docker/nginx/Dockerfile` + `docker/nginx/nginx.conf` - a reverse
  proxy in front of it, adapted from the real `deploy/nginx-ecomom.conf`
  (same `/api/`, `/static/`, `/uploads/` routing, just pointed at the
  `app` container instead of `127.0.0.1`)
- `docker-compose.yml` (repo root) - wires the two together

## Before running

You need a real `templates/honey-store/backend/.env` file (gitignored,
never commit it) with at minimum `SECRET_KEY` set - the app refuses to
start without one outside of `FLASK_ENV=development`. Copy
`templates/honey-store/backend/.env.example` as a starting point and
fill in real values for anything you need working (PhonePe, SMTP,
Google OAuth, etc.) - leave the rest as placeholders if you don't need
that feature locally.

## Running it

```
docker compose up --build
```

- App directly: http://localhost:5000
- Through nginx (the intended entrypoint): http://localhost:8080
- Health check: http://localhost:5000/api/health

The SQLite database persists in `templates/honey-store/backend/instance/`
on the host (bind
mount) and uploaded files persist in a named Docker volume
(`uploads_data`), shared read-write with the app container and
read-only with nginx - neither is baked into the image, and both
survive `docker compose down` (use `docker compose down -v` if you
actually want to wipe them).

## What's deliberately out of scope

- No database migration off SQLite (matches the existing app - see the
  architecture cleanup plan for why).
- No SSL/TLS termination in the nginx container (this isn't meant to be
  internet-facing as-is; production SSL is handled by the real server's
  certbot-managed nginx, untouched by any of this).
- Not wired into any CI pipeline yet - just runnable locally today.
