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
exit "$fail"
