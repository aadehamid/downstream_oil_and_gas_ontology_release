"""Verify the wastewater scope and the latest Core replay."""

from pathlib import Path
import runpy
from types import SimpleNamespace

from rdflib import Graph, Namespace
from rdflib.namespace import SKOS

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
HISTORY = runpy.run_path(str(HERE.parent / "B252-refinery-utility-systems/test_refinery_utility_systems.py"))
RELEASE_FILES = HISTORY["B252_FILES"]
PROCESS = Namespace("https://w3id.org/ds-bp/ontology/process/")
TREATMENT = PROCESS["DSBP-P-000732"]
UTILITY = PROCESS["DSBP-P-000915"]


def test_build_reproduces_current_outputs(tmp_path):
    builder = runpy.run_path(str(HERE / "build_candidate.py"))
    result = builder["build"]()
    outputs = {flag: tmp_path / path.name for flag, path in RELEASE_FILES.items()}
    arguments = {flag.removeprefix("--").replace("-", "_"): path for flag, path in outputs.items()}
    builder["WRITER"]["write_outputs"](result, SimpleNamespace(**arguments), canonical_end=True)
    for flag, path in outputs.items():
        assert path.read_bytes() == RELEASE_FILES[flag].read_bytes(), path.name


def test_query_requires_both_boundary_notes():
    graph = Graph().parse(PROJECT / "ontology/core/core.ttl")
    query = (PROJECT / "regression/queries/q123-wastewater-treatment-boundaries.rq").read_text()
    row, = graph.query(query)
    assert row.treatment == TREATMENT and row.utility == UTILITY
    assert str(row.treatmentScope) == (HERE / "scope.txt").read_text().strip()
    assert "separate provider" in row.treatmentScope
    assert "wastewater treatment" in row.utilityScope
    for process, note in ((TREATMENT, row.treatmentScope), (UTILITY, row.utilityScope)):
        statement = (process, SKOS.scopeNote, note)
        graph.remove(statement)
        assert list(graph.query(query)) == []
        graph.add(statement)
