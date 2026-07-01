#!/usr/bin/env bash
set -euo pipefail

if [[ $# -ne 2 ]]; then
  echo "Usage: $0 /absolute/evidence/directory <target-state>" >&2
  exit 2
fi
readonly EVIDENCE="$(readlink -f "$1")"
readonly TARGET="$2"
readonly STATE_FILE="$EVIDENCE/approval-state"
readonly AUDIT_LOG="$EVIDENCE/approval-state.log"
readonly STATES=(
  BUILT
  PREFLIGHT_PASSED
  CONTROL_HEALTHY
  CANDIDATE_HEALTHY
  INTEGRATIONS_PASSED
  FIVE_CYCLES_PASSED
  ROLLBACK_PROVEN
  OPERATOR_SIGNED
  CANARY_APPROVED
)

[[ -d "$EVIDENCE" ]] || { echo "Evidence directory does not exist" >&2; exit 1; }

index_of() {
  local wanted="$1"
  local index
  for index in "${!STATES[@]}"; do
    [[ "${STATES[$index]}" == "$wanted" ]] && { echo "$index"; return 0; }
  done
  return 1
}

target_index="$(index_of "$TARGET")" ||
  { echo "Unknown approval state: $TARGET" >&2; exit 1; }
current="$(cat "$STATE_FILE" 2>/dev/null || true)"
if [[ -n "$current" ]]; then
  current_index="$(index_of "$current")" ||
    { echo "Corrupt current approval state: $current" >&2; exit 1; }
  expected_index=$((current_index + 1))
else
  expected_index=0
fi
[[ "$target_index" -eq "$expected_index" ]] ||
  { echo "REFUSED: expected ${STATES[$expected_index]:-no further state}, got $TARGET" >&2; exit 1; }

require_file() {
  [[ -s "$EVIDENCE/$1" ]] || { echo "Missing evidence for $TARGET: $1" >&2; exit 1; }
}

require_line() {
  local file="$1"
  local line="$2"
  grep -Fqx "$line" "$EVIDENCE/$file" ||
    { echo "Missing required evidence line in $file: $line" >&2; exit 1; }
}

case "$TARGET" in
  BUILT)
    require_file release-candidate.sha256
    require_file release-control.sha256
    ;;
  PREFLIGHT_PASSED) require_file staging-preflight.log ;;
  CONTROL_HEALTHY) require_file control-health.txt ;;
  CANDIDATE_HEALTHY) require_file candidate-health.txt ;;
  INTEGRATIONS_PASSED)
    require_file phonepe-sandbox-reconciliation.txt
    require_file google-oauth-staging.txt
    require_file smtp-capture.txt
    for line in \
      environment=sandbox success=PASS pending=PASS failure=PASS \
      cancellation=PASS timeout=PASS invalid_signature=PASS duplicate_callback=PASS; do
      require_line phonepe-sandbox-reconciliation.txt "$line"
    done
    require_line google-oauth-staging.txt result=PASS
    require_line google-oauth-staging.txt callback_host=staging.ecomom.in
    require_line smtp-capture.txt result=PASS
    require_line smtp-capture.txt external_delivery=false
    ;;
  FIVE_CYCLES_PASSED)
    for cycle in 1 2 3 4 5; do
      [[ "$(cat "$EVIDENCE/cycle-$cycle/result" 2>/dev/null)" == PASS ]] ||
        { echo "Validation cycle $cycle has not passed" >&2; exit 1; }
    done
    ;;
  ROLLBACK_PROVEN)
    require_file rollback-drill.log
    require_line rollback-drill.log result=PASS
    require_line rollback-drill.log database_restore=false
    require_line rollback-drill.log state_loss=false
    duration="$(sed -n 's/^duration_seconds=//p' "$EVIDENCE/rollback-drill.log")"
    [[ "$duration" =~ ^[0-9]+$ && "$duration" -le 300 ]] ||
      { echo "Rollback duration is missing or exceeds 300 seconds" >&2; exit 1; }
    ;;
  OPERATOR_SIGNED)
    require_file operator-signoff.txt
    grep -qx 'decision=APPROVED_FOR_PRODUCTION_CANARY' \
      "$EVIDENCE/operator-signoff.txt" ||
      { echo "Operator decision is not canary approval" >&2; exit 1; }
    ;;
  CANARY_APPROVED)
    require_file ecomom-final-approval.tar.gz
    require_file ecomom-final-approval.tar.gz.sha256
    (cd "$EVIDENCE" && sha256sum --check ecomom-final-approval.tar.gz.sha256)
    ;;
esac

temporary="$EVIDENCE/.approval-state.$$"
printf '%s\n' "$TARGET" >"$temporary"
mv -f "$temporary" "$STATE_FILE"
printf '%s state=%s\n' "$(date -u +%FT%TZ)" "$TARGET" >>"$AUDIT_LOG"
echo "PASS: approval state advanced to $TARGET"
