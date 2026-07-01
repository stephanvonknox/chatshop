#!/usr/bin/env bash
set -euo pipefail

if [[ $# -ne 3 ]]; then
  echo "Usage: $0 <candidate-sha> <control-sha> /absolute/evidence/directory" >&2
  exit 2
fi
readonly CANDIDATE="$1"
readonly CONTROL="$2"
readonly EVIDENCE="$(readlink -f "$3")"
readonly ROOT="/srv/ecomom-staging"
readonly SCRIPT_ROOT="$(cd "$(dirname "$0")" && pwd)"

[[ "$(id -u)" -eq 0 ]] || { echo "Run as root on the staging VM" >&2; exit 1; }
if systemctl is-active --quiet alpine-honey-backend.service 2>/dev/null ||
   [[ -d /var/www/ecomom.in ]]; then
  echo "REFUSED: production Ecomom runtime detected" >&2
  exit 1
fi
[[ "${CONFIRM_STAGING_ROLLBACK:-}" == "DRILL_ISOLATED_STAGING_ROLLBACK" ]] ||
  { echo "REFUSED: missing rollback-drill confirmation token" >&2; exit 1; }
[[ "$(cat "$EVIDENCE/approval-state" 2>/dev/null)" == FIVE_CYCLES_PASSED ]] ||
  { echo "REFUSED: five-cycle gate has not passed" >&2; exit 1; }
[[ "$(readlink -f "$ROOT/current")" == "$ROOT/releases/$CANDIDATE" ]] ||
  { echo "REFUSED: candidate is not the active staging release" >&2; exit 1; }

set -a
# shellcheck disable=SC1091
source /etc/ecomom/staging.env
set +a
database_path="${DATABASE_URL#sqlite:///}"
before_hash="$(sha256sum "$database_path" | cut -d' ' -f1)"
set -a
# shellcheck disable=SC1091
source /etc/ecomom/seo-staging.env
set +a
seo_before_hash="$(pg_dump "$DATABASE_URL" --data-only --no-owner --no-privileges |
  sha256sum | cut -d' ' -f1)"
start_epoch="$(date +%s)"
start_utc="$(date -u +%FT%TZ)"

systemctl stop ecomom-staging.service ecomom-staging-seo.service
if curl --fail --silent --max-time 3 http://127.0.0.1:5100/api/health >/dev/null 2>&1; then
  echo "Failure injection did not stop commerce" >&2
  exit 1
fi
if curl --fail --silent --max-time 3 http://127.0.0.1:4101/health/seo >/dev/null 2>&1; then
  echo "Failure injection did not stop SEO" >&2
  exit 1
fi

CONFIRM_STAGING_SWITCH=SWITCH_ISOLATED_STAGING_RELEASE \
  "$SCRIPT_ROOT/switch-staging-release.sh" "$ROOT/releases/$CONTROL"
curl --fail --silent --max-time 15 http://127.0.0.1:5100/api/health >/dev/null
curl --fail --silent --max-time 15 http://127.0.0.1:4101/health/seo >/dev/null

after_hash="$(sha256sum "$database_path" | cut -d' ' -f1)"
[[ "$before_hash" == "$after_hash" ]] || { echo "Database changed during rollback" >&2; exit 1; }
seo_after_hash="$(pg_dump "$DATABASE_URL" --data-only --no-owner --no-privileges |
  sha256sum | cut -d' ' -f1)"
[[ "$seo_before_hash" == "$seo_after_hash" ]] ||
  { echo "SEO database changed during rollback" >&2; exit 1; }
duration="$(( $(date +%s) - start_epoch ))"
[[ "$duration" -le 300 ]] || { echo "Rollback exceeded five minutes" >&2; exit 1; }

cat >"$EVIDENCE/rollback-drill.log" <<EOF
result=PASS
candidate=$CANDIDATE
control=$CONTROL
started_utc=$start_utc
completed_utc=$(date -u +%FT%TZ)
duration_seconds=$duration
database_restore=false
state_loss=false
EOF
"$SCRIPT_ROOT/advance-approval-state.sh" "$EVIDENCE" ROLLBACK_PROVEN
echo "PASS: rollback drill restored control in ${duration}s"
