"""Where the migration map lives, and whether this copy has it.

The migration map is the folder ds_business_process/migration/: the tables that pair each predecessor IRI with its new
IRI, the approved, exclusion and gap lists, and the file ledgers. It carries the predecessor's company namespace, so it
stays on the owner's machine. Git ignores it and the public repository does not publish it (DSBP-DEC-0431, item 5).
One file of the folder is tracked: RECEIPT, the skill bundle's receipt, which is not predecessor data. It is not part
of the map: a copy with only the receipt lacks the map, and reading the receipt is not reading the map.

Every reader asks this module. A test that reads the map is skipped with REASON where the folder is absent
(ds_business_process/conftest.py), and runs as before where it exists. The packaged Core checks leave out the parts
of V2, V3, V6 and V7 that read the map (packaged_core.py). The consistency graph records a cited map file as a local
file (dsbp_graph.py).
"""
from __future__ import annotations

import os
from pathlib import Path
import re

FOLDER = Path(os.path.realpath(Path(__file__).parents[1] / "migration"))
RELATIVE = "ds_business_process/migration"
RECEIPT = "skills-source.json"
REASON = (f"needs the migration map {RELATIVE}/, which is kept on the owner's machine and is not in the "
          "repository (git-ignored); this copy lacks it")


def present(folder: Path = FOLDER) -> bool:
    """Whether this copy has the map: the folder holds a file other than the receipt."""
    return folder.is_dir() and any(p.name != RECEIPT for p in folder.iterdir())


def inside(path: str | os.PathLike, folder: Path = FOLDER) -> bool:
    """Whether a path (absolute, or relative to the working directory) is the map folder or a map file in it. The
    receipt is not a map file."""
    try:
        full = Path(os.path.realpath(os.fsdecode(path)))
    except (TypeError, ValueError):
        return False
    return full == folder or (folder in full.parents and full != folder / RECEIPT)


def mentioned(text: str) -> bool:
    """Whether a failure's text names the map folder or a map file other than the receipt, as a builder run in a
    subprocess reports a missing map file."""
    return any(not name.startswith(RECEIPT) for root in (RELATIVE, str(FOLDER))
               for name in re.findall(re.escape(root) + r"/?([^\s'\"`)\],:]*)", text))


def files(folder: Path = FOLDER) -> set[str]:
    """The map's files on disk, as repository paths (ds_business_process/migration/<name>); none without the map.
    The tracked receipt is left out."""
    if not folder.is_dir():
        return set()
    return {f"{RELATIVE}/{p.relative_to(folder).as_posix()}" for p in folder.rglob("*")
            if p.is_file() and p != folder / RECEIPT}
