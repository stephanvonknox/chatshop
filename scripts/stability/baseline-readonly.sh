#!/usr/bin/env bash
set -euo pipefail

readonly BASE_URL="${BASE_URL:-https://ecomom.in}"
readonly ACCESS_LOG="${ACCESS_LOG:-/var/log/nginx/ecomom.in.seo.access.log}"
readonly CUTOFF="$(date -d '7 days ago' +%s)"

printf 'Production read-only probes\n'
for path in / /Product_Listing_Page.html /Product_Detail_Page.html /cart.html \
  /login.html /api/health /api/products /api/categories /api/carousel \
  /api/gst /api/shipping-settings /robots.txt /sitemap.xml /blog/; do
  curl --silent --show-error --location --max-time 15 --output /dev/null \
    --write-out "$path status=%{http_code} bytes=%{size_download} total=%{time_total}s type=%{content_type}\n" \
    "${BASE_URL}${path}"
done

printf '\nPublic API envelope keys (values omitted)\n'
for path in health products categories carousel gst shipping-settings; do
  keys="$(curl --silent --show-error --max-time 15 "${BASE_URL}/api/${path}" |
    jq --raw-output 'if type=="object" then keys|join(",") else type end')"
  printf '%-20s %s\n' "$path" "$keys"
done

if [[ -r "$ACCESS_LOG" ]]; then
  printf '\nSeven-day Nginx request summary\n'
  awk -F'|' -v cutoff="$CUTOFF" '
    $1+0 >= cutoff {
      requests++
      status[$5]++
      total_time += $6
      if ($6 > max_time) max_time = $6
    }
    END {
      printf "requests=%d mean_seconds=%.4f max_seconds=%.3f\n",
        requests, requests ? total_time / requests : 0, max_time
      for (code in status) printf "status_%s=%d\n", code, status[code]
    }
  ' "$ACCESS_LOG" | sort
fi

printf '\nService state\n'
systemctl show alpine-honey-backend.service \
  --property=ActiveState --property=NRestarts --property=MemoryCurrent --no-pager
systemctl show ecomom-seo.service \
  --property=ActiveState --property=NRestarts --property=MemoryCurrent --no-pager
