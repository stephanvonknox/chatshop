#!/usr/bin/env bash
set -euo pipefail

if [[ $# -ne 1 ]]; then
  echo "Usage: $0 /srv/ecomom-staging/releases/<commit>" >&2
  exit 2
fi
readonly TARGET="$(readlink -f "$1")"
readonly ROOT="/srv/ecomom-staging"
readonly CURRENT="${ROOT}/current"
readonly LOG="${ROOT}/logs/release-switch.log"

if systemctl is-active --quiet alpine-honey-backend.service 2>/dev/null ||
   [[ -d /var/www/ecomom.in ]]; then
  echo "REFUSED: production Ecomom runtime detected" >&2
  exit 1
fi
[[ "${CONFIRM_STAGING_SWITCH:-}" == "SWITCH_ISOLATED_STAGING_RELEASE" ]] ||
  { echo "REFUSED: missing staging-switch confirmation token" >&2; exit 1; }
[[ "$TARGET" == "${ROOT}/releases/"* && -d "$TARGET" ]] ||
  { echo "Target is not an isolated staging release" >&2; exit 1; }

bash "$(dirname "$0")/verify-release.sh" "$TARGET"
previous="$(readlink -f "$CURRENT" 2>/dev/null || true)"
temporary="${ROOT}/.current.$RANDOM"
ln -s "$TARGET" "$temporary"
mv -Tf "$temporary" "$CURRENT"

if ! nginx -t ||
   ! systemctl restart ecomom-staging.service ||
   ! systemctl restart ecomom-staging-seo.service ||
   ! curl --fail --silent --max-time 15 http://127.0.0.1:5100/api/health >/dev/null ||
   ! curl --fail --silent --max-time 15 http://127.0.0.1:4101/health/seo >/dev/null; then
  if [[ -n "$previous" && -d "$previous" ]]; then
    ln -s "$previous" "$temporary"
    mv -Tf "$temporary" "$CURRENT"
    systemctl restart ecomom-staging.service || true
    systemctl restart ecomom-staging-seo.service || true
  fi
  echo "FAILED: candidate unhealthy; previous release restored" >&2
  exit 1
fi

printf '%s previous=%s current=%s\n' "$(date -u +%FT%TZ)" "$previous" "$TARGET" |
  tee -a "$LOG"
echo "PASS: isolated staging release switched and healthy"
