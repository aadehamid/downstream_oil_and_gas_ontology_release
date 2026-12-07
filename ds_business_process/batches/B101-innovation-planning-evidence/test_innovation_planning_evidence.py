"""Verify the exact innovation evidence links and preserve the process tree."""

import csv
from pathlib import Path
import runpy
import subprocess
import sys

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
RELEASE_FILES = {
    "--out": PROJECT / "ontology/core/core.ttl",
    "--map-out": PROJECT / "migration/core-process-map.csv",
    "--approved-out": PROJECT / "migration/core-approved.txt",
    "--term-map-out": PROJECT / "migration/core-term-map.csv",
    "--source-map-out": PROJECT / "migration/core-source-map.csv",
    "--fact-map-out": PROJECT / "migration/core-fact-map.csv",
    "--removals-out": PROJECT / "migration/core-removals.txt",
}


def test_citations_match_the_decided_claim_boundaries():
    graph = Graph().parse(RELEASE_FILES["--out"])
    assert set(graph.subjects(DCTERMS.source, ARAMCO)) == {NEEDS}
    assert set(graph.subjects(DCTERMS.references, PETROBRAS)) == {NEEDS, PLANS}
    assert not list(graph.subjects(DCTERMS.source, PETROBRAS))
    assert all((source, RDF.type, DCTERMS.BibliographicResource) in graph for source in (ARAMCO, PETROBRAS))
    assert "research priorities" in str(graph.value(NEEDS, SKOS.editorialNote, any=False))
    assert "refinery decarbonization" in str(graph.value(PLANS, SKOS.editorialNote, any=False))


def test_graph_and_trace_change_only_for_the_approved_evidence():
    previous = HERE.parent / "B100-supplier-site-safety" / "build_candidate.py"
    before, before_rows, *_ = runpy.run_path(str(previous))["build"]()
    graph = Graph().parse(RELEASE_FILES["--out"])
    assert set(graph - before) == set(Graph().parse(HERE / "add.ttl"))
    assert set(before - graph) == set(Graph().parse(HERE / "remove.ttl"))
    assert set(before.predicate_objects(SENSING)) == set(graph.predicate_objects(SENSING))
    assert set((graph - before).subjects()) == {NEEDS, PLANS, ARAMCO, PETROBRAS}
    with RELEASE_FILES["--map-out"].open(newline="", encoding="utf-8") as stream:
        after_rows = {row["baseline_iri"]: row for row in csv.DictReader(stream)}
    assert len(after_rows) == len(before_rows) == 707
    for row in before_rows:
        after = after_rows[row["baseline_iri"]]
        if row["new_iri"] in {str(NEEDS), str(PLANS)}:
            assert after["status"] == row["status"]
            assert after["note"].startswith(row["note"] + "; ")
            assert "DSBP-DEC-0225" in after["note"]
        else:
            assert after == row


def test_current_outputs_reproduce(tmp_path):
    paths = {flag: tmp_path / original.name for flag, original in RELEASE_FILES.items()}
    args = [arg for flag, path in paths.items() for arg in (flag, str(path))]
    subprocess.run([sys.executable, str(HERE / "build_candidate.py"), *args], check=True)
    for flag, path in paths.items():
        assert path.read_bytes() == RELEASE_FILES[flag].read_bytes(), path.name
