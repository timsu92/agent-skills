#!/usr/bin/env bash
# open-owner.sh with the real tmux, zsh and Claude Code, in Docker and without network, behind a fake Messages API.
# Not part of the unit tests, so run it when open-owner.sh or Claude Code changes. The first run downloads Claude Code.
#
#   bash tests/problem-router/problem-router/open-owner-real/run.sh [Claude Code version] [case...]
#
# Without a version it takes the latest one. `cases.py` lists the cases.
set -euo pipefail
version=${1:-latest}
[ "$version" != latest ] || version=$(curl -fsS https://downloads.claude.ai/claude-code-releases/latest)
echo "Claude Code $version"
image=agent-skills-open-owner:$version
repo=$(cd "$(dirname "$0")/../../../.." && pwd)
docker build -q -t "$image" - >/dev/null <<EOF
FROM ubuntu:24.04
RUN apt-get update -qq && apt-get install -y -qq curl ca-certificates git python3 tmux zsh >/dev/null \\
 && rm -rf /var/lib/apt/lists/* && useradd -m -s /usr/bin/zsh tester
USER tester
RUN curl -fsSL https://claude.ai/install.sh | bash -s $version >/dev/null 2>&1
ENV PATH=/home/tester/.local/bin:/usr/local/bin:/usr/bin:/bin LANG=C.UTF-8 TERM=xterm-256color PYTHONDONTWRITEBYTECODE=1
EOF

cases=("${@:2}")
[ ${#cases[@]} -gt 0 ] || mapfile -t cases < <(sed -n 's/^def case_\(.*\)():$/\1/p' "$(dirname "$0")/cases.py")
logs=$(mktemp -d)
trap 'rm -rf "$logs"' EXIT
for case in "${cases[@]}"; do
  docker run --rm --hostname open-owner-real --network none -v "$repo":/repo:ro -w /home/tester "$image" \
    python3 /repo/tests/problem-router/problem-router/open-owner-real/cases.py "$case" >"$logs/$case" 2>&1 &
  pids[$!]=$case
done
failed=0
for pid in "${!pids[@]}"; do
  if wait "$pid"; then echo "PASS ${pids[pid]}"; else failed=1; echo "FAIL ${pids[pid]}"; sed 's/^/    /' "$logs/${pids[pid]}"; fi
done
exit $failed
