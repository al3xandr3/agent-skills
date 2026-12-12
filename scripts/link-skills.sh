#!/usr/bin/env bash
# Link every skill in this repo into the local agent skill folders (macOS, Linux).
#
# For each skills/<category>/<name>/SKILL.md, creates a symlink <dest>/<name>
# pointing at this repo's skill folder, in each destination whose parent exists:
#   ~/.claude/skills       Claude Code
#   ~/.agents/skills       Codex, Copilot CLI and other Agent Skills harnesses
#   ~/.omp/agent/skills    oh-my-pi (omp)
# A `git pull` then updates every installed skill. Re-run after adding, removing
# or renaming a skill: links into this repo whose skill is gone are removed.
# A real folder, or a link that points somewhere else, with the same name is
# left alone and reported, so other installs and local work are never touched.
set -euo pipefail

repo="$(cd "$(dirname "$0")/.." && pwd -P)"

# True when link $1 points into this repo's skills folder.
owned() {
  case "$(readlink "$1")" in "$repo/skills/"*) return 0 ;; esac
  [ -e "$1" ] || return 1
  case "$(cd -P "$1" && pwd)" in "$repo/skills/"*) return 0 ;; esac
  return 1
}

for dest in "$HOME/.claude/skills" "$HOME/.agents/skills" "$HOME/.omp/agent/skills"; do
  [ -d "$(dirname "$dest")" ] || continue
  mkdir -p "$dest"

  # Remove links this script made for skills that no longer exist (the folder can
  # outlive its SKILL.md, for example when __pycache__ is left behind).
  for link in "$dest"/*; do
    if [ -L "$link" ] && [ ! -e "$link/SKILL.md" ] && owned "$link"; then
      rm "$link"
      echo "removed $link (skill gone)"
    fi
  done

  while IFS= read -r -d '' skill_md; do
    src="$(dirname "$skill_md")"
    target="$dest/$(basename "$src")"
    if [ -L "$target" ]; then
      if ! owned "$target"; then
        echo "warning: skipped $target (a link to $(readlink "$target"), not this repo)" >&2
        continue
      fi
    elif [ -e "$target" ]; then
      echo "warning: skipped $target (a real folder, not a link)" >&2
      continue
    fi
    ln -sfn "$src" "$target"
    echo "linked $target -> $src"
  done < <(find "$repo/skills" -name SKILL.md -print0)
done
