"""Verify the supplier scope and current Core build."""

import csv
from pathlib import Path
import subprocess
import sys

from rdflib import Graph, Namespace, URIRef
from rdflib.namespace import DCTERMS, RDF, SKOS

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
DS = Namespace("https://w3id.org/ds-bp/ontology/")
CORE = PROJECT / "ontology/core/core.ttl"
MIGRATION = PROJECT / "migration"

RELEASE_FILES = {
    "--out": CORE,
    "--map-out": MIGRATION / "core-process-map.csv",
    "--approved-out": MIGRATION / "core-approved.txt",
    "--term-map-out": MIGRATION / "core-term-map.csv",
    "--source-map-out": MIGRATION / "core-source-map.csv",
    "--fact-map-out": MIGRATION / "core-fact-map.csv",
    "--removals-out": MIGRATION / "core-removals.txt",
}


def test_supplier_performance_reproduces_current_core(tmp_path):
    paths = {flag: tmp_path / file.name for flag, file in RELEASE_FILES.items()}
    arguments = [value for flag, path in paths.items() for value in (flag, str(path))]
    subprocess.run([sys.executable, str(HERE / "build_candidate.py"), *arguments], check=True)
    for flag, path in paths.items():
        assert path.read_bytes() == RELEASE_FILES[flag].read_bytes(), path.name


def test_supplier_monitoring_has_three_operator_sources_and_keeps_site_controls_separate():
    graph = Graph().parse(CORE)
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
