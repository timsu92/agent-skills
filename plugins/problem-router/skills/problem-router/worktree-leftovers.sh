#!/usr/bin/env bash
# worktree-leftovers.sh <worktree>
#
# Lists what exists only in that worktree, so that removing it would lose it for good. No output and exit 0 when there
# is nothing, exit 1 otherwise. Changes nothing. An error is printed to stdout like a leftover, because a check that
# could not run must not look like "nothing to lose".
set -uo pipefail

# Every submodule's git folder below a `modules` folder. They are stored by name, which can hold slashes and need not be
# the path. A part of a name may be called `config` or `objects` too, hence the file tests. Any one of the three signs is
# enough, so that git reports a damaged folder instead of nobody seeing it.
git_folders_below() {
  [ -d "$1" ] || return 0
  find "$1" -mindepth 1 -maxdepth 1 -type d | while IFS= read -r folder; do
    if [ -f "$folder/HEAD" ] || [ -f "$folder/config" ] || { [ -d "$folder/objects" ] && [ -d "$folder/refs" ]; }; then
      printf '%s\n' "$folder"
      git_folders_below "$folder/modules"
    else
      git_folders_below "$folder"
    fi
  done
}

leftovers() {
  cd "${1:?usage: worktree-leftovers.sh <worktree>}" || return
  local modules
  modules=$(git rev-parse --absolute-git-dir) || return
  modules=$modules/modules

  # Branches and tags are the main repo's, so only a commit on none of them is lost.
  git log --oneline --decorate -n 5 HEAD --not --branches --tags --remotes

  # Commits, branches, tags and stashes of submodules, which live in this worktree's own git data even when the
  # submodule is not checked out any more. `foreach` adds the ones whose .git is a folder in the working tree.
  {
    git_folders_below "$modules"
    git submodule --quiet foreach --recursive 'git rev-parse --absolute-git-dir' | while IFS= read -r folder; do
      printf '%s\n' "$folder"
      git_folders_below "$folder/modules"
    done
  } | sort -u | while IFS= read -r folder; do
    # --work-tree: the one in the submodule's config may be gone, and git would stop there.
    # FETCH_HEAD: a shallow submodule's commit is fetched by its id, so no remote branch holds it.
    git --git-dir="$folder" --work-tree=. log --oneline --decorate -n 5 --all HEAD \
      --not --remotes $(cut -f1 "$folder/FETCH_HEAD" 2>/dev/null) 2>&1 |
      while IFS= read -r line; do printf '%s: %s\n' "${folder#"$modules"/}" "$line"; done
  done

  git status --porcelain --ignored --untracked-files=normal --ignore-submodules=none
  git submodule --quiet foreach --recursive '
    git status --porcelain --ignored --untracked-files=normal |
      while IFS= read -r line; do printf "%s: %s\n" "$displaypath" "$line"; done'
  # `git status` does not show files in the folder of a submodule that is not initialised.
  git submodule status --recursive | sed -n 's/^-[^ ]* //p' | while IFS= read -r path; do
    [ ! -d "$path" ] || find "$path" -mindepth 1 -maxdepth 1
  done
}

found=$(leftovers "$@" 2>&1)
[ -z "$found" ] && exit 0
# Ignored files last: there can be thousands, and a reader who sees only the beginning must not miss the rest.
printf '%s\n' "$found" | LC_ALL=C awk '/^([^ ]+: )?!! / { ignored = ignored $0 "\n"; next } { print } END { printf "%s", ignored }'
exit 1
