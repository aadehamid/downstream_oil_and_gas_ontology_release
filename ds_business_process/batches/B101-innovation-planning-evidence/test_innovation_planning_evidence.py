"""Verify the exact innovation evidence links and preserve the process tree."""

import hashlib
from pathlib import Path
import runpy
import subprocess
import sys

import pytest
from rdflib import Graph, Namespace, URIRef
from rdflib.namespace import DCTERMS, RDF, SKOS

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
PROCESS = Namespace("https://w3id.org/ds-bp/ontology/process/")
NEEDS = PROCESS["DSBP-P-000494"]
SENSING = PROCESS["DSBP-P-000495"]
PLANS = PROCESS["DSBP-P-000496"]
ARAMCO = URIRef("https://www.aramco.com/-/media/images/annual-review-2017/pdfs/en/07-downstream-operations_en.pdf?la")
PETROBRAS = URIRef(
    "https://petrobras.com.br/documents/2677942/45035442/RS_2025_ING_v19_final.pdf/"
    "50b5dc8f-8274-d8dc-2b50-8357eea1e617?version=1.0&t=1784637922000&download=true"
)
SNAPSHOT_FILES = {
    "--out": PROJECT / "ontology/core/core.ttl",
    "--map-out": PROJECT / "migration/core-process-map.csv",
    "--approved-out": PROJECT / "migration/core-approved.txt",
    "--term-map-out": PROJECT / "migration/core-term-map.csv",
    "--source-map-out": PROJECT / "migration/core-source-map.csv",
    "--fact-map-out": PROJECT / "migration/core-fact-map.csv",
    "--removals-out": PROJECT / "migration/core-removals.txt",
}


@pytest.fixture(scope="module")
def snapshot():
    return runpy.run_path(str(HERE / "build_candidate.py"))["build"]()


def test_citations_match_the_decided_claim_boundaries(snapshot):
    graph = snapshot[0]
    assert set(graph.subjects(DCTERMS.source, ARAMCO)) == {NEEDS}
    assert set(graph.subjects(DCTERMS.references, PETROBRAS)) == {NEEDS, PLANS}
    assert not list(graph.subjects(DCTERMS.source, PETROBRAS))
    assert all((source, RDF.type, DCTERMS.BibliographicResource) in graph for source in (ARAMCO, PETROBRAS))
    assert "research priorities" in str(graph.value(NEEDS, SKOS.editorialNote, any=False))
    assert "refinery decarbonization" in str(graph.value(PLANS, SKOS.editorialNote, any=False))


def test_graph_and_trace_change_only_for_the_approved_evidence(snapshot):
    previous = HERE.parent / "B100-supplier-site-safety" / "build_candidate.py"
    before, before_rows, *_ = runpy.run_path(str(previous))["build"]()
    graph = snapshot[0]
    assert set(graph - before) == set(Graph().parse(HERE / "add.ttl"))
    assert set(before - graph) == set(Graph().parse(HERE / "remove.ttl"))
    assert set(before.predicate_objects(SENSING)) == set(graph.predicate_objects(SENSING))
    assert set((graph - before).subjects()) == {NEEDS, PLANS, ARAMCO, PETROBRAS}
    after_rows = {row["baseline_iri"]: row for row in snapshot[1]}
    assert len(after_rows) == len(before_rows) == 707
    for row in before_rows:
        after = after_rows[row["baseline_iri"]]
        if row["new_iri"] in {str(NEEDS), str(PLANS)}:
            assert after["status"] == row["status"]
            assert after["note"].startswith(row["note"] + "; ")
            assert "DSBP-DEC-0225" in after["note"]
        else:
            assert after == row


def test_b101_reproduces_the_recorded_snapshot(tmp_path):
    paths = {flag: tmp_path / file.name for flag, file in SNAPSHOT_FILES.items()}
    args = [arg for flag, path in paths.items() for arg in (flag, str(path))]
    subprocess.run([sys.executable, str(HERE / "build_candidate.py"), *args], check=True)
    # B101 outputs recorded at 20cb008.
    expected = {
        "core.ttl": "acabd4c032476c024e6a89f4f6ea452ee9eee0d6be4fe1d65c2f840eca73865a",
        "core-process-map.csv": "4a9a6f2b0a8e5bb82184b6cf34d54aac3df0fdfd2cc6bc1d76ce28c1e6a49c2f",
        "core-approved.txt": "a33b313ad852c8c6131350c3a32b4877b2dd5f6a691d1187bf43c168637e3c25",
        "core-term-map.csv": "2348870649aea4c4208097ba757bc750d3729e5b7007d3daee6592a4a9aa2a91",
        "core-source-map.csv": "9419f2b14258f38b1115eba52676b2c675487e73b4137f62b848d1506a598fe1",
        "core-fact-map.csv": "525a413be1ee59c1e69c0c6bf5c23ae66ea9eaa6afed090686764ba4d781dbc3",
        "core-removals.txt": "05f7df059e6bee94fd0c9e381dfb60f4ea917d075a216b60bb770c8aa70311f4",
    }
    assert {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in paths.values()} == expected
