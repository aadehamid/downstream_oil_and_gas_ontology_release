"""Check that public crude assessments retain the publisher's pricing references."""

from pathlib import Path

from pyshacl import validate
from rdflib import Graph, Namespace, URIRef
from rdflib.namespace import DCTERMS, OWL

from ds_business_process.validation.dsbp_checks import competency_questions

PROJECT = Path(__file__).resolve().parents[2]
MARKET = PROJECT / "ontology/market-data"
DS = Namespace("https://w3id.org/ds-bp/ontology/")
QUESTION = "q82-argus-crude-differential-profiles"
PATOKA_PROFILE = DS["quotation-profile/argus-bakken-patoka-nov-2026"]
FORMULA_BASIS = DS["price/argus-wti-formula-basis"]
CMA_NYMEX = DS["price/argus-cma-nymex"]


def replay(graph):
    return competency_questions(
        graph, PROJECT / "regression/queries", PROJECT / "regression/answers", [QUESTION],
    )


def test_argus_quotation_profiles_and_markers_are_distinct():
    graph = Graph().parse(MARKET / "market-data.ttl")
    shapes = Graph().parse(MARKET / "market-data-shapes.ttl")
    conforms, _, report = validate(graph, shacl_graph=shapes)
    assert conforms, report
    assert replay(graph) == []
    for marker in (CMA_NYMEX, FORMULA_BASIS):
        assert not set(graph.objects(marker, OWL.sameAs))
        assert not set(graph.subjects(OWL.sameAs, marker))

    graph.set((PATOKA_PROFILE, DS.differentialMarker, FORMULA_BASIS))
    assert replay(graph)


def test_argus_profile_rejects_a_marker_from_another_publisher():
    graph = Graph().parse(MARKET / "market-data.ttl")
    shapes = Graph().parse(MARKET / "market-data-shapes.ttl")
    graph.set((CMA_NYMEX, DCTERMS.source, URIRef("https://example.org/another-method")))
    assert not validate(graph, shacl_graph=shapes)[0]
    assert replay(graph)
