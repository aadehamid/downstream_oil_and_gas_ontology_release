"""Replay Core and verify the petrochemical sourcing and sales boundary."""

from pathlib import Path
import runpy
from types import SimpleNamespace

from rdflib import Graph, Namespace
from rdflib.namespace import SKOS

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
HISTORY = runpy.run_path(str(HERE.parent / "B257-petroleum-specialty-manufacturing/test_specialty_manufacturing.py"))
B258_FILES = HISTORY["B257_FILES"]
replay_snapshot = HISTORY["replay_snapshot"]
AT_REVISION = HISTORY["AT_REVISION"]
B258_REVISION = "a34acafa989a08a13ba4d905bebd42385268dc49"
PROCESS = Namespace("https://w3id.org/ds-bp/ontology/process/")


def test_build_reproduces_the_petrochemicals_snapshot(tmp_path):
    builder = runpy.run_path(str(HERE / "build_candidate.py"))
    result = builder["build"]()
    outputs = {flag: tmp_path / path.name for flag, path in B258_FILES.items()}
    arguments = {flag.removeprefix("--").replace("-", "_"): path for flag, path in outputs.items()}
    builder["WRITER"]["write_outputs"](result, SimpleNamespace(**arguments), canonical_end=True)
    for flag, path in outputs.items():
        assert path.read_bytes() == replay_snapshot(B258_REVISION, B258_FILES[flag]), path.name


def test_query_separates_sourcing_sales_and_internal_movements():
    graph = Graph().parse(PROJECT / "ontology/core/core.ttl")
    query = (PROJECT / "regression/queries/q126-petrochemical-sourcing-handoffs.rq").read_text()
    row, = graph.query(query)
    assert row.sourcing == PROCESS["DSBP-P-000917"]
    assert row.parent == PROCESS["DSBP-P-000713"] and row.level.toPython() == 2
    assert str(row.parentScope) == (HERE / "parent-scope.txt").read_text().strip()
    assert "Purchases solely for resale" in row.sourcingScope
    assert "allocations without a commercial supply agreement" in row.sourcingScope
    assert "Use Sales Execution" in row.parentScope
    graph.set((row.sourcing, SKOS.broader, PROCESS["DSBP-P-000684"]))
    assert list(graph.query(query)) == []
    graph.set((row.sourcing, SKOS.broader, row.parent))
    graph.remove((row.parent, SKOS.scopeNote, row.parentScope))
    assert list(graph.query(query)) == []
