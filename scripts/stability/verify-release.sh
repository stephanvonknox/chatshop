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

(
  cd "$RELEASE_DIR"
  sha256sum --check --strict release-manifest.sha256
)

if find "$RELEASE_DIR" -type f -perm /222 -print -quit | grep -q .; then
  echo "Release contains writable files" >&2
  exit 1
fi

echo "PASS: release checksums and immutability verified"
