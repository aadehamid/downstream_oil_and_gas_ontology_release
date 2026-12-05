"""Check the recovered term dispositions against the pinned 1.2 graph."""

import importlib.util
from pathlib import Path

from rdflib import Graph, URIRef
from rdflib.namespace import RDF

PROJECT = Path(__file__).resolve().parents[2]
REPO = PROJECT.parent
PREDECESSOR = REPO / "business_architecture/ontology/releases/technical-graph/1.1.0/technical-graph.ttl"
CANDIDATE = PROJECT / "ontology/technical-graph/technical-graph.ttl"


def test_technical_term_map_covers_every_predecessor_term():
    spec = importlib.util.spec_from_file_location("technical_term_validation", PROJECT / "validation/dsbp_checks.py")
    validation = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(validation)
    baseline, graph = Graph().parse(PREDECESSOR), Graph().parse(CANDIDATE)
    rows = validation.read_map(PROJECT / "migration/technical-graph-term-map.csv")
    process_rows = validation.read_map(PROJECT / "migration/core-process-map.csv")
    namespace = validation.module_namespace("technical-graph")
    assert validation.module_moved(baseline, rows, graph, process_rows, namespace) == []
    assert len(rows) == len({row["baseline_iri"] for row in rows}) == 43
    assert all(row["note"].strip() for row in rows)
    for row in rows:
        successor = row["reference_successor"]
        if successor.startswith(str(validation.DSBP)):
            assert any(graph.objects(URIRef(successor), RDF.type)), successor
