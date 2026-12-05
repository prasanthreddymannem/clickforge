#!/usr/bin/env bash
# One command for judges: unit tests -> generate -> rehearsal -> Harbor (if Docker is up)
set -euo pipefail
[ -d upstream-click ] || git clone https://github.com/pallets/click.git upstream-click
git -C upstream-click checkout -q 8.5.1      # install the BASE release, not main
pip install -q -e upstream-click             # click's tests read installed package metadata
python -m pytest -q tests
python -m forge generate --repo upstream-click --ref 8.5.1 --out out
python -m forge selftest --repo upstream-click --out out
if docker info >/dev/null 2>&1; then
  python -m forge harbor --out out
else
  echo "Docker not running: skipped Harbor nop/oracle runs (python -m forge harbor --out out)"
fi
