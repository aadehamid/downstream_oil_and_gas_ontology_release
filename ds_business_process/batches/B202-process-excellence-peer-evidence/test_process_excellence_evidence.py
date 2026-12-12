"""Check the operator evidence is registered under the reviewed process scopes."""

import csv
from pathlib import Path

BATCH = Path(__file__).resolve().parent
PROJECT = BATCH.parents[1]


def test_process_excellence_operator_sources_follow_the_reviewed_boundaries():
    with (BATCH / "sources.csv").open(encoding="utf-8", newline="") as stream:
        sources = {row["publisher"]: row["url"] for row in csv.DictReader(stream)}
    assert set(sources) == {"Neste", "Vopak", "Valero"}
    with (PROJECT / "registers/sources.csv").open(encoding="utf-8", newline="") as stream:
        registered = {row["address"]: row["publisher"] for row in csv.DictReader(stream)}
    assert {registered[url]: url for url in sources.values()} == sources

    with (PROJECT / "research/peer-hierarchy-evidence.csv").open(encoding="utf-8", newline="") as stream:
        hierarchy = {row["process_id"]: row for row in csv.DictReader(stream)}
    parent = hierarchy["DSBP-P-000709"]
    design = hierarchy["DSBP-P-000893"]
    improvement = hierarchy["DSBP-P-000894"]
    assert design["parent_id"] == improvement["parent_id"] == parent["process_id"]
    assert design["placement_decision"] == improvement["placement_decision"] == "DSBP-DEC-0263"
    assert set(sources.values()) <= set(parent["primary_urls"].split(" | "))
    assert set(sources.values()) <= set(improvement["primary_urls"].split(" | "))
    assert set(sources.values()) & set(design["primary_urls"].split(" | ")) == {sources["Neste"], sources["Vopak"]}
