"""What external-model.py, beside this file, checks about the worktree that a model may change.

After a run, whoever goes on runs git there, and git runs programs that a repository's data or settings name. A model
that can only write files can make such data in a folder of its own, so Watch looks for it without running git.
"""
import contextlib
import os
import re
import shutil
import stat
import subprocess
import tempfile
from pathlib import Path

GIT_TIMEOUT = 30  # seconds for each git command
# What git itself changes in a repository's data all the time, and never takes a program from. Anything else there
# counts as changed, also what a later git adds.
HARMLESS_DATA = {"HEAD", "index", "objects", "refs", "logs", "packed-refs", "info/refs", "ORIG_HEAD", "FETCH_HEAD",
                 "COMMIT_EDITMSG"}
CREATE_ONE = "Give the top folder of a worktree made with `git worktree add`, so that the checkout you work in stays as it is"


def same_file(one, other):
    """True through links as well, and for two names of a file that doesn't exist yet."""
    return (os.path.realpath(one) == os.path.realpath(other)
            or os.path.exists(one) and os.path.exists(other) and os.path.samefile(one, other))


def within(path, folder):
    """Whether `path` is `folder` or in it, also when that folder is mounted at a second place."""
    return any(same_file(each, folder) for each in (path, *map(str, Path(path).parents)))


def named_folder(file):
    """The folder that `file` names. Git has such files in a linked worktree and in a submodule."""
    name = os.fsdecode(Path(file).read_bytes()).removeprefix("gitdir: ").rstrip("\r\n")
    return os.path.realpath(os.path.join(os.path.dirname(file), name))


def data_folders(folder):
    """(git's own folder for the linked worktree `folder`, the one it shares with the other checkouts). Raises OSError
    or ValueError when it is no linked worktree."""
    data = named_folder(os.path.join(folder, ".git"))
    return data, named_folder(os.path.join(data, "commondir"))


def checkouts(common):
    """The top folders of the checkouts of the repository whose shared folder is `common`, also of deleted ones. A main
    checkout whose data isn't in its own .git is missing."""
    if os.path.basename(common) == ".git":
        yield os.path.dirname(common)
    for file in Path(common).glob("worktrees/*/gitdir"):
        yield os.path.dirname(named_folder(file))


def worktree_problem(folder):
    """Why a model may not change files in `folder`, or None."""
    folder = os.path.realpath(folder)
    pointer = os.path.join(folder, ".git")
    if not os.path.lexists(pointer):
        return "it is not the top folder of a git worktree. " + CREATE_ONE
    if os.path.isdir(pointer):
        return "it is a repository's main checkout. " + CREATE_ONE
    try:
        data, common = data_folders(folder)
        others = [each for each in checkouts(common) if os.path.lexists(each) and not same_file(each, folder)]
    except (OSError, ValueError):  # ValueError for a NUL in a name that .git holds
        return "it is a submodule or another checkout that `git worktree add` didn't make. " + CREATE_ONE
    for name, path in (("the home folder", os.path.expanduser("~")), ("git's own data", data), ("git's own data", common),
                       *(("another checkout", other) for other in others)):
        if within(path, folder):
            return "it holds %s (%s), which the model could then change too" % (name, path)
    return None


def walk(folder, closed=None):
    """(path, what os.lstat says) of everything in `folder`. A folder that can't be read is added to `closed`."""
    folders = [folder]
    for inner in folders:
        try:
            with os.scandir(inner) as entries:
                for entry in entries:
                    try:
                        state = entry.stat(follow_symlinks=False)
                    except FileNotFoundError:
                        continue
                    yield entry.path, state
                    if stat.S_ISDIR(state.st_mode):
                        folders.append(entry.path)
        except FileNotFoundError:
            pass
        except OSError:
            if closed is not None:
                closed.add(inner)


def unshare_files(folder):
    """Give `folder` a copy of its own of each file that has another name outside of it, because writing to one changes
    both. uv and pnpm install packages that way, with the other name in the user's cache. Raises OSError."""
    names = {}
    for path, state in walk(folder):
        if stat.S_ISREG(state.st_mode) and state.st_nlink > 1:
            names.setdefault((state.st_dev, state.st_ino), []).append((path, state))
    for shared in names.values():
        path, state = shared[0]
        if len(shared) == state.st_nlink or state.st_uid != os.geteuid() and not os.access(path, os.W_OK):
            continue
        for path, _ in shared:
            descriptor, copy = tempfile.mkstemp(prefix=".external-model-", dir=os.path.dirname(path))
            os.close(descriptor)
            try:
                shutil.copy2(path, copy)
                os.replace(copy, path)
            finally:
                Path(copy).unlink(missing_ok=True)


def file_state(state):
    """What tells that a file was changed. Not for a folder's times, which also change when a temporary file came and
    went. st_ctime can't be set back, unlike the time of the last write."""
    return (state.st_mode, state.st_ino) if stat.S_ISDIR(state.st_mode) else (
        state.st_mode, state.st_ino, state.st_size, state.st_mtime_ns, state.st_ctime_ns)


def data_state(path, skip=()):
    """The state of each path that git would take a program from in `path`, a `.git` or a bare repository."""
    states = {path: file_state(os.lstat(path))}
    folders = [(path, None)] if os.path.isdir(path) and not os.path.islink(path) else []
    for folder, repository in folders:
        if os.path.lexists(os.path.join(folder, "HEAD")):
            repository = folder
        for name in sorted(os.listdir(folder)):
            inner = os.path.join(folder, name)
            if repository and os.path.relpath(inner, repository) in HARMLESS_DATA or name in skip:
                continue
            states[inner] = file_state(os.lstat(inner))
            if os.path.isdir(inner) and not os.path.islink(inner):
                folders.append((inner, repository))
    return states


def repositories(folders):
    """What git takes for a repository's data when it is run in one of `folders`. Asks the file system for each name as
    git does, because on some of them `.GIT` is `.git` too."""
    for folder in folders:
        has = {name: os.path.lexists(os.path.join(folder, name)) for name in (".git", "HEAD", "commondir", "objects", "refs")}
        if has[".git"]:
            yield os.path.join(folder, ".git")
        if has["HEAD"] and (has["commondir"] or has["objects"] and has["refs"]):
            yield folder


def named_in_settings(folder, top):
    """The paths in `top` that git's settings for the repository `folder` name, such as those of hooks, filters and
    included settings. One that may be a folder is there a second time with a slash at its end. Raises OSError or
    ValueError."""
    try:
        done = subprocess.run(["git", "-C", folder, "config", "--list", "--null", "--show-origin"], timeout=GIT_TIMEOUT,
                              stdin=subprocess.DEVNULL, capture_output=True)
    except subprocess.TimeoutExpired as error:
        raise ValueError(str(error))
    if done.returncode != 0:
        raise ValueError("`git config --list` fails there: " + done.stderr.decode(errors="replace").strip())
    fields = list(map(os.fsdecode, done.stdout.split(b"\0")[:-1]))
    found = set()
    for origin, setting in zip(fields[::2], fields[1::2]):
        name, _, value = setting.partition("\n")
        start, files = folder, []
        if name.startswith(("alias.", "branch.")):  # an alias runs only when asked for, and the others name no program
            continue
        if re.fullmatch(r"include(if\..*)?\.path", name, re.DOTALL):
            start, paths = os.path.dirname(origin.removeprefix("file:")), [value]
        elif name == "core.hookspath":
            paths = [value]
        else:  # Maybe a command. A word without a slash is no folder, and as the first one it is looked up on the PATH.
            words = [word for word in re.split(r"[\s'\"`;&|()<>=,!]+", value) if word]
            paths, files = [word for word in words if "/" in word], [word for word in words[1:] if "/" not in word]
        for path, end in [*((path, os.sep) for path in paths), *((file, "") for file in files)]:
            path = os.path.join(folder, start, os.path.expanduser(path))
            for each in (os.path.normpath(path), os.path.realpath(path)):
                if each != folder or name == "core.hookspath":
                    found.update((each, each + end))
    return {path for path in found if path.startswith(os.path.join(top, ""))}


class Watch:
    """The worktree `folder` as it is now, to be compared with later. With `git_data_too` it also covers git's own data
    for it, which is elsewhere and which a sandbox keeps from being changed. Raises OSError or ValueError."""

    def __init__(self, folder, git_data_too=False):
        self.folder = folder
        self.outside = data_folders(folder) if git_data_too else ()
        self.states, self.data, self.closed = self.look()
        self.named = named_in_settings(folder, folder)
        for path in self.data.keys() - {os.path.join(folder, ".git"), *self.outside}:
            with contextlib.suppress(OSError, ValueError):  # git doesn't work in that one, so it runs nothing there either
                self.named |= named_in_settings(os.path.dirname(path) if os.path.basename(path) == ".git" else path, folder)

    def look(self):
        closed = set()
        states = {path: file_state(state) for path, state in walk(self.folder, closed)}
        folders = [self.folder, *(path for path, state in states.items() if stat.S_ISDIR(state[0]))]
        data = {path: data_state(path) for path in repositories(folders)}
        # The other worktrees are somebody else's, who may work there right now.
        data.update((path, data_state(path, skip=("worktrees",))) for path in self.outside)
        return states, data, closed

    def compare(self):
        """(the names of what was changed in the worktree since, what git might run a program from now, a line for each)

        The second is empty when git is as safe to run in the worktree as it was before."""
        try:
            states, data, closed = self.look()
        except OSError as error:
            return [str(error.filename)], ["can't be looked at: %s" % error]
        changed = sorted(path for path in {*self.states, *states} if self.states.get(path) != states.get(path))
        dangers = ["new: " + path for path in sorted(data.keys() - self.data.keys())]
        dangers += ["gone: " + path for path in sorted(self.data.keys() - data.keys())]
        for path in sorted(data.keys() & self.data.keys()):
            before, after = self.data[path], data[path]
            dangers += ["changed: " + inner for inner in sorted({*before, *after}) if before.get(inner) != after.get(inner)]
        dangers += ["named in git's settings, and changed: " + path for path in changed
                    if path in states and self.is_named(path, states[path][0])]
        dangers += ["can't be read any more: " + path for path in sorted(closed - self.closed)]
        return [os.path.relpath(path, self.folder) for path in changed], dangers

    def is_named(self, path, mode):
        if stat.S_ISDIR(mode):
            return False
        return any(path == named or named.endswith(os.sep) and path.startswith(named)
                   or stat.S_ISLNK(mode) and named.startswith(path + os.sep) for named in self.named)

    def not_ignored(self, names):
        """Those of `names` that git doesn't ignore. Runs git, so only when compare() found nothing that it might run."""
        try:
            done = subprocess.run(["git", "-C", self.folder, "check-ignore", "-z", "--stdin"], timeout=GIT_TIMEOUT,
                                  input=b"\0".join(map(os.fsencode, names)), capture_output=True)
        except (OSError, subprocess.TimeoutExpired):
            return names
        ignored = set(map(os.fsdecode, done.stdout.split(b"\0")))
        return [name for name in names if name not in ignored]
