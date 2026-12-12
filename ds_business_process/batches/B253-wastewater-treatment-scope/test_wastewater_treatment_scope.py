"""Verify the wastewater scope and the latest Core replay."""

from pathlib import Path
import runpy
from types import SimpleNamespace

from rdflib import Graph, Namespace
from rdflib.namespace import SKOS

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
HISTORY = runpy.run_path(str(HERE.parent / "B252-refinery-utility-systems/test_refinery_utility_systems.py"))
B253_FILES = HISTORY["B252_FILES"]
WASTEWATER_REVISION = "2023fbf5d58f0ba07ac1607c2cb43d66406c55fb"
AT_REVISION = HISTORY["AT_REVISION"]
PROCESS = Namespace("https://w3id.org/ds-bp/ontology/process/")
TREATMENT = PROCESS["DSBP-P-000732"]
UTILITY = PROCESS["DSBP-P-000915"]


def test_build_reproduces_the_wastewater_scope_snapshot(tmp_path):
    builder = runpy.run_path(str(HERE / "build_candidate.py"))
    result = builder["build"]()
    outputs = {flag: tmp_path / path.name for flag, path in B253_FILES.items()}
    arguments = {flag.removeprefix("--").replace("-", "_"): path for flag, path in outputs.items()}
    builder["WRITER"]["write_outputs"](result, SimpleNamespace(**arguments), canonical_end=True)
    for flag, path in outputs.items():
        assert path.read_bytes() == AT_REVISION(WASTEWATER_REVISION, B253_FILES[flag]), path.name


def test_query_requires_both_boundary_notes():
    graph = Graph().parse(PROJECT / "ontology/core/core.ttl")
    query = (PROJECT / "regression/queries/q123-wastewater-treatment-boundaries.rq").read_text(encoding="utf-8")
    row, = graph.query(query)
    assert row.treatment == TREATMENT and row.utility == UTILITY
    assert str(row.treatmentScope) == (HERE / "scope.txt").read_text(encoding="utf-8").strip()
    assert "separate provider" in row.treatmentScope
    assert "wastewater treatment" in row.utilityScope
    for process, note in ((TREATMENT, row.treatmentScope), (UTILITY, row.utilityScope)):
        statement = (process, SKOS.scopeNote, note)
        graph.remove(statement)
        assert list(graph.query(query)) == []
        graph.add(statement)
