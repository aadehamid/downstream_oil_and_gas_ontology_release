"""Verify the operator evidence and the limits it leaves open."""

import csv
from pathlib import Path
import runpy
import subprocess
import sys

import pytest

from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import DCTERMS, SKOS

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
PROCESS = URIRef("https://w3id.org/ds-bp/ontology/process/DSBP-P-000495")
DS = Namespace("https://w3id.org/ds-bp/ontology/")
RELEASE_FILES = {
    "--out": PROJECT / "ontology/core/core.ttl",
    "--map-out": PROJECT / "migration/core-process-map.csv",
    "--approved-out": PROJECT / "migration/core-approved.txt",
    "--term-map-out": PROJECT / "migration/core-term-map.csv",
    "--source-map-out": PROJECT / "migration/core-source-map.csv",
    "--fact-map-out": PROJECT / "migration/core-fact-map.csv",
    "--removals-out": PROJECT / "migration/core-removals.txt",
}


def test_market_sensing_reports_operator_practice_and_open_questions():
    graph = Graph().parse(PROJECT / "ontology/core/core.ttl")
    note = str(graph.value(PROCESS, SKOS.editorialNote, any=False))
    for phrase in (
        "adoption, potential and business applicability",
        "actively seeks common industry trends",
        "related lubrication requirements",
        "Each source describes one operator",
        "regulatory, fuel-retail, fuel-chemistry and competitive signals",
        "a common review cadence, hypothesis validation and organizational responsibility",
    ):
        assert phrase in note


def test_source_metadata_matches_registered_publications():
    graph = Graph().parse(PROJECT / "ontology/core/core.ttl")
    approved = (PROJECT / "migration/core-approved.txt").read_text().splitlines()
    sources = HERE.parent / "B103-market-sensing-evidence/sources.csv"
    predicates = {
        "title": DCTERMS.title,
        "publisher": DCTERMS.publisher,
        "version": DCTERMS.hasVersion,
        "issued": DCTERMS.issued,
        "access_date": DS.accessDate,
    }
    with sources.open(newline="", encoding="utf-8") as stream:
        for row in csv.DictReader(stream):
            source = URIRef(row["url"])
            assert row["url"] in approved
            assert (PROCESS, DCTERMS.source, source) in graph
            for field, predicate in predicates.items():
                assert [str(value) for value in graph.objects(source, predicate)] == (
                    [row[field]] if row[field] else []
                )


def test_only_the_market_sensing_editorial_note_changes():
    preceding = HERE.parent / "B105-innovation-evidence-boundaries/build_candidate.py"
    before, before_rows, *_ = runpy.run_path(str(preceding))["build"]()
    current = Graph().parse(PROJECT / "ontology/core/core.ttl")
    for diff in (before - current, current - before):
        assert len(diff) == 1
        assert set(diff.subject_predicates()) == {(PROCESS, SKOS.editorialNote)}
    with (PROJECT / "migration/core-process-map.csv").open(newline="", encoding="utf-8") as stream:
        current_rows = list(csv.DictReader(stream))
    expected = [row.copy() for row in before_rows]
    match, = [row for row in expected if row["new_iri"] == str(PROCESS)]
    match["note"] += "; clarified Market Sensing evidence limits (DSBP-DEC-0230)"
    assert current_rows == expected


def test_rejects_conflicting_editorial_note_before_mutation():
    apply = runpy.run_path(str(HERE / "build_candidate.py"))["apply"]
    graph = Graph().parse(HERE / "remove.ttl")
    graph.add((PROCESS, SKOS.editorialNote, Literal("Conflicting note", lang="en")))
    before = set(graph)
    with pytest.raises(ValueError, match="Expected one preceding Market Sensing editorial note"):
        apply(graph)
    assert set(graph) == before


def test_core_and_migration_outputs_reproduce(tmp_path):
    paths = {flag: tmp_path / original.name for flag, original in RELEASE_FILES.items()}
    args = [arg for flag, path in paths.items() for arg in (flag, str(path))]
    subprocess.run([sys.executable, str(HERE / "build_candidate.py"), *args], check=True)
    for flag, path in paths.items():
        assert path.read_bytes() == RELEASE_FILES[flag].read_bytes(), path.name
