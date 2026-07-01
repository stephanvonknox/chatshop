#!/usr/bin/env bash
set -euo pipefail

if [[ $# -ne 1 ]]; then
  echo "Usage: $0 /absolute/path/to/staging.env" >&2
  exit 2
fi

readonly ENV_FILE="$1"
[[ "$ENV_FILE" = /* ]] || { echo "Environment path must be absolute" >&2; exit 1; }
[[ -r "$ENV_FILE" ]] || { echo "Environment file is not readable" >&2; exit 1; }

# Refuse to prepare staging on the current production host.
if systemctl is-active --quiet alpine-honey-backend.service 2>/dev/null &&
   [[ -d /var/www/ecomom.in ]]; then
  echo "REFUSED: production Ecomom runtime detected on this host" >&2
  exit 1
fi

set -a
# shellcheck disable=SC1090
source "$ENV_FILE"
set +a

required=(
  APP_ENV SECRET_KEY DATABASE_URL UPLOAD_FOLDER PHONEPE_ENV PHONEPE_BASE_URL
  PHONEPE_CLIENT_ID PHONEPE_CLIENT_SECRET PHONEPE_WEBHOOK_PASS
  GOOGLE_CLIENT_ID GOOGLE_CLIENT_SECRET SMTP_SERVER SMTP_PORT CORS_ORIGINS
)
for key in "${required[@]}"; do
  value="${!key:-}"
  [[ -n "$value" ]] || { echo "Missing required staging key: $key" >&2; exit 1; }
  [[ "$value" != REPLACE_WITH_* ]] ||
    { echo "Placeholder remains in staging key: $key" >&2; exit 1; }
done

[[ "$APP_ENV" == staging ]] || { echo "APP_ENV must be staging" >&2; exit 1; }
[[ "$PHONEPE_ENV" == sandbox ]] || { echo "PHONEPE_ENV must be sandbox" >&2; exit 1; }
[[ "$CORS_ORIGINS" != *"https://ecomom.in"* ]] ||
  { echo "Production origin is forbidden in staging CORS" >&2; exit 1; }

python3.10 -c 'import sys; assert sys.version_info[:2] == (3, 10)' ||
  { echo "Python 3.10 is required" >&2; exit 1; }
node_major="$(node -p 'process.versions.node.split(\".\")[0]' 2>/dev/null || true)"
[[ "$node_major" == 18 ]] || { echo "Node 18 is required" >&2; exit 1; }

python3.10 -c \
  'from backend.runtime_safety import assert_safe_nonproduction; assert_safe_nonproduction("staging")'

echo "PASS: staging configuration is isolated from known production resources"
