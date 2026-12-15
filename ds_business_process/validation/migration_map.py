"""Where the migration map lives, and whether this copy has it.

The migration map is the folder ds_business_process/migration/: the tables that pair each predecessor IRI with its new
IRI, the approved, exclusion and gap lists, and the file ledgers. It carries the predecessor's company namespace, so it
stays on the owner's machine. Git ignores it and the public repository does not publish it (DSBP-DEC-0431, item 5).
One file of the folder is tracked: RECEIPT, the skill bundle's receipt, which is not predecessor data. It is not part
of the map: a copy with only the receipt lacks the map, and reading the receipt is not reading the map.

Every reader asks this module. A test that needed a map file is skipped with REASON where the map is absent
(ds_business_process/conftest.py), and runs as before where it exists. The packaged Core checks leave out the parts
of V2, V3, V6 and V7 that read the map (packaged_core.py). The consistency graph records a cited map file as a local
file (dsbp_graph.py).
"""
from __future__ import annotations

import hashlib
import os
from pathlib import Path
import re
import sys

FOLDER = Path(os.path.realpath(Path(__file__).parents[1] / "migration"))
RELATIVE = "ds_business_process/migration"
RECEIPT = "skills-source.json"
NAMES = Path(__file__).resolve().parent / "migration-map-names.sha256"
REASON = (f"needs the migration map {RELATIVE}/, which is kept on the owner's machine and is not in the "
          "repository (git-ignored); this copy lacks it")
# A path in a text that ends in the map folder and a file name: the part before the folder, and the file's name.
_NAMED = re.compile(r"((?:[A-Za-z]:)?[^\s'\"`()\[\]{},;:=]*?)" + re.escape(RELATIVE) + r"/([A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)*)")


def map_file(path: Path) -> bool:
    """Whether a path is a file of the map: a regular file, not a symbolic link or a dot file, other than the receipt."""
    return path.is_file() and not path.is_symlink() and not path.name.startswith(".") and path.name != RECEIPT


def present(folder: Path = FOLDER) -> bool:
    """Whether this copy has the map: the folder holds a regular file, not a dot file, other than the receipt."""
    return folder.is_dir() and any(map_file(p) for p in folder.iterdir())


def is_map_file(path: str | os.PathLike, folder: Path = FOLDER) -> bool:
    """Whether a path (absolute, or relative to the working directory) names a file, or a glob pattern for files, in
    the map folder. The folder itself and the receipt are not map files."""
    try:
        full = Path(os.path.realpath(os.fsdecode(path)))
    except (TypeError, ValueError):
        return False
    return folder in full.parents and full != folder / RECEIPT and plain_name(full.relative_to(folder).as_posix())


def plain_name(name: str) -> bool:
    """Whether a name under the map folder has no empty segment and no segment starting with ".": no "." or "..", so
    it cannot point outside the folder, and no dot file."""
    return all(part and not part.startswith(".") for part in name.split("/"))


def mentioned(text: str, folder: Path = FOLDER) -> bool:
    """Whether a text names a missing map file of this repository, other than the receipt: a path ending in
    ds_business_process/migration/<name>, written relative to the repository or under its root, whose name is a map
    file's (NAMES lists its hash) and whose file is not there. A name that never was a map file does not count. A path into another tree (a test's temporary copy) and the bare folder name do not count."""
    # Windows writes the path with backslashes, doubled where a string's repr is printed.
    text = text.replace("\\\\", "/").replace("\\", "/")
    for prefix, name in _NAMED.findall(text):
        name = name.rstrip(".")  # a full stop that ends a sentence is not part of the name
        if not is_known(name) or (folder / name).exists():
            continue
        if not prefix or os.path.realpath(prefix) == os.path.realpath(folder.parents[1]):
            return True
    return False


def files(folder: Path = FOLDER) -> set[str]:
    """The map's files on disk, as repository paths (ds_business_process/migration/<name>); none without the map.
    The tracked receipt and dot files are left out. It lists the folder, which the test hook does not count as a
    read of the map (conftest.py)."""
    if not folder.is_dir():
        return set()
    return {f"{RELATIVE}/{p.name}" for p in folder.iterdir() if map_file(p)}


def name_hash(name: str) -> str:
    """The SHA-256 of a map file's name (its path under the map folder), as NAMES lists it."""
    return hashlib.sha256(name.encode("utf-8")).hexdigest()


def known_hashes(names: Path = NAMES) -> set[str]:
    """The hashes NAMES lists: one per map file. The names themselves are not tracked, because some carry the
    predecessor's company name."""
    if not names.exists():
        return set()
    return {line.strip() for line in names.read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.startswith("#")}


def is_known(name: str, names: Path = NAMES) -> bool:
    """Whether a name under the map folder (core-process-map.csv) is a file of the map, by its hash in NAMES."""
    return name != RECEIPT and plain_name(name) and name_hash(name) in known_hashes(names)


def write_names(folder: Path = FOLDER, names: Path = NAMES) -> int:
    """Write NAMES from the map on disk: the hash of each map file's name, sorted. Returns how many."""
    if not present(folder):
        raise SystemExit(f"migration_map: cannot write {names.name}: this copy {REASON}")
    hashes = sorted(name_hash(path[len(RELATIVE) + 1:]) for path in files(folder))
    names.write_text(
        "# SHA-256 of the name of each file of the migration map (ds_business_process/migration/), except the\n"
        "# tracked receipt skills-source.json: the graph check accepts a citation of a map file that is not in a\n"
        "# copy only when the name's hash is here (dsbp_graph.py). Regenerate where the map exists, after a map\n"
        "# file is added, removed or renamed: python ds_business_process/validation/migration_map.py names\n"
        + "".join(f"{h}\n" for h in hashes), encoding="utf-8")
    return len(hashes)


if __name__ == "__main__":
    if sys.argv[1:] != ["names"]:
        raise SystemExit("usage: python ds_business_process/validation/migration_map.py names")
    print(f"migration_map: wrote {write_names()} name hashes to {NAMES.name}")
