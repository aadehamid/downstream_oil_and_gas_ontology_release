"""Where the migration map lives, and whether this copy has it.

The migration map is the folder ds_business_process/migration/: the tables that pair each predecessor IRI with its new
IRI, the approved, exclusion and gap lists, and the file ledgers. It carries the predecessor's company namespace, so it
stays on the owner's machine. Git ignores it and the public repository does not publish it (owner, 2026-12-15).

Every reader asks this module. A test that reads the map is skipped with REASON where the folder is absent
(ds_business_process/conftest.py), and runs as before where it exists. The packaged Core checks leave out the parts
of V2, V3, V6 and V7 that read the map (packaged_core.py). The consistency graph records a cited map file as a local
file (dsbp_graph.py).
"""
from __future__ import annotations

import os
from pathlib import Path

FOLDER = Path(os.path.realpath(Path(__file__).parents[1] / "migration"))
RELATIVE = "ds_business_process/migration"
REASON = (f"needs the migration map {RELATIVE}/, which is kept on the owner's machine and is not in the "
          "repository (git-ignored); this copy lacks it")


def present(folder: Path = FOLDER) -> bool:
    """Whether this copy has the map: the folder exists and holds at least one file."""
    return folder.is_dir() and any(folder.iterdir())


def inside(path: str | os.PathLike, folder: Path = FOLDER) -> bool:
    """Whether a path (absolute, or relative to the working directory) is the map folder or a file in it."""
    try:
        full = Path(os.path.realpath(os.fsdecode(path)))
    except (TypeError, ValueError):
        return False
    return full == folder or folder in full.parents


def mentioned(text: str) -> bool:
    """Whether a failure's text names the map folder, as a builder run in a subprocess reports a missing map file."""
    return RELATIVE in text or str(FOLDER) in text


def files(folder: Path = FOLDER) -> set[str]:
    """The map's files on disk, as repository paths (ds_business_process/migration/<name>); none without the map."""
    if not folder.is_dir():
        return set()
    return {f"{RELATIVE}/{p.relative_to(folder).as_posix()}" for p in folder.rglob("*") if p.is_file()}
