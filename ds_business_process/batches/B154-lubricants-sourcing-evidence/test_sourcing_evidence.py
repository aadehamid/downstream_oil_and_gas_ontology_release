"""Keep the verified distributors and the specialty example in the public source register."""

import csv
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]


def test_source_register_has_the_verified_finished_product_evidence():
    with (HERE / "sources.csv").open(encoding="utf-8", newline="") as stream:
        sources = {row["key"]: row for row in csv.DictReader(stream)}
    with (PROJECT / "registers/sources.csv").open(encoding="utf-8", newline="") as stream:
        registered = {row["key"]: row for row in csv.DictReader(stream)}

    expected = {
        "reladyne-chevron-distribution": "RelaDyne",
        "reladyne-chevron-finished-products": "RelaDyne",
        "parman-2024-lubricant-sale": "Parman Energy",
        "parman-employee-ownership": "Parman Energy",
        "brenntag-finished-lubricants": "Brenntag",
        "brenntag-exxonmobil-white-oils": "Brenntag",
    }
    assert {key: row["publisher"] for key, row in sources.items()} == expected
    assert len({row["url"] for row in sources.values()}) == len(expected)
    for key, source in sources.items():
        register_row = registered[key]
        assert register_row["address"] == source["url"]
        for field in ("publisher", "title", "version", "access_date", "tier"):
            assert register_row[field] == source[field]
