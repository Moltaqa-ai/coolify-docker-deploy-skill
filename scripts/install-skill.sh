#!/usr/bin/env bash
# Install coolify-docker-deploy into project agent skill folders.
# Copies runtime skill files only (excludes tests/ and evals/).
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SKILL_SRC="$ROOT/skills/coolify-docker-deploy"
TARGET_ROOT="${1:-.}"

if [[ ! -f "$SKILL_SRC/SKILL.md" ]]; then
  echo "error: skill not found at $SKILL_SRC" >&2
  exit 1
fi

copy_skill() {
  local dest="$1"
  mkdir -p "$(dirname "$dest")"
  rm -rf "$dest"
  mkdir -p "$dest"
  if command -v rsync >/dev/null 2>&1; then
    rsync -a \
      --exclude 'tests/' \
      --exclude 'evals/' \
      --exclude '__pycache__/' \
      --exclude '.pytest_cache/' \
      --exclude '*.pyc' \
      "$SKILL_SRC/" "$dest/"
  else
    cp -R "$SKILL_SRC/." "$dest/"
    rm -rf "$dest/tests" "$dest/evals"
    find "$dest" -type d -name '__pycache__' -prune -exec rm -rf {} + 2>/dev/null || true
  fi
}

AGENTS_DEST="$TARGET_ROOT/.agents/skills/coolify-docker-deploy"
CLAUDE_DEST="$TARGET_ROOT/.claude/skills/coolify-docker-deploy"

copy_skill "$AGENTS_DEST"
copy_skill "$CLAUDE_DEST"

echo "Installed coolify-docker-deploy (runtime files only; tests/evals excluded)"
echo "  Cursor / Antigravity / Codex: $AGENTS_DEST"
echo "  Claude Code:                  $CLAUDE_DEST"
echo "Trigger: /coolify-docker-deploy"
echo "Validate: python3 $AGENTS_DEST/scripts/validate_deploy.py ."
