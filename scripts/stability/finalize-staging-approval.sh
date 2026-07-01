#!/usr/bin/env bash
set -euo pipefail

if [[ $# -ne 4 ]]; then
  echo "Usage: $0 <candidate-sha> <control-sha> <operator> /absolute/output-dir" >&2
  exit 2
fi
readonly CANDIDATE="$1"
readonly CONTROL="$2"
readonly OPERATOR="$3"
readonly OUTPUT_DIR="$(readlink -m "$4")"
readonly EVIDENCE="/srv/ecomom-staging/evidence/$CANDIDATE"
readonly SCRIPT_ROOT="$(cd "$(dirname "$0")" && pwd)"

[[ "$(id -u)" -eq 0 ]] || { echo "Run as root on the staging VM" >&2; exit 1; }
[[ "${CONFIRM_STAGING_APPROVAL:-}" == "SIGN_CANARY_APPROVAL_FROM_PROTECTED_ENVIRONMENT" ]] ||
  { echo "REFUSED: missing approval confirmation token" >&2; exit 1; }
[[ "$CANDIDATE" =~ ^[0-9a-f]{40}$ && "$CONTROL" =~ ^[0-9a-f]{40}$ ]] ||
  { echo "Candidate and control must be full commit SHAs" >&2; exit 1; }
[[ "$OPERATOR" =~ ^[A-Za-z0-9_.-]+$ ]] ||
  { echo "Invalid operator identity" >&2; exit 1; }
[[ "$(cat "$EVIDENCE/approval-state" 2>/dev/null)" == ROLLBACK_PROVEN ]] ||
  { echo "REFUSED: rollback gate has not passed" >&2; exit 1; }

cat >"$EVIDENCE/operator-signoff.txt" <<EOF
operator=$OPERATOR
candidate=$CANDIDATE
control=$CONTROL
signed_utc=$(date -u +%FT%TZ)
scope=PRODUCTION_CANARY_ONLY
decision=APPROVED_FOR_PRODUCTION_CANARY
EOF
"$SCRIPT_ROOT/advance-approval-state.sh" "$EVIDENCE" OPERATOR_SIGNED

install -d -m 0750 "$OUTPUT_DIR"
temporary="$OUTPUT_DIR/ecomom-final-approval.$CANDIDATE.tar.gz"
"$SCRIPT_ROOT/create-approval-bundle.sh" "$EVIDENCE" "$temporary"
cp "$temporary" "$EVIDENCE/ecomom-final-approval.tar.gz"
cp "$temporary.sha256" "$EVIDENCE/ecomom-final-approval.tar.gz.sha256"
sed -i "s|$(basename "$temporary")|ecomom-final-approval.tar.gz|" \
  "$EVIDENCE/ecomom-final-approval.tar.gz.sha256"
"$SCRIPT_ROOT/advance-approval-state.sh" "$EVIDENCE" CANARY_APPROVED
if id ecomom-deploy >/dev/null 2>&1; then
  chown ecomom-deploy:ecomom-deploy "$temporary" "$temporary.sha256"
  chmod 0640 "$temporary" "$temporary.sha256"
fi
echo "PASS: candidate is approved only for a guarded production canary"
