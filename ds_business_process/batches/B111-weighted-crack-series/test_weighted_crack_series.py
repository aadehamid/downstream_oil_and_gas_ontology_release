"""Verify dated benchmark weights, boundaries and reference integrity."""

from pathlib import Path

from pyshacl import validate
import pytest
from rdflib import BNode, Graph, Literal, Namespace, URIRef
from rdflib.namespace import DCTERMS, RDF, RDFS, SH, SKOS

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


def test_benchmark_series_inherits_price_spread_through_its_direct_parent(graph):
    assert set(graph.objects(DS.BenchmarkSeries, RDFS.subClassOf)) == {DS.CrackSpreadSeries}
    assert DS.PriceSpread in graph.transitive_objects(DS.BenchmarkSeries, RDFS.subClassOf)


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


def add_composite(graph, subject):
    graph.add((subject, RDF.type, DS.CompositeCrackSpreadSeries))
    for predicate in (DCTERMS.source, SKOS.prefLabel, SKOS.definition):
        graph.add((subject, predicate, graph.value(EX.blended, predicate, any=False)))
    graph.add((subject, SKOS.notation, Literal(str(subject).rsplit("/", 1)[-1])))


def test_indirect_cycle_is_detected(graph):
    add_composite(graph, EX.other)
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
        add_composite(graph, owner)
    graph.add((owner, relation, record))
    assert not validate_recipe(graph)[0]


def test_rejects_untyped_orphan_with_dated_profile_fields(graph):
    graph.add((EX.orphan, DS.effectiveFrom, Literal("2024-01-01", datatype=DATE)))
    okay, report, _ = validate_recipe(graph)
    assert not okay
    assert EX.orphan in set(report.objects(None, SH.focusNode))


def test_rejects_blank_composite_identity(graph):
    blank = BNode()
    for subject, predicate, obj in list(graph.triples((EX.blended, None, None))):
        graph.remove((subject, predicate, obj))
        graph.add((blank, predicate, obj))
    okay, report, _ = validate_recipe(graph)
    assert not okay
    assert any(
        (result, SH.sourceConstraintComponent, SH.NodeKindConstraintComponent) in report
        for result in report.subjects(SH.focusNode, blank)
    )


def test_fractional_constituent_can_be_blended_but_cannot_be_the_composite(graph):
    graph.parse(PROJECT / "batches/B110-fractional-crack-recipes/fixtures/martinez-recipe.ttl")
    okay, _, report = validate_recipe(graph)
    assert okay, report
    graph.add((EX.blended, RDF.type, DS.FractionalCrackSpreadSeries))
    for relation in (DS.crudeLeg, DS.productLeg):
        for leg in graph.objects(EX.gulf, relation):
            copied_leg = EX[f"outer-{str(leg).rsplit('/', 1)[-1]}"]
            graph.add((EX.blended, relation, copied_leg))
            for predicate, obj in graph.predicate_objects(leg):
                graph.add((copied_leg, predicate, obj))
    graph.set((EX.blended, DS.publishedRecipeName, Literal("Mixed profile control", lang="en")))
    graph.set((EX.blended, SKOS.notation, Literal("mixed-profile-control")))
    graph.set((EX.blended, SKOS.definition, Literal("A deliberately mixed profile.", lang="en")))
    okay, report_graph, _ = validate_recipe(graph)
    assert not okay
    assert any(
        (result, SH.sourceConstraintComponent, SH.NotConstraintComponent) in report_graph
        for result in report_graph.subjects(SH.focusNode, EX.blended)
    )


def test_query_distinguishes_two_composites_with_a_shared_constituent(graph):
    add_composite(graph, EX.outer)
    graph.add((EX.outer, DS.blendProfile, EX.outer_profile))
    graph.add((EX.outer_profile, RDF.type, DS.DatedBlendProfile))
    graph.add((EX.outer_profile, DS.effectiveFrom, Literal("2024-01-01", datatype=DATE)))
    graph.add((EX.outer_profile, DCTERMS.source, graph.value(EX.prior, DCTERMS.source)))
    for component, series in ((EX.outer_blend, EX.blended), (EX.outer_gulf, EX.gulf)):
        graph.add((EX.outer_profile, DS.blendComponent, component))
        graph.add((component, RDF.type, DS.BlendSeriesComponent))
        graph.add((component, DS.constituentSeries, series))
        graph.add((component, DS.seriesWeight, Literal("0.5", datatype=DECIMAL)))

    okay, _, report = validate_recipe(graph)
    assert okay, report
    query = PROJECT / "regression/queries/q81-dated-crack-blend-weights.rq"
    rows = graph.query(query.read_text())
    assert [(row.blend, row.profile, row.weight) for row in rows
            if row.date == Literal("2024-03-31", datatype=DATE) and row.series == EX.gulf] == [
        (EX.blended, EX.prior, Literal("0.40", datatype=DECIMAL)),
        (EX.outer, EX.outer_profile, Literal("0.5", datatype=DECIMAL)),
    ]
