"""Verify the dispatch snapshot and the dispatch process placement."""

import csv
import hashlib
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

SNAPSHOT_FILES = {
    "--out": CORE,
    "--map-out": MIGRATION / "core-process-map.csv",
    "--approved-out": MIGRATION / "core-approved.txt",
    "--term-map-out": MIGRATION / "core-term-map.csv",
    "--source-map-out": MIGRATION / "core-source-map.csv",
    "--fact-map-out": MIGRATION / "core-fact-map.csv",
    "--removals-out": MIGRATION / "core-removals.txt",
}


def test_dispatch_builder_reproduces_the_dispatch_snapshot(tmp_path):
    paths = {flag: tmp_path / file.name for flag, file in SNAPSHOT_FILES.items()}
    arguments = [argument for flag, file in paths.items() for argument in (flag, str(file))]
    subprocess.run([sys.executable, str(HERE / "build_candidate.py"), *arguments], check=True)
    # These are the B90 outputs recorded in ce7e9c7, before later Core edits.
    expected = {
        "core.ttl": "91db4bacf757285c77165a3ac493f9aeced3545566ac9aea5f1e8a001aca2cab",
        "core-process-map.csv": "799a5aa2c0fb7109fe67925064c42637247e9dd0a886b58128b2f41db8259287",
        "core-approved.txt": "c3ead587e2f1a90af0d823d4130626b168fe0f390365df06c2d20c1d8913b5ef",
        "core-term-map.csv": "2348870649aea4c4208097ba757bc750d3729e5b7007d3daee6592a4a9aa2a91",
        "core-source-map.csv": "9419f2b14258f38b1115eba52676b2c675487e73b4137f62b848d1506a598fe1",
        "core-fact-map.csv": "525a413be1ee59c1e69c0c6bf5c23ae66ea9eaa6afed090686764ba4d781dbc3",
        "core-removals.txt": "05f7df059e6bee94fd0c9e381dfb60f4ea917d075a216b60bb770c8aa70311f4",
    }
    assert {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in paths.values()} == expected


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
    reporting = str(graph.value(PROCESS["DSBP-P-000774"], SKOS.scopeNote, any=False))
    assert "a transfer to an onsite petrochemical unit as a shipment even if it stays inside the dispatch boundary" in reporting
    for notation in ("000106", "000682", "000797", "000799", "000801", "000860", "000865"):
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
