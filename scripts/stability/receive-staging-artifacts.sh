#!/usr/bin/env bash
set -euo pipefail

if [[ $# -ne 3 ]]; then
  echo "Usage: $0 /tmp/incoming <candidate-sha> <control-sha>" >&2
  exit 2
fi
readonly INCOMING="$(readlink -f "$1")"
readonly CANDIDATE="$2"
readonly CONTROL="$3"
readonly ROOT="/srv/ecomom-staging"
readonly RELEASES="$ROOT/releases"
readonly EVIDENCE="$ROOT/evidence/$CANDIDATE"
readonly SCRIPT_ROOT="$(cd "$(dirname "$0")" && pwd)"

[[ "$(id -u)" -eq 0 ]] || { echo "Run as root on the staging VM" >&2; exit 1; }
if systemctl is-active --quiet alpine-honey-backend.service 2>/dev/null ||
   [[ -d /var/www/ecomom.in ]]; then
  echo "REFUSED: production Ecomom runtime detected" >&2
  exit 1
fi
[[ "${CONFIRM_STAGING_RECEIVE:-}" == "RECEIVE_VERIFIED_STAGING_ARTIFACTS" ]] ||
  { echo "REFUSED: missing artifact-receive confirmation token" >&2; exit 1; }
[[ "$CANDIDATE" =~ ^[0-9a-f]{40}$ && "$CONTROL" =~ ^[0-9a-f]{40}$ ]] ||
  { echo "Candidate and control must be full commit SHAs" >&2; exit 1; }

for file in candidate.tar.gz candidate.tar.gz.sha256 control.tar.gz control.tar.gz.sha256; do
  [[ -r "$INCOMING/$file" ]] || { echo "Missing incoming artifact: $file" >&2; exit 1; }
done
(cd "$INCOMING" && sha256sum --check candidate.tar.gz.sha256)
(cd "$INCOMING" && sha256sum --check control.tar.gz.sha256)

work="$(mktemp -d "$ROOT/.receive.XXXXXX")"
trap 'chmod -R u+w "$work" 2>/dev/null || true; rm -rf "$work"' EXIT
mkdir -p "$work/candidate" "$work/control" "$RELEASES" "$EVIDENCE"
tar -xzf "$INCOMING/candidate.tar.gz" -C "$work/candidate"
tar -xzf "$INCOMING/control.tar.gz" -C "$work/control"
[[ -d "$work/candidate/$CANDIDATE" && -d "$work/control/$CONTROL" ]] ||
  { echo "Artifact SHA directory mismatch" >&2; exit 1; }

"$SCRIPT_ROOT/verify-release.sh" "$work/candidate/$CANDIDATE"
"$SCRIPT_ROOT/verify-release.sh" "$work/control/$CONTROL"

install_release() {
  local source="$1"
  local target="$2"
  if [[ -d "$target" ]]; then
    "$SCRIPT_ROOT/verify-release.sh" "$target"
    return
  fi
  mv "$source" "$target"
  chown -R root:root "$target"
}
install_release "$work/candidate/$CANDIDATE" "$RELEASES/$CANDIDATE"
install_release "$work/control/$CONTROL" "$RELEASES/$CONTROL"

cp "$INCOMING/candidate.tar.gz.sha256" "$EVIDENCE/release-candidate.sha256"
cp "$INCOMING/control.tar.gz.sha256" "$EVIDENCE/release-control.sha256"
"$SCRIPT_ROOT/advance-approval-state.sh" "$EVIDENCE" BUILT

"$SCRIPT_ROOT/staging-preflight.sh" \
  /etc/ecomom/staging.env \
  /etc/ecomom/seo-staging.env |
  tee "$EVIDENCE/staging-preflight.log"
"$SCRIPT_ROOT/advance-approval-state.sh" "$EVIDENCE" PREFLIGHT_PASSED

CONFIRM_STAGING_DEPENDENCIES=INSTALL_LOCKED_STAGING_DEPENDENCIES \
  "$SCRIPT_ROOT/prepare-staging-dependencies.sh" "$RELEASES/$CANDIDATE"

set -a
# shellcheck disable=SC1091
source /etc/ecomom/staging.env
set +a
database_path="${DATABASE_URL#sqlite:///}"
if [[ ! -s "$database_path" ]]; then
  (
    cd "$RELEASES/$CANDIDATE/backend"
    CONFIRM_SYNTHETIC_SEED=SEED_EMPTY_STAGING_DATABASE \
      /srv/ecomom-staging/venv/bin/python seed_staging.py
  )
fi

(
  set -a
  # shellcheck disable=SC1091
  source /etc/ecomom/seo-staging.env
  set +a
  cd "$RELEASES/$CANDIDATE/seo-toolkit"
  NODE_PATH=/srv/ecomom-staging/seo-node_modules node migrate.js
)

CONFIRM_STAGING_SWITCH=SWITCH_ISOLATED_STAGING_RELEASE \
  "$SCRIPT_ROOT/switch-staging-release.sh" "$RELEASES/$CONTROL"
{
  echo "commit=$CONTROL"
  curl --fail --silent http://127.0.0.1:5100/api/health
  curl --fail --silent http://127.0.0.1:4101/health/seo
} >"$EVIDENCE/control-health.txt"
"$SCRIPT_ROOT/advance-approval-state.sh" "$EVIDENCE" CONTROL_HEALTHY

CONFIRM_STAGING_SWITCH=SWITCH_ISOLATED_STAGING_RELEASE \
  "$SCRIPT_ROOT/switch-staging-release.sh" "$RELEASES/$CANDIDATE"
{
  echo "commit=$CANDIDATE"
  curl --fail --silent http://127.0.0.1:5100/api/health
  curl --fail --silent http://127.0.0.1:4101/health/seo
} >"$EVIDENCE/candidate-health.txt"
"$SCRIPT_ROOT/advance-approval-state.sh" "$EVIDENCE" CANDIDATE_HEALTHY

rm -rf "$INCOMING"
echo "PASS: candidate installed and healthy; integration evidence is the next gate"
