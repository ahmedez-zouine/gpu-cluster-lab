#!/usr/bin/env bash
# Sync progress (STEPS.md -> README.md), build the docs site, and preview or run all checks.
#   bash tools/docs/serve.sh          sync everything and serve live preview at http://127.0.0.1:8000
#   bash tools/docs/serve.sh check    sync progress + run all CI checks + build site + verify links
set -euo pipefail
cd "$(dirname "$0")/../.."

PYTHON_BIN="${DOCS_PYTHON:-.venv/bin/python}"
ZENSICAL_BIN="${DOCS_ZENSICAL:-.venv/bin/zensical}"

if [ ! -x "$ZENSICAL_BIN" ]; then
  python3 -m venv .venv
  .venv/bin/pip install -q -r requirements-docs.txt
  PYTHON_BIN=".venv/bin/python"
  ZENSICAL_BIN=".venv/bin/zensical"
fi

echo "==> Syncing STEPS.md -> README.md"
"$PYTHON_BIN" scripts/update_progress.py

echo "==> Syncing lab notes -> docs/"
"$PYTHON_BIN" tools/docs/sync_content.py

if [ "${1:-}" = "check" ]; then
  echo "==> Checking progress sync"
  "$PYTHON_BIN" scripts/update_progress.py --check

  if command -v git >/dev/null 2>&1 && git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
    echo "==> Checking no restricted course files or secrets are tracked in git"
    blocked=$(git ls-files | grep -E '^(cluster-lab/|.*\.pdf$|.*\.pem$|.*\.key$|.*\.p12$|.*\.crt$|.*id_rsa|.*id_ed25519|(.*/)?\.env(\..+)?$)' || true)
    if [ -n "$blocked" ]; then
      echo "ERROR: tracked files match restricted patterns:"
      echo "$blocked"
      exit 1
    fi
    echo "OK: no restricted files tracked."
  fi

  echo "==> Checking no secrets or restricted files in docs/"
  if find docs \( -name '.env' -o -name '.env.*' -o -name '*.pem' -o -name '*.key' -o -name '*.p12' -o -name '*.crt' -o -name 'id_rsa*' -o -name 'id_ed25519*' -o -name '*.pdf' \) | grep -q .; then
    echo "ERROR: restricted or secret file found under docs/"
    exit 1
  fi
  echo "OK: docs/ is clean."

  echo "==> Validating YAML configs"
  "$PYTHON_BIN" - <<'EOF'
import pathlib, yaml

SKIP_DIRS = {".git", ".venv", ".cache", "site", "cluster-lab"}
files = sorted(
    p for p in pathlib.Path(".").rglob("*")
    if p.suffix in {".yml", ".yaml"} and not (SKIP_DIRS & set(p.parts))
)
for path in files:
    with path.open("r", encoding="utf-8") as fh:
        list(yaml.safe_load_all(fh))
print(f"OK: validated {len(files)} YAML file(s).")
EOF

  echo "==> Validating shell scripts (bash -n)"
  while IFS= read -r script; do
    bash -n "$script"
  done < <(
    find . -type f -name '*.sh' \
      -not -path './.git/*' \
      -not -path './.venv/*' \
      -not -path './.cache/*' \
      -not -path './site/*' \
      -not -path './cluster-lab/*'
  )
  echo "OK: all shell scripts passed bash -n."

  if command -v node >/dev/null 2>&1; then
    echo "==> Checking site JavaScript syntax"
    node --check docs/javascripts/lab-ui.js
    echo "OK: docs/javascripts/lab-ui.js syntax valid."
  fi

  echo "==> Building docs site and checking all internal links"
  "$ZENSICAL_BIN" build
  "$PYTHON_BIN" tools/docs/check_links.py
  rm -rf site
  echo "ALL CHECKS PASSED."
else
  "$ZENSICAL_BIN" serve
fi
