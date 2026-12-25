#!/usr/bin/env bash
# Create (or update) the project venv at .venv and install the dev packages.
# Usage: scripts/setup_venv.sh, or PYTHON=python3.12 scripts/setup_venv.sh
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

PYTHON="${PYTHON:-python3}"
if ! "$PYTHON" -c 'import sys; sys.exit(not (3, 11) <= sys.version_info[:2] <= (3, 13))'; then
  echo "error: $("$PYTHON" -V) is not supported; use 3.11 or 3.12, e.g. PYTHON=python3.12 scripts/setup_venv.sh" >&2
  exit 1
fi
# A venv without pip or activate is one that an earlier run left half made.
if [ ! -x .venv/bin/pip ] || [ ! -f .venv/bin/activate ]; then
  "$PYTHON" -m venv --clear .venv
fi
# shellcheck disable=SC1091
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements-dev.txt

echo "venv ready: source .venv/bin/activate"
