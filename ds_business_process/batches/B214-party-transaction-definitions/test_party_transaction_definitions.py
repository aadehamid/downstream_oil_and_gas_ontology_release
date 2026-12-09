"""Verify the reviewed changes to the Party transaction context codes."""

import csv
from pathlib import Path

from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.compare import graph_diff, to_isomorphic
from rdflib.namespace import DCTERMS, RDF, SKOS

from ds_business_process.validation.dsbp_checks import require_public_bibliography
from ds_business_process.validation.replay_structural_annotations import predecessor_outputs, replay


HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
TRANSACTION = Namespace("https://w3id.org/ds-bp/ontology/transaction-kind/")
MODULE = Path("ontology/party/party.ttl")
APPROVED = Path("migration/party-approved.txt")


def test_party_replay_preserves_transaction_codes_and_role_associations():
    generated = predecessor_outputs("party")
    previous = replay("party", *generated, through="B211-party-address-citations")
    current = replay("party", *generated, through=HERE.name)
    for path, data in current.items():
        assert (PROJECT / path).read_bytes() == data, path

    before = Graph().parse(data=previous[MODULE], format="turtle")
    after = Graph().parse(data=current[MODULE], format="turtle")
    with (HERE / "sources.csv").open(newline="", encoding="utf-8") as stream:
        sources = {row["key"]: URIRef(row["url"]) for row in csv.DictReader(stream)}
    reviewed = {
        TRANSACTION.invoice: ("A document that requests payment.", {"ubl-invoice-2-3"}),
        TRANSACTION.order: ("A commercial document that specifies goods or services ordered from a seller.",
                            {"ubl-order-2-3"}),
        TRANSACTION.payment: ("A transfer of funds that settles all or part of an obligation to a payee.",
                              {"ecb-glossary-payment"}),
        TRANSACTION["ticket-bol"]: (
            "A movement document that records a receipt or delivery of goods or the details of their carriage.",
            {"ubl-bill-of-lading-2-3", "west-shore-measurement-ticket"},
        ),
    }
    direct_sources = {sources[key] for _, source_keys in reviewed.values() for key in source_keys}
    _, removed, added = graph_diff(to_isomorphic(before), to_isomorphic(after))
    allowed_changes = {SKOS.definition, SKOS.scopeNote, DCTERMS.source}
    assert set(removed) == {
        (term, SKOS.definition, description)
        for term in reviewed for description in before.objects(term, SKOS.definition)
    }
    for term, (definition, source_keys) in reviewed.items():
        assert list(after.objects(term, SKOS.definition)) == [Literal(definition, lang="en")]
        assert len(list(after.objects(term, SKOS.scopeNote))) == 1
        assert set(after.objects(term, DCTERMS.source)) == {sources[key] for key in source_keys}
    for subject, predicate, _ in added:
        assert subject in direct_sources or (subject in reviewed and predicate in allowed_changes)
    for source in direct_sources:
        assert (source, RDF.type, DCTERMS.BibliographicResource) in after
        require_public_bibliography(after, source)
    assert set(current[APPROVED].decode().splitlines()) - set(previous[APPROVED].decode().splitlines()) == {
        str(iri) for iri in {*reviewed, *direct_sources}
    }
