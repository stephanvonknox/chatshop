#!/usr/bin/env bash
set -euo pipefail

[[ "$(id -u)" -eq 0 ]] || { echo "Run as root on the staging VM" >&2; exit 1; }
if systemctl is-active --quiet alpine-honey-backend.service 2>/dev/null ||
   [[ -d /var/www/ecomom.in ]]; then
  echo "REFUSED: production Ecomom runtime detected" >&2
  exit 1
fi
[[ "${CONFIRM_STAGING_POSTGRES:-}" == "CREATE_ISOLATED_STAGING_DATABASE" ]] ||
  { echo "REFUSED: missing PostgreSQL confirmation token" >&2; exit 1; }
[[ -n "${SEO_DATABASE_PASSWORD:-}" ]] ||
  { echo "SEO_DATABASE_PASSWORD is required" >&2; exit 1; }
[[ "$SEO_DATABASE_PASSWORD" =~ ^[A-Za-z0-9_-]{32,128}$ ]] ||
  { echo "SEO_DATABASE_PASSWORD must be 32-128 URL-safe characters" >&2; exit 1; }

if ! runuser -u postgres -- psql -tAc \
  "SELECT 1 FROM pg_roles WHERE rolname='ecomom_staging'" | grep -qx 1; then
  runuser -u postgres -- createuser --no-createdb --no-createrole --no-superuser \
    ecomom_staging
fi
password_sql="$(mktemp)"
trap 'rm -f "$password_sql"' EXIT
chmod 0600 "$password_sql"
chown postgres:postgres "$password_sql"
printf "ALTER ROLE ecomom_staging WITH LOGIN PASSWORD '%s';\n" \
  "$SEO_DATABASE_PASSWORD" >"$password_sql"
runuser -u postgres -- psql -X --file="$password_sql" >/dev/null

if ! runuser -u postgres -- psql -tAc \
  "SELECT 1 FROM pg_database WHERE datname='ecomom_staging'" | grep -qx 1; then
  runuser -u postgres -- createdb --owner=ecomom_staging ecomom_staging
fi

runuser -u postgres -- psql -d ecomom_staging -tAc "SELECT 1" | grep -qx 1
echo "PASS: isolated local SEO staging database is ready"
