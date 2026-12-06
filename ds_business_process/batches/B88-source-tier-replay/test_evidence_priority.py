"""Exercise recorded review priority separately from adopted definition authority."""

import json
from pathlib import Path

from pyshacl import validate
from rdflib import BNode, Graph, Literal, Namespace, URIRef
from rdflib.namespace import DCTERMS, SH

ROOT = Path(__file__).resolve().parents[2]
QUERIES = ROOT / "regression/queries"
PRIORITY = QUERIES / "q44b-evidence-priority.rq"
ADOPTION = QUERIES / "q44a-adopted-definition-source.rq"
SHAPES = ROOT / "ontology/integration/integration-shapes.ttl"
DS = Namespace("https://w3id.org/ds-bp/ontology/")
EX = Namespace("https://example.org/integration-fixture/")


def test_cited_sources_stay_visible_with_no_tier_or_with_a_rankless_tier():
    graph = Graph()
    graph.add((EX["term"], DCTERMS.source, EX.ranked))
    graph.add((EX["term"], DCTERMS.source, EX.unranked))
    graph.add((EX["term"], DCTERMS.source, Literal("not an IRI")))
    graph.add((EX["term"], DCTERMS.source, BNode()))
    graph.add((EX["term"], DCTERMS.source, EX.incomplete))
    graph.add((EX.incomplete, DS.evidenceTier, EX.ranklessTier))
    graph.add((EX.ranked, DS.evidenceTier, EX.generatedTier))
    graph.add((EX.generatedTier, DS.rank, Literal(2)))
    graph.add((EX.uncited, DS.evidenceTier, EX.generatedTier))

    rows = {tuple(row) for row in graph.query(PRIORITY.read_text(encoding="utf-8"))}
    assert rows == {
        (EX.ranked, EX.generatedTier, Literal(2)),
        (EX.unranked, None, None),
        (EX.incomplete, EX.ranklessTier, None),
    }
    conforms, report, _ = validate(graph, shacl_graph=Graph().parse(SHAPES))
    assert not conforms
    assert any(report.subjects(SH.focusNode, EX.incomplete))


def test_packaged_examples_keep_adoption_separate_from_priority():
    graph = Graph()
    for reference in ("ontology/integration/integration.ttl", "batches/B63-integration/fixtures/source-adjudication.ttl"):
        graph.parse(ROOT / reference)
    manifest = json.loads((ROOT / "ontology/integration/manifest.json").read_text(encoding="utf-8"))
    for dependency in manifest["requires"].values():
        graph.parse(ROOT.parent / dependency["path"])
    rows = {tuple(row) for row in graph.query(PRIORITY.read_text(encoding="utf-8"))}
    assert (URIRef("https://www.w3.org/TR/skos-reference/"), DS["evidence-tier/standards"], Literal(1)) in rows
    assert (URIRef("https://www.w3.org/TR/vocab-dqv/"), None, None) in rows

    assert (EX.standard, DS["evidence-tier/standards"], Literal(1)) in rows
    assert (EX.sectorSource, DS["evidence-tier/sector-sources"], Literal(3)) in rows
    for url in (
        "https://www.eia.gov/dnav/pet/hist/EER_EPLLPA_PF4_Y44MB_DPGD.htm",
        "https://www.opis.com/wp-content/uploads/2026/08/OPIS-North-America-NGL-Market-Methodology.pdf",
    ):
        assert (URIRef(url), DS["evidence-tier/sector-sources"], Literal(3)) in rows
    conforms, _, report = validate(graph, shacl_graph=Graph().parse(SHAPES))
    assert conforms, report

    adopted = {tuple(row) for row in graph.query(ADOPTION.read_text(encoding="utf-8"))}
    assert adopted == {
        (
            EX.specifiedTerm, EX.choice, EX.sectorSource,
            Literal("The methodology defines the exact delivery basis used here.", lang="en-GB"),
        ),
    }
