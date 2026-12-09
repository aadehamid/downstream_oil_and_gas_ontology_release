"""Verify the exact Core replay and the specialty process boundaries."""

from pathlib import Path
import runpy
from types import SimpleNamespace

from rdflib import Graph, Namespace
from rdflib.namespace import DCTERMS, SKOS

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
HISTORY = runpy.run_path(str(HERE.parent / "B256-engine-oil-qualification/test_engine_oil_qualification.py"))
B257_FILES = HISTORY["B256_FILES"]
replay_snapshot = HISTORY["replay_snapshot"]
SPECIALTIES_REVISION = "681692a641fbcfa3d7bea35fb2a55248a7cc2740"
AT_REVISION = HISTORY["AT_REVISION"]
PROCESS = Namespace("https://w3id.org/ds-bp/ontology/process/")


def test_build_reproduces_the_specialty_snapshot(tmp_path):
    builder = runpy.run_path(str(HERE / "build_candidate.py"))
    result = builder["build"]()
    outputs = {flag: tmp_path / path.name for flag, path in B257_FILES.items()}
    arguments = {flag.removeprefix("--").replace("-", "_"): path for flag, path in outputs.items()}
    builder["WRITER"]["write_outputs"](result, SimpleNamespace(**arguments), canonical_end=True)
    for flag, path in outputs.items():
        assert path.read_bytes() == replay_snapshot(SPECIALTIES_REVISION, B257_FILES[flag]), path.name


def test_q88_covers_specialty_manufacturing_beside_the_existing_processes():
    stage = runpy.run_path(str(HERE.parent / "B70-core-release-shapes/stage_core.py"))["prepare_core"]
    graph = stage(Graph().parse(PROJECT / "ontology/core/core.ttl"))
    query = (PROJECT / "regression/queries/q88-lubricants-manufacturing.rq").read_text()
    children = {row.process: row for row in graph.query(query)}
    specialty = PROCESS["DSBP-P-000916"]
    assert set(children) == {
        PROCESS["DSBP-P-000820"], PROCESS["DSBP-P-000895"], PROCESS["DSBP-P-000896"], specialty
    }
    note = children[specialty].scope
    assert "repacking a purchased finished grade without further manufacture" in note
    assert "lubricant-grade base oil production" in note
    assert "applicable Refining or Petrochemicals processes" in note
    assert len(set(graph.objects(specialty, DCTERMS.source))) == 4

    graph.set((specialty, SKOS.broader, PROCESS["DSBP-P-000684"]))
    assert {row.process for row in graph.query(query)} == set(children) - {specialty}
