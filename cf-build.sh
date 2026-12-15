#!/usr/bin/env bash
# Cloudflare build (Workers Builds or Pages). Production branch (main) builds the real site;
# every other branch builds the private staging version (access code, no tracking, not indexed).
set -euo pipefail
python3 -m pip install -q -r requirements.txt || python3 -m pip install -q --user --break-system-packages -r requirements.txt
BRANCH="${WORKERS_CI_BRANCH:-${CF_PAGES_BRANCH:-main}}"
if [ "$BRANCH" = "main" ]; then
  python3 build.py --v3
else
  python3 build.py --staging --v3
fi
