#!/usr/bin/env bash
set -euo pipefail

# Safe rsync uploader for loading.html
# Usage examples:
#   ./deploy_loading.sh user@server.example.com /var/www/ecomom.in/html
#   ./deploy_loading.sh user@server.example.com:/var/www/ecomom.in/html --key ~/.ssh/id_rsa --port 2222

LOCAL_FILE="loading.html"

print_usage() {
  cat <<EOF
Usage: $0 <remote-user@host>[:remote-path] [--key /path/to/key] [--port PORT] [--dry-run]

Examples:
  $0 deploy@ecomom.in:/var/www/ecomom.in/html
  $0 deploy@ecomom.in /var/www/ecomom.in/html --key ~/.ssh/id_rsa --port 22
EOF
}

if [[ ! -f "${LOCAL_FILE}" ]]; then
  echo "Error: ${LOCAL_FILE} not found in $(pwd). Run this script from the repo root where loading.html exists." >&2
  exit 2
fi

if [[ $# -lt 1 ]]; then
  print_usage
  exit 1
fi

REMOTE_SPEC="$1"
shift || true

SSH_KEY=""
SSH_PORT=22
DRY_RUN=0
REMOTE_PATH=""

while [[ $# -gt 0 ]]; do
  case "$1" in
    --key)
      SSH_KEY="$2"; shift 2;;
    --port)
      SSH_PORT="$2"; shift 2;;
    --dry-run)
      DRY_RUN=1; shift;;
    --help|-h)
      print_usage; exit 0;;
    *)
      # If the remaining arg looks like a path (starts with /), treat it as remote path
      if [[ -z "$REMOTE_PATH" && "$1" == /* ]]; then
        REMOTE_PATH="$1"
        shift
      else
        echo "Unknown argument: $1" >&2; print_usage; exit 1
      fi
      ;;
  esac
done

# If REMOTE_SPEC contains a colon with path, split it
if [[ "$REMOTE_SPEC" == *:* && "$REMOTE_SPEC" != *@* ]]; then
  # edge case: no user specified but path contains colon (rare)
  :
fi

if [[ "$REMOTE_SPEC" == *:* && "$REMOTE_SPEC" == *@*:* ]]; then
  # user@host:/remote/path
  REMOTE_USER_HOST="${REMOTE_SPEC%%:*}"
  SPEC_PATH="${REMOTE_SPEC#*:}"
  if [[ -z "$REMOTE_PATH" ]]; then
    REMOTE_PATH="$SPEC_PATH"
  fi
else
  REMOTE_USER_HOST="$REMOTE_SPEC"
fi

# Default remote path if not provided
if [[ -z "$REMOTE_PATH" ]]; then
  REMOTE_PATH="/var/www/ecomom.in/html"
fi

RSYNC_OPTS=(--archive --compress --progress --omit-dir-times --no-perms)

SSH_OPTS=( -p "${SSH_PORT}" )
if [[ -n "$SSH_KEY" ]]; then
  SSH_OPTS+=( -i "$SSH_KEY" )
fi

SSH_CMD="ssh ${SSH_OPTS[*]}"

DEST="${REMOTE_USER_HOST}:${REMOTE_PATH}/"

echo "Local file: ${LOCAL_FILE}"
echo "Destination: ${DEST}"
echo "SSH: ${SSH_CMD}"

if [[ "$DRY_RUN" -eq 1 ]]; then
  echo "DRY RUN: rsync ${RSYNC_OPTS[*]} -e \"${SSH_CMD}\" \"${LOCAL_FILE}\" \"${DEST}\""
  rsync --dry-run "${RSYNC_OPTS[@]}" -e "$SSH_CMD" "$LOCAL_FILE" "$DEST"
  exit 0
fi

rsync "${RSYNC_OPTS[@]}" -e "$SSH_CMD" "$LOCAL_FILE" "$DEST"

echo "Setting file permissions to 0644 on remote host..."
${SSH_CMD} "${REMOTE_USER_HOST#*@}:" true 2>/dev/null || true
# Use ssh to chmod the uploaded file
${SSH_CMD} ${REMOTE_USER_HOST#*@} "chmod 0644 '${REMOTE_PATH}/$(basename ${LOCAL_FILE})' || true" || true

echo "Upload complete. Verify by visiting: https://ecomom.in/loading.html or use the test commands in deploy/README_deploy_loading.md"
