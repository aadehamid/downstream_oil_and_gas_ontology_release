"""Check that public crude assessments retain the publisher's pricing references."""

from pathlib import Path

from pyshacl import validate
import pytest
from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import DCTERMS, OWL, SH, SKOS

from ds_business_process.validation.dsbp_checks import company_neutral, competency_questions, evidence

PROJECT = Path(__file__).resolve().parents[2]
MARKET = PROJECT / "ontology/market-data"
DS = Namespace("https://w3id.org/ds-bp/ontology/")
QUESTION = "q82-argus-crude-differential-profiles"
PATOKA_PROFILE = DS["quotation-profile/argus-bakken-patoka-nov-2026"]
MIDLAND_PROFILE = DS["quotation-profile/argus-wti-midland-nov-2026"]
PATOKA = DS["price/argus-bakken-patoka-differential"]
MARKER_ERROR = "A simple differential's distinct marker must cite its quotation profile source."
QUOTE_SOURCE_ERROR = "A quotation profile and its price definition must cite the same methodology source."
FORMULA_BASIS = DS["price/argus-wti-formula-basis"]
CMA_NYMEX = DS["price/argus-cma-nymex"]
MONTH_TWO_FORMULA = DS["price/argus-wti-formula-basis-month-two"]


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
    for price in (CMA_NYMEX, FORMULA_BASIS, MONTH_TWO_FORMULA, *profiles):
        assert set(graph.objects(price, SKOS.inScheme)) == {DS.Series}
        for relation in (OWL.sameAs, SKOS.exactMatch, SKOS.closeMatch):
            assert (price, relation, None) not in graph
            assert (None, relation, price) not in graph


def test_lls_months_share_the_publisher_terminal_scope():
    graph = Graph().parse(MARKET / "market-data.ttl")
    scope = DS["region/argus-st-james-lls-terminals"]
    eia = DS["region/st-james-la"]
    assert set(graph.objects(scope, SKOS.inScheme)) == {DS.MarketRegions}
    for month in ("one", "two"):
        profile = DS[f"quotation-profile/argus-lls-month-{month}-nov-2026"]
        assert set(graph.objects(profile, DS.quotationLocation)) == {scope}
    for relation in (OWL.sameAs, SKOS.exactMatch, SKOS.closeMatch):
        assert (scope, relation, eia) not in graph
        assert (eia, relation, scope) not in graph


@pytest.mark.parametrize(("profile", "predicate", "value"), [
    (DS["quotation-profile/argus-lls-month-one-nov-2026"],
     DS.quotationLocation, DS["region/st-james-la"]),
    (PATOKA_PROFILE, DS.quotedCommodity, DS["commodity/ethanol"]),
    (PATOKA_PROFILE, DS.quotedSpecification, Literal("Wrong crude grade")),
    (PATOKA_PROFILE, DS.quotationCurrency, Literal("EUR")),
])
def test_replay_rejects_incorrect_quotation_details(profile, predicate, value):
    graph = Graph().parse(MARKET / "market-data.ttl")
    graph.set((profile, predicate, value))
    assert any("1 missing, 1 not expected" in problem for problem in replay(graph))


def test_replay_refuses_to_use_the_assessment_as_its_own_marker():
    graph = Graph().parse(MARKET / "market-data.ttl")
    graph.set((PATOKA_PROFILE, DS.differentialMarker, PATOKA))
    assert any("1 missing, 1 not expected" in problem for problem in replay(graph))


@pytest.mark.parametrize("variant", ("foreign source", "bare profile", "missing location"))
def test_argus_query_detects_an_extra_profile_even_when_its_fields_differ(variant):
    graph = Graph().parse(MARKET / "market-data.ttl")
    profile = URIRef("https://example.org/extra-argus-profile")
    if variant != "bare profile":
        for predicate, value in list(graph.predicate_objects(PATOKA_PROFILE)):
            graph.add((profile, predicate, value))
    graph.set((profile, DS.profilePriceDefinition, PATOKA))
    if variant == "foreign source":
        graph.set((profile, DCTERMS.source, URIRef("https://example.org/unrelated-methodology")))
    elif variant == "missing location":
        graph.remove((profile, DS.quotationLocation, None))
    assert any("0 missing, 1 not expected" in problem for problem in replay(graph))


@pytest.mark.parametrize(("profile", "wrong_marker", "expected_defect"), [
    (PATOKA_PROFILE, FORMULA_BASIS, "1 missing, 1 not expected"),
    (MIDLAND_PROFILE, CMA_NYMEX, "1 missing, 1 not expected"),
    (DS["quotation-profile/argus-lls-month-two-nov-2026"], FORMULA_BASIS, "1 missing, 1 not expected"),
    (DS["quotation-profile/argus-mars-month-two-nov-2026"], FORMULA_BASIS, "1 missing, 1 not expected"),
])
def test_replay_rejects_reference_swaps_by_the_same_publisher(profile, wrong_marker, expected_defect):
    graph = Graph().parse(MARKET / "market-data.ttl")
    graph.set((profile, DS.differentialMarker, wrong_marker))
    assert any(expected_defect in problem for problem in replay(graph))


@pytest.mark.parametrize(("subject", "predicate", "value", "message"), [
    (CMA_NYMEX, DCTERMS.source, URIRef("https://example.org/another-method"), MARKER_ERROR),
    (PATOKA, DCTERMS.source, URIRef("https://example.org/unrelated-differential"), QUOTE_SOURCE_ERROR),
    (PATOKA_PROFILE, DCTERMS.source, URIRef("https://example.org/unrelated-profile"), QUOTE_SOURCE_ERROR),
    (PATOKA_PROFILE, DS.differentialMarker, PATOKA, MARKER_ERROR),
    (PATOKA_PROFILE, DS.differentialMarker, DS["benchmark/nymex-wti"], MARKER_ERROR),
])
def test_profile_rejects_inconsistent_sources_and_markers(subject, predicate, value, message):
    graph = Graph().parse(MARKET / "market-data.ttl")
    shapes = Graph().parse(MARKET / "market-data-shapes.ttl")
    graph.set((subject, predicate, value))
    conforms, report, _ = validate(graph, shacl_graph=shapes)
    assert not conforms
    assert any(
        message in str(report.value(result, SH.resultMessage))
        and (result, SH.resultSeverity, SH.Violation) in report
        for result in report.subjects(SH.focusNode, PATOKA_PROFILE)
    )

def test_market_graph_passes_company_and_public_source_checks():
    graph = Graph().parse(MARKET / "market-data.ttl")
    dependencies = Graph()
    for name in ("core", "kpi", "party"):
        dependencies.parse(PROJECT / "ontology" / name / f"{name}.ttl")
    assert company_neutral(graph) == []
    assert evidence(Graph(), graph, [], records=graph + dependencies) == []
