#!/usr/bin/env bash
set -euo pipefail

[[ "$(id -u)" -eq 0 ]] || { echo "Run as root" >&2; exit 1; }
[[ "${CONFIRM_PRODUCTION_BACKUP:-}" == "CREATE_READ_ONLY_ECOMOM_BACKUP" ]] ||
  { echo "REFUSED: missing production-backup confirmation token" >&2; exit 1; }

readonly DATABASE="${ECOMOM_DATABASE:-/var/www/html/honey/backend/instance/alpine_gold.db}"
readonly UPLOADS="${ECOMOM_UPLOADS:-/var/www/html/honey/backend/uploads}"
readonly STOREFRONT="${ECOMOM_STOREFRONT:-/var/www/ecomom.in}"
readonly ENV_FILE="${ECOMOM_ENV_FILE:-/var/www/html/honey/backend/.env}"
readonly BACKUP_ROOT="${ECOMOM_BACKUP_ROOT:-/var/backups/ecomom}"
readonly TIMESTAMP="$(date -u +%Y%m%dT%H%M%SZ)"
readonly TARGET="$BACKUP_ROOT/$TIMESTAMP"
readonly TEMPORARY="$BACKUP_ROOT/.backup-$TIMESTAMP-$$"
readonly SCRIPT_ROOT="$(cd "$(dirname "$0")" && pwd)"

for path in "$DATABASE" "$UPLOADS" "$STOREFRONT" "$ENV_FILE"; do
  [[ -e "$path" ]] || { echo "Missing required production source: $path" >&2; exit 1; }
done
[[ -s "$DATABASE" ]] || { echo "Production database is empty" >&2; exit 1; }

umask 077
install -d -m 0700 "$BACKUP_ROOT"
exec 9>"$BACKUP_ROOT/.backup.lock"
flock -n 9 || { echo "Another Ecomom backup is running" >&2; exit 1; }
mkdir "$TEMPORARY"
trap 'rm -rf "$TEMPORARY"' EXIT

python3 - "$DATABASE" "$TEMPORARY/database.sqlite" <<'PY'
import sqlite3
import sys

source = sqlite3.connect(f"file:{sys.argv[1]}?mode=ro", uri=True)
target = sqlite3.connect(sys.argv[2])
with target:
    source.backup(target)
result = target.execute("PRAGMA integrity_check").fetchone()[0]
if result != "ok":
    raise SystemExit(f"SQLite backup integrity check failed: {result}")
source.close()
target.close()
PY

tar -C "$(dirname "$UPLOADS")" -czf "$TEMPORARY/uploads.tar.gz" \
  "$(basename "$UPLOADS")"
# Rebuildable dependency/cache trees are intentionally excluded. Public files,
# source assets, and generated SEO content remain in the archive.
tar -C "$(dirname "$STOREFRONT")" -czf "$TEMPORARY/storefront.tar.gz" \
  --exclude='ecomom.in/customer-frontend/node_modules' \
  --exclude='ecomom.in/customer-frontend/.next/cache' \
  "$(basename "$STOREFRONT")"

install -m 0600 "$ENV_FILE" "$TEMPORARY/staging-source.env"
systemctl cat alpine-honey-backend.service >"$TEMPORARY/backend.service"
nginx -T >"$TEMPORARY/nginx.conf" 2>"$TEMPORARY/nginx-validation.log"

{
  printf 'created_utc=%s\n' "$(date -u +%FT%TZ)"
  printf 'hostname=%s\n' "$(hostname -f)"
  printf 'repository_commit=%s\n' "$(git -C "$SCRIPT_ROOT/../.." rev-parse HEAD)"
  printf 'database_source=%s\n' "$DATABASE"
  printf 'uploads_source=%s\n' "$UPLOADS"
  printf 'storefront_source=%s\n' "$STOREFRONT"
  printf 'database_integrity=ok\n'
  printf 'production_service=%s\n' "$(systemctl is-active alpine-honey-backend.service)"
} >"$TEMPORARY/metadata.txt"

(
  cd "$TEMPORARY"
  sha256sum \
    database.sqlite uploads.tar.gz storefront.tar.gz staging-source.env \
    backend.service nginx.conf nginx-validation.log metadata.txt \
    >manifest.sha256
)
chmod -R go-rwx "$TEMPORARY"
mv "$TEMPORARY" "$TARGET"
trap - EXIT

"$SCRIPT_ROOT/verify-production-backup.sh" "$TARGET"
echo "PASS: production backup created and verified: $TARGET"
