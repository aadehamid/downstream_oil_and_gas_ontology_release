"""Exercise the recovered authority rule against the selected working modules."""

import csv
from pathlib import Path

from pyshacl import validate
from rdflib import Graph, Literal, Namespace
from rdflib.namespace import DCTERMS


HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
DS = Namespace("https://w3id.org/ds-bp/ontology/")
EX = Namespace("https://example.org/integration-fixture/")


def test_authority_comes_from_a_valid_recorded_decision():
    ontology = PROJECT / "ontology"
    graph = Graph().parse(HERE / "fixtures/source-adjudication.ttl")
    for module in ("core", "kpi", "lane", "market-data", "value-stream", "integration"):
        graph.parse(ontology / module / f"{module}.ttl")
    shapes = Graph().parse(ontology / "integration/integration-shapes.ttl")
    query = PROJECT / "regression/queries/q44a-adopted-definition-source.rq"
    with (PROJECT / "regression/answers/q44a-adopted-definition-source.csv").open(newline="", encoding="utf-8") as stream:
        expected = set(tuple(row.values()) for row in csv.DictReader(stream))

    def answers(data):
        return {tuple(map(str, row)) for row in data.query(query.read_text(encoding="utf-8"))}

    assert validate(graph, shacl_graph=shapes, inference="none")[0]
    assert answers(graph) == expected
    for added, removed in (
        ((EX.choice, DS.adoptedSource, EX.standard), None),
        (None, (EX.specifiedTerm, DCTERMS.source, EX.sectorSource)),
        ((EX.choice, DCTERMS.description, Literal("Wrong language", lang="fr")),
         (EX.choice, DCTERMS.description, None)),
    ):
        altered = graph + Graph()
        if removed:
            altered.remove(removed)
        if added:
            altered.add(added)
        assert not validate(altered, shacl_graph=shapes, inference="none")[0]
        assert answers(altered) == set()
