#!/usr/bin/env bash
set -euo pipefail

[[ "$(id -u)" -eq 0 ]] || { echo "Run as root on the staging VM" >&2; exit 1; }
if systemctl is-active --quiet alpine-honey-backend.service 2>/dev/null ||
   [[ -d /var/www/ecomom.in ]]; then
  echo "REFUSED: production Ecomom runtime detected" >&2
  exit 1
fi
[[ "${CONFIRM_STAGING_SERVICE_INSTALL:-}" == "INSTALL_ISOLATED_STAGING_SERVICES" ]] ||
  { echo "REFUSED: missing service-install confirmation token" >&2; exit 1; }

required=(
  STAGING_HOST STAGING_CERTIFICATE STAGING_CERTIFICATE_KEY
  STAGING_BASIC_USER STAGING_BASIC_PASSWORD
)
for key in "${required[@]}"; do
  [[ -n "${!key:-}" ]] || { echo "Missing $key" >&2; exit 1; }
done
[[ "$STAGING_HOST" != "ecomom.in" && "$STAGING_HOST" != "www.ecomom.in" ]] ||
  { echo "REFUSED: production hostname" >&2; exit 1; }
[[ -r "$STAGING_CERTIFICATE" && -r "$STAGING_CERTIFICATE_KEY" ]] ||
  { echo "Staging TLS certificate or key is unreadable" >&2; exit 1; }

readonly ROOT="$(git rev-parse --show-toplevel)"
readonly NGINX_TARGET="/etc/nginx/sites-available/ecomom-staging"
readonly SMTP_UNIT="/etc/systemd/system/ecomom-staging-smtp-sink.service"

install -m 0644 "$ROOT/deploy/ecomom-staging.service" \
  /etc/systemd/system/ecomom-staging.service
install -m 0644 "$ROOT/deploy/ecomom-staging-seo.service" \
  /etc/systemd/system/ecomom-staging-seo.service
sed "s|/srv/ecomom-operator|$ROOT|g" \
  "$ROOT/deploy/ecomom-staging-smtp-sink.service" >"$SMTP_UNIT"
chmod 0644 "$SMTP_UNIT"

export STAGING_HOST STAGING_CERTIFICATE STAGING_CERTIFICATE_KEY
envsubst '${STAGING_HOST} ${STAGING_CERTIFICATE} ${STAGING_CERTIFICATE_KEY}' \
  <"$ROOT/deploy/nginx-ecomom-staging.conf.template" >"$NGINX_TARGET"

printf '%s\n' "$STAGING_BASIC_PASSWORD" |
  htpasswd -i -c /etc/nginx/ecomom-staging.htpasswd "$STAGING_BASIC_USER" >/dev/null
chmod 0640 /etc/nginx/ecomom-staging.htpasswd
chown root:www-data /etc/nginx/ecomom-staging.htpasswd
ln -sfn "$NGINX_TARGET" /etc/nginx/sites-enabled/ecomom-staging

nginx -t
systemctl daemon-reload
systemctl enable --now ecomom-staging-smtp-sink.service
systemctl is-active --quiet ecomom-staging-smtp-sink.service

echo "PASS: staging edge and SMTP capture installed; backend remains unstarted"
