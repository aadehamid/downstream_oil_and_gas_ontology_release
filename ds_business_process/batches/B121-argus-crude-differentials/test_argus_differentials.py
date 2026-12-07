"""Check that public crude assessments retain the publisher's pricing references."""

from pathlib import Path

from pyshacl import validate
import pytest
from rdflib import Graph, Namespace, URIRef
from rdflib.namespace import DCTERMS, OWL, SH, SKOS

from ds_business_process.validation.dsbp_checks import company_neutral, competency_questions, evidence

PROJECT = Path(__file__).resolve().parents[2]
MARKET = PROJECT / "ontology/market-data"
DS = Namespace("https://w3id.org/ds-bp/ontology/")
QUESTION = "q82-argus-crude-differential-profiles"
PATOKA_PROFILE = DS["quotation-profile/argus-bakken-patoka-nov-2026"]
MIDLAND_PROFILE = DS["quotation-profile/argus-wti-midland-nov-2026"]
PATOKA = DS["price/argus-bakken-patoka-differential"]
MARKER_ERROR = "A simple differential and its distinct marker share their quotation profile source."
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
    profiles = [
        DS[f"price/argus-{name}-differential"]
        for name in ("bakken-patoka", "lls-month-one", "lls-month-two", "mars-month-one",
                     "mars-month-two", "wti-houston-meh", "wti-midland")
    ]
    for price in (CMA_NYMEX, FORMULA_BASIS, *profiles):
        assert set(graph.objects(price, SKOS.inScheme)) == {DS.Series}
        for relation in (OWL.sameAs, SKOS.exactMatch, SKOS.closeMatch):
            assert (price, relation, None) not in graph
            assert (None, relation, price) not in graph


@pytest.mark.parametrize(("profile", "wrong_marker", "expected_defect"), [
    (PATOKA_PROFILE, FORMULA_BASIS, "1 missing, 1 not expected"),
    (MIDLAND_PROFILE, CMA_NYMEX, "1 missing, 1 not expected"),
])
def test_replay_rejects_reference_swaps_by_the_same_publisher(profile, wrong_marker, expected_defect):
    graph = Graph().parse(MARKET / "market-data.ttl")
    graph.set((profile, DS.differentialMarker, wrong_marker))
    assert any(expected_defect in problem for problem in replay(graph))


@pytest.mark.parametrize(("subject", "predicate", "value"), [
    (CMA_NYMEX, DCTERMS.source, URIRef("https://example.org/another-method")),
    (PATOKA, DCTERMS.source, URIRef("https://example.org/unrelated-differential")),
    (PATOKA_PROFILE, DCTERMS.source, URIRef("https://example.org/unrelated-profile")),
    (PATOKA_PROFILE, DS.differentialMarker, PATOKA),
    (PATOKA_PROFILE, DS.differentialMarker, DS["benchmark/nymex-wti"]),
])
def test_profile_rejects_inconsistent_sources_and_markers(subject, predicate, value):
    graph = Graph().parse(MARKET / "market-data.ttl")
    shapes = Graph().parse(MARKET / "market-data-shapes.ttl")
    graph.set((subject, predicate, value))
    conforms, report, _ = validate(graph, shacl_graph=shapes)
    assert not conforms
    assert any(
        MARKER_ERROR in str(report.value(result, SH.resultMessage))
        for result in report.subjects(SH.focusNode, PATOKA_PROFILE)
    )


def test_market_graph_passes_company_and_public_source_checks():
    graph = Graph().parse(MARKET / "market-data.ttl")
    dependencies = Graph()
    for name in ("core", "kpi", "party"):
        dependencies.parse(PROJECT / "ontology" / name / f"{name}.ttl")
    assert company_neutral(graph) == []
    assert evidence(Graph(), graph, [], records=graph + dependencies) == []
