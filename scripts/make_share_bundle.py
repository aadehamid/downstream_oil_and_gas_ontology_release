"""Copies the part of a KPI Store release that a team needs to run and change the ontology into a new folder.

Usage: python scripts/make_share_bundle.py <release folder> <new folder> [--replace] [--forbid <word>]...

The new folder holds every file that KEEP names and DROP does not, unchanged, except three files written new: a
scripts/check.sh without the checks whose files the folder does not hold, a scripts/pinned-tests.txt without the tests
whose files it does not hold, and a decisions index that lists only the records the folder holds. A zip of the folder is written beside it, under the folder's name. The folder is built
under a temporary name and renamed at the end, so a run that fails leaves neither the folder nor the zip. Rehearsals on copies of 1.2 showed that
the folder passes its check, takes a KPI change and a new module, and passes its check again (KPI-DEC-0007). The
parts left out are the tests of the commands, scripts and skills, the CI, the work records and the viewer builders.

When the release folder is a Git copy, only the files Git tracks ship, as they are on disk; the script names any that are
not committed. A plain folder ships every file KEEP names, so give it a clean copy, such as `git archive`'s.
Before anything is moved into place, the script checks that the zip holds the folder's files byte for byte, and scans
every file, and every file inside a zip-format file such as a workbook, for personal data (PERSONAL, your Git name and
e-mail, the GitHub owner of the copy's origin, and each --forbid word). Either finding stops it, and nothing is written.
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
        done = subprocess.run(["git", "-C", str(root), *args], capture_output=True, env=env, check=False)
    except FileNotFoundError:
        return None
    return done.stdout.decode("utf-8", "replace") if done.returncode == 0 else None


def is_git_copy(root):
    """True when root is the top folder of a Git copy."""
    top = _git(root, "rev-parse", "--show-toplevel")
    return top is not None and Path(top.strip()).resolve() == Path(root).resolve()


def walk(root):
    """Every file under root, as a path relative to it with forward slashes, outside .git."""
    for p in sorted(Path(root).rglob("*")):
        if p.is_file() and ".git" not in p.relative_to(root).parts:
            yield p.relative_to(root).as_posix()


def files(root):
    """The release's files, as paths relative to root with forward slashes: in a Git copy the files Git tracks, so a
    file it does not track, such as a local settings file, never ships; in a plain folder every file outside .git."""
    root = Path(root)
    if (root / ".git").exists() and is_git_copy(root):
        tracked = _git(root, "ls-files", "-z") or ""
        yield from sorted(p for p in tracked.split("\0") if p and (root / p).is_file())
    elif (root / ".git").exists() and _git(root, "--version") is None:
        sys.exit(f"{root} is a Git copy, and Git is not installed, so the files it tracks cannot be read.")
    else:
        yield from walk(root)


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
    have = set(files(share))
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


PERSONAL = [
    ("a home folder", re.compile(r"(?<![\w/\\])(?:/Users/|/home/|[A-Za-z]:[\\/]+Users[\\/]+)[\w.-]+", re.I)),
    ("a temporary folder of a machine", re.compile(r"(?<![\w/])(?:/private/(?:tmp|var)/|/var/folders/)")),
    ("a synced folder", re.compile(r"[\\/](?:Dropbox|OneDrive[^\\/\n]*|iCloud Drive|Google Drive|My Drive)(?:[\\/]|$)",
                                   re.I | re.M)),
    ("a sharing link", re.compile(r"\b(?:dropbox\.com|db\.tt|1drv\.ms|onedrive\.live\.com|drive\.google\.com|"
                                  r"docs\.google\.com)/", re.I)),
    ("a personal e-mail address", re.compile(r"[\w.+-]+@(?:gmail|googlemail|outlook|hotmail|live|yahoo|icloud|me|aol|"
                                             r"proton|protonmail)\.\w+", re.I)),
]


def own_words(src, forbid=()):
    """The words that name the person who makes the folder: Git's user.name and user.email, the GitHub owner of the
    copy's origin, and the words given with --forbid. A word shorter than four characters is left out, because it
    would match inside other words."""
    words = [(_git(src, "config", key) or "").strip() for key in ("user.name", "user.email")]
    owner = re.search(r"github\.com[:/]([\w.-]+)/", _git(src, "remote", "get-url", "origin") or "")
    words += [f"github.com/{owner.group(1)}"] if owner else []
    return sorted({w for w in [*words, *forbid] if len(w) >= 4})


def personal(folder, words):
    """Each place in folder that holds personal data, as "<file>: <what> (<text>)". The paths are read, and the bytes
    of every file; a zip-format file, such as a workbook, is read member by member. Returns the places and the count
    of zip-format files read."""
    rules = PERSONAL + [("a word of your own", re.compile(re.escape(w), re.I)) for w in words]
    found, zips = [], 0

    def scan(name, text):
        found.extend(f"{name}: {what} ({m.group(0)})" for what, rule in rules for m in rule.finditer(text))

    for rel in walk(folder):
        scan(rel, rel)
        data = (Path(folder) / rel).read_bytes()
        if data[:4] == b"PK\x03\x04":
            zips += 1
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                for member in z.namelist():
                    scan(f"{rel}!{member}", z.read(member).decode("utf-8", "replace"))
        else:
            scan(rel, data.decode("utf-8", "replace"))
    return found, zips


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


def build(src, work):
    """Copies the kept files of src into the empty folder work and writes the three shortened files. Returns the count
    of files copied."""
    kept = [p for p in files(src) if wanted(p)]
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
    if a move fails, so a failure leaves what was there before."""
    placed = []
    try:
        for there in (dst, archive):
            if there.exists():
                os.replace(there, old / there.name)
        os.replace(made, archive)
        placed.append(archive)
        os.replace(new, dst)
        placed.append(dst)
    except BaseException:
        for there in placed:
            shutil.rmtree(there) if there.is_dir() else there.unlink()
        for there in (dst, archive):
            if (old / there.name).exists():
                os.replace(old / there.name, there)
        raise


def main(src, dst, replace=False, forbid=()):
    src, dst = Path(src).resolve(), Path(dst).resolve()
    archive = dst.with_name(dst.name + ".zip")
    if not (src / "scripts" / "check.sh").is_file():
        sys.exit(f"{src} is not a release folder: it holds no scripts/check.sh.")
    for there in (dst, archive):
        if there.exists() and not replace:
            sys.exit(f"{there} exists already. Name a new folder, or give --replace to replace it.")
    if dst.exists() and not dst.is_dir():
        sys.exit(f"{dst} is a file, not a folder made before. Name a new folder.")
    if (src / ".git").exists() and is_git_copy(src):
        commit = (_git(src, "rev-parse", "--short", "HEAD") or "no commit").strip()
        print(f"made from the files Git tracks in {src}, at commit {commit}")
        loose = [line[3:] for line in (_git(src, "status", "--porcelain", "--untracked-files=no") or "").splitlines()]
        if loose:
            print(_listed(f"not committed, and shipped as they are on disk ({len(loose)})", loose))
    dst.parent.mkdir(parents=True, exist_ok=True)
    # Everything is made in one temporary folder beside the new one, and moved into place only when it is whole.
    work = Path(tempfile.mkdtemp(prefix=f".{dst.name}-", dir=dst.parent))
    try:
        new = work / dst.name
        count = build(src, new)
        # The zip holds the folder under its own name, so it unpacks to one folder.
        made = Path(shutil.make_archive(str(work / "folder"), "zip", root_dir=work, base_dir=dst.name))
        differ = zip_differs(made, new)
        if differ:
            sys.exit(_listed("the zip does not hold the folder's files byte for byte, so nothing was written", differ))
        found, zips = personal(new, own_words(src, forbid))
        if found:
            sys.exit(_listed(f"personal data in {len(found)} places, so nothing was written. Take it out of the "
                             f"release, or out of KEEP", found))
        changed = changes(dst, new) if dst.is_dir() else None
        old = work / "old"
        old.mkdir()
        _put_in_place(made, new, dst, archive, old)
    finally:
        shutil.rmtree(work, ignore_errors=True)
    total = sum(1 for _ in walk(dst))
    print(f"copied {count} files to {dst} and wrote {archive}")
    print(f"the zip holds the folder's {total} files byte for byte")
    print(f"no personal data in the {total} files and the {zips} zip-format files among them")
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
