"""Check that the Party code keeps its identifier and allowed assignments."""

import csv
from pathlib import Path

from rdflib import Graph, Literal, URIRef
from rdflib.compare import graph_diff, to_isomorphic
from rdflib.namespace import DCTERMS, SKOS

from ds_business_process.validation.dsbp_checks import require_public_bibliography
from ds_business_process.validation.replay_structural_annotations import predecessor_outputs, replay


HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
TRADE = URIRef("https://w3id.org/ds-bp/ontology/transaction-kind/trade")
MODULE = Path("ontology/party/party.ttl")
SHAPES = MODULE.with_name("party-shapes.ttl")
APPROVED = Path("migration/party-approved.txt")


def test_commercial_deal_relabels_the_existing_approved_context():
    generated = predecessor_outputs("party")
    previous = replay("party", *generated, through="B214-party-transaction-definitions")
    current = replay("party", *generated, through=HERE.name)
    for path, data in current.items():
        assert (PROJECT / path).read_bytes() == data, path
    assert current[SHAPES] == previous[SHAPES]

    before = Graph().parse(data=previous[MODULE], format="turtle")
    after = Graph().parse(data=current[MODULE], format="turtle")
    _, removed, added = graph_diff(to_isomorphic(before), to_isomorphic(after))
    assert set(removed) == {
        (TRADE, SKOS.prefLabel, Literal("Trade", lang="en")),
        (TRADE, SKOS.definition, Literal("A trade captured in a deal: a buy, a sell or a storage rental.", lang="en")),
    }
    with (HERE / "sources.csv").open(newline="", encoding="utf-8") as stream:
        sources = {URIRef(row["url"]) for row in csv.DictReader(stream)}
    assert {triple for triple in added if triple[0] not in sources} == {
        (TRADE, SKOS.prefLabel, Literal("Commercial Deal", lang="en")),
        (TRADE, SKOS.altLabel, Literal("Trade", lang="en")),
        (TRADE, SKOS.definition, Literal(
            "A commercial transaction recorded as a deal for a commodity purchase, commodity sale or contracted storage rental.",
            lang="en",
        )),
        (TRADE, SKOS.scopeNote, Literal(
            "Use this code for a party role on the deal record. A storage rental establishes a service obligation. "
            "A commodity purchase or sale establishes a commodity obligation. Use the applicable context for a related "
            "order, invoice, payment or movement record.",
            lang="en",
        )),
        *((TRADE, DCTERMS.source, source) for source in sources),
    }
    for source in sources:
        require_public_bibliography(after, source)
    assert set(current[APPROVED].decode().splitlines()) - set(previous[APPROVED].decode().splitlines()) == {
        str(iri) for iri in {TRADE, *sources}
    }
