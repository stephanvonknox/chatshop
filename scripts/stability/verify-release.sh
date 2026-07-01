#!/usr/bin/env bash
set -euo pipefail

if [[ $# -ne 1 ]]; then
  echo "Usage: $0 /absolute/path/to/release" >&2
  exit 2
fi

readonly RELEASE_DIR="$1"
[[ "$RELEASE_DIR" = /* && -d "$RELEASE_DIR" ]] ||
  { echo "Release directory is invalid" >&2; exit 1; }
[[ -r "$RELEASE_DIR/release-manifest.sha256" ]] ||
  { echo "Release manifest is missing" >&2; exit 1; }
[[ -r "$RELEASE_DIR/release-metadata.json" ]] ||
  { echo "Release metadata is missing" >&2; exit 1; }

unexpected_top_level="$(
  find "$RELEASE_DIR" -mindepth 1 -maxdepth 1 \
    ! -name web \
    ! -name backend \
    ! -name seo-toolkit \
    ! -name release-manifest.sha256 \
    ! -name release-metadata.json \
    -printf '%f\n'
)"
[[ -z "$unexpected_top_level" ]] || {
  echo "Unexpected top-level release content:" >&2
  echo "$unexpected_top_level" >&2
  exit 1
}

prohibited="$(
  find "$RELEASE_DIR" -type f \
    \( -name '.env*' -o -name '*.bak*' -o -name '*.backup*' \
       -o -name '*.db' -o -name '*.sqlite*' \
       -o -name '*.log' -o -name '*.out' -o -name 'test_*' \
       -o -name 'test-*' \) \
    -print
)"
[[ -z "$prohibited" ]] || {
  echo "Prohibited release files:" >&2
  echo "$prohibited" >&2
  exit 1
}

unexpected_sql="$(
  find "$RELEASE_DIR" -type f -name '*.sql' \
    ! -path "$RELEASE_DIR/seo-toolkit/schema.sql" \
    ! -path "$RELEASE_DIR/seo-toolkit/migrations/*" \
    -print
)"
[[ -z "$unexpected_sql" ]] || {
  echo "Unexpected SQL payload:" >&2
  echo "$unexpected_sql" >&2
  exit 1
}

(
  cd "$RELEASE_DIR"
  sha256sum --check --strict release-manifest.sha256
)

if find "$RELEASE_DIR" -type f -perm /222 -print -quit | grep -q .; then
  echo "Release contains writable files" >&2
  exit 1
fi

echo "PASS: release checksums and immutability verified"
