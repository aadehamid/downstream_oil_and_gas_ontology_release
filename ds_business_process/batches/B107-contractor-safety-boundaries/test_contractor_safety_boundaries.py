"""Check the contractual, site and covered-process safety boundaries."""

import csv
from pathlib import Path
import runpy
import subprocess
import sys

from rdflib import Graph, Namespace
from rdflib.namespace import SKOS

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
P = Namespace("https://w3id.org/ds-bp/ontology/process/")
RELEASE_FILES = {
    "--out": PROJECT / "ontology/core/core.ttl",
    "--map-out": PROJECT / "migration/core-process-map.csv",
    "--approved-out": PROJECT / "migration/core-approved.txt",
    "--term-map-out": PROJECT / "migration/core-term-map.csv",
    "--source-map-out": PROJECT / "migration/core-source-map.csv",
    "--fact-map-out": PROJECT / "migration/core-fact-map.csv",
    "--removals-out": PROJECT / "migration/core-removals.txt",
}


def test_site_safety_points_to_selection_and_covered_work():
    graph = Graph().parse(PROJECT / "ontology/core/core.ttl")
    scope = str(graph.value(P["DSBP-P-000396"], SKOS.scopeNote, any=False))
    for phrase in (
        "DSBP-P-000678",
        "DSBP-P-000721",
        "DSBP-P-000823",
        "separately assigned emergency response roles",
        "site work, induction and work control",
    ):
        assert phrase in scope


def test_covered_employer_duties_keep_their_legal_limits():
    graph = Graph().parse(PROJECT / "ontology/core/core.ttl")
    scope = str(graph.value(P["DSBP-P-000721"], SKOS.scopeNote, any=False))
    for phrase in (
        "(h)(2)(i)",
        "(h)(2)(ii)",
        "(h)(2)(iii)",
        "(h)(2)(iv)",
        "(h)(2)(v)",
        "(h)(2)(vi)",
        "entrance, presence and exit of contract employers and contract employees",
        "contract employee injury and illness log",
        "DSBP-P-000729",
        "Other jurisdictions",
    ):
        assert phrase in scope
    assert "contract employer ensures its employees are trained" in scope


def test_procurement_scope_preserves_covered_process_evaluation():
    graph = Graph().parse(PROJECT / "ontology/core/core.ttl")
    scope = str(graph.value(P["DSBP-P-000823"], SKOS.scopeNote, any=False))
    for phrase in (
        "during supply against applicable requirements",
        "DSBP-P-000396",
        "DSBP-P-000721",
        "at selection",
        "during covered work",
    ):
        assert phrase in scope


def test_boundary_edits_change_only_three_scope_notes_and_one_trace():
    predecessor = HERE.parent / "B106-market-sensing-boundaries/build_candidate.py"
    before, before_rows, *_ = runpy.run_path(str(predecessor))["build"]()
    current = Graph().parse(RELEASE_FILES["--out"])
    subjects = {P["DSBP-P-000396"], P["DSBP-P-000721"], P["DSBP-P-000823"]}
    for diff in (before - current, current - before):
        assert len(diff) == 3
        assert set(diff.subject_predicates()) == {(subject, SKOS.scopeNote) for subject in subjects}
    with RELEASE_FILES["--map-out"].open(newline="", encoding="utf-8") as stream:
        current_rows = list(csv.DictReader(stream))
    expected = [row.copy() for row in before_rows]
    site, = [row for row in expected if row["new_iri"] == str(P["DSBP-P-000396"])]
    site["note"] += "; clarified the site, Procurement and covered contractor interfaces (DSBP-DEC-0231)"
    assert current_rows == expected


def test_core_and_migration_outputs_reproduce(tmp_path):
    paths = {flag: tmp_path / original.name for flag, original in RELEASE_FILES.items()}
    args = [arg for flag, path in paths.items() for arg in (flag, str(path))]
    subprocess.run([sys.executable, str(HERE / "build_candidate.py"), *args], check=True)
    for flag, path in paths.items():
        assert path.read_bytes() == RELEASE_FILES[flag].read_bytes(), path.name
