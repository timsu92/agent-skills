#!/usr/bin/env bash
# Install every plugin of this marketplace into the current Codex config and
# check that Codex read the Claude Code manifests.
#
#   bash scripts/codex_install_test.sh <marketplace dir>
#
# This repo has no Codex-only marketplace or manifest: Codex reads
# .claude-plugin/marketplace.json and plugins/<name>/.claude-plugin/plugin.json.
# This test fails if a Codex release stops doing that. It needs no Codex login,
# because it never asks the model anything. Codex names a plugin's cache
# directory after the manifest version, so finding every SKILL.md under
# <cache>/<plugin>/<version>/ shows the manifest was read.
#
# Like install_test.sh it edits the current user's config, so it only runs in
# CI (CI=true) or a container (/.dockerenv).
set -euo pipefail

src=${1:?usage: codex_install_test.sh <marketplace dir>}

if [[ "${CI:-}" != true && ! -e /.dockerenv ]]; then
  echo "codex_install_test: refusing to run outside CI or a container (it would edit your real ~/.codex)" >&2
  exit 2
fi

fail() {
  echo "codex_install_test: FAIL: $*" >&2
  exit 1
}

mkt=$(python3 -c 'import json, sys; print(json.load(open(sys.argv[1]))["name"])' "$src/.claude-plugin/marketplace.json")
names() { # $1: "local" or "all"
  python3 -c 'import json, sys
plugins = json.load(open(sys.argv[1]))["plugins"]
print(" ".join(p["name"] for p in plugins if sys.argv[2] == "all" or isinstance(p["source"], str)))' \
    "$src/.claude-plugin/marketplace.json" "$1"
}
plugins=$(names all)
local_plugins=" $(names local) "

codex plugin marketplace add "$src"
for plugin in $plugins; do
  codex plugin add "$plugin@$mkt"
done

list=$(codex plugin list)
cache=${CODEX_HOME:-$HOME/.codex}/plugins/cache/$mkt
for plugin in $plugins; do
  grep -Eq "^$plugin@$mkt +installed, enabled" <<<"$list" || fail "$plugin@$mkt is not installed and enabled"
  [[ "$local_plugins" == *" $plugin "* ]] || continue # third-party entry: installing it is the check
  manifest=$src/plugins/$plugin/.claude-plugin/plugin.json
  [[ -f "$manifest" ]] || fail "$plugin: $manifest is missing"
  version=$(python3 -c 'import json, sys; print(json.load(open(sys.argv[1]))["version"])' "$manifest")
  [[ -d "$cache/$plugin/$version" ]] || fail "$plugin: no cache for version $version, so Codex did not read $manifest"
  for skill in "$src/plugins/$plugin/skills"/*/; do
    name=$(basename "$skill")
    [[ -f "$cache/$plugin/$version/skills/$name/SKILL.md" ]] || fail "$plugin: skill $name missing from the Codex cache"
  done
done
python3 "$src/scripts/check_pstack.py" "$(echo "$cache"/pstack/*/)" ||
  fail "the installed pstack is not what marketplace.json and our skills expect"
echo "codex_install_test: OK"
