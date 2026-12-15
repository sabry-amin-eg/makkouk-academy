#!/bin/bash
# Compare every local deployable file against the live stage, byte for byte.
BASE="${1:-https://makkouk-academy-stage.surge.sh}"
cd "$(dirname "$0")/.." || exit 1
list=$(find . -type f -not -path './.git/*' -not -path './_checks/*' | sed 's|^\./||' | sort)
one() {
  f="$1"
  tmp=$(mktemp)
  code=$(curl -s -o "$tmp" -w '%{http_code}' --max-time 20 "$BASE/$f?cb=$RANDOM")
  if [ "$code" != "200" ]; then echo "MISSING $code $f"; rm -f "$tmp"; return; fi
  if ! cmp -s "$f" "$tmp"; then echo "DIFF $f"; fi
  rm -f "$tmp"
}
export -f one; export BASE
echo "$list" | xargs -P 10 -I{} bash -c 'one "$@"' _ {}
echo "checked $(echo "$list" | wc -l) files"
