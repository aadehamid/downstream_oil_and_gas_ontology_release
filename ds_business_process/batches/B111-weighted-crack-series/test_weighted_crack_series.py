"""Verify dated benchmark weights, boundaries and reference integrity."""

from pathlib import Path

from pyshacl import validate
import pytest
from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import DCTERMS, RDF, SH

from ds_business_process.validation.dsbp_checks import competency_questions, fixture_defects

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
MARKET = PROJECT / "ontology/market-data"
DS = Namespace("https://w3id.org/ds-bp/ontology/")
EX = Namespace("https://example.org/regional-crack-blend/")
DECIMAL = URIRef("http://www.w3.org/2001/XMLSchema#decimal")
DATE = URIRef("http://www.w3.org/2001/XMLSchema#date")


@pytest.fixture()
def graph():
    return Graph().parse(MARKET / "market-data.ttl").parse(HERE / "fixtures/regional-weights.ttl")


def validate_recipe(graph):
    return validate(graph, shacl_graph=Graph().parse(MARKET / "market-data-shapes.ttl"))


def test_reported_weights_use_a_separate_dated_profile(graph):
    fixture = Graph().parse(HERE / "fixtures/regional-weights.ttl")
    assert fixture_defects(fixture, graph - fixture, str(EX)) == []
    assert (DS.CompositeCrackSpreadSeries, RDF.type, None) in graph
    okay, _, report = validate_recipe(graph)
    assert okay, report
    assert set(graph.objects(EX.blended, DS.blendProfile)) == {EX.prior, EX.subsequent, EX["first-half-2026"]}
    assert set(graph.objects(EX.prior, DS.effectiveUntil)) == set(graph.objects(EX.subsequent, DS.effectiveFrom))
    assert competency_questions(graph, PROJECT / "regression/queries", PROJECT / "regression/answers",
                                ["q81-dated-crack-blend-weights"]) == []


@pytest.mark.parametrize(("subject", "property_iri", "new_value"), [
    (EX.prior, DS.effectiveUntil, Literal("2024-04-02", datatype=DATE)),
    (EX.prior, DS.effectiveUntil, Literal("2024-01-01", datatype=DATE)),
    (EX["prior-west"], DS.seriesWeight, Literal("0.19", datatype=DECIMAL)),
    (EX["prior-west"], DS.seriesWeight, Literal("0.20")),
    (EX["prior-west"], DS.constituentSeries, EX.gulf),
    (EX["prior-west"], DS.constituentSeries, EX.prior),
    (EX["prior-west"], DS.constituentSeries, EX.blended),
])
def test_invalid_period_weight_or_constituent_fails(graph, subject, property_iri, new_value):
    graph.set((subject, property_iri, new_value))
    assert not validate_recipe(graph)[0]


def test_indirect_cycle_is_detected(graph):
    graph.add((EX.other, RDF.type, DS.CompositeCrackSpreadSeries))
    graph.add((EX.other, DS.blendProfile, EX.other_profile))
    graph.add((EX.other_profile, RDF.type, DS.DatedBlendProfile))
    graph.add((EX.other_profile, DS.effectiveFrom, Literal("2024-01-01", datatype=DATE)))
    graph.add((EX.other_profile, DCTERMS.source, graph.value(EX.prior, DCTERMS.source)))
    graph.set((EX["prior-west"], DS.constituentSeries, EX.other))
    for component, series in [(EX.other_main, EX.blended), (EX.other_gulf, EX.gulf)]:
        graph.add((EX.other_profile, DS.blendComponent, component))
        graph.add((component, RDF.type, DS.BlendSeriesComponent))
        graph.add((component, DS.constituentSeries, series))
        graph.add((component, DS.seriesWeight, Literal("0.5", datatype=DECIMAL)))
    okay, report, _ = validate_recipe(graph)
    assert not okay
    assert set(map(str, report.objects(None, SH.resultMessage))) == {
        "A composite series has no direct or indirect constituent cycle."
    }


@pytest.mark.parametrize(("owner", "relation", "record"), [
    (EX.other, DS.blendProfile, EX.prior),
    (EX.subsequent, DS.blendComponent, EX["prior-gulf"]),
])
def test_rejects_records_shared_across_owners(graph, owner, relation, record):
    if relation == DS.blendProfile:
        graph.add((owner, RDF.type, DS.CompositeCrackSpreadSeries))
    graph.add((owner, relation, record))
    assert not validate_recipe(graph)[0]
