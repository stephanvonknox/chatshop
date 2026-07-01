#!/usr/bin/env bash
set -euo pipefail

required=(STAGING_BASE_URL STAGING_BASIC_USER STAGING_BASIC_PASSWORD)
for key in "${required[@]}"; do
  [[ -n "${!key:-}" ]] || { echo "Missing $key" >&2; exit 1; }
done
case "$(python3 -c 'from urllib.parse import urlparse; import os; print(urlparse(os.environ["STAGING_BASE_URL"]).hostname)')" in
  ecomom.in|www.ecomom.in) echo "REFUSED: production target" >&2; exit 1 ;;
esac

readonly ROOT="$(git rev-parse --show-toplevel)"
readonly EVIDENCE="${STAGING_EVIDENCE_DIR:-$ROOT/staging-evidence/$(date -u +%Y%m%dT%H%M%SZ)}"
mkdir -p "$EVIDENCE"

for cycle in 1 2 3 4 5; do
  cycle_dir="$EVIDENCE/cycle-$cycle"
  mkdir -p "$cycle_dir"
  (
    cd "$ROOT"
    python3 -m pytest -q | tee "$cycle_dir/pytest.log"
    node --test tests/test_ecomom_compatibility.js | tee "$cycle_dir/node.log"
    bash scripts/stability/brand-audit.sh | tee "$cycle_dir/brand-audit.log"
    npm --prefix "SEO Toolkit" run test:staging | tee "$cycle_dir/seo-runtime.log"
  )
  (
    cd "$ROOT/customer-frontend"
    npx playwright test --output="$cycle_dir/playwright-results" |
      tee "$cycle_dir/playwright.log"
  )
  echo "PASS" >"$cycle_dir/result"
done

printf 'commit=%s\ncompleted_utc=%s\ncycles=5\n' \
  "$(git -C "$ROOT" rev-parse HEAD)" "$(date -u +%FT%TZ)" \
  >"$EVIDENCE/summary.txt"
echo "PASS: five staging validation cycles completed: $EVIDENCE"
