"""Verify the evidence added to Market Sensing and the unchanged process tree."""

import csv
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
RELEASE_FILES = {
    "--out": PROJECT / "ontology/core/core.ttl",
    "--map-out": PROJECT / "migration/core-process-map.csv",
    "--approved-out": PROJECT / "migration/core-approved.txt",
    "--term-map-out": PROJECT / "migration/core-term-map.csv",
    "--source-map-out": PROJECT / "migration/core-source-map.csv",
    "--fact-map-out": PROJECT / "migration/core-fact-map.csv",
    "--removals-out": PROJECT / "migration/core-removals.txt",
}


def test_only_market_sensing_cites_the_new_sources():
    graph = Graph().parse(RELEASE_FILES["--out"])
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


def test_graph_and_identity_trace_only_change_for_market_sensing(predecessor):
    prior, rows, *_ = predecessor
    graph = Graph().parse(RELEASE_FILES["--out"])
    added, removed = graph - prior, prior - graph
    assert set(added.subjects()) == {PROCESS, REPSOL, FUCHS}
    assert set(added.predicates(PROCESS)) == {DCTERMS.source, SKOS.editorialNote}
    assert len(removed) == 1 and set(removed.predicates()) == {SKOS.editorialNote}
    assert set(removed.subjects()) == {PROCESS}
    with RELEASE_FILES["--map-out"].open(newline="", encoding="utf-8") as stream:
        actual = list(csv.DictReader(stream))
    assert len(actual) == len(rows) == 707
    old = {row["baseline_iri"]: row for row in rows}
    changed = [row for row in actual if row != old[row["baseline_iri"]]]
    assert len(changed) == 1 and changed[0]["new_iri"] == str(PROCESS)
    assert "DSBP-DEC-0227" in changed[0]["note"]
    assert changed[0]["status"] == old[changed[0]["baseline_iri"]]["status"]


def test_current_outputs_reproduce(tmp_path):
    paths = {flag: tmp_path / original.name for flag, original in RELEASE_FILES.items()}
    args = [arg for flag, path in paths.items() for arg in (flag, str(path))]
    subprocess.run([sys.executable, str(HERE / "build_candidate.py"), *args], check=True)
    for flag, path in paths.items():
        assert path.read_bytes() == RELEASE_FILES[flag].read_bytes(), path.name
