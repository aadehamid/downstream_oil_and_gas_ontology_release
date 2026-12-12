"""Check the distinct scopes for supplier, site and contract process safety."""

import hashlib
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


def test_supplier_scope_does_not_require_evidence_transfer(snapshot):
    current = snapshot[0]
    scope = str(current.value(SUPPLIER, SKOS.scopeNote, any=False))
    assert "during supply against applicable requirements" in scope
    assert "Use findings" not in scope
    assert "company-managed terminal and fleet operations" in scope
    assert "DSBP-P-000396" in scope and "DSBP-P-000721" in scope


def test_osha_scope_narrows_the_us_example_and_periodic_evaluation(snapshot):
    current = snapshot[0]
    scope = str(current.value(CONTRACTOR, SKOS.scopeNote, any=False))
    assert "U.S. OSHA" in scope and "29 CFR 1910.119(h)(1)" in scope
    assert "maintenance or repair, turnaround, major renovation, or specialty work" in scope
    assert "on or adjacent to a covered process" in scope
    assert "incidental services that do not influence process safety" in scope
    assert "periodically evaluate how contract employers fulfill their obligations under (h)(3)" in scope
    assert any("29 CFR 1910.119(h)(1)" in text for text in current.objects(SITE, SKOS.scopeNote))


def test_only_three_scope_statements_change(snapshot):
    current = snapshot[0]
    prev = HERE.parent / "B99-service-trial-boundaries" / "build_candidate.py"
    before = runpy.run_path(str(prev))["build"]()[0]
    for delta in (current - before, before - current):
        assert len(delta) == 3
        assert set(delta.subjects()) == {SUPPLIER, SITE, CONTRACTOR}
        assert set(delta.predicates()) == {SKOS.scopeNote}


def test_b100_reproduces_the_recorded_snapshot(tmp_path):
    paths = {flag: tmp_path / file.name for flag, file in SNAPSHOT_FILES.items()}
    args = [arg for flag, path in paths.items() for arg in (flag, str(path))]
    subprocess.run([sys.executable, str(HERE / "build_candidate.py"), *args], check=True)
    # B100 outputs recorded at 5360cbe.
    expected = {
        "core.ttl": "63032e051e5832dc798d21fdf8318d43c94b8609ec0726d3fec5a057aabcb8ee",
        "core-process-map.csv": "4323ecf2c39194921f16d051555cd84f11e81346cfcb1c6cbffbdcd9db07a62d",
        "core-approved.txt": "a33b313ad852c8c6131350c3a32b4877b2dd5f6a691d1187bf43c168637e3c25",
        "core-term-map.csv": "2348870649aea4c4208097ba757bc750d3729e5b7007d3daee6592a4a9aa2a91",
        "core-source-map.csv": "9419f2b14258f38b1115eba52676b2c675487e73b4137f62b848d1506a598fe1",
        "core-fact-map.csv": "525a413be1ee59c1e69c0c6bf5c23ae66ea9eaa6afed090686764ba4d781dbc3",
        "core-removals.txt": "05f7df059e6bee94fd0c9e381dfb60f4ea917d075a216b60bb770c8aa70311f4",
    }
    assert {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in paths.values()} == expected


def test_existing_process_identities_trace_the_correction(snapshot):
    rows = snapshot[1]
    affected = {str(SUPPLIER), str(SITE), str(CONTRACTOR)}
    assert len(rows) == 707
    matching = {row["new_iri"] for row in rows if "DSBP-DEC-0224" in row["note"]}
    assert matching == affected & {row["new_iri"] for row in rows}
    assert {str(SITE)} <= matching
