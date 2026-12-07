"""Verify the evidence added to Market Sensing and the unchanged process tree."""

from hashlib import sha256
from pathlib import Path
import runpy
import subprocess
import sys

import pytest
from rdflib import Graph, URIRef
from rdflib.namespace import DCTERMS, RDF, SKOS

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
PROCESS = URIRef("https://w3id.org/ds-bp/ontology/process/DSBP-P-000495")
REPSOL = URIRef("https://www.repsol.com/content/dam/repsol-corporate/en_gb/energia-e-innovacion/repsol-digital-trends-radar.pdf")
FUCHS = URIRef("https://www.nyelubricants.com/new-video-research-development-at-fuchs")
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


def test_only_market_sensing_cites_the_new_sources(snapshot):
    graph = snapshot[0]
    for source in REPSOL, FUCHS:
        assert set(graph.subjects(DCTERMS.source, source)) == {PROCESS}
        assert (source, RDF.type, DCTERMS.BibliographicResource) in graph
    note = str(graph.value(PROCESS, SKOS.editorialNote, any=False))
    for phrase in ("digital trend", "lubricant trends", "regulatory signals", "retail fuel"):
        assert phrase in note


@pytest.fixture(scope="module")
def predecessor():
    previous = HERE.parent / "B102-development-contributor-notes/build_candidate.py"
    return runpy.run_path(str(previous))["build"]()


def test_graph_and_identity_trace_only_change_for_market_sensing(predecessor, snapshot):
    prior, rows, *_ = predecessor
    graph = snapshot[0]
    added, removed = graph - prior, prior - graph
    assert set(added.subjects()) == {PROCESS, REPSOL, FUCHS}
    assert set(added.predicates(PROCESS)) == {DCTERMS.source, SKOS.editorialNote}
    assert len(removed) == 1 and set(removed.predicates()) == {SKOS.editorialNote}
    assert set(removed.subjects()) == {PROCESS}
    actual = snapshot[1]
    assert len(actual) == len(rows) == 707
    old = {row["baseline_iri"]: row for row in rows}
    changed = [row for row in actual if row != old[row["baseline_iri"]]]
    assert len(changed) == 1 and changed[0]["new_iri"] == str(PROCESS)
    assert "DSBP-DEC-0227" in changed[0]["note"]
    assert changed[0]["status"] == old[changed[0]["baseline_iri"]]["status"]


def test_b103_reproduces_the_recorded_snapshot(tmp_path):
    paths = {flag: tmp_path / file.name for flag, file in SNAPSHOT_FILES.items()}
    args = [arg for flag, path in paths.items() for arg in (flag, str(path))]
    subprocess.run([sys.executable, str(HERE / "build_candidate.py"), *args], check=True)
    # B103 outputs recorded at 64ec2c8.
    expected = {
        "core.ttl": "142bba10fdddd7ec98e2d83af009d9de7e0a755eed387a996d7ee9287fef1ba7",
        "core-process-map.csv": "2ce61430bf53fb875eba1a140ba64bcdecb26e38e32149f830a50ab3c142bcb2",
        "core-approved.txt": "e7ebc2fb15b5c1c8109185c3c8a24df9021d4ac9996250f55af02439932860c7",
        "core-term-map.csv": "2348870649aea4c4208097ba757bc750d3729e5b7007d3daee6592a4a9aa2a91",
        "core-source-map.csv": "9419f2b14258f38b1115eba52676b2c675487e73b4137f62b848d1506a598fe1",
        "core-fact-map.csv": "525a413be1ee59c1e69c0c6bf5c23ae66ea9eaa6afed090686764ba4d781dbc3",
        "core-removals.txt": "05f7df059e6bee94fd0c9e381dfb60f4ea917d075a216b60bb770c8aa70311f4",
    }
    assert {path.name: sha256(path.read_bytes()).hexdigest() for path in paths.values()} == expected
