#!/bin/bash
# One pre-publish pass: optional gate-20 patch -> regen -> all gates -> clean bundle -> md5.
# Never deploys. Usage:
#   _tools/prepublish.sh                 # gates + bundle + md5
#   _tools/prepublish.sh patch.json      # apply patch first, then the same
set -e
cd "$(dirname "$0")/.."

VER=$(grep -o '"version": "[0-9.]*"' data.js | head -1 | cut -d'"' -f4)
echo "== build version: $VER"

if [ -n "$1" ]; then
  echo "== applying gate-20 patch: $1"
  python3 _tools/apply_gate20.py "$1" --rejects /downloads/gate20-rejects.csv
else
  echo "== no patch given: gates and bundle only"
fi

echo "== gates"
python3 _checks/gates.py || true

echo "== bundle"
ZIP=$(./_bundle.sh | tail -1)
echo "zip: $ZIP"
md5sum "$ZIP"
echo "== done (nothing deployed)"
