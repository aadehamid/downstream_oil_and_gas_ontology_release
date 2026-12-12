"""Verify the retained record of selected predecessor releases and their files."""

import argparse
import csv
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path, PurePosixPath
import re
from subprocess import CalledProcessError

from build_files_map import BASELINE, HERE, REPO, baseline_git, tree_paths

ORIGINAL_RELEASE = "business_architecture/ontology/release"
RELEASES = "business_architecture/ontology/releases"
ARCHIVE = f"{RELEASES}/previous"
PACKAGES = ("core/2.3.0", "integration/2.4.0", "market-data/1.0.0", "technical-graph/1.0.0")
CHANGELOGS = (
    *(f"core/CHANGELOG-2.{minor}.0.md" for minor in range(5)),
    *(f"{module}/CHANGELOG.md" for module in ("integration", "logical-model", "market-data", "technical-graph")),
)
CORE_BUILDERS = (
    "build_core.py", "build_core_next.py", "build_core_2_1.py", "build_core_2_2.py",
    "build_core_2_3.py", "build_core_2_4.py",
)
CORE_BUILD_TESTS = ("test_build_core_2_4.py",)
CORE_BUILD_SUPPORT = ("core-2-2-0-expected-text.json", "frozen_sources.py")
CORE_BUILD_INPUTS = (
    "frozen/.gitkeep",
    "frozen/4906666a0650-downstream_process_map.json",
    "frozen/82593547cc16-downstream_process_map.json",
    "frozen/b75fd991e243-downstream_process_map.json",
    "frozen/c351ef0ecb1e-downstream_process_map.json",
)
EDITORIAL_BUILD = "business_architecture/ontology/build/scripts"
EDITORIAL_SCRIPTS = (
    "step3d-naming-pass-apply.py",
    *(f"step3d-naming-pass-apply-batch{number}.py" for number in range(1, 7)),
    "step3d-naming-pass-apply-kpi6.py",
    "step3d-ptc001-tree-pass.py",
    "step3d-ptc001-workbook-update.py",
)
OTHER_BUILD_SCRIPTS = (
    "r1-gate-check.py", "r1-json-update.py", "r1-workbook-update.py", "relation-correct.py",
    "scope-note-append.py", "step3c-source-traceability.py", "step3c-workbook-validate.py",
    "test_relation_correct.py", "test_scope_note_append.py", "test_step3c_workbook_validate.py",
)
PROPOSALS = "business_architecture/business_process/proposals/"
INVENTORY = HERE / "release-history.csv"


def archive_rows(package, paths, read):
    prefix = f"{ARCHIVE}/{package}/"
    manifest_path = prefix + "manifest.json"
    manifest_bytes = read(manifest_path)
    manifest = json.loads(manifest_bytes)
    module, version = package.split("/")
    if not isinstance(manifest, dict) or (manifest.get("module"), manifest.get("version")) != (module, version):
        raise ValueError(f"Archive manifest has the wrong identity: {manifest_path}")
    hashes = manifest.get("files")
    if not isinstance(hashes, dict) or not hashes:
        raise ValueError(f"Archive manifest needs file hashes: {manifest_path}")
    if any(name in {"", ".", "..", "manifest.json"} or PurePosixPath(name).name != name
           or chr(92) in name or ":" in name for name in hashes):
        raise ValueError(f"Archive manifest has an invalid local file: {manifest_path}")
    if any(not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest)
           for digest in hashes.values()):
        raise ValueError(f"Archive manifest has an invalid digest: {manifest_path}")
    package_paths = {path for path in paths if path.startswith(prefix)}
    if package_paths != {manifest_path, *(prefix + name for name in hashes)}:
        raise ValueError(f"Archive manifest inventory differs from the protected tree: {manifest_path}")
    rows = [(manifest_path, sha256(manifest_bytes).hexdigest(), "")]
    for name, expected in hashes.items():
        path = prefix + name
        actual = sha256(read(path)).hexdigest()
        if actual != expected:
            raise ValueError(f"Archive file differs from its manifest: {path}")
        rows.append((path, actual, manifest_path))
    return rows


def history_csv(repo):
    """Read the protected tree and verify each archived package against its own manifest."""
    paths = tree_paths(repo, BASELINE)

    def read(path):
        return baseline_git(repo, "cat-file", "blob", f"{BASELINE}:{path}")

    notes = [f"{RELEASES}/{suffix}" for suffix in (*CHANGELOGS, "previous/README.md")]
    notes.extend(f"{ORIGINAL_RELEASE}/CHANGELOG.{ext}" for ext in ("md", "html"))
    frozen_prefix = f"{ORIGINAL_RELEASE}/frozen/"
    recorded_frozen = {f"{ORIGINAL_RELEASE}/{name}" for name in CORE_BUILD_INPUTS}
    if {path for path in paths if path.startswith(frozen_prefix)} != recorded_frozen:
        raise ValueError("The frozen Core input inventory differs from the protected tree.")
    historical = notes + [
        f"{ORIGINAL_RELEASE}/{name}" for name in (*CORE_BUILDERS, *CORE_BUILD_TESTS, *CORE_BUILD_SUPPORT)
    ]
    historical.extend(recorded_frozen)
    editorial_prefix = f"{EDITORIAL_BUILD}/"
    recorded_editorial = {editorial_prefix + name for name in EDITORIAL_SCRIPTS}
    build_script_paths = {path for path in paths if path.startswith(editorial_prefix)}
    other_scripts = {editorial_prefix + name for name in OTHER_BUILD_SCRIPTS}
    if build_script_paths != recorded_editorial | other_scripts:
        raise ValueError("The build script inventory differs from the protected tree.")
    historical.extend(recorded_editorial)
    historical.extend(path for path in paths if path.startswith(PROPOSALS))
    rows = [(path, sha256(read(path)).hexdigest(), "") for path in historical]
    for package in PACKAGES:
        rows.extend(archive_rows(package, paths, read))
    out = StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(("predecessor_path", "sha256", "verified_by_manifest"))
    writer.writerows(sorted(rows))
    return out.getvalue()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, help="write a fresh history inventory to a new path")
    args = parser.parse_args()
    try:
        expected = history_csv(REPO)
        if args.out:
            with args.out.open("x", encoding="utf-8", newline="") as stream:
                stream.write(expected)
        elif INVENTORY.read_bytes() != expected.encode("utf-8"):
            raise ValueError("The checked-in history inventory differs from the protected tree.")
    except (CalledProcessError, OSError, ValueError, KeyError) as error:
        parser.exit(1, f"{error}\n")
    print(f"Verified {len(expected.splitlines()) - 1} predecessor files in the release history.")


if __name__ == "__main__":
    main()
