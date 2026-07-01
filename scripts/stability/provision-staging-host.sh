#!/usr/bin/env bash
set -euo pipefail

[[ "$(id -u)" -eq 0 ]] || { echo "Run as root on the new staging VM" >&2; exit 1; }
if systemctl is-active --quiet alpine-honey-backend.service 2>/dev/null ||
   [[ -d /var/www/ecomom.in ]]; then
  echo "REFUSED: production Ecomom runtime detected" >&2
  exit 1
fi
[[ "${CONFIRM_STAGING_PROVISION:-}" == "PROVISION_NEW_ISOLATED_VM" ]] ||
  { echo "REFUSED: missing staging-provision confirmation token" >&2; exit 1; }

apt-get update
DEBIAN_FRONTEND=noninteractive apt-get install -y \
  nginx apache2-utils gettext-base \
  python3.10 python3.10-venv python3-pip nodejs npm sqlite3 postgresql

id ecomom-staging >/dev/null 2>&1 ||
  useradd --system --create-home --shell /usr/sbin/nologin ecomom-staging
id ecomom-deploy >/dev/null 2>&1 ||
  useradd --create-home --shell /bin/bash ecomom-deploy
install -d -o ecomom-staging -g ecomom-staging -m 0750 \
  /srv/ecomom-staging/releases \
  /srv/ecomom-staging/data \
  /srv/ecomom-staging/uploads \
  /srv/ecomom-staging/logs \
  /srv/ecomom-staging/mail \
  /srv/ecomom-staging/dependencies
install -d -o root -g ecomom-deploy -m 0750 \
  /srv/ecomom-staging/evidence \
  /srv/ecomom-staging/approvals
install -d -o root -g ecomom-staging -m 0750 /etc/ecomom
install -o root -g root -m 0440 \
  "$(git rev-parse --show-toplevel)/deploy/ecomom-staging-sudoers" \
  /etc/sudoers.d/ecomom-staging-deploy
visudo -cf /etc/sudoers.d/ecomom-staging-deploy

python3.10 -m venv /srv/ecomom-staging/venv
/srv/ecomom-staging/venv/bin/pip install --upgrade pip

echo "PASS: base staging host provisioned; configure secrets and release next"
