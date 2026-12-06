"""Verify the supplier scope and the recorded B94 Core build."""

import csv
import hashlib
from pathlib import Path
import subprocess
import sys

import pytest
from rdflib import Graph, Namespace, URIRef
from rdflib.namespace import DCTERMS, RDF, SKOS

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
DS = Namespace("https://w3id.org/ds-bp/ontology/")
CORE = PROJECT / "ontology/core/core.ttl"
MIGRATION = PROJECT / "migration"

SNAPSHOT_FILES = {
    "--out": CORE,
    "--map-out": MIGRATION / "core-process-map.csv",
    "--approved-out": MIGRATION / "core-approved.txt",
    "--term-map-out": MIGRATION / "core-term-map.csv",
    "--source-map-out": MIGRATION / "core-source-map.csv",
    "--fact-map-out": MIGRATION / "core-fact-map.csv",
    "--removals-out": MIGRATION / "core-removals.txt",
}


@pytest.fixture(scope="module")
def b94_snapshot(tmp_path_factory):
    tmp_path = tmp_path_factory.mktemp("b94")
    paths = {flag: tmp_path / file.name for flag, file in SNAPSHOT_FILES.items()}
    arguments = [value for flag, path in paths.items() for value in (flag, str(path))]
    subprocess.run([sys.executable, str(HERE / "build_candidate.py"), *arguments], check=True)
    return paths


def test_supplier_performance_reproduces_its_recorded_core(b94_snapshot):
    # B94 outputs recorded at 1685ef7 before the development placement.
    expected = {
        "core.ttl": "253803cb36db154b6ac15d092d897a8f1d8ccf0ee9f637fb124366c9e2366053",
        "core-process-map.csv": "30c0fc005eeddd5afe71437761d0db4618ade4533cccdf9de106342e59503aa6",
        "core-approved.txt": "084b1df81cfbbd74b055c4b26d90603e119319a0f8aea216dce6e8c00ede7c40",
        "core-term-map.csv": "2348870649aea4c4208097ba757bc750d3729e5b7007d3daee6592a4a9aa2a91",
        "core-source-map.csv": "9419f2b14258f38b1115eba52676b2c675487e73b4137f62b848d1506a598fe1",
        "core-fact-map.csv": "525a413be1ee59c1e69c0c6bf5c23ae66ea9eaa6afed090686764ba4d781dbc3",
        "core-removals.txt": "05f7df059e6bee94fd0c9e381dfb60f4ea917d075a216b60bb770c8aa70311f4",
    }
    assert {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in b94_snapshot.values()} == expected



def test_supplier_monitoring_has_three_operator_sources_and_keeps_site_controls_separate(b94_snapshot):
    graph = Graph().parse(b94_snapshot["--out"])
    parent, selection, management = (DS[f"process/{item}"] for item in (
        "DSBP-P-000686", "DSBP-P-000822", "DSBP-P-000823",
    ))
    assert set(graph.subjects(SKOS.broader, parent)) == {selection, management}
    assert "monitor their performance" in str(graph.value(management, SKOS.definition, any=False))
    scope = str(graph.value(management, SKOS.scopeNote, any=False))
    assert "Site safety processes control work on site." in scope
    with (HERE / "sources.csv").open(newline="", encoding="utf-8") as stream:
        evidence = {URIRef(row["url"]) for row in csv.DictReader(stream)}
    assert len(evidence) == 3
    assert len({graph.value(ref, DCTERMS.publisher, any=False) for ref in evidence}) == 3
    for ref in evidence:
        assert (ref, RDF.type, DCTERMS.BibliographicResource) in graph
        assert (management, DCTERMS.source, ref) in graph
        assert (selection, DCTERMS.source, ref) not in graph
