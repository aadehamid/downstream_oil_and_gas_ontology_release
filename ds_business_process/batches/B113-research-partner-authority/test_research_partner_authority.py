"""Check current Core authority wording and the migration replay."""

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
RELEASE_FILES = {
    "--out": PROJECT / "ontology/core/core.ttl",
    "--map-out": PROJECT / "migration/core-process-map.csv",
    "--approved-out": PROJECT / "migration/core-approved.txt",
    "--term-map-out": PROJECT / "migration/core-term-map.csv",
    "--source-map-out": PROJECT / "migration/core-source-map.csv",
    "--fact-map-out": PROJECT / "migration/core-fact-map.csv",
    "--removals-out": PROJECT / "migration/core-removals.txt",
}

def test_current_core_preserves_the_delegated_note_and_open_classification():
    graph = Graph().parse(RELEASE_FILES["--out"])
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
    paths = {flag: tmp_path / original.name for flag, original in RELEASE_FILES.items()}
    args = [arg for flag, path in paths.items() for arg in (flag, str(path))]
    subprocess.run([sys.executable, str(HERE / "build_candidate.py"), *args], check=True)
    for flag, path in paths.items():
        assert path.read_bytes() == RELEASE_FILES[flag].read_bytes(), path.name
