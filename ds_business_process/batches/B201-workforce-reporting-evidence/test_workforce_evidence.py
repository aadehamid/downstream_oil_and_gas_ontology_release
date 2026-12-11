"""Check the workforce evidence reaches the source and hierarchy registers."""

import csv
from pathlib import Path

BATCH = Path(__file__).resolve().parent
PROJECT = BATCH.parents[1]


def test_workforce_evidence_preserves_the_approved_placement_and_published_source():
    with (PROJECT / "research/peer-hierarchy-evidence.csv").open(encoding="utf-8", newline="") as stream:
        workforce, = [row for row in csv.DictReader(stream) if row["process_id"] == "DSBP-P-000784"]
    assert workforce["parent_id"] == "DSBP-P-000680"
    assert workforce["placement_decision"] == "DSBP-DEC-0116"
    assert set(workforce["independent_operators"].split(" | ")) == {"Valero", "Phillips 66", "Neste"}
    with (BATCH / "sources.csv").open(encoding="utf-8", newline="") as stream:
        issuer, = csv.DictReader(stream)
    with (PROJECT / "registers/sources.csv").open(encoding="utf-8", newline="") as stream:
        registered, = [row for row in csv.DictReader(stream) if row["key"] == issuer["key"]]
    assert registered["address"] == issuer["url"]
    assert registered["address"] in workforce["primary_urls"].split(" | ")
    assert registered["version"] == issuer["version"]
