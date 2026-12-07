"""Check data object replacement and builder plans in a synthetic deployment."""

from pathlib import Path

import pytest
from pyshacl import validate
from rdflib import BNode, Graph, Literal, Namespace
from rdflib.namespace import DCTERMS, RDF, SH

from ds_business_process.validation.dsbp_checks import competency_questions

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
EX = Namespace("https://example.org/technical-asset-transition/")
DS = Namespace("https://w3id.org/ds-bp/ontology/")
SHP = Namespace("https://w3id.org/ds-bp/ontology/modules/technical-graph/shapes/")


@pytest.fixture
def asset_transition():
    technical = PROJECT / "ontology/technical-graph"
    graph = Graph().parse(technical / "technical-graph.ttl")
    graph.parse(HERE / "fixtures/asset-transition.ttl")
    shapes = Graph().parse(technical / "technical-graph-shapes.ttl")
    return graph, shapes


def test_replacement_and_designated_builder_questions(asset_transition):
    graph, shapes = asset_transition
    conforms, _, report = validate(graph, shacl_graph=shapes, inference="none")
    assert conforms, report

    queries = PROJECT / "regression/queries"
    cycle_question = "q71b-replacement-cycles"
    questions = ["q71-replaces", "q72-built-by"]
    assert competency_questions(graph, queries, PROJECT / "regression/answers", questions) == []

    query = (queries / f"{cycle_question}.rq").read_text(encoding="utf-8")
    assert not list(graph.query(query))
    graph.add((EX.archivedTable, DCTERMS.replaces, EX.archivedTable))
    assert competency_questions(graph, queries, PROJECT / "regression/answers", [cycle_question]) == []
    graph.set((EX.archivedTable, DCTERMS.replaces, EX.previousTable))
    assert set(map(tuple, graph.query(query))) == {
        (EX.previousTable, EX.archivedTable), (EX.archivedTable, EX.previousTable),
    }

    graph.set((EX.archivedTable, DCTERMS.replaces, EX.currentTable))
    assert set(map(tuple, graph.query(query))) == {
        (EX.currentTable, EX.previousTable), (EX.previousTable, EX.archivedTable),
        (EX.archivedTable, EX.currentTable),
    }


@pytest.mark.parametrize(("predicate", "question"), [
    (DCTERMS.replaces, "q71-replaces"),
    (DS.builtBy, "q72-built-by"),
])
def test_queries_require_explicit_replacement_and_builder_links(asset_transition, predicate, question):
    graph, _ = asset_transition
    graph.remove((None, predicate, None))
    query = PROJECT / "regression" / "queries" / f"{question}.rq"
    assert not list(graph.query(query.read_text(encoding="utf-8")))


@pytest.mark.parametrize(("path", "shape"), [
    (DS.builtBy, SHP["AssetBuilder-builder"]),
    (DCTERMS.replaces, SHP["AssetReplacement-object"]),
])
def test_asset_links_allow_zero_or_more_values(asset_transition, path, shape):
    _, shapes = asset_transition
    assert shapes.value(shape, SH.path, any=False) == path
    assert shapes.value(shape, SH.minCount, any=False) == Literal(0)
    assert shapes.value(shape, SH.maxCount, any=False) is None


def test_multiple_replacements_and_designated_plans_conform(asset_transition):
    graph, shapes = asset_transition
    graph.add((EX.currentTable, DCTERMS.replaces, EX.archivedTable))
    assert set(graph.objects(EX.currentTable, DCTERMS.replaces)) == {EX.previousTable, EX.archivedTable}
    assert set(graph.objects(EX.currentTable, DS.builtBy)) == {EX.designatedJob, EX.designatedPipeline}
    conforms, _, report = validate(graph, shacl_graph=shapes, inference="none")
    assert conforms, report


@pytest.mark.parametrize(("predicate", "subject", "value", "value_type", "source_shape", "constraint"), [
    (DS.builtBy, EX.currentTable, EX.archivedTable, None, SHP["AssetBuilder-builder"], SH.ClassConstraintComponent),
    (DS.builtBy, EX.currentTable, BNode(), DS.Job, SHP["AssetBuilder-builder"], SH.NodeKindConstraintComponent),
    (DS.builtBy, EX.designatedJob, EX.designatedPipeline, None, SHP.AssetBuilder, SH.ClassConstraintComponent),
    (DCTERMS.replaces, EX.currentTable, EX.designatedJob, None, SHP["AssetReplacement-object"], SH.ClassConstraintComponent),
    (DCTERMS.replaces, EX.currentTable, BNode(), DS.Table, SHP["AssetReplacement-object"], SH.NodeKindConstraintComponent),
    (DCTERMS.replaces, EX.designatedJob, EX.previousTable, None, SHP.AssetReplacement, SH.ClassConstraintComponent),
], ids=[
    "builder-target-class", "builder-target-iri", "builder-subject-class",
    "replacement-target-class", "replacement-target-iri", "replacement-subject-class",
])
def test_asset_links_require_named_objects_of_the_expected_kind(
    asset_transition, predicate, subject, value, value_type, source_shape, constraint,
):
    graph, shapes = asset_transition
    if value_type is not None:
        graph.add((value, RDF.type, value_type))
    graph.add((subject, predicate, value))
    conforms, report_graph, report = validate(graph, shacl_graph=shapes, inference="none")
    assert not conforms, report
    property_violation = (source_shape, SH.path, predicate) in shapes
    expected = {(SH.focusNode, subject), (SH.sourceShape, source_shape),
                (SH.resultSeverity, SH.Violation), (SH.sourceConstraintComponent, constraint)}
    if property_violation:
        expected |= {(SH.resultPath, predicate), (SH.value, value)}
    assert any(
        expected <= set(report_graph.predicate_objects(result))
        for result in report_graph.subjects(RDF.type, SH.ValidationResult)
    ), report
