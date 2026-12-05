"""Check data object replacement and builder plans in a synthetic deployment."""

from pathlib import Path

from pyshacl import validate
from rdflib import Graph, Namespace
from rdflib.namespace import DCTERMS

from ds_business_process.validation.dsbp_checks import competency_questions

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
EX = Namespace("https://example.org/technical-asset-transition/")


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
