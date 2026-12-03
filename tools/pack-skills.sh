#!/usr/bin/env bash
# Package each skill in skills/ as a ZIP for the Claude app
# (Customize > Skills > + > Upload a skill). Claude Code needs no packaging:
# it loads .claude/skills/ from the project automatically.
#
#   bash tools/pack-skills.sh        ->  dist/<skill-name>.zip
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
mkdir -p "$ROOT/dist"
cd "$ROOT/skills"
for d in */; do
  n="${d%/}"
  rm -f "$ROOT/dist/$n.zip"
  zip -qr "$ROOT/dist/$n.zip" "$n" -x '*/__pycache__/*' '*.DS_Store' '*.pyc'
  echo "dist/$n.zip"
done
