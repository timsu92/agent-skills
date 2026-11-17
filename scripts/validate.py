#!/usr/bin/env python3
"""Structural checks for this marketplace repo.

Usage: python3 scripts/validate.py [--root DIR] [--base REF]

Every check returns a list of error strings that start with a path relative
to the repo root; an empty list means the check passed. --base REF also fails
when a plugin's content changed since REF without a version bump, because
Claude Code only ships an update to users when `version` changes.

docs/manual/dependencies.md must carry, for every dependency the plugins
declare, the table of which of our skills name which of its skills. The table
comes from check_third_party.skill_usage, the same reading the weekly PR uses,
so the page and the PR cannot disagree.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import urllib.parse
from pathlib import Path

from check_third_party import skill_usage

CLAUDE_MARKETPLACE = Path(".claude-plugin/marketplace.json")
MANIFEST = Path(".claude-plugin/plugin.json")
REQUIRED_FIELDS = ("name", "version", "description")
# Codex reads the Claude Code marketplace and manifest, so a second copy would
# only be a place for the same facts to drift apart.
NOT_ALLOWED = (Path(".agents/plugins/marketplace.json"),)
NOT_ALLOWED_IN_PLUGIN = (Path("plugin.json"), Path(".codex-plugin/plugin.json"))
FULL_SHA = re.compile(r"[0-9a-f]{40}")
FORBIDDEN_PATHS = ("/home/", "~/.claude/skills", "$HOME/.claude/skills")
DEPENDENCY_PAGE = Path("docs/manual/dependencies.md")

FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})")
INLINE_CODE = re.compile(r"(`+)(?!`)(.+?)(?<!`)\1(?!`)")
MD_LINK = re.compile(r"\]\(\s*<?([^()<>\s]+)>?(?:\s+\"[^\"]*\")?\s*\)")
WIKILINK = re.compile(r"!?\[\[([^\]]+)\]\]")
SCHEME = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]*:")


def _rel(root: Path, path: Path) -> str:
    try:
        return str(path.relative_to(root))
    except ValueError:
        return str(path)


def _repo_root(path: Path) -> Path:
    """The repo root for a path inside plugins/<p>/..., else the path's parent."""
    for parent in path.parents:
        if parent.name == "plugins":
            return parent.parent
    return path.parent


def _load_json(root: Path, path: Path, errors: list[str]) -> dict | None:
    try:
        data = json.loads(path.read_text())
    except FileNotFoundError:
        errors.append(f"{_rel(root, path)}: missing")
        return None
    except json.JSONDecodeError as exc:
        errors.append(f"{_rel(root, path)}: invalid JSON ({exc})")
        return None
    if not isinstance(data, dict):
        errors.append(f"{_rel(root, path)}: top level must be an object")
        return None
    return data


def _inside(root: Path, rel_path: str) -> Path | None:
    target = (root / rel_path).resolve()
    if target != root.resolve() and root.resolve() not in target.parents:
        return None
    return target


# --- frontmatter and markdown text -------------------------------------------

def split_frontmatter(text: str) -> tuple[dict[str, str], int]:
    """Top-level `key: value` pairs and the number of frontmatter lines.

    A value of `>` or `|` (with an optional chomping indicator) collects the
    indented lines that follow it.
    """
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}, 0
    fields: dict[str, str] = {}
    key = None
    block: list[str] | None = None
    for i, line in enumerate(lines[1:], start=1):
        if line.strip() == "---":
            if key is not None and block is not None:
                fields[key] = " ".join(block).strip()
            return fields, i + 1
        if block is not None and (line.startswith((" ", "\t")) or not line.strip()):
            block.append(line.strip())
            continue
        if key is not None and block is not None:
            fields[key] = " ".join(block).strip()
            key, block = None, None
        m = re.match(r"^([A-Za-z0-9_-]+):\s*(.*)$", line)
        if not m:
            continue
        name, value = m.group(1), m.group(2).strip()
        if re.fullmatch(r"[>|][+-]?", value):
            key, block = name, []
        else:
            fields[name] = value.strip("\"'")
    return {}, 0  # unterminated frontmatter


def body_lines(text: str) -> list[str]:
    """The file's lines with frontmatter blanked, so line numbers still match."""
    lines = text.splitlines()
    _, n = split_frontmatter(text)
    return [""] * n + lines[n:]


def strip_code(lines: list[str]) -> list[str]:
    """Blank fenced code blocks and inline code spans, keeping line numbers."""
    out: list[str] = []
    fence: str | None = None
    for line in lines:
        m = FENCE.match(line)
        if fence is None:
            if m:
                fence = m.group(1)
                out.append("")
                continue
            out.append(INLINE_CODE.sub(lambda c: " " * len(c.group(0)), line))
        else:
            if m and m.group(1)[0] == fence[0] and len(m.group(1)) >= len(fence) \
                    and not line.strip()[len(m.group(1)):].strip():
                fence = None
            out.append("")
    return out


# --- checks --------------------------------------------------------------------

def check_marketplaces(root: Path) -> list[str]:
    errors: list[str] = [f"{rel}: remove it; Codex reads {CLAUDE_MARKETPLACE}"
                         for rel in NOT_ALLOWED if (root / rel).exists()]
    claude = _load_json(root, root / CLAUDE_MARKETPLACE, errors)
    if claude is None:
        return errors
    for entry in claude.get("plugins", []):
        where = f"{CLAUDE_MARKETPLACE}: plugin {entry.get('name')!r}"
        source = entry.get("source")
        if isinstance(source, dict):
            errors += _check_third_party_source(where, source)
            continue
        if not isinstance(source, str) or not source.startswith("./"):
            errors.append(f"{where}: source must start with ./")
            continue
        target = _inside(root, source)
        if target is None or not target.is_dir():
            errors.append(f"{where}: source {source} is not a directory in the repo")
            continue
        if "version" in entry:
            errors.append(f"{where}: remove version, it lives only in the plugin manifest")
        manifest = _load_json(root, target / MANIFEST, [])
        if manifest and entry.get("description") != manifest.get("description"):
            errors.append(f"{where}: description differs from {_rel(root, target)}/{MANIFEST}")
    return errors


def _check_third_party_source(where: str, source: dict) -> list[str]:
    """A third-party entry follows releases (`ref`, a tag) or a branch (`sha`), never both.

    Both agents install `sha` and ignore `ref` when both are set, so a second
    field could only disagree with the one that counts.
    """
    has_ref, has_sha = bool(source.get("ref")), bool(source.get("sha"))
    if has_ref == has_sha:
        return [f"{where}: set either ref (follow releases) or sha (follow the branch)"
                + (", not both" if has_ref else "")]
    if has_sha and not FULL_SHA.fullmatch(source["sha"]):
        return [f"{where}: sha must be a full 40-character commit"]
    return []


def check_skill(skill_dir: Path) -> list[str]:
    root = _repo_root(skill_dir)
    skill_md = skill_dir / "SKILL.md"
    if not skill_md.is_file():
        return [f"{_rel(root, skill_dir)}: missing SKILL.md"]
    fields, n = split_frontmatter(skill_md.read_text())
    where = _rel(root, skill_md)
    if n == 0:
        return [f"{where}: missing frontmatter"]
    errors = []
    if fields.get("name") != skill_dir.name:
        errors.append(f"{where}: frontmatter name {fields.get('name')!r} must equal the directory name {skill_dir.name!r}")
    if not fields.get("description"):
        errors.append(f"{where}: frontmatter description is missing or empty")
    return errors


def _wikilink_exists(md_file: Path, target: str) -> bool:
    candidates = [target, f"{target}.md"]
    base = md_file.parent
    if any((base / c).exists() for c in candidates):
        return True
    # Obsidian also resolves a bare name anywhere in the vault; the plugin is the vault here.
    plugin = next((p for p in md_file.parents if p.parent.name == "plugins"), base)
    return any(next(plugin.rglob(Path(c).name), None) for c in candidates)


def check_links(md_file: Path) -> list[str]:
    root = _repo_root(md_file)
    errors = []
    for n, line in enumerate(strip_code(body_lines(md_file.read_text())), start=1):
        for m in MD_LINK.finditer(line):
            target = m.group(1)
            if target.startswith("#") or SCHEME.match(target):
                continue
            path = urllib.parse.unquote(target.split("#", 1)[0])
            if not (md_file.parent / path).exists():
                errors.append(f"{_rel(root, md_file)}:{n}: broken link {target}")
        for m in WIKILINK.finditer(line):
            target = m.group(1).split("|", 1)[0].split("#", 1)[0].rstrip("\\")
            if target and not _wikilink_exists(md_file, target):
                errors.append(f"{_rel(root, md_file)}:{n}: broken wikilink [[{m.group(1)}]]")
    return errors


def check_sibling_refs(plugin_dir: Path) -> list[str]:
    root = _repo_root(plugin_dir)
    skills_dir = plugin_dir / "skills"
    if not skills_dir.is_dir():
        return []
    names = sorted(p.name for p in skills_dir.iterdir() if p.is_dir())
    if not names:
        return []
    alt = "|".join(re.escape(n) for n in names)
    bare_code = re.compile(rf"`({alt})`")
    bare_command = re.compile(rf"(?<![\w./:-])/({alt})(?![\w/:-])")
    errors = []
    for md in sorted(skills_dir.rglob("*.md")):
        for n, line in enumerate(body_lines(md.read_text()), start=1):
            for pattern in (bare_code, bare_command):
                for m in pattern.finditer(line):
                    errors.append(f"{_rel(root, md)}:{n}: bare reference {m.group(0)}, "
                                  f"write {plugin_dir.name}:{m.group(1)}")
    return errors


def check_no_install_paths(md_file: Path) -> list[str]:
    root = _repo_root(md_file)
    errors = []
    for n, line in enumerate(md_file.read_text().splitlines(), start=1):
        for needle in FORBIDDEN_PATHS:
            if needle in line:
                errors.append(f"{_rel(root, md_file)}:{n}: install path {needle} "
                              f"(write <skill-dir>/<file> instead)")
    return errors


def check_plugin(plugin_dir: Path) -> list[str]:
    root = _repo_root(plugin_dir)
    where = _rel(root, plugin_dir)
    errors = [f"{where}/{rel}: remove it; Claude Code and Codex both read {MANIFEST}"
              for rel in NOT_ALLOWED_IN_PLUGIN if (plugin_dir / rel).exists()]
    manifest = _load_json(root, plugin_dir / MANIFEST, errors) or {}
    for field in REQUIRED_FIELDS:
        if not manifest.get(field) and (plugin_dir / MANIFEST).exists():
            errors.append(f"{where}/{MANIFEST}: {field} missing")
    if manifest.get("name") and manifest["name"] != plugin_dir.name:
        errors.append(f"{where}/{MANIFEST}: name {manifest['name']!r} must equal the directory name "
                      f"{plugin_dir.name!r}")

    skills_dir = plugin_dir / "skills"
    if skills_dir.is_dir():
        for skill in sorted(p for p in skills_dir.iterdir() if p.is_dir()):
            errors += check_skill(skill)
    for md in sorted(plugin_dir.rglob("*.md")):
        errors += check_links(md)
        errors += check_no_install_paths(md)
    errors += check_sibling_refs(plugin_dir)
    return errors


def _git(root: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True)


def check_version_bumped(root: Path, base: str) -> list[str]:
    errors = []
    plugins = root / "plugins"
    if not plugins.is_dir():
        return errors
    if _git(root, "rev-parse", "--verify", "--quiet", f"{base}^{{commit}}").returncode != 0:
        # Fail closed: an unknown base (a typo, or a shallow CI checkout without
        # the base branch) must not turn the check off silently.
        return [f"--base {base}: not a commit in this repo (shallow clone or typo?)"]
    for plugin_dir in sorted(p for p in plugins.iterdir() if p.is_dir()):
        manifest = f"plugins/{plugin_dir.name}/{MANIFEST}"
        old = _git(root, "show", f"{base}:{manifest}")
        if old.returncode != 0:
            continue  # new plugin: nothing to bump from
        changed = _git(root, "diff", "--name-only", base, "--", f"plugins/{plugin_dir.name}").stdout.split()
        changed += _git(root, "ls-files", "--others", "--exclude-standard",
                        f"plugins/{plugin_dir.name}").stdout.split()
        if not changed:
            continue
        try:
            old_version = json.loads(old.stdout).get("version")
            new_version = json.loads((root / manifest).read_text()).get("version")
        except (json.JSONDecodeError, FileNotFoundError):
            continue  # reported by check_plugin
        if old_version == new_version:
            errors.append(f"plugins/{plugin_dir.name}: content changed since {base} "
                          f"but version is still {new_version}; bump it so users get the update")
    return errors


def usage_table(dep_name: str, usage: dict[str, set[str]]) -> str:
    """The table of which of our skills name which `dep_name` skills, each
    linked to the 升級注意 section of its manual page."""
    users: dict[str, list[str]] = {}
    for ours in sorted(usage):
        for skill in usage[ours]:
            users.setdefault(skill, []).append(ours)
    rows = [f"| `{dep_name}` 的 skill | 我們用到它的 skill |", "|---|---|"]
    for skill in sorted(users):
        links = "、".join(
            f"[`{ours}`]({ours.replace(':', '/') if ':' in ours else ours + '/index'}.md#升級注意)"
            for ours in users[skill])
        rows.append(f"| `{dep_name}:{skill}` | {links} |")
    return "\n".join(rows) + "\n"


def check_dependency_page(root: Path) -> list[str]:
    deps: set[str] = set()
    for manifest in sorted((root / "plugins").glob(f"*/{MANIFEST}")):
        try:
            declared = json.loads(manifest.read_text()).get("dependencies", [])
        except json.JSONDecodeError:
            continue  # reported by check_plugin
        deps.update(d.split("@")[0] for d in declared if isinstance(d, str))
    if not deps:
        return []
    page = root / DEPENDENCY_PAGE
    if not page.is_file():
        return [f"{DEPENDENCY_PAGE}: missing; it lists which of our skills use "
                f"{', '.join(sorted(deps))}"]
    text = page.read_text()
    errors = []
    for dep in sorted(deps):
        table = usage_table(dep, skill_usage(root / "plugins", dep))
        if table not in text:
            errors.append(f"{DEPENDENCY_PAGE}: the `{dep}` table does not match the skills "
                          f"that name {dep}:<skill>; replace it with\n\n{table}")
    return errors


def validate(root: Path) -> list[str]:
    errors = check_marketplaces(root)
    plugins = root / "plugins"
    if plugins.is_dir():
        for plugin_dir in sorted(p for p in plugins.iterdir() if p.is_dir()):
            errors += check_plugin(plugin_dir)
        errors += check_dependency_page(root)
    return errors


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parent.parent)
    parser.add_argument("--base", help="git ref to compare plugin versions against")
    args = parser.parse_args(argv)
    root = args.root.resolve()
    errors = validate(root)
    if args.base:
        errors += check_version_bumped(root, args.base)
    for error in errors:
        print(error)
    if errors:
        print(f"\n{len(errors)} error(s)", file=sys.stderr)
        return 1
    print("validate: OK")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
