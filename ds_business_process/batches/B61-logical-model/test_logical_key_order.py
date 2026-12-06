"""Validate an exported logical model before reading its declared keys."""

import csv
from pathlib import Path

from pyshacl import validate
from rdflib import Graph, Namespace
from rdflib.namespace import RDF

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
DS = Namespace("https://w3id.org/ds-bp/ontology/")
EX = Namespace("https://example.org/logical-model-fixture/")


def test_primary_and_alternate_key_attributes_are_returned_in_declared_order():
    ontology = PROJECT / "ontology"
    graph = Graph().parse(HERE / "fixtures/customer-keys.ttl")
    for module in ("core", "party", "system", "logical-model"):
        graph.parse(ontology / module / f"{module}.ttl")
    shapes = Graph().parse(ontology / "logical-model/logical-model-shapes.ttl")
    shapes.parse(ontology / "system/system-shapes.ttl")
    query = PROJECT / "regression/queries/q53a-logical-customer-keys.rq"
    with (PROJECT / "regression/answers/q53a-logical-customer-keys.csv").open(newline="", encoding="utf-8") as stream:
        expected = [tuple(row.values()) for row in csv.DictReader(stream)]
    assert validate(graph, shacl_graph=shapes, inference="none")[0]
    actual = [tuple(map(str, row)) for row in graph.query(query.read_text(encoding="utf-8"))]
    assert actual == expected

    head = graph.value(EX.primaryKey, DS.keyAttributes)
    graph.set((head, RDF.rest, head))
    assert not validate(graph, shacl_graph=shapes, inference="none")[0]
