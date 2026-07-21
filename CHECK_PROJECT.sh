#!/bin/sh
set -eu
python tests/test_site.py
node --check static/app.js
node --check - < google-apps-script/Code.gs
python tests/browser_smoke.py
python tests/google_backend_smoke.py
if command -v nginx >/dev/null 2>&1; then
  tmp_conf="$(mktemp)"
  trap 'rm -f "$tmp_conf"' EXIT
  printf 'events {}\nhttp {\n  include /etc/nginx/mime.types;\n  include %s/nginx.conf;\n}\n' "$(pwd)" > "$tmp_conf"
  nginx -t -c "$tmp_conf"
fi
printf '\nAll project checks passed.\n'
