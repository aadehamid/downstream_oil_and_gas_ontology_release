"""Verify the refinery movement scope and the current Core build."""

from pathlib import Path
import runpy
from types import SimpleNamespace

from rdflib import Graph, Namespace
from rdflib.namespace import DCTERMS, SKOS

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
HISTORY = runpy.run_path(str(HERE.parent / "B248-crude-gathering/test_crude_gathering.py"))
B251_FILES = HISTORY["B248_FILES"]
MOVEMENTS_REVISION = "d4441582a8b519c7ec589f1a3433c12ec86092e8"
PROCESS = Namespace("https://w3id.org/ds-bp/ontology/process/")
REFINING = PROCESS["DSBP-P-000684"]
UNIT_OPERATIONS = PROCESS["DSBP-P-000733"]
MOVEMENTS = PROCESS["DSBP-P-000914"]


def test_build_reproduces_the_material_movements_snapshot(tmp_path):
    builder = runpy.run_path(str(HERE / "build_candidate.py"))
    result = builder["build"]()
    graph, _, approved, *_ = result
    outputs = {flag: tmp_path / path.name for flag, path in B251_FILES.items()}
    arguments = {flag.removeprefix("--").replace("-", "_"): path for flag, path in outputs.items()}
    builder["WRITER"]["write_outputs"](result, SimpleNamespace(**arguments), canonical_end=True)
    at_revision = HISTORY["HISTORY"]["HISTORY"]["at_revision"]
    for flag, path in outputs.items():
        assert path.read_bytes() == at_revision(MOVEMENTS_REVISION, B251_FILES[flag]), path.name
    assert {"DSBP-P-000914", "DSBP-P-000733"} <= approved
    assert len(set(graph.objects(MOVEMENTS, DCTERMS.source))) == 3
    assert any(str(note).startswith(builder["NEW_SENTENCES"]) for note in graph.objects(UNIT_OPERATIONS, SKOS.scopeNote))
    assert any("co-processed" in str(note) for note in graph.objects(UNIT_OPERATIONS, SKOS.scopeNote))


def test_query_exposes_wrong_parent_and_stale_unit_responsibility():
    graph = Graph().parse(PROJECT / "ontology/core/core.ttl")
    query = (PROJECT / "regression/queries/q121-refinery-material-movements.rq").read_text()
    rows = {row.process: row for row in graph.query(query)}
    assert set(rows) == {MOVEMENTS, UNIT_OPERATIONS}
    assert all(row.parent == REFINING and row.level.toPython() == 2 for row in rows.values())
    assert "verify and execute tank and transfer line-ups" in rows[UNIT_OPERATIONS].scope

    graph.set((MOVEMENTS, SKOS.broader, UNIT_OPERATIONS))
    wrong = {row.process: row for row in graph.query(query)}
    assert wrong[MOVEMENTS].parent == UNIT_OPERATIONS
    assert wrong[MOVEMENTS].parent != rows[MOVEMENTS].parent
    graph.remove((UNIT_OPERATIONS, SKOS.scopeNote, rows[UNIT_OPERATIONS].scope))
    assert {row.process for row in graph.query(query)} == {MOVEMENTS}
