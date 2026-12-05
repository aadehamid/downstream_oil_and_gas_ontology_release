"""Check that the deployment can distinguish missing and different layer records."""

import csv
from pathlib import Path

from rdflib import Graph, Namespace

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
EX = Namespace("https://example.org/deployment-accountability/")
PROFILE = Namespace("https://example.org/deployment-profile/")


def test_deployed_layers_preserve_gaps_and_report_every_different_pair():
    graph = Graph().parse(PROJECT / "ontology/technical-graph/technical-graph.ttl")
    graph.parse(HERE / "fixtures/deployed-accountability.ttl")
    graph.parse(HERE / "fixtures/deployed-layers.ttl")
    all_pairs = "q48-built-as-designed"
    mismatches = "q48b-layer-differs"

    def answers(name):
        query = (PROJECT / "regression/queries" / f"{name}.rq").read_text(encoding="utf-8")
        return {tuple(str(value) if value is not None else "" for value in row) for row in graph.query(query)}

    for name in (all_pairs, mismatches):
        with (PROJECT / "regression/answers" / f"{name}.csv").open(newline="", encoding="utf-8") as stream:
            expected = {tuple(row.values()) for row in csv.DictReader(stream)}
        assert answers(name) == expected

    graph.remove((EX.balanceTable, PROFILE.actualLayer, PROFILE.reported))
    assert answers(mismatches) == set()

    graph.remove((EX.balanceDesign, PROFILE.declaredLayer, PROFILE.curated))
    assert tuple(map(str, (EX.balanceTable, EX.balanceDesign, PROFILE.curated, ""))) in answers(all_pairs)
    assert answers(mismatches) == set()
