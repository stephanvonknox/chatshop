#!/usr/bin/env bash
set -euo pipefail

readonly ROOT="$(git rev-parse --show-toplevel)"
cd "$ROOT"

failures=0
while IFS= read -r path; do
  case "$path" in
    *.example|*.example.*) continue ;;
  esac
  printf 'FAIL tracked secret-like filename: %s\n' "$path" >&2
  failures=$((failures + 1))
done < <(
  git ls-files |
    grep -E '(^|/)\.env($|\.)|\.pem$|\.p12$|\.pfx$|(^|/)(id_rsa|id_ed25519)$|backup.*\.(sql|db)$' ||
    true
)

patterns=(
  '-----BEGIN ([A-Z ]+ )?PRIVATE KEY-----'
  'AKIA[0-9A-Z]{16}'
  'gh[pousr]_[A-Za-z0-9_]{30,}'
  'github_pat_[A-Za-z0-9_]{30,}'
)
for pattern in "${patterns[@]}"; do
  matches="$(
    git grep -n -I -E -e "$pattern" -- \
      . ':!*.md' ':!*.example*' ':!scripts/stability/secret-audit.sh' ||
      true
  )"
  if [[ -n "$matches" ]]; then
    printf 'FAIL high-confidence credential pattern detected:\n%s\n' "$matches" >&2
    failures=$((failures + 1))
  fi
done

((failures == 0)) || {
  printf 'Secret audit failed with %d finding group(s).\n' "$failures" >&2
  exit 1
}
echo "PASS: no tracked secret files or high-confidence credentials detected"
