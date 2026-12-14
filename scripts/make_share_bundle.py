"""Copies the part of a KPI Store release that a team needs to run and change the ontology into a new folder.

Usage: python scripts/make_share_bundle.py <release folder> <new folder> [--replace] [--forbid <word>]...

The new folder holds every file that KEEP names and DROP does not, unchanged, except three files written new: a
scripts/check.sh without the checks whose files the folder does not hold, a scripts/pinned-tests.txt without the tests
whose files it does not hold, and a decisions index that lists only the records the folder holds. A zip of the folder is written beside it, under the folder's name. The folder is built
under a temporary name and renamed at the end, so a run that fails leaves neither the folder nor the zip. Rehearsals on copies of 1.2 showed that
the folder passes its check, takes a KPI change and a new module, and passes its check again (KPI-DEC-0007). The
parts left out are the tests of the commands, scripts and skills, the CI, the work records and the viewer builders.

When the release folder is a Git copy, only the files Git tracks ship, as they are on disk; the script names those
that are not committed. A plain folder ships every file KEEP names, so give it a clean copy, such as `git archive`'s.
Before anything is moved into place, the script checks that the zip holds the folder's files byte for byte, and scans
the name and text of every file, and every part of a zip-format file such as a workbook, for what points at a person
or a machine (personal_marks and PERSONAL_PATHS: a name, an e-mail, a home, temporary or synced folder, a GitHub
owner, and each --forbid word). Either finding stops it, and nothing is written.
--replace replaces a folder and zip made before, and says which files the new folder adds, removes and changes.
"""
import argparse
import fnmatch
import io
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

O = "business_architecture/ontology"
DECISIONS = "business_architecture/domain/kpi-store-decisions"

KEEP = [
    # Start here, the walkthrough, and Git's two files (line ends on Windows)
    "README.md", "HANDOUT.md", "HANDOUT.html", "HOW-TO-UPDATE.md", "HOW-TO-UPDATE.html", "CODE-WALKTHROUGH.md",
    "CODE-WALKTHROUGH.html", "release.json", ".gitattributes", ".gitignore",
    "conftest.py",   # skips the tests that compare the copy with the release as shipped, after a change
    # The ontology: packages, module sources, builders, regression, projection
    f"{O}/*",
    "business_architecture/business_process/*", "business_architecture/schema/*", "business_architecture/reference/*",
    "business_architecture/domain/business-glossary.md", "business_architecture/domain/business-glossary.html",
    f"{DECISIONS}/README.md", f"{DECISIONS}/KPI-DEC-0001.md", f"{DECISIONS}/answers/2026-11-11-kpi-store-1.1.md",
    # The commands
    "kpi_store/*",
    "skills/ontology-to-lpg/scripts/*.py", "skills/rdf-store/scripts/rdfstore.py", "skills/ontology-change/*",
    # The skill files the AI help reads when it runs (kpi_store/ai)
    "skills/ontology/SKILL.md", "skills/ontology/references/domain-model.md", "skills/ontology/references/shacl.md",
    "skills/ontology/references/quality.md", "skills/clear-writing/SKILL.md",
    # apply rebuilds every page from its Markdown and registers a new module in these
    "scripts/build_docs_html.py", "scripts/docs_template.html", "scripts/pinned-tests.txt",
    # The facts the guides tell a reader to print, and the run of the pinned tests that README.md names
    "scripts/epm_facts.py", "scripts/check-pinned.sh",
    # The method pages of the ontology skill that the guides send a reader to
    "skills/ontology/references/release.md", "skills/ontology/references/new-module.md",
    "skills/ontology/references/playbook.md", "skills/ontology/references/logical-model.md",
    # The documents, the viewers, the intake pack
    "best-practices/README.md", "best-practices/controlled-vocabulary.md", "best-practices/controlled-vocabulary.html",
    "best-practices/controlled-vocabulary-end-to-end.png",
    "viewer/*", "horoi_viewer/*", "kpi-intake/*",
]

DROP = [
    # The tests of the commands, scripts and skills. The ontology's own tests stay: apply runs them.
    "kpi_store/tests/*", "kpi_store/*/test_*.py", "skills/*/test_*.py", "*/test_*.mjs",
    "*/browser_check.py",
    "kpi_store/questions/*",                      # the build team's own questions
    "business_architecture/business_process/proposals/*",
    f"{O}/viewer/*",                              # the viewer's builders; the built viewers ship
    # The build team's working notes
    f"{O}/business-process-architecture-playbook.md", f"{O}/apqc-scope-decisions.md", f"{O}/apqc-crosscheck-report.md",
    "*/__pycache__/*", "*.pyc",
]

PATH = re.compile(r"(?<![\w$/.-])((?:business_architecture|scripts|skills|kpi_store)/[\w./-]*\w)")


def _git(root, *args):
    """The output of a git command run in root, or None when it fails or Git is not installed. GIT_ settings of the
    caller, such as those of a hook, are left out, so the command reads root's own repository."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    try:
        done = subprocess.run(["git", "-C", str(root), *args], capture_output=True, env=env, stdin=subprocess.DEVNULL,
                              check=False)
    except OSError:
        return None
    return done.stdout.decode("utf-8", "replace") if done.returncode == 0 else None


def is_git_copy(root):
    """True when Git reads root as the top folder of a copy, so a broken .git inside another copy is not one."""
    top = _git(root, "rev-parse", "--show-toplevel")
    try:
        return top is not None and os.path.samefile(top.rstrip("\r\n"), root)
    except OSError:
        return False


def walk(root):
    """Every file under root, as a path relative to it with forward slashes, outside .git."""
    for p in sorted(Path(root).rglob("*")):
        if p.is_file() and ".git" not in p.relative_to(root).parts:
            yield p.relative_to(root).as_posix()


def files(root):
    """The release's files, as paths relative to root with forward slashes. In a Git copy (root holds .git) they are
    the files Git tracks, so a file it does not track, such as a local settings file, never ships; a copy whose files
    Git cannot list stops the run. In a plain folder they are every file outside .git."""
    root = Path(root)
    if not os.path.lexists(root / ".git"):
        return list(walk(root))
    tracked = _git(root, "ls-files", "-z") if is_git_copy(root) else None
    if tracked is None:
        sys.exit(f"{root} holds .git, and Git could not list the files it tracks: Git is not installed, or the copy is "
                 f"broken or not trusted (git config --global --add safe.directory). Give a clean copy instead, such as "
                 f"git archive's.")
    return sorted(p for p in tracked.split("\0") if p and (root / p).is_file())


def uncommitted(root, shipped):
    """The files of the Git copy root that ship, or would have shipped, with content that is not the last commit's:
    changed, added or deleted. With no commit yet, every file shipped. None when Git cannot tell."""
    untracked_check = [] if "scripts/check.sh" in shipped else ["scripts/check.sh"]   # build() reads it from disk
    if _git(root, "rev-parse", "-q", "--verify", "HEAD") is None:
        return sorted({p for p in shipped if wanted(p) or p == "scripts/check.sh"} | set(untracked_check))
    changed = _git(root, "diff", "--name-only", "--no-renames", "-z", "HEAD", "--")
    if changed is None:
        return None
    return sorted({p for p in changed.split("\0") if p and (wanted(p) or p == "scripts/check.sh")} | set(untracked_check))


def wanted(path):
    """True when the bundle ships the file at this relative path."""
    return any(fnmatch.fnmatch(path, k) for k in KEEP) and not any(fnmatch.fnmatch(path, d) for d in DROP)


PINNED = "scripts/pinned-tests.txt"
REWRITTEN = {"scripts/check.sh", PINNED, f"{DECISIONS}/README.md"}   # build() writes these three shortened


def compare(src, share):
    """How the folder share differs from the bundle of the release src: the files it should ship and lacks, the files
    it holds and should not, and the shipped files whose bytes differ from the release's, leaving out the files in
    REWRITTEN, which build() writes shortened. Three empty lists mean the folder ships exactly the release's files."""
    src, share = Path(src), Path(share)
    want = {p for p in files(src) if wanted(p)} | {"scripts/check.sh"}
    have = set(walk(share))
    differ = sorted(p for p in want & have if p not in REWRITTEN and (src / p).read_bytes() != (share / p).read_bytes())
    return sorted(want - have), sorted(have - want), differ


SHARED_NOTE = ("# This is the shared folder's check: the release's check without the checks of the files the folder\n"
               "# leaves out. Those are the tests of the commands, scripts and skills, the skills' own checks, and the\n"
               "# checks of the documents' code blocks, links and stand-alone wording. The lines below describe the\n"
               "# full release's check.\n")


def short_check(text, has):
    """check.sh without each line that names a path the bundle does not hold (has(path) is False), and without the
    lines that run the skills' own tests. When the line dropped ended a list of continued lines, the line kept
    before it loses its trailing backslash, so the list still ends. A comment goes with the commands under it: when
    every command line under a comment is dropped, the comment is dropped too, so no comment claims a check that is
    not there. A comment that names a path the bundle does not hold is dropped whole, and its commands stay. The
    note SHARED_NOTE follows the first line."""
    out, comments, after_commands = [], [], False
    names_gone = lambda line: not all(has(p) for p in PATH.findall(line))  # noqa: E731
    for line in text.splitlines():
        if line.lstrip().startswith("#") and not line.startswith("#!"):
            if after_commands:                # a comment after commands starts the next group
                comments, after_commands = [], False
            comments.append(line)
            continue
        if any(names_gone(c) for c in comments):
            comments = []
        if not line.strip():                  # a blank line ends the group; comments with no command stay
            out += ([] if after_commands else comments) + [line]
            comments, after_commands = [], False
            continue
        after_commands = True
        if line.startswith("(cd skills") or names_gone(line):
            if not line.rstrip().endswith("\\") and out and out[-1].rstrip().endswith("\\"):
                out[-1] = out[-1].rstrip()[:-1].rstrip()
            continue
        out += comments + [line]
        comments = []
    out += [] if after_commands or any(names_gone(c) for c in comments) else comments
    if out and out[0].startswith("#!"):
        out.insert(1, SHARED_NOTE.rstrip("\n"))
    return "\n".join(out) + "\n"


def short_pinned(text, has):
    """The pinned-tests list without the lines of a test file the bundle does not hold (has(path) is False), so
    scripts/check-pinned.sh runs in the folder. The comment at the top stays. A later comment goes with the tests
    under it, so it stays only when one of them does."""
    out, comments, seen_test, after_test = [], [], False, False
    for line in text.splitlines(keepends=True):
        if line.startswith("#") or not line.strip():
            if not seen_test:
                out.append(line)
                continue
            if after_test:                # a comment after tests starts the next group
                comments, after_test = [], False
            comments.append(line)
            continue
        seen_test, after_test = True, True
        if has(line.split("::", 1)[0]):
            out += comments + [line]
            comments = []
    return "".join(out)

LINK_ROW = re.compile(r"^\| \[[^]]+\]\(([^)#]+)\)")


def short_index(text, has):
    """A decisions index without the table rows whose link names a record the folder does not hold."""
    return "".join(line for line in text.splitlines(keepends=True)
                   if not (LINK_ROW.match(line) and not has(LINK_ROW.match(line).group(1))))


# The names that a copy made for a test, or set up as HANDOUT.md says, gives itself in its own Git settings:
# scripts/doc_snippets_parts/run.py's, the CI jobs' and the handout's. They are no person's, and the guides use them.
TEST_COPY_NAMES = {"Document test", "KPI Store test job", "Share job", "KPI Store operator"}
EXAMPLE_MAIL = re.compile(r"@example\.(?:com|org|net|invalid)$", re.I)


def personal_marks(root, forbid=()):
    """What would point at the person who makes the bundle: their name, email, home folder and code host account,
    read from this machine and this copy at run time, so the script itself names no one, and the words of forbid."""
    def git(*args):
        return (_git(root, *args) or "").strip()
    # The whole name, not its words: a name such as "Mark Field" holds words every guide uses. Both the name this copy
    # uses and the global one, since a copy made for a test sets a name of its own.
    names = {" ".join(git("config", *scope, "user.name").split()) for scope in ((), ("--global",))}
    mails = {git("config", *scope, "user.email") for scope in ((), ("--global",))}
    marks = {str(Path.home()), *(names - TEST_COPY_NAMES), *(m for m in mails if not EXAMPLE_MAIL.search(m)), *forbid}
    owner = re.search(r"github\.com(?::\d+)?[:/]([^/]+)/", git("remote", "get-url", "origin"), re.I)
    if owner:
        marks.add(owner.group(1))
    return sorted(m for m in marks if m and m != "/")


# A home folder on macOS, Linux or Windows, a machine's temporary folder and a synced folder. "/Workspace/Users/" is
# a Databricks folder, not one.
PERSONAL_PATHS = re.compile(r"(?<![\w])/(?:Users|home)/[A-Za-z][\w.-]*/|\b[A-Za-z]:\\Users\\[A-Za-z]"
                            r"|(?<![\w])/(?:private/tmp|var/folders)/|dropbox", re.IGNORECASE)


def readable_text(path):
    """The text of a file as a reader or a program could find it: every part of a zip-format file such as a workbook
    (the names of its parts, its cells, shared strings, comments and properties), the file itself when it is text,
    and None for another binary file."""
    data = Path(path).read_bytes()
    if data[:4] == b"PK\x03\x04":
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            data = b"\n".join(name.encode("utf-8") + b"\n" + z.read(name) for name in z.namelist())
    elif b"\0" in data[:4096]:
        return None
    return data.decode("utf-8", "replace")


def marks_in(text, marks):
    hits = [m.group(0) for m in PERSONAL_PATHS.finditer(text)]
    hits += [m for m in marks if re.search(r"(?<![\w])" + re.escape(m) + r"(?![\w])", text, re.IGNORECASE)]
    return sorted(set(hits))


def personal(folder, marks):
    """Each file of folder whose name or text points at a person or a machine, as "<file>: <what it holds>"."""
    found = []
    for rel in walk(folder):
        text = readable_text(Path(folder) / rel)
        hits = sorted(set(marks_in(rel, marks) + (marks_in(text, marks) if text is not None else [])))
        if hits:
            found.append(f"{rel}: {', '.join(hits[:3])}")
    return found


def zip_differs(archive, folder):
    """The files that differ between the zip and the folder it was made from: in one only, or with other bytes."""
    folder, top = Path(folder), Path(folder).name + "/"
    with zipfile.ZipFile(archive) as z:
        inside = {n[len(top):]: n for n in z.namelist() if not n.endswith("/") and n.startswith(top)}
        outside = [n for n in z.namelist() if not n.startswith(top)]
        disk = set(walk(folder))
        return sorted(set(inside) ^ disk) + outside + sorted(
            p for p in set(inside) & disk if z.read(inside[p]) != (folder / p).read_bytes())


def changes(old, new):
    """The files the folder new adds to the folder old, removes from it, and holds with other bytes."""
    before, after = set(walk(old)), set(walk(new))
    return (sorted(after - before), sorted(before - after),
            sorted(p for p in before & after if (Path(old) / p).read_bytes() != (Path(new) / p).read_bytes()))


def build(src, work, shipped=None):
    """Copies the kept files of src (of shipped, the list files(src) gives, when it is given) into the empty folder
    work and writes the three shortened files. Returns the count of files copied."""
    kept = [p for p in (files(src) if shipped is None else shipped) if wanted(p)]
    for rel in kept:
        (work / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src / rel, work / rel)
    has = lambda p: (work / p).exists()  # noqa: E731
    check = work / "scripts" / "check.sh"
    check.parent.mkdir(parents=True, exist_ok=True)
    with open(check, "w", encoding="utf-8", newline="\n") as f:
        f.write(short_check((src / "scripts" / "check.sh").read_text(encoding="utf-8"), has))
    if has(PINNED):
        with open(work / PINNED, "w", encoding="utf-8", newline="\n") as f:
            f.write(short_pinned((src / PINNED).read_text(encoding="utf-8"), has))
    index = work / DECISIONS / "README.md"
    if index.exists():
        with open(index, "w", encoding="utf-8", newline="\n") as f:
            f.write(short_index((src / DECISIONS / "README.md").read_text(encoding="utf-8"),
                                lambda p: has(f"{DECISIONS}/{p}")))
    return len(kept)


def _listed(title, paths, most=20):
    more = f" and {len(paths) - most} more" if len(paths) > most else ""
    return f"  {title}: {', '.join(paths[:most])}{more}" if paths else None


def _put_in_place(made, new, dst, archive, old):
    """Moves the new zip and folder to archive and dst. A folder and zip already there go to old first, and come back
    if a move fails; old is then deleted. When they cannot come back, they stay in old, and the message says where."""
    placed = []
    try:
        for there in (dst, archive):
            if os.path.lexists(there):
                os.replace(there, old / there.name)
        os.replace(made, archive)
        placed.append(archive)
        os.replace(new, dst)
        placed.append(dst)
    except BaseException:
        try:
            for there in placed:
                shutil.rmtree(there) if there.is_dir() else there.unlink()
            for there in (dst, archive):
                if os.path.lexists(old / there.name):
                    os.replace(old / there.name, there)
            old.rmdir()
        except OSError as err:
            print(f"the folder and zip made before could not be put back ({err}); they are in {old}", file=sys.stderr)
            raise SystemExit(1) from None
        raise


def main(src, dst, replace=False, forbid=()):
    # The new folder as given: a link or a junction in its last part, or in its zip's, is refused before resolve()
    # follows it, so --replace never moves or deletes the folder a link leads to. Such a last part resolves to
    # another place than its parent's resolved path and its own name (a Windows short name does too).
    given = Path.cwd() / dst
    if given.name in ("", ".."):
        sys.exit(f"{dst} is the top of a drive or ends in '..'. Name a new folder.")
    for there in (given, given.with_name(given.name + ".zip")):
        if os.path.lexists(there) and there.resolve() != there.parent.resolve() / there.name:
            sys.exit(f"{there} is a link or a short name. Name the folder itself, by its full name.")
    src, dst = Path(src).resolve(), given.resolve()
    archive = dst.with_name(dst.name + ".zip")
    if not (src / "scripts" / "check.sh").is_file():
        sys.exit(f"{src} is not a release folder: it holds no scripts/check.sh.")
    if dst == src or dst in src.parents or src in dst.parents:
        sys.exit(f"{dst} is the release folder, or in it, or holds it. Name a folder outside the release.")
    for there in (dst, archive):
        if os.path.lexists(there) and not replace:
            sys.exit(f"{there} exists already. Name a new folder, or give --replace to replace it.")
    if (os.path.lexists(dst) and not dst.is_dir()) or (os.path.lexists(archive) and not archive.is_file()):
        sys.exit(f"{dst} or {archive} is not a folder and a zip made before. Name a new folder.")
    shipped = files(src)
    dst.parent.mkdir(parents=True, exist_ok=True)
    # Everything is made in one temporary folder beside the new one, and moved into place only when it is whole. The
    # folder and zip made before wait in another one until the new ones are in place.
    work = Path(tempfile.mkdtemp(prefix=f".{dst.name}-", dir=dst.parent))
    old = None
    try:
        new = work / dst.name
        count = build(src, new, shipped)
        # The zip holds the folder under its own name, so it unpacks to one folder.
        made = Path(shutil.make_archive(str(work / "folder"), "zip", root_dir=work, base_dir=dst.name))
        differ = zip_differs(made, new)
        if differ:
            sys.exit(_listed("the zip does not hold the folder's files byte for byte, so nothing was written", differ))
        found = personal(new, personal_marks(src, forbid))
        if found:
            sys.exit(_listed(f"{len(found)} files point at a person or a machine, so nothing was written. Take it out "
                             f"of the release, or the file out of KEEP", found))
        changed = changes(dst, new) if dst.is_dir() else None
        old = Path(tempfile.mkdtemp(prefix=f".{dst.name}-before-", dir=dst.parent))
        _put_in_place(made, new, dst, archive, old)
        shutil.rmtree(old)
    finally:
        shutil.rmtree(work, ignore_errors=True)
    total = sum(1 for _ in walk(dst))
    if os.path.lexists(src / ".git"):
        commit = (_git(src, "rev-parse", "--short", "HEAD") or "no commit yet").strip()
        print(f"made from the files Git tracks in {src}, at commit {commit}")
        loose = uncommitted(src, shipped)
        if loose is None:
            print("  Git could not say which shipped files are not committed (git diff failed)")
        elif loose:
            print(_listed(f"shipped with changes that are not committed ({len(loose)})", loose))
    print(f"copied {count} files to {dst} and wrote {archive}")
    print(f"the zip holds the folder's {total} files byte for byte")
    print("no file of the folder points at a person or a machine")
    if changed is not None:
        added, removed, other = changed
        print(f"replaced the folder made before: {len(added)} files added, {len(removed)} removed, {len(other)} changed")
        for line in (_listed("added", added), _listed("removed", removed), _listed("changed", other)):
            if line:
                print(line)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(prog="python scripts/make_share_bundle.py", description=__doc__.split("\n\n")[0],
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("release", help="the release folder: a Git copy, or a clean copy such as git archive's")
    ap.add_argument("new", help="the new folder; its zip is written beside it")
    ap.add_argument("--replace", action="store_true", help="replace a folder and zip made before")
    ap.add_argument("--forbid", action="append", default=[], metavar="WORD",
                    help="a word that must not be in the folder, such as a name; give it once for each word")
    a = ap.parse_args()
    main(a.release, a.new, replace=a.replace, forbid=a.forbid)
