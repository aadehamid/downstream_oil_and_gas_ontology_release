"""Check exact source-tier history and keep citation distinct from source disposition."""

from collections import defaultdict
import csv

import pytest
from rdflib import Graph, URIRef
from rdflib.namespace import DCTERMS

from trace_predecessor_sources import (
    ANSWER, BASELINE, IDENTITIES, PROJECT, REPO, committed_blob, frozen_rows,
    input_maps, predecessor_rows, trace, verify_commit,
)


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
    assert all(record[4] != "no identity mapping" for records in by_source.values() for record in records)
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


def test_supplemental_dispositions_follow_the_exact_source_identity_and_decisions():
    verify_commit(REPO, BASELINE)
    source_path = "business_architecture/ontology/releases/ref-mpc/1.3.0/ref-mpc.ttl"
    frozen = Graph().parse(data=committed_blob(REPO, BASELINE, source_path), format="turtle")
    with IDENTITIES.open(encoding="utf-8", newline="") as stream:
        rows = {row["baseline_iri"]: row for row in csv.DictReader(stream)}
    with (PROJECT / "batches/B22-fact-dispositions/dispositions.csv").open(encoding="utf-8", newline="") as stream:
        dispositions = list(csv.DictReader(stream))
    with ANSWER.open(encoding="utf-8", newline="") as stream:
        cited = {row["source"] for row in csv.DictReader(stream)}

    old = "https://w3id.org/mpc/ontology/source/"
    for key in ("mpc-s01", "mplx-s01"):
        source = URIRef(old + key)
        row = rows.pop(str(source))
        assert row["basis"] == "DSBP-DEC-0054" and row["status"] == "public citation"
        assert [str(value) for value in frozen.objects(source, DCTERMS.bibliographicCitation)] == [row["new_iri"]]
        assert row["new_iri"] in cited

    lei = URIRef(old + "gleif-lei")
    row = rows.pop(str(lei))
    assert row["basis"] == "DSBP-DEC-0010" and row["status"] == "archived" and not row["new_iri"]
    assert len(set(frozen.subjects(DCTERMS.source, lei))) == 2
    with (PROJECT / "migration/ref-mpc-files.csv").open(encoding="utf-8", newline="") as stream:
        assert any(
            row["path"] == source_path and row["disposition"] == "exclude" and "DSBP-DEC-0010" in row["basis"]
            for row in csv.DictReader(stream)
        )

    for source, count in (("urn:epm:comment:6115309253", 11), ("urn:epm:comment:6116668059", 6)):
        row = rows.pop(source)
        facts = [fact for fact in dispositions if source in fact["sources"].split()]
        assert row["basis"] == "DSBP-DEC-0093" and row["status"] == "archived" and not row["new_iri"]
        assert len(facts) == count
        assert all(fact["kind"] == "sequence" and fact["disposition"] == "dropped" for fact in facts)
    assert not rows
