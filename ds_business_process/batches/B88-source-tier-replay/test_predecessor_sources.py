"""Check exact source-tier history and keep citation distinct from source disposition."""

from collections import defaultdict
import csv

import pytest

from trace_predecessor_sources import ANSWER, frozen_rows, input_maps, predecessor_rows, trace


def test_frozen_assignments_trace_to_module_dispositions_and_current_citations():
    rows = predecessor_rows()
    with ANSWER.open(encoding="utf-8", newline="") as stream:
        report = list(trace(rows, input_maps(), csv.DictReader(stream)))
    by_source = defaultdict(list)
    for source, tier, filename, status, target, citation, new_tier, rank in report:
        by_source[source].append((tier, filename, status, target, citation, new_tier, rank))
    assert list(by_source) == [row["source"] for row in rows]
    assert len(by_source) == 106

    old = "https://w3id.org/mpc/ontology/source/"
    assert {source for source, records in by_source.items() if records[0][4] == "no identity mapping"} == {
        old + "gleif-lei", old + "mpc-s01", old + "mplx-s01",
        "urn:epm:comment:6115309253", "urn:epm:comment:6116668059",
    }
    assert any(
        record[4:7] == ("cited", "", "")
        for record in by_source[old + "cme-trading-crack-spreads-2024"]
    )
    vendor_rows = by_source[old + "vendor-lexisnexis-bridger-insight-xg"]
    assert {(record[1], record[2], record[4]) for record in vendor_rows} == {
        ("party-term-map.csv", "excluded", "no citation in replay"),
        ("system-term-map.csv", "retained", "no citation in replay"),
    }


def test_frozen_rdf_does_not_accept_a_changed_tier():
    table = "source,tier\nhttps://example.org/source,1\n"
    graph = b"""
      @prefix dcterms: <http://purl.org/dc/terms/> .
      @prefix auth: <https://w3id.org/mpc/ontology/modules/authority/> .
      <https://example.org/source> a dcterms:BibliographicResource ;
          auth:evidenceTier <https://w3id.org/mpc/ontology/modules/authority/tier/mpc> .
    """
    with pytest.raises(ValueError, match="disagrees"):
        frozen_rows(table, graph)
