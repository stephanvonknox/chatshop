#!/usr/bin/env bash
set -euo pipefail

if [[ $# -ne 1 ]]; then
  echo "Usage: $0 /srv/ecomom-staging/releases/<commit>" >&2
  exit 2
fi
readonly RELEASE="$(readlink -f "$1")"
readonly STAGING_ROOT="/srv/ecomom-staging"

if systemctl is-active --quiet alpine-honey-backend.service 2>/dev/null ||
   [[ -d /var/www/ecomom.in ]]; then
  echo "REFUSED: production Ecomom runtime detected" >&2
  exit 1
fi
[[ "${CONFIRM_STAGING_DEPENDENCIES:-}" == "INSTALL_LOCKED_STAGING_DEPENDENCIES" ]] ||
  { echo "REFUSED: missing dependency-install confirmation token" >&2; exit 1; }
[[ "$RELEASE" == "$STAGING_ROOT/releases/"* && -d "$RELEASE" ]] ||
  { echo "Release is outside isolated staging storage" >&2; exit 1; }

bash "$(dirname "$0")/verify-release.sh" "$RELEASE"
[[ -r "$RELEASE/seo-toolkit/package-lock.json" ]] ||
  { echo "SEO lockfile is missing" >&2; exit 1; }

/srv/ecomom-staging/venv/bin/pip install \
  --requirement "$RELEASE/backend/requirements.txt"

seo_hash="$(sha256sum "$RELEASE/seo-toolkit/package-lock.json" | cut -d' ' -f1)"
seo_dependencies="$STAGING_ROOT/dependencies/seo-$seo_hash"
if [[ ! -d "$seo_dependencies/node_modules" ]]; then
  mkdir -p "$seo_dependencies"
  install -m 0644 "$RELEASE/seo-toolkit/package.json" \
    "$seo_dependencies/package.json"
  install -m 0644 "$RELEASE/seo-toolkit/package-lock.json" \
    "$seo_dependencies/package-lock.json"
  npm ci --omit=dev --prefix "$seo_dependencies"
  chmod -R a-w "$seo_dependencies"
fi
ln -sfn "$seo_dependencies/node_modules" "$STAGING_ROOT/seo-node_modules"

readonly ROOT="$(git rev-parse --show-toplevel)"
npm ci --prefix "$ROOT/customer-frontend"
"$ROOT/customer-frontend/node_modules/.bin/playwright" install chromium

echo "PASS: locked backend, SEO, and browser dependencies are ready"
