#!/usr/bin/env bash
set -euo pipefail

if [[ $# -ne 3 ]]; then
  echo "Usage: $0 /tmp/validation <candidate-sha> /absolute/evidence/directory" >&2
  exit 2
fi
readonly INCOMING="$(readlink -f "$1")"
readonly CANDIDATE="$2"
readonly EVIDENCE="$(readlink -f "$3")"
readonly SCRIPT_ROOT="$(cd "$(dirname "$0")" && pwd)"

[[ "$(id -u)" -eq 0 ]] || { echo "Run as root on the staging VM" >&2; exit 1; }
[[ "${CONFIRM_STAGING_VALIDATION:-}" == "ACCEPT_VERIFIED_STAGING_VALIDATION" ]] ||
  { echo "REFUSED: missing validation confirmation token" >&2; exit 1; }
[[ "$CANDIDATE" =~ ^[0-9a-f]{40}$ ]] ||
  { echo "Candidate must be a full commit SHA" >&2; exit 1; }
[[ "$EVIDENCE" == "/srv/ecomom-staging/evidence/$CANDIDATE" ]] ||
  { echo "REFUSED: evidence path does not match candidate" >&2; exit 1; }
current_state="$(cat "$EVIDENCE/approval-state" 2>/dev/null)"
[[ "$current_state" == CANDIDATE_HEALTHY ||
   "$current_state" == INTEGRATIONS_PASSED ]] ||
  { echo "REFUSED: candidate-health gate has not passed" >&2; exit 1; }
[[ "$(readlink -f /srv/ecomom-staging/current)" == \
   "/srv/ecomom-staging/releases/$CANDIDATE" ]] ||
  { echo "REFUSED: candidate is not active" >&2; exit 1; }

# These files must come from genuine sandbox/capture runs already performed on
# the isolated host. The state machine validates their required assertions.
[[ -d "$INCOMING" ]] || { echo "Missing validation directory" >&2; exit 1; }
if find "$INCOMING" -type l -print -quit | grep -q .; then
  echo "REFUSED: validation payload contains symlinks" >&2
  exit 1
fi
for cycle in 1 2 3 4 5; do
  [[ "$(cat "$INCOMING/cycle-$cycle/result" 2>/dev/null)" == PASS ]] ||
    { echo "Incoming cycle $cycle did not pass" >&2; exit 1; }
done
grep -Fqx "commit=$CANDIDATE" "$INCOMING/summary.txt" ||
  { echo "Validation summary does not match candidate" >&2; exit 1; }

if [[ "$current_state" == CANDIDATE_HEALTHY ]]; then
  "$SCRIPT_ROOT/advance-approval-state.sh" "$EVIDENCE" INTEGRATIONS_PASSED
fi
for cycle in 1 2 3 4 5; do
  rm -rf "$EVIDENCE/cycle-$cycle"
  cp -a "$INCOMING/cycle-$cycle" "$EVIDENCE/cycle-$cycle"
done
cp "$INCOMING/summary.txt" "$EVIDENCE/summary.txt"
chown -R root:root "$EVIDENCE"
"$SCRIPT_ROOT/advance-approval-state.sh" "$EVIDENCE" FIVE_CYCLES_PASSED
rm -rf "$INCOMING"
echo "PASS: five-cycle validation accepted for $CANDIDATE"
