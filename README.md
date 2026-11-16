# agent-skills

A plugin marketplace of personal agent skills for Claude Code and Codex. Each
plugin groups skills that are used together, so you install only the groups you
need. Third-party skills are listed by pointing at their own repository at a
fixed commit, never copied.

## Install

The repository is private for now. Both agents fetch it over HTTPS, so git on
your machine needs GitHub credentials first, for example with
`gh auth login` followed by `gh auth setup-git`.

### Claude Code

```bash
# problem-router depends on plugins from the official marketplace, so add it first.
claude plugin marketplace add https://github.com/anthropics/claude-plugins-official.git
claude plugin marketplace add https://github.com/timsu92/agent-skills.git
claude plugin install problem-router@timsu92-agent-skills
claude plugin install doc-formats@timsu92-agent-skills
claude plugin install anatomy@timsu92-agent-skills
```

Installing `problem-router` installs `superpowers` and `mattpocock-skills` from
`claude-plugins-official` with it. Without that marketplace added, the install
succeeds but `problem-router` fails to load because its dependencies are
missing.

### Codex

```bash
codex plugin marketplace add https://github.com/timsu92/agent-skills.git
codex plugin add problem-router@timsu92-agent-skills
codex plugin add doc-formats@timsu92-agent-skills
```

Codex ignores plugin dependencies, so install the two that `problem-router`
needs yourself, from Codex's curated marketplace:

```bash
codex plugin add superpowers@openai-curated-remote
codex plugin add mattpocock-skills@openai-curated-remote
```

`anatomy` is not listed for Codex: Codex installs it from a marketplace but
does not load a `SKILL.md` that sits at a repository's root. Clone it into a
skill directory instead:

```bash
git clone https://github.com/wheresryan22/anatomy.git ~/.agents/skills/anatomy
```

The tests behind these notes are in
[docs/spikes/2026-11-16-codex-plugin-format.md](docs/spikes/2026-11-16-codex-plugin-format.md).

## Plugins

| Plugin | Skills | Depends on |
|---|---|---|
| `problem-router` | `problem-router`, `setup-problem-router`, `closing-a-plan`, `linting-a-manual` | `superpowers`, `mattpocock-skills` |
| `doc-formats` | `writing-obsidian-markdown`, `checking-drawio-diagrams`, `generating-pdf-documents` | none |

Skills are named `<plugin>:<skill>` once installed, for example
`problem-router:closing-a-plan`, in both Claude Code and Codex.

## Third-party entries

| Name | Source | Pinned commit | License |
|---|---|---|---|
| `anatomy` | [wheresryan22/anatomy](https://github.com/wheresryan22/anatomy) | `1482e8469b0a9e0d8cc18ea2740a01423d29ae80` | MIT |

Every Monday, the `check-third-party` workflow compares each pinned commit with
the upstream default branch. When upstream has moved, it opens a pull request
that bumps the commit, with the commit list and a compare link, or updates the
pull request that is already open. The same workflow watches the major version
of `superpowers` and `mattpocock-skills` against `tested-dependencies.json` and
opens a pull request when a new major appears. Dependencies carry no version
range, because a range only resolves against `<plugin>--v<version>` git tags,
which those projects do not publish.

## Development

```bash
python3 -m unittest discover -s tests   # unit tests for the scripts
python3 scripts/validate.py             # manifests, skills, links
bash scripts/docker_test.sh             # install every plugin in a fresh container
bash scripts/docker_test.sh --remote    # same, from GitHub at the current branch
```

- Change anything under `plugins/<name>/` and you must raise `version` in both
  `plugins/<name>/plugin.json` and `plugins/<name>/.claude-plugin/plugin.json`.
  Claude Code only delivers an update when the version changes, and CI fails a
  pull request that forgets it
- Inside a skill, refer to a sibling skill as `<plugin>:<skill>`, and to its own
  files as `<skill-dir>/<file>` (the directory that holds the `SKILL.md`), never
  by an absolute path
- `scripts/install_test.sh` installs plugins into the current user's Claude
  Code config, so it only runs in CI or inside a container

## License

MIT, see [LICENSE](LICENSE). Third-party entries keep their own licenses.
