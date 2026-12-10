"""Copies the part of a KPI Store release that a team needs to run and change the ontology into a new folder.

Usage: python scripts/make_share_bundle.py <release folder> <new folder>

The new folder holds every file that KEEP names and DROP does not, unchanged, except three files written new: a
scripts/check.sh without the checks whose files the folder does not hold, a scripts/pinned-tests.txt without the tests
whose files it does not hold, and a decisions index that lists only the records the folder holds. A zip of the folder is written beside it, under the folder's name. The folder is built
under a temporary name and renamed at the end, so a run that fails leaves neither the folder nor the zip. Rehearsals on copies of 1.2 showed that
the folder passes its check, takes a KPI change and a new module, and passes its check again (KPI-DEC-0007). The
parts left out are the tests of the commands, scripts and skills, the CI, the work records and the viewer builders.
Run it on a clean copy of the release, such as `git archive`'s, because it copies untracked files too.
"""
import fnmatch
import os
import re
import shutil
import sys
import tempfile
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


def files(root):
    """Every file under root, as a path relative to it with forward slashes, outside .git."""
    for p in sorted(root.rglob("*")):
        if p.is_file() and ".git" not in p.relative_to(root).parts:
            yield p.relative_to(root).as_posix()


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


def main(src, dst):
    src, dst = Path(src).resolve(), Path(dst).resolve()
    archive = dst.with_name(dst.name + ".zip")
    if not (src / "scripts" / "check.sh").is_file():
        sys.exit(f"{src} is not a release folder: it holds no scripts/check.sh.")
    for there in (dst, archive):
        if there.exists():
            sys.exit(f"{there} exists already. Name a new folder.")
    dst.parent.mkdir(parents=True, exist_ok=True)
    # Everything is made in one temporary folder beside the new one, and moved into place only when it is whole.
    work = Path(tempfile.mkdtemp(prefix=f".{dst.name}-", dir=dst.parent))
    try:
        count = build(src, work / dst.name)
        # The zip holds the folder under its own name, so it unpacks to one folder.
        made = Path(shutil.make_archive(str(work / "folder"), "zip", root_dir=work, base_dir=dst.name))
        os.replace(made, archive)
        try:
            (work / dst.name).rename(dst)
        except BaseException:
            archive.unlink(missing_ok=True)
            raise
    finally:
        shutil.rmtree(work, ignore_errors=True)
    print(f"copied {count} files to {dst} and wrote {archive}")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2])
