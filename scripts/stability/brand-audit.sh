#!/usr/bin/env bash
set -euo pipefail

readonly ROOT="$(git rev-parse --show-toplevel)"
readonly ALLOWLIST="${BRAND_ALLOWLIST:-$ROOT/config/brand-legacy-allowlist.txt}"
readonly MATCHES="$(mktemp)"
trap 'rm -f "$MATCHES"' EXIT

cd "$ROOT"

# Scan tracked runtime and generated-site files; documentation is historical
# evidence and is intentionally excluded from the release gate.
git grep -n -I -i -E \
  'alpine[[:space:]_-]*gold|alpinegold|alpine-squeeze-12oz|art-of-beekeeping-alpine-meadows' \
  -- \
  ':!*.md' ':!*.txt' ':!*.bak*' ':!archive/**' \
  >"$MATCHES" || true

failures=0
while IFS= read -r match; do
  [[ -z "$match" ]] && continue
  path="${match%%:*}"
  content="${match#*:}"
  allowed=false

  while IFS='|' read -r allowed_path allowed_pattern reason; do
    [[ -z "$allowed_path" || "$allowed_path" == \#* ]] && continue
    if [[ "$path" == "$allowed_path" ]] && grep -Eiq "$allowed_pattern" <<<"$content"; then
      printf 'ALLOW %s (%s)\n' "$match" "$reason"
      allowed=true
      break
    fi
  done <"$ALLOWLIST"

  if [[ "$allowed" == false ]]; then
    printf 'FAIL  %s\n' "$match" >&2
    failures=$((failures + 1))
  fi
done <"$MATCHES"

if (( failures > 0 )); then
  printf '\nBrand audit failed: %d forbidden runtime reference(s).\n' "$failures" >&2
  exit 1
fi

printf '\nBrand audit passed: no unapproved runtime legacy-brand references.\n'
