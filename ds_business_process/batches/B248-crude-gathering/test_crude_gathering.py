"""Verify the new Core process and the classification boundaries."""

import runpy
from pathlib import Path
from types import SimpleNamespace

from rdflib import Dataset, Namespace, URIRef
from rdflib.namespace import DCTERMS, SKOS

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
PROCESS = Namespace("https://w3id.org/ds-bp/ontology/process/")
DSBP = Namespace("https://w3id.org/ds-bp/ontology/")
GATHERING = PROCESS["DSBP-P-000913"]
MIDSTREAM = PROCESS["DSBP-P-000682"]
HISTORY = runpy.run_path(str(HERE.parent / "B246-process-kind-cadence/test_process_kind_cadence.py"))
GATHERING_REVISION = "087ab4a9479717965feb6dcaa54a03a371df5b83"
B248_FILES = HISTORY["B246_FILES"]
PIPELINE = PROCESS["DSBP-P-000690"]
TRUCK = PROCESS["DSBP-P-000798"]


def test_build_reproduces_the_gathering_core_snapshot(tmp_path):
    builder = runpy.run_path(str(HERE / "build_candidate.py"))
    result = builder["build"]()
    graph, _, approved, *_ = result
    outputs = {flag: tmp_path / path.name for flag, path in B248_FILES.items()}
    arguments = {flag.removeprefix("--").replace("-", "_"): path for flag, path in outputs.items()}
    builder["WRITER"]["write_outputs"](result, SimpleNamespace(**arguments), canonical_end=True)
    for flag, path in outputs.items():
        snapshot = HISTORY["HISTORY"]["at_revision"](GATHERING_REVISION, B248_FILES[flag])
        assert path.read_bytes() == snapshot, path.name
    assert GATHERING.split("/")[-1] in approved
    assert len(set(graph.objects(GATHERING, DCTERMS.source))) == 7
    assert set(graph.objects(GATHERING, SKOS.broader)) == {MIDSTREAM}
    scope = str(graph.value(GATHERING, SKOS.scopeNote))
    assert "Classify each movement segment by its service purpose." in scope
    assert "lease actualization and first-purchaser settlement" in scope
    for peer in (PIPELINE, TRUCK):
        assert str(graph.value(peer, SKOS.scopeNote)).endswith(builder["MODE_SCOPE"])


def test_competency_exposes_misplacement_and_rejects_a_fixed_mode():
    dataset = Dataset()
    graph = dataset.default_graph.parse(PROJECT / "ontology/core/core.ttl")
    mode = dataset.graph(URIRef(str(DSBP["modules/transport-mode"])))
    mode.parse(PROJECT / "ontology/transport-mode/transport-mode.ttl")
    query = (PROJECT / "regression/queries/q120-crude-gathering-boundaries.rq").read_text()
    assert {row.process: row.parent for row in dataset.query(query)} == {
        GATHERING: MIDSTREAM,
        PIPELINE: MIDSTREAM,
        TRUCK: MIDSTREAM,
    }

    graph.set((GATHERING, SKOS.broader, PIPELINE))
    assert {row.process: row.parent for row in dataset.query(query)}[GATHERING] == PIPELINE

    mode.add((GATHERING, DSBP.transportMode, DSBP["transport-mode/pipeline"]))
    assert {row.process for row in dataset.query(query)} == {PIPELINE, TRUCK}
