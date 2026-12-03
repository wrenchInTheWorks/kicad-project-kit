#!/usr/bin/env bash
# Copy the kit's skills from skills/ into .claude/skills/, where Claude Code
# finds them. skills/ is the source to edit; run this after any change.
# (Claude's remote file tools can't write into .claude/, so this step is yours.)
#
#   bash tools/install-skills.sh
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
mkdir -p "$ROOT/.claude/skills"
for d in "$ROOT"/skills/*/; do
  n="$(basename "$d")"
  rm -rf "$ROOT/.claude/skills/$n"
  cp -R "$d" "$ROOT/.claude/skills/$n"
  find "$ROOT/.claude/skills/$n" -name '__pycache__' -prune -exec rm -rf {} +
  echo "installed .claude/skills/$n"
done
