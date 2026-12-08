"""Verify that the reviewed evidence changes reproduce the Party module."""

import csv
from pathlib import Path

from rdflib import Graph, URIRef
from rdflib.compare import isomorphic
from rdflib.namespace import DCTERMS, RDF, SKOS

from ds_business_process.validation.dsbp_checks import require_public_bibliography
from ds_business_process.validation.replay_structural_annotations import predecessor_outputs, replay

BUILDS_ON = ("B185-party-transfer-roles",)
PROJECT = Path(__file__).resolve().parents[2]


def test_party_annotations_reproduce_the_current_module():
    outputs, paths = predecessor_outputs("party")
    before = replay("party", outputs, paths, through=BUILDS_ON[0])
    after = replay("party", outputs, paths)
    assert all((PROJECT / path).read_bytes() == data for path, data in after.items())
    assert before[paths["shapes"].relative_to(PROJECT)] == after[paths["shapes"].relative_to(PROJECT)]

    module = paths["module"].relative_to(PROJECT)
    prior = Graph().parse(data=before[module], format="turtle")
    current = Graph().parse(data=after[module], format="turtle")
    with paths["map"].open(newline="", encoding="utf-8") as stream:
        decisions = {URIRef(row["new_iri"]): row for row in csv.DictReader(stream)
                     if "DSBP-DEC-0319" in row["note"]}
    assert len(decisions) == 24

    expected_citations = set()
    for term, row in decisions.items():
        citations = set(current.objects(term, DCTERMS.source))
        assert citations
        for source in citations:
            require_public_bibliography(current, source)
            expected_citations.add((term, source))
            current.remove((term, DCTERMS.source, source))
        revised = row["note"].endswith("and revised wording")
        assert (current.value(term, SKOS.definition) != prior.value(term, SKOS.definition)) == revised
        if revised:
            assert row["status"] == "modified"
        for predicate in (SKOS.definition, SKOS.scopeNote):
            current.remove((term, predicate, None))
            prior.remove((term, predicate, None))

    with (PROJECT / "registers/source-log.csv").open(newline="", encoding="utf-8") as stream:
        addresses = {row["key"]: URIRef(row["address"]) for row in csv.DictReader(stream)}
    batch = Path(__file__).parent
    with (batch / "quotes.csv").open(newline="", encoding="utf-8") as stream:
        quotes = list(csv.DictReader(stream))
    assert all(row["section"].strip() and row["quote"].strip() for row in quotes)
    assert {(URIRef(f"https://w3id.org/ds-bp/ontology/{row['term']}"), addresses[row["source"]])
            for row in quotes} == expected_citations
    assert {row["section"] for row in quotes if row["term"] == "paymentTerms"} == {
        "PaymentTermsType / PaymentDueDate", "PaymentTermsType / PaymentMeansID",
        "PaymentTermsType / SettlementPeriod",
    }

    for record in set(current.subjects(RDF.type, DCTERMS.BibliographicResource)) - set(
        prior.subjects(RDF.type, DCTERMS.BibliographicResource)
    ):
        current.remove((record, None, None))
    assert isomorphic(current, prior)
