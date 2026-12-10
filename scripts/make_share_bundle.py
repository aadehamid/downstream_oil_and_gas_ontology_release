"""Copies the part of a KPI Store release that a team needs to run and change the ontology into a new folder.

Usage: python scripts/make_share_bundle.py <release folder> <new folder>

The new folder holds every file that KEEP names and DROP does not, unchanged, and one file written new: a
scripts/check.sh without the lines that name a file the folder does not hold. Rehearsals on copies of 1.2 showed that
the folder passes its check, takes a KPI change and a new module, and passes its check again (KPI-DEC-0007). The
parts left out are the tests of the commands, scripts and skills, the CI, the work records and the viewer builders.
Run it on a clean copy of the release, such as `git archive`'s, because it copies untracked files too.
"""
import fnmatch
import re
import shutil
import sys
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
    # The documents, the viewers, the intake pack
    "best-practices/controlled-vocabulary.html", "best-practices/controlled-vocabulary-end-to-end.png",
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


def short_check(text, has):
    """check.sh without each line that names a path the bundle does not hold (has(path) is False), and without the
    line that runs the skills' own tests. When the line dropped ended a list of continued lines, the line kept
    before it loses its trailing backslash, so the list still ends."""
    out = []
    for line in text.splitlines():
        if line.startswith("(cd skills") or not all(has(p) for p in PATH.findall(line)):
            if not line.rstrip().endswith("\\") and out and out[-1].rstrip().endswith("\\"):
                out[-1] = out[-1].rstrip()[:-1].rstrip()
            continue
        out.append(line)
    return "\n".join(out) + "\n"


def main(src, dst):
    src, dst = Path(src).resolve(), Path(dst).resolve()
    if dst.exists():
        sys.exit(f"{dst} exists already. Name a new folder.")
    kept = [p for p in files(src) if wanted(p)]
    for rel in kept:
        (dst / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src / rel, dst / rel)
    check = dst / "scripts" / "check.sh"
    check.parent.mkdir(parents=True, exist_ok=True)
    with open(check, "w", encoding="utf-8", newline="\n") as f:
        f.write(short_check((src / "scripts" / "check.sh").read_text(encoding="utf-8"), lambda p: (dst / p).exists()))
    print(f"copied {len(kept)} files and wrote scripts/check.sh to {dst}")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2])
