#!/usr/bin/env bash
# Install every plugin of this marketplace into the current Claude Code config
# and check what got installed.
#
#   bash scripts/install_test.sh <marketplace source>
#
# The source is anything `claude plugin marketplace add` accepts: a local
# checkout or a git URL. This adds marketplaces and installs plugins for the
# current user, so it refuses to run outside a throwaway environment: a CI
# runner (CI=true) or a container (/.dockerenv). Locally, use
# scripts/docker_test.sh, which runs this script in Docker.
set -euo pipefail

src=${1:?usage: install_test.sh <marketplace source>}
mkt=timsu92
scripts=$(cd "$(dirname "$0")" && pwd)

if [[ "${CI:-}" != true && ! -e /.dockerenv ]]; then
  echo "install_test: refusing to run outside CI or a container (it would edit your real ~/.claude)" >&2
  exit 2
fi

fail() {
  echo "install_test: FAIL: $*" >&2
  exit 1
}

# env_setup adds the official marketplace first too; the cross-marketplace
# dependencies of problem-router resolve against it.
claude plugin marketplace add https://github.com/anthropics/claude-plugins-official.git
claude plugin marketplace add "$src"
for plugin in problem-router doc-formats tools anatomy; do
  claude plugin install "$plugin@$mkt"
done

# pstack, superpowers and mattpocock-skills are not in the loop above: they
# have to come with problem-router.
list=$(claude plugin list --json)
for id in "problem-router@$mkt" "doc-formats@$mkt" "tools@$mkt" "anatomy@$mkt" "pstack@$mkt" \
  superpowers@claude-plugins-official mattpocock-skills@claude-plugins-official; do
  python3 -c '
import json, sys
plugins = {p["id"]: p for p in json.load(sys.stdin)}
p = plugins.get(sys.argv[1])
sys.exit(0 if p and p.get("enabled") else 1)
' "$id" <<<"$list" || fail "$id is not installed and enabled"
done

# `claude plugin details` prints "Skills (N)  a, b, c" in its inventory.
expect_skills() {
  local plugin=$1 expected=$2 actual
  actual=$(claude plugin details "$plugin@$mkt" | sed -n 's/^ *Skills ([0-9]*) *//p')
  [[ "$actual" == "$expected" ]] || fail "$plugin skills: expected '$expected', got '$actual'"
}
expect_skills problem-router "closing-a-plan, linting-a-manual, problem-router, setup-problem-router, upgrade-problem-router"
expect_skills doc-formats "checking-drawio-diagrams, generating-pdf-documents, writing-obsidian-markdown"
expect_skills tools "tmux"
expect_skills anatomy "anatomy"

# No list of skills for pstack, because upstream keeps adding some. This
# compares it with the pinned commit and with the names our skills use.
pstack_dir=$(python3 -c '
import json, sys
print(next(p["installPath"] for p in json.load(sys.stdin) if p["id"] == sys.argv[1]))
' "pstack@$mkt" <<<"$list")
python3 "$scripts/check_pstack.py" "$pstack_dir" || fail "the installed pstack is not what marketplace.json and our skills expect"

echo "install_test: OK"
