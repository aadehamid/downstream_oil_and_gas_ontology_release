"""Verify the working Core outputs and the dispatch process placement."""

import csv
from pathlib import Path
import subprocess
import sys

from rdflib import Graph, Namespace, URIRef
from rdflib.namespace import DCTERMS, RDF, SKOS

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
CORE = PROJECT / "ontology/core/core.ttl"
MIGRATION = PROJECT / "migration"
PROCESS = Namespace("https://w3id.org/ds-bp/ontology/process/")

RELEASE_FILES = {
    "--out": CORE,
    "--map-out": MIGRATION / "core-process-map.csv",
    "--approved-out": MIGRATION / "core-approved.txt",
    "--term-map-out": MIGRATION / "core-term-map.csv",
    "--source-map-out": MIGRATION / "core-source-map.csv",
    "--fact-map-out": MIGRATION / "core-fact-map.csv",
    "--removals-out": MIGRATION / "core-removals.txt",
}


def test_dispatch_builder_reproduces_the_working_core(tmp_path):
    paths = {flag: tmp_path / file.name for flag, file in RELEASE_FILES.items()}
    arguments = [argument for flag, file in paths.items() for argument in (flag, str(file))]
    subprocess.run([sys.executable, str(HERE / "build_candidate.py"), *arguments], check=True)
    for flag, file in paths.items():
        assert file.read_bytes() == RELEASE_FILES[flag].read_bytes(), file.name


def test_dispatch_placement_requires_the_logistics_parent_and_keeps_production_separate():
    graph = Graph().parse(CORE)
    regression = PROJECT / "regression"
    query = (regression / "queries/q78-plant-dispatch.rq").read_text(encoding="utf-8")
    with (regression / "answers/q78-plant-dispatch.csv").open(newline="", encoding="utf-8") as stream:
        header, *expected = csv.reader(stream)
    result = graph.query(query)
    assert list(map(str, result.vars)) == header
    assert sorted(list(map(str, row)) for row in result) == expected

    dispatch = PROCESS["DSBP-P-000890"]
    evidence = set(graph.objects(dispatch, DCTERMS.source))
    assert URIRef("https://scor.ascm.org/processes/fulfill/F2.10") in evidence
    assert URIRef("https://scor.ascm.org/processes/fulfill/F3.9") in evidence
    assert all((source, RDF.type, DCTERMS.BibliographicResource) in graph for source in evidence)

    graph.set((dispatch, SKOS.broader, PROCESS["DSBP-P-000863"]))
    assert sorted(list(map(str, row)) for row in graph.query(query)) != expected
