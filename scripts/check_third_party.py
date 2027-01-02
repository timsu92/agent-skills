#!/usr/bin/env python3
"""Weekly check for third-party entries and dependency major versions.

Usage: python3 scripts/check_third_party.py [--root DIR] [--dry-run] [--verify]
       python3 scripts/check_third_party.py --track NAME

1. Each third-party entry in .claude-plugin/marketplace.json follows either
   upstream releases (`ref`, a release tag) or the default branch (`sha`).
   --track NAME sets that once, when an entry is added: the latest release if
   upstream publishes any, else the branch head. When the followed upstream
   moves past the pin, open a PR on `third-party/<name>` that bumps `ref` or
   `sha`, or update the PR already open. A release older than the pinned one
   is never proposed, nor is a prerelease. An entry with `path` installs one
   folder of a repo, so only a change inside that folder counts.
2. tested-dependencies.json records the version and commit of each dependency
   problem-router was tested against. When claude-plugins-official serves a
   different commit, open (or update) a PR on `dependency/<name>` that lists
   which of our skills use it, the release notes and the commits in between.
   A new major version gets a warning, since it may carry breaking changes.
   The update reaches users either way (there is no version range), so the PR
   is a review reminder, not a gate.

--verify runs validate.py and install_test.sh on the changed tree (CI only)
and writes the result into the PR. It never runs a file that came from
upstream, because nobody has read the new version yet and the workflow's token
can write to this repo. Exit status is 1 when any entry could not
be checked, so a vanished upstream shows up as a failed run.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

MARKETPLACE = ".claude-plugin/marketplace.json"
TESTED = "tested-dependencies.json"
OFFICIAL_REPO = "anthropics/claude-plugins-official"
MARKER = re.compile(r"<!-- check-third-party target: (\S+) -->")
BOT_EMAIL = "41898282+github-actions[bot]@users.noreply.github.com"
MENTION = re.compile(r"@(?=[A-Za-z0-9])")
RELEASE_NOTE_LIMIT = 3000
RELEASE_NOTES_TOTAL = 30000
COMMIT_LIMIT = 50
FILE_LIMIT = 300
GITHUB_URL = re.compile(r"^https://github\.com/([^/]+/[^/]+?)(?:\.git)?/?$")


@dataclass
class ThirdParty:
    name: str
    owner_repo: str
    clone_url: str
    sha: str | None  # follows the default branch
    ref: str | None = None  # follows releases: the pinned release tag
    path: str | None = None  # the plugin is this folder of the repo, not the whole repo


@dataclass
class FolderChange:
    """`commits` and `files` have the shape of GitHub's compare response, with
    file names relative to the folder."""
    head: str  # the last commit on the default branch that changed the folder
    commits: list[dict]
    files: list[dict]
    parts: dict[str, str]  # see plugin_parts
    old_version: str | None
    new_version: str | None


@dataclass
class Dependency:
    id: str
    tested: str
    tested_sha: str
    current: str
    current_sha: str
    owner_repo: str

    @property
    def name(self) -> str:
        return self.id.split("@", 1)[0]

    @property
    def target(self) -> str:
        """The new version, or the new commit when the version did not change."""
        return self.current if self.current != self.tested else self.current_sha[:7]


# --- pure helpers ---------------------------------------------------------------

def _third_party(entry: dict) -> ThirdParty | None:
    source = entry.get("source")
    if not isinstance(source, dict):
        return None
    try:
        owner_repo = _owner_repo(source)
    except ValueError:
        return None
    return ThirdParty(entry["name"], owner_repo, f"https://github.com/{owner_repo}.git",
                      source.get("sha"), source.get("ref"), source.get("path"))


def find_third_party(marketplace: dict) -> list[ThirdParty]:
    found = map(_third_party, marketplace.get("plugins", []))
    return [tp for tp in found if tp and (tp.sha or tp.ref)]


def repin(text: str, name: str, field: str, new: str) -> str:
    """marketplace.json with one field of `name`'s source changed and every other byte kept."""
    wanted = json.loads(text)
    source = next(p for p in wanted["plugins"] if p["name"] == name)["source"]
    old, source[field] = json.dumps(source[field]), new
    for m in re.finditer(re.escape(old), text):
        changed = text[:m.start()] + json.dumps(new) + text[m.end():]
        if json.loads(changed) == wanted:
            return changed
    raise ValueError(f"{name}: cannot find {old} in {MARKETPLACE}")


def _owner_repo(source: dict) -> str:
    if source.get("source") == "github" and source.get("repo"):
        return source["repo"]
    m = GITHUB_URL.match(source.get("url", ""))
    if not m:
        raise ValueError(f"not a GitHub source: {source}")
    return m.group(1)


def branch_name(name: str) -> str:
    return f"third-party/{name}"


def marker(target: str) -> str:
    return f"<!-- check-third-party target: {target} -->"


def read_target(body: str) -> str | None:
    m = MARKER.search(body or "")
    return m.group(1) if m else None


def quiet_mentions(text: str) -> str:
    """Break @handles so GitHub does not notify people named in upstream text."""
    return MENTION.sub("@\u200b", text)


def render_commits(compare: dict) -> list[str]:
    commits = compare.get("commits", [])
    lines = [f"- {c['sha'][:7]} {quiet_mentions(c['commit']['message'].splitlines()[0])}"
             for c in commits[:COMMIT_LIMIT]]
    if len(commits) > COMMIT_LIMIT:
        lines.append(f"- ……另外 {len(commits) - COMMIT_LIMIT} 個 commit 見上面的差異連結")
    return lines


def latest_release(releases: list[dict]) -> dict | None:
    return next((r for r in releases if not r.get("prerelease")), None)


def is_major_bump(old_tag: str, new_tag: str) -> bool:
    try:
        return major(new_tag) > major(old_tag)
    except ValueError:
        return False


def releases_in(compare: dict, releases: list[dict]) -> list[dict]:
    """Releases whose tag points at a commit in this update's range."""
    shas = {c["sha"] for c in compare.get("commits", [])}
    return [r for r in releases if r["sha"] in shas]


def render_files(files: list[dict]) -> list[str]:
    lines = [f"- `{f['filename']}`" for f in files[:FILE_LIMIT]]
    if len(files) > FILE_LIMIT:
        lines.append(f"- ……另外 {len(files) - FILE_LIMIT} 個檔案見上面的差異連結")
    return lines


def render_release_notes(releases: list[dict]) -> list[str]:
    lines: list[str] = []
    total = 0
    for i, r in enumerate(releases):
        body = r.get("body") or ""
        if len(body) > RELEASE_NOTE_LIMIT:
            body = body[:RELEASE_NOTE_LIMIT] + "\n\n……(已截斷，完整內容見上面的連結)"
        if total + len(body) > RELEASE_NOTES_TOTAL:
            lines.append(f"另外 {len(releases) - i} 個 release 沒有列出，見上游的 release 頁面。")
            break
        total += len(body)
        quoted = [f"> {line}" if line else ">" for line in quiet_mentions(body).splitlines()]
        lines += ["<details>", f"<summary>{r['tag']}</summary>", "", f"[GitHub 上的 release]({r['url']})", "",
                  *quoted, "", "</details>", ""]
    return lines


def render_unrun_code(tp: ThirdParty) -> list[str]:
    if tp.name != "pstack":  # the only entry whose files a test of ours runs
        return []
    return ["## 合併前要在本機跑一次安裝測試", "",
            "這一版的 `log.sh` (寫進度檔的腳本) 還沒執行過，因為每週檢查的環境有可以寫入這個 repo 的 token，"
            "所以那裡的驗證只比對裝到的檔案，不執行上游的程式。下面這一行會在 Docker 裡安裝這個分支，"
            "並用 `log.sh` 寫一列紀錄，確認欄位沒有變：", "",
            "```bash", f"gh pr checkout {branch_name(tp.name)} && bash scripts/docker_test.sh", "```", ""]


def render_pr_body(tp: ThirdParty, old_sha: str, new: str, compare: dict, releases: list[dict],
                   release: dict | None = None, major_bump: bool = False, folder: FolderChange | None = None,
                   usage: dict[str, set[str]] | None = None) -> str:
    if release:
        lines = [f"上游 `{tp.owner_repo}` 發佈了新的 release `{release['tag']}`。"]
    elif folder:
        lines = [f"上游 `{tp.owner_repo}` 的 `{tp.path}` 在釘選的 commit 之後有變動。"]
    else:
        lines = [f"上游 `{tp.owner_repo}` 的預設分支在釘選的 commit 之後有新的 commit。"]
    if folder:
        lines[0] += f"我們只安裝 `{tp.path}` 這個資料夾，所以下面只列動到它的 commit 與檔案。"
    lines.append("")
    if major_bump:
        lines += ["> [!WARNING]", "> 這是 major 版本更新，可能有 breaking change。", ""]
    if folder and folder.new_version and folder.old_version == folder.new_version:
        lines += ["> [!WARNING]",
                  f"> 上游沒有調版本號 (仍是 {folder.new_version})，所以已經裝過的機器不會更新到這個 commit，"
                  "只有第一次安裝的會拿到。", ""]
    lines += [
        f"- 目前釘選：`{tp.ref}` (`{old_sha}`)" if release else f"- 目前釘選：`{old_sha}`",
        f"- 更新到：`{release['tag']}` (`{new}`)" if release else f"- 更新到：`{new}`",
        f"- 差異：https://github.com/{tp.owner_repo}/compare/{old_sha}...{new}",
    ]
    if folder:
        lines.append(f"- 這個資料夾的 commit 紀錄：https://github.com/{tp.owner_repo}/commits/{new}/{tp.path}")
    lines.append("")
    lines += render_unrun_code(tp)
    if folder:
        lines += render_usage(tp.name, usage or {}, folder.parts, folder.files)
    notes = render_release_notes(releases_in(compare, releases))
    if notes:
        lines += ["## Release notes", "", *notes]
    changes = {"commits": folder.commits, "files": folder.files} if folder else compare
    lines += ["## Commits", "", *render_commits(changes), "", "## 變更的檔案", ""]
    lines += render_files(changes.get("files", []))
    return "\n".join(lines) + "\n"


def major(version: str) -> int:
    return int(version.lstrip("v").split(".")[0])


def skill_usage(plugins_dir: Path, dep_name: str) -> dict[str, set[str]]:
    """Which dependency skills each of our skills names, as `<dep_name>:<skill>`."""
    pattern = re.compile(rf"\b{re.escape(dep_name)}:([A-Za-z0-9_-]+)")
    usage: dict[str, set[str]] = {}
    for md in sorted(plugins_dir.rglob("*.md")):
        found = set(pattern.findall(md.read_text()))
        if not found:
            continue
        parts = md.relative_to(plugins_dir).parts
        ours = f"{parts[0]}:{parts[2]}" if len(parts) > 3 and parts[1] == "skills" else parts[0]
        usage.setdefault(ours, set()).update(found)
    return usage


def skill_users(usage: dict[str, set[str]]) -> dict[str, list[str]]:
    """skill_usage turned around: each dependency skill, with which of ours name it, sorted."""
    users: dict[str, list[str]] = {}
    for ours in sorted(usage):
        for skill in usage[ours]:
            users.setdefault(skill, []).append(ours)
    return users


# What the PR and docs/manual/dependencies.md say for a dependency no skill of ours names.
NO_USERS = "我們的 skill 都沒有直接引用它。"


def plugin_parts(manifest: dict, files: list[str]) -> dict[str, str]:
    """What `<plugin>:<name>` can refer to: skill or agent name -> its path in the plugin.

    Claude Code loads skills/<name>/ even when the manifest lists skills, and
    the list is the only way to find the ones nested deeper.
    """
    parts = {m.group(1): f for f in files if (m := re.fullmatch(r"agents/([^/]+)\.md", f))}
    parts |= {m.group(1): f"skills/{m.group(1)}" for f in files
              if (m := re.fullmatch(r"skills/([^/]+)/SKILL\.md", f))}
    if isinstance(manifest.get("skills"), list):
        parts |= {PurePosixPath(p).name: PurePosixPath(p).as_posix() for p in manifest["skills"]}
    return parts


def skill_change(skill: str, paths: dict[str, str], files: list[dict]) -> str:
    if skill not in paths:
        return "新版沒有這個 skill"
    path = paths[skill].rstrip("/")
    changed = any(f["filename"] == path or f["filename"].startswith(path + "/") for f in files)
    return "有修改" if changed else "沒有修改"


def render_usage(name: str, usage: dict[str, set[str]], paths: dict[str, str], files: list[dict]) -> list[str]:
    lines = ["## 用到它的 skill", ""]
    if usage:
        users = skill_users(usage)
        order = ["新版沒有這個 skill", "有修改", "沒有修改"]
        rows = sorted(users, key=lambda s: (order.index(skill_change(s, paths, files)), s))
        lines += ["| 用到的 skill | 這次的變化 | 我們哪些 skill 用到 |", "|---|---|---|"]
        lines += [f"| `{name}:{s}` | {skill_change(s, paths, files)} | {'、'.join(f"`{o}`" for o in users[s])} |" for s in rows]
    else:
        lines.append(NO_USERS)
    return [*lines, ""]


def render_dependency_body(dep: Dependency, compare: dict, paths: dict[str, str], usage: dict[str, set[str]],
                           releases: list[dict]) -> str:
    to = dep.current if dep.current != dep.tested else f"{dep.current} 之後的 commit `{dep.current_sha[:7]}`"
    lines = [f"claude-plugins-official 上的 `{dep.id}` 從測試過的 {dep.tested} 更新到 {to}。", ""]
    if major(dep.current) > major(dep.tested):
        lines += ["> [!WARNING]",
                  "> 這是 major 版本更新，可能有 breaking change，請逐一檢查下面用到它的 skill。", ""]
    lines += [
        "依賴沒有寫版本範圍，所以這個版本已經透過官方 marketplace 的自動更新送到各台機器上。"
        "合併這個 PR 代表確認我們的 plugin 在新版本上能正常運作。",
        "",
        f"- 差異：https://github.com/{dep.owner_repo}/compare/{dep.tested_sha}...{dep.current_sha}",
        "",
    ]
    lines += render_usage(dep.name, usage, paths, compare.get("files", []))
    notes = render_release_notes(releases_in(compare, releases))
    if notes:
        lines += ["## Release notes", "", *notes]
    lines += ["## Commits", "", *render_commits(compare)]
    return "\n".join(lines) + "\n"


# --- GitHub and git ---------------------------------------------------------------

def _run(*cmd: str, cwd: Path | None = None) -> str:
    result = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"{' '.join(cmd[:3])} failed: {result.stderr.strip()}")
    return result.stdout


class Gh:
    """Every call that leaves this process. Tests replace it with a fake."""

    def __init__(self, root: Path):
        self.root = root

    def _raw(self, owner_repo: str, path: str, ref: str) -> str:
        return _run("gh", "api", f"repos/{owner_repo}/contents/{path}?ref={ref}",
                    "-H", "Accept: application/vnd.github.raw")

    def upstream_head(self, tp: ThirdParty) -> str:
        return _run("git", "ls-remote", tp.clone_url, "HEAD").split()[0]

    def compare(self, owner_repo: str, old: str, new: str) -> dict:
        return json.loads(_run("gh", "api", f"repos/{owner_repo}/compare/{old}...{new}"))

    def open_pr(self, branch: str) -> tuple[int, str | None] | None:
        prs = json.loads(_run("gh", "pr", "list", "--head", branch, "--state", "open",
                              "--json", "number,body", cwd=self.root))
        return (prs[0]["number"], read_target(prs[0]["body"])) if prs else None

    def official_entry(self, name: str) -> dict:
        marketplace = json.loads(self._raw(OFFICIAL_REPO, ".claude-plugin/marketplace.json", "HEAD"))
        return next(p for p in marketplace["plugins"] if p["name"] == name)

    def plugin_version(self, owner_repo: str, sha: str) -> str:
        return json.loads(self._raw(owner_repo, ".claude-plugin/plugin.json", sha))["version"]

    def skill_paths(self, owner_repo: str, sha: str) -> dict[str, str]:
        """plugin_parts of the plugin at the root of the repo, at `sha`."""
        manifest = json.loads(self._raw(owner_repo, ".claude-plugin/plugin.json", sha))
        tree = json.loads(_run("gh", "api", f"repos/{owner_repo}/git/trees/{sha}?recursive=1"))
        return plugin_parts(manifest, [t["path"] for t in tree["tree"]])

    def folder_change(self, tp: ThirdParty, old: str, new: str) -> FolderChange:
        # GitHub's compare API returns at most 300 files and 250 commits of the whole
        # repo, so in a busy repo the folder's own changes can be missing from it.
        with tempfile.TemporaryDirectory() as tmp:
            _run("git", "clone", "--quiet", "--bare", "--filter=blob:none", tp.clone_url, tmp)

            def git(*args: str) -> str:
                return _run("git", *args, cwd=Path(tmp))

            def manifest(sha: str, files: list[str]) -> dict:
                name = ".claude-plugin/plugin.json"
                return json.loads(git("show", f"{sha}:{tp.path}/{name}")) if name in files else {}

            def files_at(sha: str) -> list[str]:
                return git("ls-tree", "-r", "-z", "--name-only", f"{sha}:{tp.path}").split("\0")

            new_files = files_at(new)
            new_manifest = manifest(new, new_files)
            changed = git("diff", "--name-only", "-z", "--no-renames", f"{old}:{tp.path}", f"{new}:{tp.path}")
            in_range = (f"{old}..{new}", "--", tp.path)
            commits = [line.split(" ", 1) for line in git("log", "--reverse", "--format=%H %s", *in_range).splitlines()]
            return FolderChange(
                head=git("log", "-1", "--first-parent", "--format=%H", *in_range).strip() or new,
                commits=[{"sha": sha, "commit": {"message": subject}} for sha, subject in commits],
                files=[{"filename": name} for name in changed.split("\0") if name],
                parts=plugin_parts(new_manifest, new_files),
                old_version=manifest(old, files_at(old)).get("version"),
                new_version=new_manifest.get("version"),
            )

    def releases(self, owner_repo: str) -> list[dict]:
        """The latest 100 releases, newest first, with the commit each tag points at."""
        tags = dict(line.split("\t") for line in _run(
            "gh", "api", "--paginate", f"repos/{owner_repo}/tags?per_page=100",
            "--jq", ".[] | [.name, .commit.sha] | @tsv").splitlines() if line)
        releases = json.loads(_run("gh", "api", f"repos/{owner_repo}/releases?per_page=100"))
        return [{"tag": r["tag_name"], "sha": tags[r["tag_name"]], "body": r.get("body") or "", "url": r["html_url"],
                 "prerelease": r.get("prerelease", False)}
                for r in releases if r["tag_name"] in tags and not r.get("draft")]

    def push_branch(self, branch: str, files: dict[str, str], message: str) -> None:
        worktree = Path(tempfile.mkdtemp())
        try:
            _run("git", "worktree", "add", "--force", "-B", branch, str(worktree), "HEAD", cwd=self.root)
            for path, text in files.items():
                (worktree / path).write_text(text)
            _run("git", "add", *files, cwd=worktree)
            _run("git", "commit", "-m", message, cwd=worktree)
            _run("git", "push", "--force", "origin", branch, cwd=worktree)
        finally:
            subprocess.run(["git", "worktree", "remove", "--force", str(worktree)], cwd=self.root,
                           capture_output=True)

    def branch_has_foreign_commits(self, branch: str) -> bool:
        """True when the PR branch has commits on top of HEAD not made by this workflow."""
        _run("git", "fetch", "--quiet", "origin", branch, cwd=self.root)
        authors = _run("git", "log", "--format=%ae", f"HEAD..origin/{branch}", cwd=self.root).split()
        return any(author != BOT_EMAIL for author in authors)

    def comment_pr(self, number: int, body: str) -> None:
        _run("gh", "pr", "comment", str(number), "--body", body, cwd=self.root)

    def create_pr(self, branch: str, title: str, body: str) -> None:
        _run("gh", "pr", "create", "--head", branch, "--title", title, "--body", body, cwd=self.root)

    def edit_pr(self, number: int, title: str, body: str) -> None:
        _run("gh", "pr", "edit", str(number), "--title", title, "--body", body, cwd=self.root)


def verify(root: Path, files: dict[str, str]) -> tuple[bool, str]:
    """Run validate.py and install_test.sh on a copy of the repo with `files` applied."""
    with tempfile.TemporaryDirectory() as tmp:
        tree = Path(tmp) / "repo"
        shutil.copytree(root, tree, ignore=shutil.ignore_patterns(".git"))
        for path, text in files.items():
            (tree / path).write_text(text)
        env = {**os.environ, "CLAUDE_CONFIG_DIR": str(Path(tmp) / "claude")}
        outputs = []
        for cmd in (["python3", "scripts/validate.py"],
                    ["bash", "scripts/install_test.sh", "--no-upstream-code", str(tree)]):
            result = subprocess.run(cmd, cwd=tree, env=env, capture_output=True, text=True)
            outputs.append(f"$ {' '.join(cmd[:3])}\n{(result.stdout + result.stderr)[-3000:]}")
            if result.returncode != 0:
                return False, "\n".join(outputs)
        return True, "\n".join(outputs)


# --- the run ----------------------------------------------------------------------

def _propose(gh, args, branch: str, target: str, files: dict[str, str], title: str, body: str,
             commit_message: str) -> None:
    existing = gh.open_pr(branch)
    if existing and existing[1] == target:
        print(f"{branch}: PR #{existing[0]} already proposes {target}")
        return
    if existing and gh.branch_has_foreign_commits(branch):
        note = (f"Upstream moved on to `{target}`, but this branch has commits that were not made by "
                "the weekly check, so it was left alone. Merge or close this PR, or move the commits "
                "elsewhere, and the next run proposes the new target.")
        print(f"{branch}: PR #{existing[0]} has manual commits; not updating it")
        if not args.dry_run:
            gh.comment_pr(existing[0], note)
        return
    if args.verify:
        ok, log = verify(args.root, files)
        body += f"\n## Verification\n\n{'Passed' if ok else 'FAILED'}:\n\n```\n{log}\n```\n"
        if not ok:
            title = f"[failing] {title}"
    body += f"\n{marker(target)}\n"
    if args.dry_run:
        print(f"--- {branch} (dry run, {'update #%d' % existing[0] if existing else 'new PR'})\n{title}\n\n{body}")
        return
    gh.push_branch(branch, files, commit_message)
    if existing:
        gh.edit_pr(existing[0], title, body)
        print(f"{branch}: updated PR #{existing[0]}")
    else:
        gh.create_pr(branch, title, body)
        print(f"{branch}: opened PR")


def _compare_ahead(gh, owner_repo: str, old: str, new: str) -> dict:
    return _require_ahead(gh.compare(owner_repo, old, new), old, new)


def _require_ahead(compare: dict, old: str, new: str) -> dict:
    if compare.get("status") != "ahead":
        # behind: upstream went back; diverged: history was rewritten and the
        # recorded commit may vanish. Either needs a human, not a PR.
        raise RuntimeError(f"upstream {new[:7]} is {compare.get('status')} relative to the "
                           f"recorded {old[:7]}; check upstream history by hand")
    return compare


def check_third_party(gh, args) -> bool:
    ok = True
    text = (args.root / MARKETPLACE).read_text()
    for tp in find_third_party(json.loads(text)):
        try:
            releases = gh.releases(tp.owner_repo)
            release = None
            if tp.ref:
                release = latest_release(releases)
                if release is None:
                    raise RuntimeError("follows releases (ref), but upstream has none")
                pinned = next((r for r in releases if r["tag"] == tp.ref), None)
                if pinned is None:
                    raise RuntimeError(f"ref {tp.ref} is not a release upstream")
                old, head, target = pinned["sha"], release["sha"], release["tag"]
                if target == tp.ref:
                    print(f"{tp.name}: up to date at {tp.ref}")
                    continue
            else:
                old = tp.sha
                head = target = gh.upstream_head(tp)
                if head == old:
                    print(f"{tp.name}: up to date at {old[:7]}")
                    continue
            compare = gh.compare(tp.owner_repo, old, head)
            if release and compare.get("status") == "behind":
                print(f"{tp.name}: the latest release {release['tag']} is older than the pinned {tp.ref}; "
                      "waiting for a newer release")
                continue
            _require_ahead(compare, old, head)
            folder = gh.folder_change(tp, old, head) if tp.path else None
            if folder and not folder.files:
                print(f"{tp.name}: up to date at {tp.ref or old[:7]}; upstream moved on without changing {tp.path}")
                continue
            if folder and not release:
                # The branch head moves with every commit elsewhere in the repo,
                # so pinning it would push an open PR again each week.
                head = target = folder.head
            files = {MARKETPLACE: repin(text, tp.name, "ref" if release else "sha", target)}
        except Exception as exc:  # report every entry, fail the run at the end
            print(f"{tp.name}: ERROR {exc}", file=sys.stderr)
            ok = False
            continue
        major_bump = bool(release) and is_major_bump(tp.ref, release["tag"])
        title = f"chore(third-party): bump {tp.name} to {target if release else head[:7]}"
        if major_bump:
            title += " (major)"
        body = render_pr_body(tp, old, head, compare, releases, release, major_bump, folder,
                              skill_usage(args.root / "plugins", tp.name))
        _propose(gh, args, branch_name(tp.name), target, files, title, body, title)
    return ok


def track(gh, args, name: str) -> int:
    """Point a new third-party entry at the latest release, or at the branch head without releases."""
    path = args.root / MARKETPLACE
    marketplace = json.loads(path.read_text())
    entry = next((e for e in marketplace.get("plugins", []) if e.get("name") == name), None)
    tp = _third_party(entry) if entry else None
    if entry is None or tp is None:
        print(f"{name}: not a third-party entry in {MARKETPLACE}", file=sys.stderr)
        return 1
    release = latest_release(gh.releases(tp.owner_repo))
    source = {k: v for k, v in entry["source"].items() if k not in ("ref", "sha")}
    if release:
        source["ref"] = release["tag"]
    else:
        source["sha"] = gh.upstream_head(tp)
    entry["source"] = source
    path.write_text(json.dumps(marketplace, indent=2, ensure_ascii=False) + "\n")
    print(f"{name}: follows {'releases, pinned to ' + release['tag'] if release else 'the default branch at ' + source['sha'][:7]}")
    return 0


def check_dependencies(gh, args) -> bool:
    path = args.root / TESTED
    if not path.exists():
        return True
    tested = json.loads(path.read_text())
    ok = True
    for dep_id, record in tested.items():
        name = dep_id.split("@", 1)[0]
        try:
            source = gh.official_entry(name)["source"]
            if source["sha"] == record["sha"]:
                print(f"{dep_id}: still at the tested {record['version']} ({record['sha'][:7]})")
                continue
            owner_repo = _owner_repo(source)
            dep = Dependency(dep_id, record["version"], record["sha"], gh.plugin_version(owner_repo, source["sha"]),
                             source["sha"], owner_repo)
            compare = _compare_ahead(gh, owner_repo, dep.tested_sha, dep.current_sha)
            body = render_dependency_body(dep, compare, gh.skill_paths(owner_repo, dep.current_sha),
                                          skill_usage(args.root / "plugins", name), gh.releases(owner_repo))
        except Exception as exc:
            print(f"{dep_id}: ERROR {exc}", file=sys.stderr)
            ok = False
            continue
        files = {TESTED: json.dumps({**tested, dep_id: {"version": dep.current, "sha": dep.current_sha}},
                                    indent=2) + "\n"}
        title = f"chore(deps): {name} {dep.tested} → {dep.target}"
        if major(dep.current) > major(dep.tested):
            title += " (major)"
        _propose(gh, args, f"dependency/{name}", dep.current_sha, files, title, body,
                 f"chore(deps): record {name} {dep.current} as tested")
    return ok


def main(argv: list[str], gh=None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parent.parent)
    parser.add_argument("--dry-run", action="store_true", help="print what would happen, write nothing")
    parser.add_argument("--verify", action="store_true", help="validate and install-test each change (CI only)")
    parser.add_argument("--track", metavar="NAME", help="point a new third-party entry at its latest release, or its branch head without releases")
    args = parser.parse_args(argv)
    args.root = args.root.resolve()
    gh = gh or Gh(args.root)
    if args.track:
        return track(gh, args, args.track)
    ok = check_third_party(gh, args)
    ok = check_dependencies(gh, args) and ok
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
