"""Verify the released utility assignment and reproduce the current Core files."""

from pathlib import Path
import runpy
from types import SimpleNamespace

from rdflib import Graph, Namespace
from rdflib.namespace import SKOS

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
HISTORY = runpy.run_path(str(HERE.parent / "B251-refinery-material-movements/test_refinery_material_movements.py"))
B252_FILES = HISTORY["B251_FILES"]
UTILITY_REVISION = "50d758f0d1b27cf2bb5f35395dad472787aeedd4"
AT_REVISION = HISTORY["HISTORY"]["HISTORY"]["HISTORY"]["at_revision"]
PROCESS = Namespace("https://w3id.org/ds-bp/ontology/process/")
UNIT_OPERATIONS = PROCESS["DSBP-P-000733"]
UTILITY = PROCESS["DSBP-P-000915"]
PLANNING = PROCESS["DSBP-P-000213"]


def test_build_reproduces_the_utility_systems_snapshot(tmp_path):
    builder = runpy.run_path(str(HERE / "build_candidate.py"))
    result = builder["build"]()
    outputs = {flag: tmp_path / path.name for flag, path in B252_FILES.items()}
    arguments = {flag.removeprefix("--").replace("-", "_"): path for flag, path in outputs.items()}
    builder["WRITER"]["write_outputs"](result, SimpleNamespace(**arguments), canonical_end=True)
    for flag, path in outputs.items():
        assert path.read_bytes() == AT_REVISION(UTILITY_REVISION, B252_FILES[flag]), path.name


def test_query_checks_utility_and_unit_boundaries():
    graph = Graph().parse(PROJECT / "ontology/core/core.ttl")
    query = (PROJECT / "regression/queries/q122-refinery-utility-systems.rq").read_text()
    row, = graph.query(query)
    assert row.utility == UTILITY and row.parent == UNIT_OPERATIONS and row.level.toPython() == 3
    assert "receipt and distribution of hydrogen as process feedstock" in row.utilityScope
    assert "restore utility service after interruptions" in row.utilityScope
    assert "the restart of individual processing units remain process-unit operations" in row.unitScope

    graph.set((UTILITY, SKOS.broader, PLANNING))
    assert list(graph.query(query)) == []
    graph.set((UTILITY, SKOS.broader, UNIT_OPERATIONS))
    graph.remove((UNIT_OPERATIONS, SKOS.scopeNote, row.unitScope))
    assert list(graph.query(query)) == []
