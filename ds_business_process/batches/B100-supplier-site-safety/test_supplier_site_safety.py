"""Check the distinct scopes for supplier, site and contract process safety."""

import csv
from pathlib import Path
import runpy
import subprocess
import sys

import pytest
from rdflib import Graph, Namespace
from rdflib.namespace import SKOS

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
PROCESS = Namespace("https://w3id.org/ds-bp/ontology/process/")
SUPPLIER = PROCESS["DSBP-P-000823"]
SITE = PROCESS["DSBP-P-000396"]
CONTRACTOR = PROCESS["DSBP-P-000721"]
RELEASE_FILES = {
    "--out": PROJECT / "ontology/core/core.ttl",
    "--map-out": PROJECT / "migration/core-process-map.csv",
    "--approved-out": PROJECT / "migration/core-approved.txt",
    "--term-map-out": PROJECT / "migration/core-term-map.csv",
    "--source-map-out": PROJECT / "migration/core-source-map.csv",
    "--fact-map-out": PROJECT / "migration/core-fact-map.csv",
    "--removals-out": PROJECT / "migration/core-removals.txt",
}


@pytest.fixture(scope="module")
def current():
    return Graph().parse(RELEASE_FILES["--out"])


def test_supplier_scope_does_not_require_evidence_transfer(current):
    scope = str(current.value(SUPPLIER, SKOS.scopeNote, any=False))
    assert "during supply against applicable requirements" in scope
    assert "Use findings" not in scope
    assert "company-managed terminal and fleet operations" in scope
    assert "DSBP-P-000396" in scope and "DSBP-P-000721" in scope


def test_osha_scope_narrows_the_us_example_and_periodic_evaluation(current):
    scope = str(current.value(CONTRACTOR, SKOS.scopeNote, any=False))
    assert "U.S. OSHA" in scope and "29 CFR 1910.119(h)(1)" in scope
    assert "maintenance or repair, turnaround, major renovation, or specialty work" in scope
    assert "on or adjacent to a covered process" in scope
    assert "incidental services that do not influence process safety" in scope
    assert "periodically evaluate how contract employers fulfill their obligations under (h)(3)" in scope
    assert any("29 CFR 1910.119(h)(1)" in text for text in current.objects(SITE, SKOS.scopeNote))


def test_only_three_scope_statements_change(current):
    prev = HERE.parent / "B99-service-trial-boundaries" / "build_candidate.py"
    before = runpy.run_path(str(prev))["build"]()[0]
    for delta in (current - before, before - current):
        assert len(delta) == 3
        assert set(delta.subjects()) == {SUPPLIER, SITE, CONTRACTOR}
        assert set(delta.predicates()) == {SKOS.scopeNote}


def test_current_outputs_reproduce(tmp_path):
    paths = {flag: tmp_path / source.name for flag, source in RELEASE_FILES.items()}
    args = [arg for flag, path in paths.items() for arg in (flag, str(path))]
    subprocess.run([sys.executable, str(HERE / "build_candidate.py"), *args], check=True)
    assert {flag: path.read_bytes() for flag, path in paths.items()} == {
        flag: path.read_bytes() for flag, path in RELEASE_FILES.items()
    }


def test_existing_process_identities_trace_the_correction():
    with RELEASE_FILES["--map-out"].open(newline="", encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    affected = {str(SUPPLIER), str(SITE), str(CONTRACTOR)}
    assert len(rows) == 707
    matching = {row["new_iri"] for row in rows if "DSBP-DEC-0224" in row["note"]}
    assert matching == affected & {row["new_iri"] for row in rows}
    assert {str(SITE)} <= matching
