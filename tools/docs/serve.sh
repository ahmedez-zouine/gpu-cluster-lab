#!/usr/bin/env bash
# Build the docs site from the lab notes and serve it at http://127.0.0.1:8000
#   bash tools/docs/serve.sh          live preview with reload
#   bash tools/docs/serve.sh check    build once and check every internal link
set -euo pipefail
cd "$(dirname "$0")/../.."

if [ ! -x .venv/bin/zensical ]; then
  python3 -m venv .venv
  .venv/bin/pip install -q -r requirements-docs.txt
fi

.venv/bin/python tools/docs/sync_content.py

if [ "${1:-}" = "check" ]; then
  .venv/bin/zensical build
  .venv/bin/python tools/docs/check_links.py
else
  .venv/bin/zensical serve
fi
