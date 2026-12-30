"""What external-model.py, beside this file, checks about the worktree that a model may change.

After a run, whoever goes on runs git there, and git runs programs that a repository's data or settings name. A model
that can only write files can make such data in a folder of its own, or a `git` where the PATH leads to, so Watch looks for
them without running git.
"""
import collections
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
HARMLESS_DATA = {"HEAD", "index", "objects", "refs", "logs", "packed-refs", "info/refs", "shallow", "gc.pid", "gc.log",
                 "ORIG_HEAD", "FETCH_HEAD", "COMMIT_EDITMSG", "TAG_EDITMSG", "MERGE_HEAD", "MERGE_MSG", "MERGE_MODE",
                 "MERGE_RR", "MERGE_AUTOSTASH", "AUTO_MERGE", "SQUASH_MSG", "CHERRY_PICK_HEAD", "REVERT_HEAD", "REBASE_HEAD",
                 "BISECT_LOG", "BISECT_START", "BISECT_TERMS", "BISECT_NAMES", "BISECT_EXPECTED_REV", "BISECT_ANCESTORS_OK"}
# The settings whose value names nothing that git runs or takes settings from. Any other may be a command, also one that a
# later git adds. An alias is one, but it runs only when asked for.
NO_PROGRAM = re.compile(r"(alias|branch|user|safe|url|gitflow)\..*|(remote|submodule)\..*\.(url|pushurl|fetch|push|branch|gh-resolved)|"
                        r"core\.(worktree|excludesfile|attributesfile|autocrlf)|init\.defaultbranch|commit\.template|tag\.sort|"
                        r"blame\.ignorerevsfile|mailmap\.file|gpg\.ssh\.(allowedsignersfile|revocationfile)|lfs\.fetch(in|ex)clude", re.DOTALL)
# A value that is no command in any setting. Each repository has a core.repositoryformatversion of 0.
NO_COMMAND = re.compile(r"-?[0-9]+[kmg]?|true|false|yes|no|on|off", re.IGNORECASE)
EDITORS = ("EDITOR", "VISUAL", "PAGER")  # what git runs besides, when no setting and no GIT_ variable has another
# What running tests leaves behind. A change in one of these folders alone says nothing about what a model has done.
TEST_CACHES = frozenset(("__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache"))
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
    both. uv and pnpm install packages that way, with the other name in the user's cache. Raises OSError, or ValueError when
    it can't look into a folder that a program could still open files in."""
    names, closed = {}, set()
    for path, state in walk(folder, closed):
        if stat.S_ISREG(state.st_mode) and state.st_nlink > 1:
            names.setdefault((state.st_dev, state.st_ino), []).append((path, state))
    # An owner can make a folder readable again, and in one that is only not readable, a file opens by its name.
    reachable = sorted(each for each in closed if os.lstat(each).st_uid == os.geteuid() or os.access(each, os.X_OK))
    if reachable:
        raise ValueError("these folders can't be read, so a file in them may also have a name outside of --cd (a hard link), "
                         "and a change would reach that one too:\n" + "\n".join(reachable))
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


def is_harmless(path, repository):
    """Whether `path` is one of HARMLESS_DATA or a lock, which git never reads, in the data folder `repository`."""
    name = os.path.relpath(path, repository)
    return name in HARMLESS_DATA or name.endswith(".lock") and os.sep not in name and not os.path.isdir(path)


def data_state(path, skip=()):
    """The state of each path that git would take a program from in `path`, a `.git` or a bare repository."""
    states = {path: file_state(os.lstat(path))}
    folders = [(path, None)] if os.path.isdir(path) and not os.path.islink(path) else []
    for folder, repository in folders:
        if os.path.lexists(os.path.join(folder, "HEAD")):
            repository = folder
        with contextlib.suppress(FileNotFoundError):  # somebody else may be at work in the main checkout
            for name in sorted(os.listdir(folder)):
                inner = os.path.join(folder, name)
                if repository and is_harmless(inner, repository) or name in skip:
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


def unquoted(text):
    return re.sub(r"[\\'\"]", "", text)


def git(folder, *argv, **options):
    """What `git` with `argv` prints in `folder`, as bytes. Raises OSError, or ValueError when it fails."""
    try:
        done = subprocess.run(["git", "-C", folder, *argv], timeout=GIT_TIMEOUT, capture_output=True,
                              **(options or {"stdin": subprocess.DEVNULL}))
    except subprocess.TimeoutExpired as error:
        raise ValueError(str(error))
    # check-ignore exits 1 when git ignores none of the files.
    if done.returncode != 0 and not (argv[0] == "check-ignore" and done.returncode == 1):
        raise ValueError("`git %s` fails in %s: %s" % (argv[0], folder, done.stderr.decode(errors="replace").strip()))
    return done.stdout


class Watch:
    """Tells what a run changed in the worktree `folder`: begin() before it, compare() after it.

    It is made before any other program starts, so that the caller can use `safe_path` for the PATH. That lacks the folders
    in `left_out`, the ones where a program may be a file in the worktree, which a model could replace, and those that
    depend on the folder that a program starts in."""

    def __init__(self, folder):
        self.folder, self.changed, self.committed = folder, [], False
        self.places = os.environ.get("PATH", os.defpath).split(os.pathsep)
        self.inside = {place for place in self.places if os.path.isabs(place) and self.holds(place)}
        self.left_out = [place for place in dict.fromkeys(self.places) if not os.path.isabs(place) or place in self.inside
                         or any(self.programs_in(place))]
        self.safe_path = os.pathsep.join(place for place in self.places if place not in self.left_out) or os.defpath

    def holds(self, path):
        return within(path, self.folder) or within(os.path.realpath(path), self.folder)

    def programs_in(self, place):
        """(its path, the file that it leads to) of what is in the folder `place`, a part of the PATH, and may be a file in the
        worktree."""
        inside = place in self.inside or self.holds(place)
        with contextlib.suppress(OSError), os.scandir(place) as entries:
            for entry in entries:
                if inside or entry.is_symlink():
                    real = os.path.realpath(entry.path)
                    if inside or real.startswith(self.folder + os.sep):
                        yield entry.path, real

    def head(self):
        """The commit that the worktree is at. Runs git."""
        return git(self.folder, "rev-parse", "--revs-only", "HEAD")

    def begin(self, git_data_too=False):
        """Look at everything as it is now. With `git_data_too` also at git's own data for the worktree, which is elsewhere.
        Leave it out when a sandbox keeps the run from changing that data, or when others work with it during the run.
        Raises OSError or ValueError."""
        self.committed = False
        self.outside = data_folders(self.folder) if git_data_too else ()
        self.states, self.data, self.closed, self.programs = self.look()
        self.tops, self.paths, self.commands, self.links = [], set(), set(), {}
        self.read_settings(self.folder)
        self.start = self.head()
        for path in self.data.keys() - {os.path.join(self.folder, ".git"), *self.outside}:
            with contextlib.suppress(OSError, ValueError):  # git doesn't work in that one, so it runs nothing there either
                self.read_settings(os.path.dirname(path) if os.path.basename(path) == ".git" else path)
        self.links.update((path, os.path.realpath(path)) for path, state in self.states.items()
                          if stat.S_ISLNK(state[0]) and self.is_mentioned(path))
        self.paths.update(real for real in self.links.values() if real.startswith(self.folder + os.sep))

    def look(self):
        closed = set()
        states = {path: file_state(state) for path, state in walk(self.folder, closed)}
        folders = [self.folder, *(path for path, state in states.items() if stat.S_ISDIR(state[0]))]
        data = {path: data_state(path) for path in repositories(folders)}
        # The other worktrees are somebody else's, who may work there right now.
        data.update((path, data_state(path, skip=("worktrees",))) for path in self.outside)
        programs = {}
        for place in self.left_out:
            # Which folder a relative one means depends on where a program is started, and that may be anywhere.
            for start in [""] if os.path.isabs(place) else [os.getcwd(), *folders]:
                for path, real in self.programs_in(os.path.join(start, place)):
                    with contextlib.suppress(OSError):
                        state = os.stat(real)
                        if stat.S_ISREG(state.st_mode) and state.st_mode & 0o111:
                            programs[path] = real, file_state(state)
        return states, data, closed, programs

    def read_settings(self, folder):
        """Remember the repository `folder` in `tops`, and what git's settings for it name: `commands`, `paths` of what git
        looks for in one place, and `links` to hooks. Raises OSError or ValueError."""
        self.tops.append(folder)
        fields = list(map(os.fsdecode, git(folder, "config", "--list", "--null", "--show-origin").split(b"\0")[:-1]))
        environment = ["%s\n%s" % each for each in os.environ.items() if each[0].startswith("GIT_") or each[0] in EDITORS]
        for origin, setting in [*zip(fields[::2], fields[1::2]), *(("", each) for each in environment)]:
            name, _, value = setting.partition("\n")
            included = re.fullmatch(r"include(if\..*)?\.path", name, re.DOTALL)
            if value and (included or name in ("core.hookspath", "init.templatedir")):
                start = os.path.join(folder, os.path.dirname(origin.removeprefix("file:")) if included else "")
                path = os.path.join(start, os.path.expanduser(value))
                self.paths.update(each for each in (os.path.normpath(path), os.path.realpath(path)) if within(each, self.folder))
            elif not (NO_PROGRAM.fullmatch(name) or NO_COMMAND.fullmatch(value)) or (
                    name.startswith("remote.") and "::" in value):  # `ext::` runs a command
                self.commands.add(unquoted(value))
        hooks = Path(folder, os.fsdecode(git(folder, "rev-parse", "--git-path", "hooks")).removesuffix("\n"))
        if hooks != Path(folder):  # as with an empty core.hooksPath, which turns hooks off
            self.links.update((str(path), os.path.realpath(path)) for path in hooks.glob("*") if path.is_symlink())

    def compare(self):
        """What git might run a program from since begin(), a line for each. Empty when git is as safe to run in the worktree as
        it was before. `changed` then has the path of everything that was changed there."""
        try:
            self.now, data, closed, programs = self.look()
        except OSError as error:
            self.changed = [str(error.filename)]
            return ["can't be looked at: %s" % error]
        self.changed = sorted(path for path in {*self.states, *self.now} if self.states.get(path) != self.now.get(path))
        dangers = ["new: " + path for path in sorted(data.keys() - self.data.keys())]
        dangers += ["gone: " + path for path in sorted(self.data.keys() - data.keys())]
        for path in sorted(data.keys() & self.data.keys()):
            before, after = self.data[path], data[path]
            dangers += ["changed: " + inner for inner in sorted({*before, *after}) if before.get(inner) != after.get(inner)]
        named = [path for path in self.changed if path in self.now and self.is_named(path, self.now[path][0])]
        named += [link for link, real in self.links.items() if os.path.lexists(link) and os.path.realpath(link) != real]
        dangers += ["named in git's settings, and changed: " + path for path in dict.fromkeys(named)]
        dangers += ["on the PATH, and changed: " + os.path.normpath(path) for path in sorted(programs)
                    if self.programs.get(path) != programs[path] and self.is_wanted(os.path.basename(path))]
        dangers += ["can't be read any more: " + path for path in sorted(closed - self.closed)]
        return dangers

    def is_named(self, path, mode):
        return not stat.S_ISDIR(mode) and (self.is_mentioned(path) or any(
            (path + os.sep).startswith(named + os.sep) or stat.S_ISLNK(mode) and named.startswith(path + os.sep) for named in self.paths))

    def is_mentioned(self, path):
        """Whether the name of the file `path`, or the path of a folder that it is in, is anywhere in a command. That is all that
        can be told, because a command may be for a shell, as in `cd "$(git rev-parse --show-toplevel)"/tools && ./clean.sh`."""
        names = {os.path.basename(path)}
        # As in `python3 tools/strip`. Not a folder right in the top one, because `bin` is in `/usr/bin/less` too.
        names.update(str(parent) for top in self.tops if path.startswith(top + os.sep)
                     for parent in Path(path).relative_to(top).parents if len(parent.parts) > 1)
        # Not as a part of a longer name, but also right after a one-letter option, as in `sed -fclean.sed`.
        return any(name in command and re.search(r"((?<![\w.%%-])|(?<=-\w))%s(?![\w.-])" % re.escape(name), command)
                   for name in map(unquoted, names) for command in self.commands)

    def is_wanted(self, name):
        """Whether git or whoever runs a program by this name means the one of the system, or one of git's settings does."""
        if re.fullmatch("git(-.*)?", name, re.DOTALL | re.IGNORECASE) or self.is_mentioned(name):
            return True
        others = (os.path.join(place, name) for place in self.places if os.path.isabs(place) and place not in self.inside)
        return any(os.path.isfile(other) and os.access(other, os.X_OK) and not self.holds(other) for other in others)

    def sort_changes(self):
        """(the names of what the run has done, (how, name) of all that git ignores, what git says when it can't tell). A
        folder that is new or gone as a whole stands for what is in it, with a slash at its end. Also sets `committed`,
        whether the worktree is at another commit than at begin(), or git can't tell.

        The first has no change in one of TEST_CACHES. What git doesn't ignore comes first in it, and in both those nearest
        to the top, so that a cut list keeps what matters.

        Runs git, so only when compare() found nothing that it might run."""
        try:
            self.committed = self.head() != self.start
        except (OSError, ValueError):
            self.committed = True
        data = tuple(path + os.sep for path in self.data)
        links = tuple(path + os.sep for path in self.changed if stat.S_ISLNK(self.now.get(path, (0,))[0]))
        # Without what a link took the place of, because git refuses to look behind one.
        files = [path for path in self.changed if not path.startswith(data + links)
                 and any(path in states and not stat.S_ISDIR(states[path][0]) for states in (self.states, self.now))]
        # git tells nothing about any file when one is in a submodule, so each repository is asked about its own, and nobody
        # about those in a submodule that isn't checked out, which git doesn't show.
        tops = sorted({os.path.dirname(path) if os.path.basename(path) == ".git" else path for path in self.data
                       if path.startswith(self.folder + os.sep)}, key=len, reverse=True)
        asked = {top: [] for top in tops}
        for path in [*files, *tops[:-1]]:
            asked[next(top for top in tops if path.startswith(top + os.sep))].append(path)
        ignored, problems = set(), []
        for top, paths in asked.items():
            if paths:
                try:
                    index = map(os.fsdecode, git(top, "ls-files", "--stage", "-z").split(b"\0"))
                    submodules = tuple(os.path.join(top, entry.partition("\t")[2], "") for entry in index if entry.startswith("160000 "))
                    ignored.update(path for path in paths if path.startswith(submodules))
                    rest = b"\0".join(os.fsencode(path) for path in paths if path not in ignored)
                    ignored.update(map(os.fsdecode, git(top, "check-ignore", "-z", "--stdin", input=rest).split(b"\0")[:-1]))
                except (OSError, ValueError) as error:
                    problems.append(str(error))
        hidden = tuple(top + os.sep for top in tops if top in ignored)
        ignored = {path for path in files if path in ignored or path.startswith(hidden)}
        cached = {path for path in files if not TEST_CACHES.isdisjoint(os.path.relpath(path, self.folder).split(os.sep))}
        listed = self.folded(files, ignored)
        # What is ignored is folded as in the list and only then thinned out, or a cache in a new folder would keep each of
        # its files on a line of its own.
        worked = set()
        for path in ignored - cached:
            name = os.path.relpath(path, self.folder)
            worked.add(name)
            while name := os.path.dirname(name):
                worked.add(name + os.sep)

        def nearness(name):
            return name.count(os.sep), name

        shown = [os.path.relpath(path, self.folder) for path in files if path not in ignored and path not in cached]
        done = sorted(shown, key=nearness) + sorted((name for _, name in listed if name in worked), key=nearness)
        return done, listed, "\n".join(problems)

    def folded(self, files, ignored):
        def parents(path):
            while (path := os.path.dirname(path)) != self.folder:
                yield path

        others = collections.Counter(parent for path in files if path not in ignored for parent in parents(path))
        found = set()
        for path in ignored:
            how = "new" if path not in self.states else "changed" if path in self.now else "gone"
            there = {"new": self.states, "gone": self.now}.get(how)
            for parent in parents(path) if there is not None else ():
                if parent in there or others[parent]:
                    break
                path = os.path.join(parent, "")
            found.add((how, os.path.relpath(path, self.folder) + (os.sep if path.endswith(os.sep) else "")))
        return sorted(found, key=lambda each: (("changed", "gone", "new").index(each[0]), each[1].count(os.sep), each[1]))
