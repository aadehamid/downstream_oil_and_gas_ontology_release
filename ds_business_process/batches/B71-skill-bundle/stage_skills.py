"""Stage the reusable skills from a pinned source commit and account for the predecessor files."""

from argparse import ArgumentParser
import csv
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import stat
import subprocess
from tempfile import TemporaryDirectory

REPO = Path(__file__).resolve().parents[3]
BASELINE = "ddf6b68b614c8ae5cdaeb935fe435562bf2678d0"
SKILL_ROOTS = {
    "skills/writing/clear-writing": "skills/clear-writing",
    "skills/data/ontology": "skills/ontology",
    "skills/data/ontology-change": "skills/ontology-change",
    "skills/data/ontology-to-lpg": "skills/ontology-to-lpg",
    "skills/data/ontology-visualization": "skills/ontology-visualization",
    "skills/data/rdf-store": "skills/rdf-store",
}
LOCAL_COPIES = {
    "skills/ontology-to-lpg/scripts/check_plugins.py",
    "skills/scripts/build_playbook_html.py",
    "skills/scripts/playbook_template.html",
    "skills/scripts/test_playbook_html.py",
}
COLUMNS = (
    "path", "disposition", "kind", "target_path", "reason", "basis",
    "company_terms", "env_names", "old_ns_iris", "credential_like",
)


def git(repository: Path, *argv: str) -> bytes:
    return subprocess.check_output(["git", "--no-replace-objects", "-C", str(repository), *argv])


def tracked(repository: Path, revision: str, path: str) -> dict[str, tuple[str, str]]:
    found = {}
    for entry in git(repository, "ls-tree", "-rz", revision, "--", path).split(b"\0"):
        if not entry:
            continue
        details, name = entry.decode().split("\t", 1)
        mode, kind, blob = details.split()
        if kind != "blob" or mode not in {"100644", "100755"}:
            raise ValueError(f"A skill artifact must be a regular file: {name}")
        found[name] = (mode, blob)
    return found


def stage(source: Path, revision: str, out: Path) -> int:
    if not re.fullmatch(r"[a-f0-9]{40}", revision):
        raise ValueError("Pass the full shared skill source commit SHA.")
    if out.exists() or out.is_symlink():
        raise ValueError(f"The staging output already exists: {out}")
    files = {}
    for origin, target in SKILL_ROOTS.items():
        entries = tracked(source, revision, origin)
        if f"{origin}/SKILL.md" not in entries:
            raise ValueError(f"The shared source has no skill entry point under {origin}.")
        for path, (mode, blob) in entries.items():
            destination = target + path.removeprefix(origin)
            files[destination] = (source, revision, path, mode, blob)

    baseline = tracked(REPO, BASELINE, "skills")
    for path in sorted(LOCAL_COPIES):
        mode, blob = baseline[path]
        files[path] = (REPO, BASELINE, path, mode, blob)
    missing = baseline.keys() - files.keys()
    if missing:
        raise ValueError("Give these predecessor skill files an explicit disposition: " + ", ".join(sorted(missing)))

    out.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=out.parent) as tmp:
        package = Path(tmp) / "bundle"
        receipts = []
        for destination, (repository, commit, path, mode, blob) in sorted(files.items()):
            output = package / destination
            output.parent.mkdir(parents=True, exist_ok=True)
            contents = git(repository, "cat-file", "blob", blob)
            output.write_bytes(contents)
            output.chmod(int(mode, 8) & 0o777)
            receipts.append({"path": destination, "origin_path": path, "source_commit": commit,
                             "mode": mode, "sha256": hashlib.sha256(contents).hexdigest()})

        ledger = package / "migration" / "skills-files.csv"
        ledger.parent.mkdir()
        with ledger.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=COLUMNS, lineterminator="\n")
            writer.writeheader()
            for entry in receipts:
                path = entry["path"]
                if path in baseline:
                    copied = baseline[path] == files[path][-2:]
                    writer.writerow({
                        "path": path, "target_path": path,
                        "disposition": "migrate-as-is" if copied else "migrate-generalized",
                        "kind": "as-is" if copied else "generalized",
                        "reason": "Carry the reusable skill or its supporting file into the bundle.",
                        "basis": f'DSBP-DEC-0035; source commit {entry["source_commit"]}',
                    })

        record = package / "migration" / "skills-source.json"
        record.write_text(json.dumps(receipts, indent=2) + "\n", encoding="utf-8")
        package.rename(out)
    return len(baseline)


def verify(root: Path, committed_receipt: Path) -> set[str]:
    """Check the assembled skill tree against the receipt in the source checkout."""
    root = root.resolve()
    received = root / "migration" / "skills-source.json"
    expected_bytes = committed_receipt.read_bytes()
    if received.resolve() != received or not received.is_file() or received.read_bytes() != expected_bytes:
        raise ValueError("The assembled skill receipt differs from the source checkout's receipt.")
    records = json.loads(expected_bytes)
    paths = set()
    for record in records:
        path = record["path"]
        relative = PurePosixPath(path)
        if (relative.as_posix() != path or not path.startswith("skills/") or ".." in relative.parts
                or chr(92) in path or ":" in path or path in paths):
            raise ValueError(f"Unsafe or repeated path in the skill receipt: {path}")
        file = root.joinpath(*relative.parts)
        if file.resolve() != file or not file.is_file():
            raise ValueError(f"Missing or unsafe assembled skill file: {path}")
        if hashlib.sha256(file.read_bytes()).hexdigest() != record["sha256"]:
            raise ValueError(f"Assembled skill file differs from its receipt: {path}")
        mode = "100755" if file.stat().st_mode & stat.S_IXUSR else "100644"
        if mode != record["mode"]:
            raise ValueError(f"Assembled skill file has the wrong Git mode: {path}")
        paths.add(path)
    actual = {p.relative_to(root).as_posix() for p in (root / "skills").rglob("*")
              if p.is_file() or p.is_symlink()}
    if paths != actual or not paths:
        extras = ", ".join(sorted(actual - paths))
        raise ValueError(f"The assembled skill tree and receipt differ. Unrecorded files: {extras}")
    return paths


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, type=Path, help="checkout of the maintained skill repository")
    parser.add_argument("--commit", required=True, help="the full reviewed commit in the shared skill repository")
    parser.add_argument("--out", required=True, type=Path, help="a new staging directory")
    options = parser.parse_args()
    count = stage(options.source, options.commit, options.out)
    print(f"Recorded {count} predecessor skill files in the migration ledger.")
