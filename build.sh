#!/usr/bin/env bash
# Repack the skill source into dist/codebase-audit.skill
#
# A .skill file is a zip archive whose single top-level entry is the skill directory.
# The zip is built from the repo root so that path stays exactly "codebase-audit/".
set -euo pipefail

cd "$(dirname "$0")"

SKILL_DIR=codebase-audit
OUT=dist/codebase-audit.skill

if [ ! -f "$SKILL_DIR/SKILL.md" ]; then
  echo "error: $SKILL_DIR/SKILL.md not found; run this from the repo" >&2
  exit 1
fi

# Delivered files are US English with zero em-dashes. Fail the build if one creeps in.
EMDASH=$(printf '\xe2\x80\x94')
if grep -rl -- "$EMDASH" "$SKILL_DIR" 2>/dev/null; then
  echo "error: em-dash found in the files listed above" >&2
  exit 1
fi

mkdir -p dist
rm -f "$OUT"
zip -q -r -X "$OUT" "$SKILL_DIR" \
  -x '*.DS_Store' -x '*/._*' -x '*/__pycache__/*' -x '*.pyc'

echo "built $OUT ($(wc -c < "$OUT") bytes)"
unzip -l "$OUT"
