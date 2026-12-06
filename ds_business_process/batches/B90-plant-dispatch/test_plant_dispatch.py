"""Verify the working Core outputs and the dispatch process placement."""

import csv
import importlib.util
from pathlib import Path
import subprocess
import sys

import pytest

from rdflib import Graph, Literal, Namespace, URIRef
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
    assert URIRef("https://www.eia.gov/survey/form/eia_819/instructions.pdf") in evidence
    comparisons = set(graph.objects(dispatch, DCTERMS.references))
    assert URIRef("https://scor.ascm.org/processes/fulfill/F2.10") in comparisons
    assert URIRef("https://scor.ascm.org/processes/fulfill/F3.9") in comparisons
    assert comparisons.isdisjoint(evidence)
    assert all((source, RDF.type, DCTERMS.BibliographicResource) in graph for source in evidence | comparisons)
    assert "blendstocks and other intermediates" in str(graph.value(dispatch, SKOS.definition, any=False))
    for notation in ("000106", "000682", "000774", "000797", "000799", "000801", "000860", "000865"):
        scope = str(graph.value(PROCESS[f"DSBP-P-{notation}"], SKOS.scopeNote, any=False))
        assert "Dispatch Products from Production Sites" in scope
    loading_scope = str(graph.value(PROCESS["DSBP-P-000106"], SKOS.scopeNote, any=False))
    exclusions = next(line for line in loading_scope.splitlines() if line.startswith("Out of scope:"))
    assert exclusions.endswith("in-transit tracking (DSBP-P-000107)")
    assert "\nLoad authorization and confirmation establish the loading record." in loading_scope

    dispatch_parent = graph.value(dispatch, SKOS.broader, any=False)
    concept = (dispatch_parent, RDF.type, SKOS.Concept)
    graph.remove(concept)
    assert dispatch not in {row.process for row in graph.query(query)}
    graph.add(concept)
    graph.set((dispatch, SKOS.broader, PROCESS["DSBP-P-000863"]))
    assert sorted(list(map(str, row)) for row in graph.query(query)) != expected


def test_dispatch_builder_rejects_an_existing_process_identifier():
    spec = importlib.util.spec_from_file_location("dispatch_builder", HERE / "build_candidate.py")
    builder = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(builder)
    previous = builder.previous_batch()
    graph = previous.build()[0]
    dispatch = PROCESS["DSBP-P-000890"]
    existing = (dispatch, SKOS.editorialNote, Literal("Identifier already used."))
    graph.add(existing)
    additions = Graph().parse(HERE / "add.ttl", format="turtle")
    assert not (additions & graph)
    with pytest.raises(ValueError, match="expected plant dispatch change"):
        previous.previous_batch().apply_changes(graph, HERE, "plant dispatch")
    assert existing in graph
