"""Verify the scope and primary-source limits agreed in DSBP-DEC-0222."""

import hashlib
from pathlib import Path
import runpy
import subprocess
import sys

import pytest
from rdflib import Graph, Literal, Namespace
from rdflib.namespace import DCTERMS, SKOS

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
DS = Namespace("https://w3id.org/ds-bp/ontology/")
PROCESS = DS["process/DSBP-P-000503"]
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


def test_scope_keeps_optional_trials_distinct_from_approval_and_service_operations(snapshot):
    current = snapshot[0]
    definition = str(current.value(PROCESS, SKOS.definition, any=False))
    assert "optional prototypes or pilot trials" in definition
    assert "from gate entry to development completion" in definition
    assert current.value(PROCESS, DS.primaryPurpose, any=False) == Literal(
        "Each product or service developed to spec, tested, and ready for its gates.", lang="en"
    )
    scope = str(current.value(PROCESS, SKOS.scopeNote, any=False))
    assert "developed product or service under specification control" in scope
    assert "under 40 CFR Part 79 precedes introduction into US commerce" in scope
    assert "customer field-trial collaboration coordinated through DSBP-P-000519" in scope
    assert "applicable safety, privacy, security, contractual, consent, and operating-owner controls" in scope
    for number in (455, 456, 458, 459, 502, 504, 522, 549, 574, 608, 610, 659, 662, 667, 670, 714):
        assert f"DSBP-P-{number:06}" in scope
    assert "optional prototypes or pilot trials" in scope


def test_editorial_note_retains_each_limit_and_the_prior_label_is_in_the_trace(snapshot):
    current = snapshot[0]
    editorial = str(current.value(PROCESS, SKOS.editorialNote, any=False))
    for limit in ("wider deployment remained prospective", "no results by feature or customer",
                  "employee-only", "no results for public customers or fuel purchases", "optional"):
        assert limit in editorial
    traces = [row for row in snapshot[1] if row["new_iri"] == str(PROCESS)]
    assert len(traces) == 1 and traces[0]["status"] == "modified"
    assert "prior label Conduct Product Development" in traces[0]["note"]
    assert "prototype and pilot evidence (DSBP-DEC-0222)" in traces[0]["note"]


def test_only_the_authorized_annotations_change_and_previous_source_links_hold(snapshot):
    current = snapshot[0]
    previous_path = HERE.parent / "B98-development-contributors/build_candidate.py"
    previous = runpy.run_path(str(previous_path))["build"]()[0]
    added = current - previous
    removed = previous - current
    replaced = {SKOS.definition, SKOS.scopeNote, SKOS.editorialNote, DS.primaryPurpose}
    assert set(removed.predicates()) == replaced and len(removed) == 4
    assert set(added.predicates()) == replaced | {SKOS.changeNote} and len(added) == 5
    assert set(added.subjects()) == set(removed.subjects()) == {PROCESS}
    assert set(current.objects(PROCESS, DCTERMS.source)) == set(previous.objects(PROCESS, DCTERMS.source))


def test_b99_reproduces_the_recorded_snapshot(tmp_path):
    paths = {flag: tmp_path / file.name for flag, file in SNAPSHOT_FILES.items()}
    args = [arg for flag, path in paths.items() for arg in (flag, str(path))]
    subprocess.run([sys.executable, str(HERE / "build_candidate.py"), *args], check=True)
    # B99 outputs recorded at ac48be8.
    expected = {
        "core.ttl": "efe240548c94f5342cb2661e3500c249542b0792767755c1ed2f2a000a58ab21",
        "core-process-map.csv": "76163fe52c20ebe70a0da00a4dc421d88ab26e47098909bfe5f40551573007e5",
        "core-approved.txt": "a33b313ad852c8c6131350c3a32b4877b2dd5f6a691d1187bf43c168637e3c25",
        "core-term-map.csv": "2348870649aea4c4208097ba757bc750d3729e5b7007d3daee6592a4a9aa2a91",
        "core-source-map.csv": "9419f2b14258f38b1115eba52676b2c675487e73b4137f62b848d1506a598fe1",
        "core-fact-map.csv": "525a413be1ee59c1e69c0c6bf5c23ae66ea9eaa6afed090686764ba4d781dbc3",
        "core-removals.txt": "05f7df059e6bee94fd0c9e381dfb60f4ea917d075a216b60bb770c8aa70311f4",
    }
    assert {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in paths.values()} == expected


def test_conflicting_predecessor_fails_before_mutation():
    graph = Graph().parse(HERE / "remove.ttl")
    graph.add((PROCESS, DS.primaryPurpose, Literal("Different purpose", lang="en")))
    previous = set(graph)
    with pytest.raises(ValueError, match="Unexpected preceding service development statement"):
        runpy.run_path(str(HERE / "build_candidate.py"))["apply"](graph)
    assert set(graph) == previous
