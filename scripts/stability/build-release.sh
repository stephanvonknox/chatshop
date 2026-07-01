#!/usr/bin/env bash
set -euo pipefail

if [[ $# -ne 3 ]]; then
  echo "Usage: $0 /absolute/output/directory <commit> <rollback-commit>" >&2
  exit 2
fi

readonly OUTPUT_ROOT="$1"
readonly REQUESTED_COMMIT="$2"
readonly REQUESTED_ROLLBACK="$3"
[[ "$OUTPUT_ROOT" = /* ]] || { echo "Output path must be absolute" >&2; exit 1; }

ROOT="$(git rev-parse --show-toplevel)"
cd "$ROOT"

[[ -z "$(git status --porcelain)" ]] ||
  { echo "REFUSED: commit or remove all working-tree changes first" >&2; exit 1; }

readonly COMMIT="$(git rev-parse --verify "${REQUESTED_COMMIT}^{commit}")"
readonly ROLLBACK="$(git rev-parse --verify "${REQUESTED_ROLLBACK}^{commit}")"
readonly RELEASE_DIR="${OUTPUT_ROOT}/${COMMIT}"
[[ ! -e "$RELEASE_DIR" ]] || { echo "Release already exists: $RELEASE_DIR" >&2; exit 1; }

mkdir -p "$RELEASE_DIR"
git archive "$COMMIT" | tar -x -C "$RELEASE_DIR"

cat >"${RELEASE_DIR}/release-metadata.json" <<EOF
{
  "commit": "${COMMIT}",
  "created_utc": "$(date -u +%FT%TZ)",
  "database_compatibility": "no schema migration",
  "rollback_release": "${ROLLBACK}"
}
EOF

(
  cd "$RELEASE_DIR"
  find . -type f ! -path './release-manifest.sha256' -print0 |
    sort -z |
    xargs -0 sha256sum >release-manifest.sha256
)

chmod -R a-w "$RELEASE_DIR"
echo "Built immutable release: $RELEASE_DIR"
