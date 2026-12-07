"""Check the contractual, site and covered-process safety boundaries."""

from hashlib import sha256
from pathlib import Path
import runpy
import subprocess
import sys

import pytest
from rdflib import Namespace
from rdflib.namespace import SKOS

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
P = Namespace("https://w3id.org/ds-bp/ontology/process/")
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


def test_site_safety_points_to_selection_and_covered_work(snapshot):
    graph = snapshot[0]
    scope = str(graph.value(P["DSBP-P-000396"], SKOS.scopeNote, any=False))
    for phrase in (
        "DSBP-P-000678",
        "DSBP-P-000721",
        "DSBP-P-000823",
        "separately assigned emergency response roles",
        "site work, induction and work control",
    ):
        assert phrase in scope


def test_covered_employer_duties_keep_their_legal_limits(snapshot):
    graph = snapshot[0]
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


def test_procurement_scope_preserves_covered_process_evaluation(snapshot):
    graph = snapshot[0]
    scope = str(graph.value(P["DSBP-P-000823"], SKOS.scopeNote, any=False))
    for phrase in (
        "during supply against applicable requirements",
        "DSBP-P-000396",
        "DSBP-P-000721",
        "at selection",
        "during covered work",
    ):
        assert phrase in scope


def test_boundary_edits_change_only_three_scope_notes_and_one_trace(snapshot):
    predecessor = HERE.parent / "B106-market-sensing-boundaries/build_candidate.py"
    before, before_rows, *_ = runpy.run_path(str(predecessor))["build"]()
    current = snapshot[0]
    subjects = {P["DSBP-P-000396"], P["DSBP-P-000721"], P["DSBP-P-000823"]}
    for diff in (before - current, current - before):
        assert len(diff) == 3
        assert set(diff.subject_predicates()) == {(subject, SKOS.scopeNote) for subject in subjects}
    current_rows = snapshot[1]
    expected = [row.copy() for row in before_rows]
    site, = [row for row in expected if row["new_iri"] == str(P["DSBP-P-000396"])]
    site["note"] += "; clarified the site, Procurement and covered contractor interfaces (DSBP-DEC-0231)"
    assert current_rows == expected


def test_core_and_migration_outputs_reproduce(tmp_path):
    paths = {flag: tmp_path / original.name for flag, original in SNAPSHOT_FILES.items()}
    args = [arg for flag, path in paths.items() for arg in (flag, str(path))]
    subprocess.run([sys.executable, str(HERE / "build_candidate.py"), *args], check=True)
    # B107 outputs recorded at 79fddbc.
    expected = {
        "core.ttl": "b6ac5106ee7613ea6c23e4e81729f7b1e3402617e5efef2b9ac575113ae753e0",
        "core-process-map.csv": "1b35847e8b96536cc76377c7aa37b54398f4ed79a27a74d3a8eceef47aa283bb",
        "core-approved.txt": "e7ebc2fb15b5c1c8109185c3c8a24df9021d4ac9996250f55af02439932860c7",
        "core-term-map.csv": "2348870649aea4c4208097ba757bc750d3729e5b7007d3daee6592a4a9aa2a91",
        "core-source-map.csv": "9419f2b14258f38b1115eba52676b2c675487e73b4137f62b848d1506a598fe1",
        "core-fact-map.csv": "525a413be1ee59c1e69c0c6bf5c23ae66ea9eaa6afed090686764ba4d781dbc3",
        "core-removals.txt": "05f7df059e6bee94fd0c9e381dfb60f4ea917d075a216b60bb770c8aa70311f4",
    }
    assert {path.name: sha256(path.read_bytes()).hexdigest() for path in paths.values()} == expected
