#!/usr/bin/env bash
set -euo pipefail

if [[ $# -ne 2 ]]; then
  echo "Usage: $0 /absolute/evidence/directory /absolute/output.tar.gz" >&2
  exit 2
fi
readonly EVIDENCE="$(readlink -f "$1")"
readonly OUTPUT="$2"
[[ "$OUTPUT" = /* ]] || { echo "Output must be absolute" >&2; exit 1; }
[[ "$(cat "$EVIDENCE/approval-state" 2>/dev/null)" == OPERATOR_SIGNED ]] ||
  { echo "REFUSED: approval state must be OPERATOR_SIGNED" >&2; exit 1; }

required=(
  summary.txt
  staging-preflight.log
  release-control.sha256
  release-candidate.sha256
  rollback-drill.log
  phonepe-sandbox-reconciliation.txt
  smtp-capture.txt
  google-oauth-staging.txt
  operator-signoff.txt
)
for artifact in "${required[@]}"; do
  [[ -s "$EVIDENCE/$artifact" ]] ||
    { echo "REFUSED: missing approval artifact $artifact" >&2; exit 1; }
done
for cycle in 1 2 3 4 5; do
  [[ "$(cat "$EVIDENCE/cycle-$cycle/result" 2>/dev/null)" == PASS ]] ||
    { echo "REFUSED: validation cycle $cycle has not passed" >&2; exit 1; }
done

tar -C "$(dirname "$EVIDENCE")" -czf "$OUTPUT" "$(basename "$EVIDENCE")"
(
  cd "$(dirname "$OUTPUT")"
  sha256sum "$(basename "$OUTPUT")" >"$(basename "$OUTPUT").sha256"
)
echo "PASS: final-approval evidence bundle created: $OUTPUT"
