"""Verify the exact scope changes and the boundary of the contributor notes."""

import hashlib
from pathlib import Path
import runpy
import subprocess
import sys

import pytest
from rdflib import Graph, Literal, Namespace
from rdflib.namespace import SKOS

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
DS = Namespace("https://w3id.org/ds-bp/ontology/")
PROCESS = Namespace(DS["process/"])
DECISION = "DSBP-DEC-0223"
SNAPSHOT_FILES = {
    "--out": PROJECT / "ontology/core/core.ttl",
    "--map-out": PROJECT / "migration/core-process-map.csv",
    "--approved-out": PROJECT / "migration/core-approved.txt",
    "--term-map-out": PROJECT / "migration/core-term-map.csv",
    "--source-map-out": PROJECT / "migration/core-source-map.csv",
    "--fact-map-out": PROJECT / "migration/core-fact-map.csv",
    "--removals-out": PROJECT / "migration/core-removals.txt",
}
SCOPE_CORRECTIONS = {
    399: (" Retail promotions may run in an app and at company-operated stores.", ""),
    516: ("(per the L4 transition statement)", "(per the transition statement on Lifecycle Management, DSBP-P-000512)"),
    517: ("integrated at this L4", "integrated in this parent process"),
}
NOTE_IDS = (*range(493, 505), *range(512, 522))


def process(number):
    return PROCESS[f"DSBP-P-{number:06}"]


@pytest.fixture(scope="module")
def predecessor():
    return runpy.run_path(str(HERE.parent / "B97-service-development-pilots/build_candidate.py"))["build"]()


@pytest.fixture(scope="module")
def snapshot():
    return runpy.run_path(str(HERE / "build_candidate.py"))["build"]()


def test_b98_reproduces_the_recorded_snapshot(tmp_path):
    paths = {flag: tmp_path / file.name for flag, file in SNAPSHOT_FILES.items()}
    arguments = [arg for flag, path in paths.items() for arg in (flag, str(path))]
    subprocess.run([sys.executable, str(HERE / "build_candidate.py"), *arguments], check=True)
    # B98 outputs recorded at 1910217.
    expected = {
        "core.ttl": "285d66378b7a46a9d7841ffb2a6434c320948316012d4a5d9494a2211baeaa1f",
        "core-process-map.csv": "1699c49c36c5cbdc3a40b49051c9c1653046b193aa340fb3054b2ca81039e3c8",
        "core-approved.txt": "a33b313ad852c8c6131350c3a32b4877b2dd5f6a691d1187bf43c168637e3c25",
        "core-term-map.csv": "2348870649aea4c4208097ba757bc750d3729e5b7007d3daee6592a4a9aa2a91",
        "core-source-map.csv": "9419f2b14258f38b1115eba52676b2c675487e73b4137f62b848d1506a598fe1",
        "core-fact-map.csv": "525a413be1ee59c1e69c0c6bf5c23ae66ea9eaa6afed090686764ba4d781dbc3",
        "core-removals.txt": "05f7df059e6bee94fd0c9e381dfb60f4ea917d075a216b60bb770c8aa70311f4",
    }
    assert {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in paths.values()} == expected


def test_only_the_authorized_literals_change(predecessor, snapshot):
    before = predecessor[0]
    after = snapshot[0]
    added = after - before
    removed = before - after
    assert set(added.predicates()) == {SKOS.scopeNote, SKOS.note}
    assert len(added) == 25 and len(removed) == 3
    for number, (old, new) in SCOPE_CORRECTIONS.items():
        subject = process(number)
        original = before.value(subject, SKOS.scopeNote, any=False)
        expected = Literal(str(original).replace(old, new), lang="en")
        assert (subject, SKOS.scopeNote, original) in removed
        assert after.value(subject, SKOS.scopeNote, any=False) == expected
    assert set(added.subjects(SKOS.note)) == {process(number) for number in NOTE_IDS}
    for subject, note in added.subject_objects(SKOS.note):
        assert before.value(subject, DS.businessDomain, any=False) == DS["business-domain/cross-functional"]
        assert note.language == "en"
        assert note.startswith("Cross-functional domain detail: ")
        assert note.endswith(
            "Names participating functional domains only; formal RACI assignments, company posts, "
            "and decision authority belong to the Organization module or the company layer."
        )
    assert "blending" in str(after.value(process(518), SKOS.note))
    assert "technical service" in str(after.value(process(519), SKOS.note))
    assert "Procurement" in str(after.value(process(520), SKOS.note))
    assert "Commercial & Marketing" in str(after.value(process(521), SKOS.note))


def test_trace_amends_only_changed_predecessor_rows(predecessor, snapshot):
    trace_before = {row["baseline_iri"]: row for row in predecessor[1]}
    trace_after = {row["baseline_iri"]: row for row in snapshot[1]}
    assert len(trace_after) == 707 and set(trace_after) == set(trace_before)
    scopes = {str(process(number)) for number in SCOPE_CORRECTIONS}
    changed = scopes | {str(process(number)) for number in NOTE_IDS}
    for old_iri, row in trace_after.items():
        if row["new_iri"] in changed:
            original = trace_before[old_iri]
            assert DECISION in row["note"] and row["new_iri"] == original["new_iri"]
            assert row["note"].startswith(original["note"] + "; ")
            expected_status = "modified" if row["new_iri"] in scopes else original["status"]
            assert row["status"] == expected_status
        else:
            assert row == trace_before[old_iri]


def test_rejects_an_existing_note_without_changing_scope(predecessor):
    graph = Graph()
    graph += predecessor[0]
    graph.add((process(493), SKOS.note, Literal("Unexpected preceding note", lang="en")))
    before = set(graph)
    with pytest.raises(ValueError, match="Unexpected preceding contributor note"):
        runpy.run_path(str(HERE / "build_candidate.py"))["apply"](graph)
    assert set(graph) == before
