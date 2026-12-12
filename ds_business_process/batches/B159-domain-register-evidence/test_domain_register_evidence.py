"""Keep the verified pricing evidence reachable from the domain register."""

import csv
from pathlib import Path


HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]


def test_documentation_cites_a_registered_filing_facsimile():
    with (HERE / "sources.csv").open(encoding="utf-8", newline="") as stream:
        [source] = list(csv.DictReader(stream))
    with (PROJECT / "registers/sources.csv").open(encoding="utf-8", newline="") as stream:
        [registered] = [row for row in csv.DictReader(stream) if row["key"] == source["key"]]

    assert registered["address"] == source["url"]
    assert registered["listed_in"] == "batches/B159-domain-register-evidence/sources.csv"
    for field in ("title", "publisher", "version", "access_date", "tier", "kind"):
        assert registered[field] == source[field]
    assert registered["status"] == "read"

    note = (HERE / "README.md").read_text(encoding="utf-8")
    register = (PROJECT / "DATA-DOMAIN-REGISTER.md").read_text(encoding="utf-8")
    assert "(sources.csv)" in note
    assert register.count("(batches/B159-domain-register-evidence/README.md)") == 2
