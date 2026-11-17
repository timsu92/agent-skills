#!/usr/bin/env bash
# Run scripts/install_test.sh in a fresh Docker container, so the real
# ~/.claude is never touched. The container has no ~/.ssh, so every git source
# must work over HTTPS.
#
#   bash scripts/docker_test.sh            # this checkout, mounted read-only
#   bash scripts/docker_test.sh --remote   # the GitHub repo at the current branch
#   bash scripts/docker_test.sh --codex    # this checkout, installed into Codex
#
# --remote needs `gh auth login` on the host: the token goes into the container
# as an environment variable only, and git reads it through a credential helper.
set -euo pipefail

# The latest Claude Code, like CI. Tagging the image by version keeps the
# Docker cache until the next release.
claude_version=$(curl -fsS https://downloads.claude.ai/claude-code-releases/latest)
echo "Claude Code $claude_version"
image=agent-skills-test:claude-$claude_version
repo=$(cd "$(dirname "$0")/.." && pwd)

docker build -q -t "$image" - >/dev/null <<EOF
FROM ubuntu:24.04
RUN apt-get update -qq && apt-get install -y -qq curl ca-certificates git python3 >/dev/null \\
 && rm -rf /var/lib/apt/lists/*
RUN curl -fsSL https://claude.ai/install.sh | bash -s $claude_version >/dev/null 2>&1
ENV PATH=/root/.local/bin:\$PATH
EOF

if [[ "${1:-}" == --codex ]]; then
  # The latest Codex, like CI: the test is there to notice a new release that
  # stops reading the Claude Code files. Tagging the image by version keeps the
  # Docker cache until the next release.
  codex_version=$(curl -fsS https://registry.npmjs.org/@openai/codex/latest |
    python3 -c 'import json, sys; print(json.load(sys.stdin)["version"])')
  echo "Codex $codex_version"
  codex_image=agent-skills-codex:$codex_version
  docker build -q -t "$codex_image" - >/dev/null <<EOF
FROM ubuntu:24.04
RUN apt-get update -qq && apt-get install -y -qq curl ca-certificates git python3 >/dev/null \\
 && curl -fsSL https://deb.nodesource.com/setup_22.x | bash - >/dev/null 2>&1 \\
 && apt-get install -y -qq nodejs >/dev/null && npm install -g @openai/codex@$codex_version >/dev/null 2>&1 \\
 && rm -rf /var/lib/apt/lists/*
EOF
  docker run --rm -v "$repo":/src:ro "$codex_image" bash -c '
    cp -r /src /repo && bash /repo/scripts/codex_install_test.sh /repo'
  exit
fi

if [[ "${1:-}" == --remote ]]; then
  branch=$(git -C "$repo" rev-parse --abbrev-ref HEAD)
  GH_TOKEN=$(gh auth token) docker run --rm -e GH_TOKEN -v "$repo":/repo:ro "$image" bash -c '
    git config --global credential.https://github.com.helper \
      "!f() { echo username=x-access-token; echo \"password=\$GH_TOKEN\"; }; f"
    bash /repo/scripts/install_test.sh "https://github.com/timsu92/agent-skills.git#'"$branch"'"'
else
  # Copy the checkout so nothing in the container can write to it.
  docker run --rm -v "$repo":/src:ro "$image" bash -c '
    cp -r /src /repo && bash /repo/scripts/install_test.sh /repo'
fi
