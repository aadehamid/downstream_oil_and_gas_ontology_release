"""Keep the two distinct distribution allocation publications in the source register."""

import csv
from pathlib import Path


HERE = Path(__file__).resolve().parent


def test_allocation_sources_keep_the_reviewed_versions_and_locators():
    with (HERE / "sources.csv").open(newline="", encoding="utf-8") as stream:
        captures = {row["key"]: row for row in csv.DictReader(stream)}
    with (HERE.parents[1] / "registers/sources.csv").open(newline="", encoding="utf-8") as stream:
        register = {row["key"]: row for row in csv.DictReader(stream)}

    assert {key: row["version"] for key, row in captures.items()} == {
        "west-shore-allocation-2020": "August 2020, section 2.5, PDF p. 8",
        "australia-liquid-fuel-emergency-act-2025": "Compilation No. 17 in force 5 December 2025, sections 16 and 21",
    }
    for key, capture in captures.items():
        recorded = register[key]
        assert recorded["address"] == capture["url"]
        for field in ("publisher", "version", "access_date"):
            assert recorded[field] == capture[field]
        assert recorded["listed_in"] == f"batches/{HERE.name}/sources.csv"
