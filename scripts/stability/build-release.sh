#!/usr/bin/env bash
set -euo pipefail

if [[ $# -ne 3 ]]; then
  echo "Usage: $0 /absolute/output/directory <commit> <rollback-commit>" >&2
  exit 2
fi

readonly OUTPUT_ROOT="$1"
readonly REQUESTED_COMMIT="$2"
readonly REQUESTED_ROLLBACK="$3"
[[ "$OUTPUT_ROOT" = /* ]] || { echo "Output path must be absolute" >&2; exit 1; }

ROOT="$(git rev-parse --show-toplevel)"
cd "$ROOT"

[[ -z "$(git status --porcelain)" ]] ||
  { echo "REFUSED: commit or remove all working-tree changes first" >&2; exit 1; }

readonly COMMIT="$(git rev-parse --verify "${REQUESTED_COMMIT}^{commit}")"
readonly ROLLBACK="$(git rev-parse --verify "${REQUESTED_ROLLBACK}^{commit}")"
readonly RELEASE_DIR="${OUTPUT_ROOT}/${COMMIT}"
[[ ! -e "$RELEASE_DIR" ]] || { echo "Release already exists: $RELEASE_DIR" >&2; exit 1; }

readonly WORK_DIR="$(mktemp -d "${OUTPUT_ROOT}/.release-build.XXXXXX")"
trap 'chmod -R u+w "$WORK_DIR" 2>/dev/null || true; rm -rf "$WORK_DIR"' EXIT
mkdir -p "$RELEASE_DIR/web" "$WORK_DIR/seo"

# Public payload: root web assets plus the static tree. Python, tests, backups,
# environments, repository metadata, and operational scripts are never placed
# beneath the Nginx document root.
mapfile -t root_web_files < <(
  git ls-tree -r --name-only "$COMMIT" |
    awk '
      index($0, "/") == 0 &&
      $0 !~ /(^test[_-]|[_-]test\.|debug)/ &&
      $0 ~ /\.(html|css|js|json|xml|txt|png|jpe?g|gif|svg|webp|ico|woff2?|ttf|eot|gz)$/
    '
)
web_paths=("${root_web_files[@]}")
git cat-file -e "${COMMIT}:static" 2>/dev/null && web_paths+=("static")
git archive "$COMMIT" -- "${web_paths[@]}" | tar -x -C "$RELEASE_DIR/web"

# Generated SEO pages are public content, but SEO environments and source
# backups are never part of the web payload.
if git cat-file -e "${COMMIT}:SEO Toolkit/site-root" 2>/dev/null; then
  git archive "$COMMIT" -- "SEO Toolkit/site-root" | tar -x -C "$WORK_DIR/seo"
  cp -a "$WORK_DIR/seo/SEO Toolkit/site-root/." "$RELEASE_DIR/web/"
fi

# SEO API payload: explicit tracked source selection, excluding environments,
# backups, tests, generated service units, and already-published site output.
mapfile -t seo_runtime_files < <(
  git ls-tree -r --name-only "$COMMIT" "SEO Toolkit" |
    awk '
      $0 !~ /^SEO Toolkit\/site-root\// &&
      $0 !~ /^SEO Toolkit\/tests\// &&
      $0 !~ /^SEO Toolkit\/generated-systemd\// &&
      $0 !~ /\/\.env/ &&
      $0 !~ /\.bak/ &&
      $0 ~ /\.(js|json|sql|sh|html|png|jpe?g|svg|webp)$/
    '
)
if ((${#seo_runtime_files[@]})); then
  mkdir -p "$WORK_DIR/seo-runtime"
  git archive "$COMMIT" -- "${seo_runtime_files[@]}" |
    tar -x -C "$WORK_DIR/seo-runtime"
  mv "$WORK_DIR/seo-runtime/SEO Toolkit" "$RELEASE_DIR/seo-toolkit"
fi

# Backend payload is an explicit allowlist.
backend_paths=(backend/app.py backend/config.py backend/requirements.txt)
for optional in \
  backend/__init__.py backend/wsgi.py backend/runtime_safety.py \
  backend/seed_staging.py backend/services; do
  git cat-file -e "${COMMIT}:${optional}" 2>/dev/null &&
    backend_paths+=("$optional")
done
git archive "$COMMIT" -- "${backend_paths[@]}" | tar -x -C "$RELEASE_DIR"

cat >"${RELEASE_DIR}/release-metadata.json" <<EOF
{
  "commit": "${COMMIT}",
  "created_utc": "$(date -u +%FT%TZ)",
  "database_compatibility": "no schema migration",
  "rollback_release": "${ROLLBACK}"
}
EOF

(
  cd "$RELEASE_DIR"
  find . -type f ! -path './release-manifest.sha256' -print0 |
    sort -z |
    xargs -0 sha256sum >release-manifest.sha256
)

chmod -R a-w "$RELEASE_DIR"
echo "Built immutable release: $RELEASE_DIR"
