#!/usr/bin/env bash
# Link every skill in this repo into the local agent skill folders (macOS, Linux).
#
# For each skills/<category>/<name>/SKILL.md, creates a symlink <dest>/<name>
# pointing at this repo's skill folder, in each destination whose parent exists:
#   ~/.claude/skills       Claude Code
#   ~/.agents/skills       Codex, Copilot CLI and other Agent Skills harnesses
#   ~/.omp/agent/skills    oh-my-pi (omp)
# A `git pull` then updates every installed skill. Re-run after adding, removing
# or renaming a skill. A real folder (not a link) with the same name is left
# alone and reported, so local work is never deleted.
set -euo pipefail

repo="$(cd "$(dirname "$0")/.." && pwd)"

for dest in "$HOME/.claude/skills" "$HOME/.agents/skills" "$HOME/.omp/agent/skills"; do
  [ -d "$(dirname "$dest")" ] || continue
  mkdir -p "$dest"
  while IFS= read -r -d '' skill_md; do
    src="$(dirname "$skill_md")"
    target="$dest/$(basename "$src")"
    if [ -e "$target" ] && [ ! -L "$target" ]; then
      echo "warning: skipped $target (a real folder, not a link)" >&2
      continue
    fi
    ln -sfn "$src" "$target"
    echo "linked $target -> $src"
  done < <(find "$repo/skills" -name SKILL.md -print0)
done
