"""Check current Core authority wording and the migration replay."""

from hashlib import sha256
from pathlib import Path
import runpy
import subprocess
import sys

import pytest
from rdflib import Graph, Literal, Namespace
from rdflib.namespace import SKOS

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
DS = Namespace("https://w3id.org/ds-bp/ontology/")
PARTNERS = DS["process/DSBP-P-000520"]
SNAPSHOT_FILES = {
    "--out": PROJECT / "ontology/core/core.ttl",
    "--map-out": PROJECT / "migration/core-process-map.csv",
    "--approved-out": PROJECT / "migration/core-approved.txt",
    "--term-map-out": PROJECT / "migration/core-term-map.csv",
    "--source-map-out": PROJECT / "migration/core-source-map.csv",
    "--fact-map-out": PROJECT / "migration/core-fact-map.csv",
    "--removals-out": PROJECT / "migration/core-removals.txt",
}

def test_current_core_preserves_the_delegated_note_and_open_classification():
    graph = Graph().parse(SNAPSHOT_FILES["--out"])
    expected = Graph().parse(HERE / "add.ttl").value(PARTNERS, SKOS.note, any=False)
    assert graph.value(PARTNERS, SKOS.note, any=False) == expected
    assert not list(graph.objects(PARTNERS, DS.businessDomain))
    assert not list(graph.objects(PARTNERS, DS.responsibleDomain))


@pytest.mark.parametrize("defect", ["approval", "trace", "preceding note"])
def test_invalid_predecessor_fails_before_mutation(defect):
    builder = runpy.run_path(str(HERE / "build_candidate.py"))
    approval = {"DSBP-P-000520"}
    rows = [{"new_iri": str(PARTNERS), "note": "prior trace"}]
    graph = Graph().parse(HERE / "remove.ttl")
    if defect == "approval":
        approval.clear()
    elif defect == "trace":
        rows.clear()
    else:
        graph.add((PARTNERS, SKOS.note, Literal("Conflicting note", lang="en")))
    original = set(graph)
    with pytest.raises(ValueError, match="Expected"):
        builder["apply"](graph, rows, approval)
    assert set(graph) == original


def test_core_and_migration_outputs_reproduce(tmp_path):
    paths = {flag: tmp_path / original.name for flag, original in SNAPSHOT_FILES.items()}
    args = [arg for flag, path in paths.items() for arg in (flag, str(path))]
    subprocess.run([sys.executable, str(HERE / "build_candidate.py"), *args], check=True)
    # B113 outputs recorded at c0cea62.
    expected = {
        "core.ttl": "c15ba3ac6a3500cb81ddb22be362bee939bdef3cb703f7a3d942f2439c620ceb",
        "core-process-map.csv": "5f3b5737c61e060cb8b358d7d9a9c2bf0bad39e753b34cc22eeed92ed244ecb3",
        "core-approved.txt": "e044cdd1b1dd827e02d57d35897b92563856ea5e56c006578c2d6f7b94925939",
        "core-term-map.csv": "2348870649aea4c4208097ba757bc750d3729e5b7007d3daee6592a4a9aa2a91",
        "core-source-map.csv": "9419f2b14258f38b1115eba52676b2c675487e73b4137f62b848d1506a598fe1",
        "core-fact-map.csv": "525a413be1ee59c1e69c0c6bf5c23ae66ea9eaa6afed090686764ba4d781dbc3",
        "core-removals.txt": "05f7df059e6bee94fd0c9e381dfb60f4ea917d075a216b60bb770c8aa70311f4",
    }
    assert {path.name: sha256(path.read_bytes()).hexdigest() for path in paths.values()} == expected
