"""Check that measure lineage follows evidence specific to each output."""

import csv
from pathlib import Path

from pyshacl import validate
from rdflib import Graph, Namespace
from rdflib.namespace import DCTERMS

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
EX = Namespace("https://example.org/technical-graph-fixture/")
PROV = Namespace("http://www.w3.org/ns/prov#")


def test_reported_measure_lineage_requires_a_derivation_for_each_input():
    ontology = PROJECT / "ontology"
    graph = Graph().parse(HERE / "fixtures/measure-lineage.ttl")
    for module in ("core", "kpi", "party", "system", "technical-graph"):
        graph.parse(ontology / module / f"{module}.ttl")
    shapes = Graph().parse(ontology / "technical-graph/technical-graph-shapes.ttl")
    assert validate(graph, shacl_graph=shapes, inference="none")[0]
    query = (PROJECT / "regression/queries/q45a-reported-measure-lineage.rq").read_text(encoding="utf-8")
    with (PROJECT / "regression/answers/q45a-reported-measure-lineage.csv").open(newline="", encoding="utf-8") as stream:
        expected = {tuple(row.values()) for row in csv.DictReader(stream)}

    def answers():
        return {tuple(str(value) if value is not None else "" for value in row) for row in graph.query(query)}

    assert answers() == expected
    association = graph.value(EX.publishedOutput, PROV.qualifiedDerivation)
    graph.set((association, PROV.hadActivity, EX.differentRun))
    assert EX.qualifiedInput not in {row.input for row in graph.query(query)}
    graph.add((EX.otherOutput, PROV.wasDerivedFrom, EX.otherInput))
    assert any(row.report == EX.untracedReport and row.input == EX.otherInput for row in graph.query(query))


def test_latest_refresh_distinguishes_failed_unknown_and_absent_check_outcomes():
    ontology = PROJECT / "ontology"
    graph = Graph().parse(HERE / "fixtures/refresh-outcomes.ttl")
    graph.parse(ontology / "technical-graph/technical-graph.ttl")
    shapes = Graph().parse(ontology / "technical-graph/technical-graph-shapes.ttl")
    assert validate(graph, shacl_graph=shapes, inference="none")[0]
    query = (PROJECT / "regression/queries/q46a-latest-recorded-refresh.rq").read_text(encoding="utf-8")
    with (PROJECT / "regression/answers/q46a-latest-recorded-refresh.csv").open(newline="", encoding="utf-8") as stream:
        expected = {tuple(row.values()) for row in csv.DictReader(stream)}
    assert {tuple(str(value) if value is not None else "" for value in row) for row in graph.query(query)} == expected


def test_observed_impact_distinguishes_direct_derivation_from_reachability():
    graph = Graph().parse(HERE / "fixtures/measure-lineage.ttl")
    query = (PROJECT / "regression/queries/q47a-observed-technical-impact.rq").read_text(encoding="utf-8")
    with (PROJECT / "regression/answers/q47a-observed-technical-impact.csv").open(newline="", encoding="utf-8") as stream:
        expected = {tuple(row.values()) for row in csv.DictReader(stream)}

    def answers():
        return {tuple(map(str, row)) for row in graph.query(query)}

    assert answers() == expected
    graph.add((EX.downstreamAsset, DCTERMS.replaces, EX.otherAsset))
    assert answers() == expected



def test_direct_source_system_impact_requires_recorded_version_derivation():
    root = PROJECT / "regression"
    name = "q47b-direct-source-system-impact"
    ex = Namespace("https://example.org/source-system-impact/")
    dsbp = Namespace("https://w3id.org/ds-bp/ontology/")
    graph = Graph().parse(PROJECT / "ontology/technical-graph/technical-graph.ttl")
    graph.parse(HERE / "fixtures/source-system-impact.ttl")
    shapes = Graph().parse(PROJECT / "ontology/technical-graph/technical-graph-shapes.ttl")
    conforms, _, report = validate(graph, shacl_graph=shapes, inference="none")
    assert conforms, report
    query = (root / "queries" / f"{name}.rq").read_text(encoding="utf-8")
    with (root / "answers" / f"{name}.csv").open(newline="", encoding="utf-8") as stream:
        expected = {tuple(row.values()) for row in csv.DictReader(stream)}

    def answers():
        return {tuple(map(str, row)) for row in graph.query(query)}

    assert len(expected) == 2 and answers() == expected
    graph.add((ex.quantityVersion, PROV.wasDerivedFrom, ex.meteringSnapshot))
    assert answers() == expected
    graph.set((ex.balanceVersion, PROV.wasDerivedFrom, ex.otherSnapshot))
    assert {row.databaseVersion for row in graph.query(query)} == {ex.meteringSnapshot, ex.otherSnapshot}
    graph.remove((ex.meteringDatabase, dsbp.standsFor, ex.meteringSystem))
    assert not answers()
