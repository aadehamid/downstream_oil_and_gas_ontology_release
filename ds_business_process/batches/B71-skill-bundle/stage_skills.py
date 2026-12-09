"""Stage the reusable skills from a pinned source commit and account for the predecessor files."""

from argparse import ArgumentParser
import csv
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import subprocess
import sys
from tempfile import TemporaryDirectory

REPO = Path(__file__).resolve().parents[3]
PORTABLE_COPIER = "scripts/stage_ontology_skills.py"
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
MAINTAINER_TESTS = {
    "skills/ontology/scripts/test_playbook_guide.py": "scripts/test_playbook_guide.py",
    "skills/scripts/test_playbook_html.py": "scripts/test_playbook_html.py",
}
BUNDLE_AUDITOR = "ds_business_process/batches/B66-release-file-map/build_files_map.py"
COLUMNS = (
    "path", "disposition", "kind", "target_path", "reason", "basis",
    "company_terms", "env_names", "old_ns_iris", "credential_like",
)


def source_environment():
    env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    env["GIT_NO_REPLACE_OBJECTS"] = "1"
    return env


def git(repository: Path, *argv: str) -> bytes:
    return subprocess.check_output(
        ["git", "--no-replace-objects", "-C", str(repository), *argv], env=source_environment()
    )


def file_mode(path: Path) -> int:
    info = path.lstat()
    if getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
        return 0
    return info.st_mode


def skill_files(directory: Path):
    if not stat.S_ISDIR(file_mode(directory)):
        raise ValueError("The staged skills must be in a regular directory.")
    pending = [directory]
    while pending:
        for entry in pending.pop().iterdir():
            mode = file_mode(entry)
            if stat.S_ISREG(mode):
                yield entry
            elif stat.S_ISDIR(mode):
                pending.append(entry)
            else:
                raise ValueError(f"Unexpected file type in staged skills: {entry.relative_to(directory)}")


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


def supersession_row(source, revision, path, maintainer_path, approved):
    prefix = "DSBP-DEC-0035; source commit "
    row = {
        "path": path, "target_path": BUNDLE_AUDITOR,
        "disposition": "superseded", "kind": "excluded",
        "reason": ("Source CI checks the playbook and renderer with maintainer fixtures. "
                   "The release audit checks the assembled skill files."),
    }
    previous = approved.get(path, {})
    previous_basis = previous.get("basis", "")
    prior_pin = re.fullmatch(re.escape(prefix) + r"([a-f0-9]{40}); " + re.escape(maintainer_path),
                             previous_basis)
    if prior_pin and all(previous.get(key) == value for key, value in row.items()):
        old = prior_pin[1]
        resolved = git(source, "rev-parse", "--verify", "--end-of-options", f"{old}^{{commit}}").decode().strip()
        if resolved != old:
            raise ValueError("The approved skill disposition must cite a commit SHA.")
        if tracked(source, old, maintainer_path) == tracked(source, revision, maintainer_path):
            return {**row, "basis": previous_basis}
    return {**row, "basis": f"{prefix}{revision}; {maintainer_path}"}


def stage(source: Path, revision: str, out: Path, *, reviewed_source: bool = False,
          approved_exclusions: Path | None = None) -> int:
    if not re.fullmatch(r"[a-f0-9]{40}", revision):
        raise ValueError("Pass the full shared skill source commit SHA.")
    try:
        out.lstat()
    except FileNotFoundError:
        pass
    else:
        raise ValueError(f"The staging output already exists: {out}")
    try:
        pinned = git(source, "rev-parse", "--verify", "--end-of-options", f"{revision}^{{commit}}")
    except subprocess.CalledProcessError:
        raise ValueError("The shared skill source SHA must identify a commit.") from None
    if pinned.strip() != revision.encode("ascii"):
        raise ValueError("The shared skill source SHA must identify the commit itself.")
    copier_entry = tracked(source, revision, PORTABLE_COPIER).get(PORTABLE_COPIER)
    if copier_entry is None:
        raise ValueError("The pinned skill source must provide the portable copy tool.")
    _, copier_blob = copier_entry
    copier_bytes = git(source, "cat-file", "blob", copier_blob)
    approved = {}
    if approved_exclusions is not None:
        with approved_exclusions.open(encoding="utf-8", newline="") as stream:
            for row in csv.DictReader(stream):
                if row["path"] in approved:
                    raise ValueError(f"Repeated approved disposition: {row['path']}")
                approved[row["path"]] = row

    out.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=out.parent) as tmp:
        scratch = Path(tmp)
        package = scratch / "bundle"
        copier = scratch / "stage_ontology_skills.py"
        copier.write_bytes(copier_bytes)
        command = [
            sys.executable, "-I", str(copier), "--source", str(source.resolve()),
            "--commit", revision, "--out", str(package / "skills"),
        ]
        for target in SKILL_ROOTS.values():
            command.extend(("--skill", target.removeprefix("skills/")))
        env = source_environment()
        subprocess.run(command, check=True, env=env)
        subprocess.run([*command, "--check"], check=True, env=env)
        copied_files = set(skill_files(package / "skills"))

        files = {}
        for origin, target in SKILL_ROOTS.items():
            entries = tracked(source, revision, origin)
            for output in copied_files:
                if package / target not in output.parents:
                    continue
                destination = output.relative_to(package).as_posix()
                path = origin + destination.removeprefix(target)
                if path not in entries:
                    raise ValueError(f"The portable copy returned an untracked file: {destination}")
                mode, blob = entries[path]
                files[destination] = (revision, path, mode, blob)

        baseline = tracked(REPO, BASELINE, "skills")
        superseded = {
            old: new for old, new in MAINTAINER_TESTS.items()
            if old in baseline and old not in files and tracked(source, revision, new)
        }
        local_copies = LOCAL_COPIES - superseded.keys()
        for path in sorted(local_copies):
            mode, blob = baseline[path]
            output = package / path
            output.parent.mkdir(parents=True, exist_ok=True)
            if output.exists():
                raise ValueError(f"The portable copy conflicts with a predecessor helper: {path}")
            output.write_bytes(git(REPO, "cat-file", "blob", blob))
            output.chmod(int(mode, 8) & 0o777)
            files[path] = (BASELINE, path, mode, blob)
        missing = baseline.keys() - files.keys() - superseded.keys()
        if missing:
            raise ValueError("Give these predecessor skill files an explicit disposition: " + ", ".join(sorted(missing)))

        receipts = []
        for destination, (commit, path, mode, blob) in sorted(files.items()):
            contents = (package / destination).read_bytes()
            repository = REPO if destination in local_copies else source
            if contents != git(repository, "cat-file", "blob", blob):
                raise ValueError(f"The portable copy differs from the source Git blob: {destination}")
            receipts.append({"path": destination, "origin_path": path, "source_commit": commit,
                             "mode": mode, "sha256": hashlib.sha256(contents).hexdigest()})

        ledger = package / "migration" / "skills-files.csv"
        ledger.parent.mkdir()
        with ledger.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=COLUMNS, lineterminator="\n")
            writer.writeheader()
            for path in sorted(baseline):
                if path in superseded:
                    writer.writerow(supersession_row(source, revision, path, superseded[path], approved))
                else:
                    commit = files[path][0]
                    copied = baseline[path] == files[path][-2:]
                    writer.writerow({
                        "path": path, "target_path": path,
                        "disposition": "migrate-as-is" if copied else "migrate-generalized",
                        "kind": "as-is" if copied else "generalized",
                        "reason": "Carry the reusable skill or its supporting file into the bundle.",
                        "basis": f"DSBP-DEC-0035; source commit {commit}",
                    })

        record = package / "migration" / "skills-source.json"
        receipt = {"preview": not reviewed_source, "files": receipts}
        record.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8", newline="\n")
        verify(package, record, allow_preview=not reviewed_source)
        package.rename(out)
    return len(baseline)


def verify(root: Path, committed_receipt: Path, *, allow_preview: bool = False) -> dict[str, str]:
    """Check the assembled skill tree against the receipt in the source checkout."""
    if not stat.S_ISREG(file_mode(committed_receipt)):
        raise ValueError("The source skill receipt must be a regular file.")
    return verify_receipt(root, committed_receipt.read_bytes(), allow_preview=allow_preview)


def verify_receipt(root: Path, expected_bytes: bytes, *, allow_preview: bool = False) -> dict[str, str]:
    """Check the staged tree against the supplied receipt bytes."""
    root = root.resolve()
    received = root / "migration" / "skills-source.json"
    if received.resolve() != received or not received.is_file() or received.read_bytes() != expected_bytes:
        raise ValueError("The assembled skill receipt differs from the source checkout's receipt.")
    receipt = json.loads(expected_bytes)
    if (not isinstance(receipt, dict) or type(receipt.get("preview")) is not bool
            or not isinstance(receipt.get("files"), list)):
        raise ValueError("The skill receipt must declare its preview status and files.")
    if receipt["preview"] and not allow_preview:
        raise ValueError("A preview skill receipt is allowed only in a preview package.")
    actual = {p.relative_to(root).as_posix() for p in skill_files(root / "skills")}
    paths = {}
    for record in receipt["files"]:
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
        if record["mode"] not in {"100644", "100755"} or (os.name != "nt" and mode != record["mode"]):
            raise ValueError(f"Assembled skill file has the wrong Git mode: {path}")
        paths[path] = record["mode"]
    if paths.keys() != actual or not paths:
        extras = ", ".join(sorted(actual - paths.keys()))
        raise ValueError(f"The assembled skill tree and receipt differ. Unrecorded files: {extras}")
    return paths


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, type=Path, help="checkout of the maintained skill repository")
    parser.add_argument("--commit", required=True, help="the full reviewed commit in the shared skill repository")
    parser.add_argument("--out", required=True, type=Path, help="a new staging directory")
    parser.add_argument("--reviewed-source", action="store_true", help="attest the source commit has passed review")
    parser.add_argument("--approved-exclusions", type=Path,
                        help="preserve the approved basis of a supersession when its cited file is identical")
    options = parser.parse_args()
    count = stage(options.source, options.commit, options.out, reviewed_source=options.reviewed_source,
                  approved_exclusions=options.approved_exclusions)
    print(f"Recorded {count} predecessor skill files in the migration ledger.")
