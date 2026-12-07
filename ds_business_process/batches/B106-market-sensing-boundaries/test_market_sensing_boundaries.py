"""Verify the operator evidence and the limits it leaves open."""

import csv
from hashlib import sha256
from pathlib import Path
import runpy
import subprocess
import sys

import pytest

from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import DCTERMS, RDF, SKOS, XSD

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
PROCESS = URIRef("https://w3id.org/ds-bp/ontology/process/DSBP-P-000495")
DS = Namespace("https://w3id.org/ds-bp/ontology/")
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


def test_market_sensing_reports_operator_practice_and_open_questions(snapshot):
    graph = snapshot[0]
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
            assert (source, RDF.type, DCTERMS.BibliographicResource) in graph
            for field, predicate in predicates.items():
                if not row[field]:
                    assert not list(graph.objects(source, predicate))
                    continue
                if field in {"issued", "access_date"}:
                    value = Literal(row[field], datatype=XSD.date)
                else:
                    value = Literal(row[field], lang="en")
                assert list(graph.objects(source, predicate)) == [value]


def test_only_the_market_sensing_editorial_note_changes(snapshot):
    preceding = HERE.parent / "B105-innovation-evidence-boundaries/build_candidate.py"
    before, before_rows, *_ = runpy.run_path(str(preceding))["build"]()
    current = snapshot[0]
    for diff in (before - current, current - before):
        assert len(diff) == 1
        assert set(diff.subject_predicates()) == {(PROCESS, SKOS.editorialNote)}
    current_rows = snapshot[1]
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


@pytest.mark.parametrize("defect", ("missing trace", "duplicate trace", "missing approval", "replayed decision"))
def test_invalid_preceding_trace_fails_before_graph_changes(monkeypatch, defect):
    builder = runpy.run_path(str(HERE / "build_candidate.py"))
    prior_folder = HERE.parent / "B105-innovation-evidence-boundaries"
    before = runpy.run_path(str(prior_folder / "build_candidate.py"))["build"]()
    graph, rows, approvals, *_ = before
    trace, = [row for row in rows if row["new_iri"] == str(PROCESS)]
    if defect == "missing trace":
        rows.remove(trace)
    elif defect == "duplicate trace":
        rows.append(trace.copy())
    elif defect == "missing approval":
        approvals.remove("DSBP-P-000495")
    else:
        trace["note"] += " DSBP-DEC-0230"
    original = set(graph)
    monkeypatch.setattr(runpy, "run_path", lambda path: {"build": lambda: before})
    with pytest.raises(ValueError, match="Expected one approved preceding Market Sensing trace"):
        builder["build"]()
    assert set(graph) == original


def test_core_and_migration_outputs_reproduce(tmp_path):
    paths = {flag: tmp_path / original.name for flag, original in SNAPSHOT_FILES.items()}
    args = [arg for flag, path in paths.items() for arg in (flag, str(path))]
    subprocess.run([sys.executable, str(HERE / "build_candidate.py"), *args], check=True)
    # B106 outputs recorded at fb8e5fd.
    expected = {
        "core.ttl": "edf26691eb09deead9723a49795c4c85128c834f309810bf17adaa1699ce44a3",
        "core-process-map.csv": "39f65192383b5bb7c265615f1aa695a7f32ca9f96effd3bc631c85919761e03a",
        "core-approved.txt": "e7ebc2fb15b5c1c8109185c3c8a24df9021d4ac9996250f55af02439932860c7",
        "core-term-map.csv": "2348870649aea4c4208097ba757bc750d3729e5b7007d3daee6592a4a9aa2a91",
        "core-source-map.csv": "9419f2b14258f38b1115eba52676b2c675487e73b4137f62b848d1506a598fe1",
        "core-fact-map.csv": "525a413be1ee59c1e69c0c6bf5c23ae66ea9eaa6afed090686764ba4d781dbc3",
        "core-removals.txt": "05f7df059e6bee94fd0c9e381dfb60f4ea917d075a216b60bb770c8aa70311f4",
    }
    assert {path.name: sha256(path.read_bytes()).hexdigest() for path in paths.values()} == expected
