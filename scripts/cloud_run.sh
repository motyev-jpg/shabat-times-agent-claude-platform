#!/usr/bin/env bash
# Weekly cloud run (Claude Managed Agents sandbox, Linux).
# Usage: scripts/cloud_run.sh <zmanei_shabbat file id> <MINCHA-TIME file id> <upload web-app URL>
# Needs: env var SHABBAT_UPLOAD_KEY (vault credential, substituted at egress).
# Prints a final line starting with RESULT: (ok / skipped / failed).
set -uo pipefail

ZMANEI_ID="$1"; MINCHA_ID="$2"; UPLOAD_URL="$3"
REPO="$(cd "$(dirname "$0")/.." && pwd)"
D=/tmp/shabbat; rm -rf "$D"; mkdir -p "$D/out"
fail() { echo "RESULT: failed - $*"; exit 1; }

# 0. Holiday guard (Israel schedule). No run on Yom Tov.
TODAY=$(TZ=Asia/Jerusalem date +%F)
if curl -s --max-time 20 "https://www.hebcal.com/hebcal?cfg=json&v=1&maj=on&i=on&start=$TODAY&end=$TODAY" \
     | grep -q '"yomtov":true'; then
  echo "RESULT: skipped - $TODAY is Yom Tov"; exit 0
fi

# 1. Python package
pip install -q openpyxl >/dev/null 2>&1 || fail "pip install openpyxl"

# 2. A headless browser that can print to PDF
works() { "$1" --headless --no-sandbox --disable-gpu --dump-dom about:blank >/dev/null 2>&1; }
pick_browser() {
  # Prefer Playwright's headless shell: in the sandbox the full Chromium hangs when printing.
  for p in $(ls -d /opt/pw-browsers/chromium_headless_shell-*/*/chrome-headless-shell                    "${PLAYWRIGHT_BROWSERS_PATH:-/nonexistent}"/chromium_headless_shell-*/*/chrome-headless-shell                    "$HOME"/.cache/ms-playwright/chromium_headless_shell-*/*/chrome-headless-shell 2>/dev/null); do
    works "$p" && { echo "$p"; return 0; }
  done
  for b in google-chrome chromium chromium-browser; do
    p=$(command -v "$b") && works "$p" && { echo "$p"; return 0; }
  done
  for p in $(ls -d "$HOME"/.cache/ms-playwright/chromium-*/chrome-linux*/chrome 2>/dev/null); do
    works "$p" && { echo "$p"; return 0; }
  done
  return 1
}
B=$(pick_browser) || {
  echo "no working browser; installing Playwright Chromium"
  pip install -q playwright >/dev/null 2>&1 && python3 -m playwright install --with-deps chromium >/dev/null 2>&1
  B=$(pick_browser) || fail "no headless browser"
}
export BROWSER_PATH="$B"; echo "browser: $B"

# 3. Base data from the Drive folder (link-shared)
dl() { curl -sfL --max-time 60 -o "$D/$2" "https://drive.google.com/uc?export=download&id=$1"; }
dl "$ZMANEI_ID" zmanei_shabbat.xlsx || fail "download zmanei_shabbat.xlsx"
dl "$MINCHA_ID" MINCHA-TIME.xlsx   || fail "download MINCHA-TIME.xlsx"

# 4. Build the PDF (times from yeshiva.org.il)
python3 -I "$REPO/scripts/make_shabbat_pdf.py" --data-dir "$D" --out-dir "$D/out" 2>&1 | tee "$D/run.log"
PDF=$(ls "$D"/out/shabbat-*.pdf 2>/dev/null | head -1)
[ -n "$PDF" ] || fail "no PDF produced (see output above)"

# 5. Upload to Drive through the Apps Script web app
python3 - "$PDF" > "$D/payload.json" <<'EOF'
import base64, json, os, sys
p = sys.argv[1]
print(json.dumps({"key": os.environ.get("SHABBAT_UPLOAD_KEY", ""),
                  "filename": os.path.basename(p),
                  "data_b64": base64.b64encode(open(p, "rb").read()).decode()}))
EOF
RESP=$(curl -sL --max-time 120 -H 'Content-Type: application/json' --data @"$D/payload.json" "$UPLOAD_URL")
rm -f "$D/payload.json"
echo "upload response: $RESP"
echo "$RESP" | grep -q '"ok":true' || fail "upload"
echo "RESULT: ok - $(basename "$PDF") uploaded"
