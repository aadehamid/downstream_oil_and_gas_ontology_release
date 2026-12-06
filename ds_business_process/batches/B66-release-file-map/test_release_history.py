"""Check the archived package record and its migration entries."""

import csv
from io import StringIO

import verify_release_history as history
from build_files_map import PROJECT


def test_archive_inventory_matches_the_protected_tree_and_the_migration_ledger():
    generated = history.history_csv(history.REPO)
    assert history.INVENTORY.read_bytes() == generated.encode("utf-8")
    inventory = list(csv.DictReader(StringIO(generated)))
    with (PROJECT / "migration/release-history-files.csv").open(newline="", encoding="utf-8") as stream:
        ledger = list(csv.DictReader(stream))
    paths = {row["predecessor_path"] for row in inventory}
    assert len(inventory) == len(ledger) == len(paths)
    assert paths == {row["path"] for row in ledger}
    for row in inventory:
        manifest = row["verified_by_manifest"]
        if manifest:
            assert manifest in paths and manifest.rpartition("/")[0] == row["predecessor_path"].rpartition("/")[0]
