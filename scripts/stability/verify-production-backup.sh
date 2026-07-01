#!/usr/bin/env bash
set -euo pipefail

if [[ $# -ne 1 ]]; then
  echo "Usage: $0 /absolute/backup/directory" >&2
  exit 2
fi
readonly BACKUP="$(readlink -f "$1")"
[[ "$BACKUP" = /* && -d "$BACKUP" ]] ||
  { echo "Invalid backup directory" >&2; exit 1; }
[[ -r "$BACKUP/manifest.sha256" ]] ||
  { echo "Backup manifest is missing" >&2; exit 1; }

(cd "$BACKUP" && sha256sum --check --strict manifest.sha256)
[[ "$(sqlite3 "$BACKUP/database.sqlite" 'PRAGMA integrity_check;')" == ok ]] ||
  { echo "Restored SQLite integrity check failed" >&2; exit 1; }

validate_archive() {
  local archive="$1"
  local entry
  while IFS= read -r entry; do
    [[ "$entry" != /* && "$entry" != ../* && "$entry" != */../* ]] ||
      { echo "Unsafe archive path in $archive: $entry" >&2; exit 1; }
  done < <(tar -tzf "$archive")
}
validate_archive "$BACKUP/uploads.tar.gz"
validate_archive "$BACKUP/storefront.tar.gz"

restore="$(mktemp -d /tmp/ecomom-restore-proof.XXXXXX)"
trap 'rm -rf "$restore"' EXIT
cp "$BACKUP/database.sqlite" "$restore/database.sqlite"
tar -xzf "$BACKUP/uploads.tar.gz" -C "$restore"
tar -xzf "$BACKUP/storefront.tar.gz" -C "$restore"
[[ -d "$restore/uploads" && -d "$restore/ecomom.in" ]] ||
  { echo "Isolated archive restoration failed" >&2; exit 1; }
[[ "$(sqlite3 "$restore/database.sqlite" 'PRAGMA quick_check;')" == ok ]] ||
  { echo "Isolated database restoration failed" >&2; exit 1; }

echo "PASS: checksums, SQLite, archive paths, and isolated restore verified"
