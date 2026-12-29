#!/usr/bin/env bash
# Deploy-time header check for the AtlasSOC web page. Run after every upload; exits non-zero if a protection is missing.
# frame-ancestors cannot be set from the page's meta CSP, so the server header is the only clickjacking guard.
# Usage: scripts/check-headers.sh [base-url]   (default https://ibert.se/AtlasSOC/)
set -euo pipefail
BASE="${1:-https://ibert.se/AtlasSOC/}"
case "$BASE" in https://*/) ;; *) echo "base URL must be https and end with /" >&2; exit 2;; esac
fail=0
page="$(curl -fsSI --max-time 20 "$BASE")" || { echo "🚨 cannot fetch $BASE" >&2; exit 1; }
wasm="$(curl -fsSI --max-time 20 "${BASE}atlassoc.wasm")" || { echo "🚨 cannot fetch ${BASE}atlassoc.wasm" >&2; exit 1; }
check() { # name, headers, case-insensitive extended regex
  if grep -qiE "$3" <<<"$2"; then echo "✅ $1"; else echo "🚨 $1 missing"; fail=1; fi
}
check "CSP frame-ancestors 'none'" "$page" "^content-security-policy:.*frame-ancestors[[:space:]]+'none'"
check "X-Frame-Options: DENY" "$page" "^x-frame-options:[[:space:]]*deny"
check "no X-Robots-Tag noindex" "$(grep -iE '^x-robots-tag:.*noindex' <<<"$page" || echo ok)" "^ok$"
check "atlassoc.wasm served as application/wasm" "$wasm" "^content-type:[[:space:]]*application/wasm"
# The .htaccess rules for compressed copies can switch off this redirect.
plain="$(curl -sSI --max-time 20 "http://${BASE#https://}")" || plain=""
target="$(tr -d '\r' <<<"$plain" | awk 'tolower($1)=="location:"{print $2}')"
if [ "$target" = "$BASE" ]; then echo "✅ http redirects to the same page on https"
else echo "🚨 http redirects to '${target:-nothing}', not to $BASE"; fail=1; fi
# What a browser unpacks must be the .wasm itself, also when the host sends a compressed copy.
wasm_sha() { curl -fsS --max-time 60 "$@" "${BASE}$file" | shasum -a 256; }
for file in atlassoc.wasm globe/atlassoc-globe.wasm; do
  # The globe page is published separately and may not be there.
  if [ "$file" != atlassoc.wasm ] &&
    [ "$(curl -sSI -o /dev/null -w '%{http_code}' --max-time 20 "${BASE}$file")" = 404 ]; then
    echo "$file is not published here: skipped"; continue
  fi
  want="$(wasm_sha -H 'Accept-Encoding: identity')" || want="unreadable"
  # Asked for by name and unpacked here: curl on macOS cannot unpack brotli itself.
  for enc in gzip br; do
    tmp="$(mktemp)"
    sent="$(curl -fsS --max-time 60 -H "Accept-Encoding: $enc" -D - -o "$tmp" "${BASE}$file" | tr -d '\r' |
      awk -F': *' 'tolower($1)=="content-encoding"{print tolower($2)}')" || sent="unreadable"
    case "$sent" in
      gzip) got="$(gzip -d -c <"$tmp" | shasum -a 256)" || got="damaged" ;;
      br) got="$(brotli -d -c <"$tmp" | shasum -a 256)" || got="damaged" ;;
      "") got="$(shasum -a 256 <"$tmp")" ;;
      *) got="unexpected: $sent" ;;
    esac
    rm -f "$tmp"
    if [ "$got" = "$want" ]; then echo "✅ $file for $enc (${sent:-plain}) is the same program"
    else echo "🚨 $file for $enc differs from the plain file"; fail=1; fi
  done
done
exit "$fail"
