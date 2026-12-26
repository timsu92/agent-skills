#!/usr/bin/env bash
# worktree-leftovers.sh <worktree>
#
# Lists what exists only in that worktree, so that removing it would lose it for good. No output and exit 0 when there
# is nothing, exit 1 otherwise. Changes nothing. An error is printed to stdout like a leftover, because a check that
# could not run must not look like "nothing to lose".
set -uo pipefail

leftovers() {
  cd "${1:?usage: worktree-leftovers.sh <worktree>}" || return
  git status --porcelain --ignored --untracked-files=normal --ignore-submodules=none

  # A submodule's commits, branches and stashes live in this worktree's own git data, and `git status` above does not
  # show them.
  git submodule --quiet foreach --recursive '
    {
      git status --porcelain --ignored --untracked-files=normal
      git log --oneline -n 5 --branches HEAD --not --remotes
      git stash list
    } | while IFS= read -r line; do printf "%s: %s\n" "$displaypath" "$line"; done'

  # `foreach` skips a submodule that is not initialised. Files put into its folder are invisible to `git status`, and
  # one that was initialised before still has its git data here.
  modules=$(git rev-parse --git-path modules)
  git submodule status --recursive | sed -n 's/^-[^ ]* //p' | while IFS= read -r path; do
    find "$path" "$modules/$path" -mindepth 1 -maxdepth 1 2>/dev/null
  done
}

found=$(leftovers "$@" 2>&1)
[ -z "$found" ] && exit 0
printf '%s\n' "$found"
exit 1
