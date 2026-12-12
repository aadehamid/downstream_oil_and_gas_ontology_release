"""Verify the Technical Graph relationships retained from the predecessor."""

from pathlib import Path

from pyshacl import validate
import pytest
from rdflib import BNode, Graph, Namespace
from rdflib.namespace import RDF, SH

PROJECT = Path(__file__).resolve().parents[2]
FIXTURE = Path(__file__).with_name("fixtures") / "measure-lineage.ttl"
EX = Namespace("https://example.org/technical-graph-fixture/")
DS = Namespace("https://w3id.org/ds-bp/ontology/")
SHP = Namespace("https://w3id.org/ds-bp/ontology/modules/technical-graph/shapes/")


@pytest.fixture(scope="module")
def profile():
    graph = Graph().parse(FIXTURE)
    for module in ("technical-graph", "system", "kpi"):
        graph.parse(PROJECT / "ontology" / module / f"{module}.ttl")
    shapes = Graph().parse(PROJECT / "ontology/technical-graph/technical-graph-shapes.ttl")
    assert validate(graph, shacl_graph=shapes, inference="none")[0]
    return graph, shapes


@pytest.mark.parametrize(("subject", "predicate", "value", "rule", "constraint"), [
    (EX.metricsAsset, DS.implements, None, SHP["MetricView-implements"], SH.MinCountConstraintComponent),
    (EX.metricsAsset, DS.implements, EX.sourceAsset, SHP["MetricView-implements"], SH.ClassConstraintComponent),
    (EX.sourceDatabase, DS.standsFor, EX.sourceAsset, SHP["SourceSystemLink-system"], SH.ClassConstraintComponent),
    (EX.inputCheck, DS.checks, EX.calculation, SHP["CheckScope-object"], SH.ClassConstraintComponent),
])
def test_retained_link_has_the_expected_shape_violation(profile, subject, predicate, value, rule, constraint):
    graph, shapes = profile
    broken = graph + Graph()
    if value is None:
        broken.remove((subject, predicate, None))
    else:
        broken.set((subject, predicate, value))
    okay, report, details = validate(broken, shacl_graph=shapes, inference="none")
    assert not okay, details
    assert any(
        (result, SH.focusNode, subject) in report
        and (result, SH.resultPath, predicate) in report
        and (result, SH.sourceShape, rule) in report
        and (result, SH.sourceConstraintComponent, constraint) in report
        for result in report.subjects(RDF.type, SH.ValidationResult)
    ), details


def test_metric_view_requires_a_named_measure(profile):
    graph, shapes = profile
    broken = graph + Graph()
    blank = BNode()
    broken.add((blank, RDF.type, DS.MeasureDefinition))
    broken.set((EX.metricsAsset, DS.implements, blank))
    okay, report, details = validate(broken, shacl_graph=shapes, inference="none")
    assert not okay, details
    assert any(
        (result, SH.focusNode, EX.metricsAsset) in report
        and (result, SH.value, blank) in report
        and (result, SH.sourceShape, SHP["MetricView-implements"]) in report
        and (result, SH.sourceConstraintComponent, SH.NodeKindConstraintComponent) in report
        for result in report.subjects(RDF.type, SH.ValidationResult)
    ), details


@pytest.mark.parametrize(("value", "constraint"), [
    (DS["run-status/completed"], SH.NodeConstraintComponent),
    (None, SH.MinCountConstraintComponent),
])
def test_check_observation_requires_a_result_in_its_scheme(profile, value, constraint):
    graph, shapes = profile
    broken = graph + Graph()
    note = EX.checkOnDirectInput
    old = tuple(graph.objects(note, DS.checkResult))
    assert len(old) == 1
    broken.remove((note, DS.checkResult, old[0]))
    if value is not None:
        broken.add((note, DS.checkResult, value))
    okay, report, details = validate(broken, shacl_graph=shapes, inference="none")
    assert not okay
    assert any(
        (result, SH.focusNode, note) in report
        and (result, SH.resultPath, DS.checkResult) in report
        and (result, SH.sourceConstraintComponent, constraint) in report
        for result in report.subjects(RDF.type, SH.ValidationResult)
    ), details


def test_a_view_can_compute_several_measures_and_optional_links_can_be_absent(profile):
    graph, shapes = profile
    candidate = graph + Graph()
    candidate.add((EX.metricsAsset, DS.implements, DS["measure/DSBP-M-000002"]))
    candidate.remove((EX.sourceDatabase, DS.standsFor, None))
    candidate.remove((EX.inputCheck, DS.checks, None))
    okay, _, details = validate(candidate, shacl_graph=shapes, inference="none")
    assert okay, details


def test_implements_requires_a_metric_view_even_without_a_class_target(profile):
    graph, shapes = profile
    broken = graph + Graph()
    broken.add((EX.sourceAsset, DS.implements, DS["measure/DSBP-M-000001"]))
    okay, report, details = validate(broken, shacl_graph=shapes, inference="none")
    assert not okay, details
    assert any(
        (result, SH.focusNode, EX.sourceAsset) in report
        and (result, SH.sourceShape, SHP.MetricView) in report
        and (result, SH.sourceConstraintComponent, SH.ClassConstraintComponent) in report
        for result in report.subjects(RDF.type, SH.ValidationResult)
    ), details
