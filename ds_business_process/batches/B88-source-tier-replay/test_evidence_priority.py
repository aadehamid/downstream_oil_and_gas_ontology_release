"""Exercise recorded review priority separately from adopted definition authority."""

from pathlib import Path

from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import DCTERMS

ROOT = Path(__file__).resolve().parents[2]
QUERY = ROOT / "regression/queries/q44b-evidence-priority.rq"
DS = Namespace("https://w3id.org/ds-bp/ontology/")
EX = Namespace("https://example.org/integration-fixture/")


def test_a_cited_source_with_no_priority_stays_in_the_answer():
    graph = Graph()
    graph.add((EX["term"], DCTERMS.source, EX.ranked))
    graph.add((EX["term"], DCTERMS.source, EX.unranked))
    graph.add((EX["term"], DCTERMS.source, Literal("not an IRI")))
    graph.add((EX["term"], DS.sourceDecision, EX.decision))
    graph.add((EX.decision, DS.adoptedSource, EX.unranked))
    graph.add((EX.ranked, DS.evidenceTier, EX.generatedTier))
    graph.add((EX.generatedTier, DS.rank, Literal(2)))
    graph.add((EX.uncited, DS.evidenceTier, EX.generatedTier))

    rows = {tuple(row) for row in graph.query(QUERY.read_text(encoding="utf-8"))}
    assert rows == {
        (EX.ranked, EX.generatedTier, Literal(2)),
        (EX.unranked, None, None),
    }


def test_packaged_examples_report_the_recorded_order():
    graph = Graph()
    for reference in ("ontology/integration/integration.ttl", "batches/B63-integration/fixtures/source-adjudication.ttl"):
        graph.parse(ROOT / reference)
    rows = {tuple(row) for row in graph.query(QUERY.read_text(encoding="utf-8"))}
    assert (URIRef("https://www.w3.org/TR/skos-reference/"), DS["evidence-tier/standards"], Literal(1)) in rows
    assert (URIRef("https://www.w3.org/TR/vocab-dqv/"), None, None) in rows
