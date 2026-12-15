"""Check migration_map.py: what counts as the map, the tracked name hashes, and which texts name a missing map file."""
from __future__ import annotations

import pytest

import migration_map  # loaded by ds_business_process/conftest.py


def test_the_tracked_name_hashes_match_the_map_on_disk():
    if not migration_map.present():
        pytest.skip(f"the name hashes are checked against the map, and this copy {migration_map.REASON}")
    on_disk = {migration_map.name_hash(path.rsplit("/", 1)[1]) for path in migration_map.files()}
    assert migration_map.known_hashes() == on_disk, (
        "the map's files changed: run python ds_business_process/validation/migration_map.py names")


def test_names_are_written_sorted_from_the_map_and_the_receipt_is_left_out(tmp_path):
    folder = tmp_path / "migration"
    folder.mkdir()
    for name in ("b.csv", "a.txt", migration_map.RECEIPT, ".DS_Store"):
        (folder / name).write_text("x\n", encoding="utf-8")
    names = tmp_path / "names.sha256"
    assert migration_map.write_names(folder, names) == 2
    lines = [line for line in names.read_text(encoding="utf-8").splitlines() if not line.startswith("#")]
    assert lines == sorted(migration_map.name_hash(n) for n in ("a.txt", "b.csv"))
    assert migration_map.is_known("a.txt", names) and not migration_map.is_known("c.csv", names)
    assert not migration_map.is_known(migration_map.RECEIPT, names)


def test_names_are_not_written_without_the_map(tmp_path):
    folder = tmp_path / "migration"
    folder.mkdir()
    (folder / migration_map.RECEIPT).write_text("{}\n", encoding="utf-8")
    with pytest.raises(SystemExit, match="lacks it"):
        migration_map.write_names(folder, tmp_path / "names.sha256")


@pytest.mark.parametrize("entries, expected", [
    ([], False),
    ([migration_map.RECEIPT], False),
    ([".DS_Store"], False),
    (["sub/"], False),
    (["core-approved.txt"], True),
])
def test_only_a_regular_file_that_is_not_a_dot_file_or_the_receipt_is_the_map(tmp_path, entries, expected):
    folder = tmp_path / "migration"
    folder.mkdir()
    for entry in entries:
        if entry.endswith("/"):
            (folder / entry).mkdir()
        else:
            (folder / entry).write_text("x\n", encoding="utf-8")
    assert migration_map.present(folder) is expected
    assert bool(migration_map.files(folder)) is expected


def test_a_text_names_a_missing_map_file_only_with_a_file_name_in_this_repository(tmp_path):
    folder = tmp_path / "ds_business_process" / "migration"
    folder.mkdir(parents=True)
    (folder / "here.csv").write_text("x\n", encoding="utf-8")
    missing = "ds_business_process/migration/core-process-map.csv"
    assert migration_map.mentioned(f"No such file: '{missing}'", folder)
    assert migration_map.mentioned(f"No such file: '{tmp_path}/{missing}'", folder)
    windows = missing.replace("/", "\\")
    assert migration_map.mentioned(f"No such file: '{windows}'", folder)
    assert migration_map.mentioned(f"No such file: {windows!r}", folder)  # a repr doubles each backslash
    assert not migration_map.mentioned("No such file: 'ds_business_process\\migration\\here.csv'", folder)
    assert not migration_map.mentioned("No such file: 'ds_business_process/migration/here.csv'", folder)
    assert not migration_map.mentioned("see ds_business_process/migration/ for the map", folder)
    assert not migration_map.mentioned(f"ds_business_process/migration/{migration_map.RECEIPT}", folder)
    assert not migration_map.mentioned(f"/elsewhere/{missing}", folder)


def test_a_drive_letter_is_part_of_the_path_before_the_map_folder(tmp_path):
    folder = tmp_path / "ds_business_process" / "migration"
    folder.mkdir(parents=True)
    named = migration_map._NAMED.findall(r"No such file: 'D:/a/r/ds_business_process/migration/core-process-map.csv'")
    assert named == [("D:/a/r/", "core-process-map.csv")]
    assert not migration_map.mentioned(r"No such file: 'D:\a\r\ds_business_process\migration\core-process-map.csv'", folder)
