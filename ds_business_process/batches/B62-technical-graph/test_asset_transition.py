"""Check data object replacement and builder plans in a synthetic deployment."""

from pathlib import Path

from pyshacl import validate
from rdflib import Graph, Namespace
from rdflib.namespace import DCTERMS, RDF, SH

from ds_business_process.validation.dsbp_checks import competency_questions

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
EX = Namespace("https://example.org/technical-asset-transition/")
DS = Namespace("https://w3id.org/ds-bp/ontology/")


def test_replacement_and_designated_builder_questions():
    technical = PROJECT / "ontology/technical-graph"
    graph = Graph().parse(technical / "technical-graph.ttl")
    graph.parse(HERE / "fixtures/asset-transition.ttl")
    shapes = Graph().parse(technical / "technical-graph-shapes.ttl")
    conforms, _, report = validate(graph, shacl_graph=shapes, inference="none")
    assert conforms, report

    queries = PROJECT / "regression/queries"
    cycle_question = "q71b-replacement-cycles"
    questions = ["q71-replaces", "q72-built-by"]
    assert competency_questions(graph, queries, PROJECT / "regression/answers", questions) == []

    invalid_builder = graph + Graph()
    invalid_builder.add((EX.currentTable, DS.builtBy, EX.archivedTable))
    conforms, report_graph, report = validate(invalid_builder, shacl_graph=shapes, inference="none")
    assert not conforms, report
    assert any(
        (result, SH.focusNode, EX.currentTable) in report_graph
        and (result, SH.resultPath, DS.builtBy) in report_graph
        and (result, SH.value, EX.archivedTable) in report_graph
        and (result, SH.sourceConstraintComponent, SH.ClassConstraintComponent) in report_graph
        for result in report_graph.subjects(RDF.type, SH.ValidationResult)
    ), report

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
