"""Exercise the evidence, classification and migration boundaries."""

from hashlib import sha256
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
P = Namespace(DS["process/"])
NEEDS, PLANS, PARTNERS = (P[f"DSBP-P-{number:06}"] for number in (494, 496, 520))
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
def predecessor():
    path = HERE.parent / "B104-supplier-safety-scope-consolidation/build_candidate.py"
    return runpy.run_path(str(path))["build"]()


@pytest.fixture(scope="module")
def snapshot():
    return runpy.run_path(str(HERE / "build_candidate.py"))["build"]()


def test_operator_evidence_states_the_precise_limits(snapshot):
    graph = snapshot[0]
    needs = str(graph.value(NEEDS, SKOS.editorialNote, any=False))
    for fragment in ("heavy-oil upgrading", "catalysts", "one operator", "customer, consumer and channel"):
        assert fragment in needs
    plans = str(graph.value(PLANS, SKOS.editorialNote, any=False))
    for fragment in ("preliminary roadmaps", "refinery decarbonization", "investment authorization",
                     "resources, dependencies, sequencing and collaboration"):
        assert fragment in plans


def test_partner_note_leaves_classification_open(snapshot):
    graph = snapshot[0]
    assert not list(graph.objects(PARTNERS, DS.businessDomain))
    assert not list(graph.objects(PARTNERS, DS.responsibleDomain))
    note = str(graph.value(PARTNERS, SKOS.note, any=False))
    for fragment in ("external research partners", "Legal and procurement support", "classification remains open"):
        assert fragment in note


def test_only_authorized_evidence_and_classification_properties_change(predecessor, snapshot):
    before = predecessor[0]
    current = snapshot[0]
    removed, added = before - current, current - before
    assert set(added.subjects()) == set(removed.subjects()) == {NEEDS, PLANS, PARTNERS}
    assert len(removed) == 5 and len(added) == 4
    assert set(removed.predicates()) == {SKOS.note, SKOS.editorialNote, DS.businessDomain, DS.responsibleDomain}
    assert set(added.predicates()) == {SKOS.note, SKOS.editorialNote, SKOS.changeNote}
    rows = {row["baseline_iri"]: row for row in snapshot[1]}
    assert len(rows) == len(predecessor[1]) == 707
    changed = {str(NEEDS), str(PLANS), str(PARTNERS)}
    for before_row in predecessor[1]:
        after = rows[before_row["baseline_iri"]]
        if before_row["new_iri"] in changed:
            assert after["new_iri"] == before_row["new_iri"]
            assert "DSBP-DEC-0229" in after["note"]
        else:
            assert after == before_row


def test_conflicting_predecessor_fails_before_mutation():
    apply = runpy.run_path(str(HERE / "build_candidate.py"))["apply"]
    graph = Graph().parse(HERE / "remove.ttl")
    graph.add((NEEDS, SKOS.editorialNote, Literal("Unexpected note", lang="en")))
    original = set(graph)
    with pytest.raises(ValueError, match="Unexpected preceding innovation evidence"):
        apply(graph)
    assert set(graph) == original


def test_b105_core_and_migration_snapshot_reproduces(tmp_path):
    paths = {flag: tmp_path / original.name for flag, original in SNAPSHOT_FILES.items()}
    args = [arg for flag, path in paths.items() for arg in (flag, str(path))]
    subprocess.run([sys.executable, str(HERE / "build_candidate.py"), *args], check=True)
    # B105 outputs recorded at 1e4785a.
    expected = {
        "core.ttl": "b1f0259fa67cf0078bc7f5cbb3502a5d04d8824c126931ced2e7b7f3dde56889",
        "core-process-map.csv": "ad7f8d806a3383c395db1cb4699db058881b10fd71f68ed602f8817ea63ad82c",
        "core-approved.txt": "e7ebc2fb15b5c1c8109185c3c8a24df9021d4ac9996250f55af02439932860c7",
        "core-term-map.csv": "2348870649aea4c4208097ba757bc750d3729e5b7007d3daee6592a4a9aa2a91",
        "core-source-map.csv": "9419f2b14258f38b1115eba52676b2c675487e73b4137f62b848d1506a598fe1",
        "core-fact-map.csv": "525a413be1ee59c1e69c0c6bf5c23ae66ea9eaa6afed090686764ba4d781dbc3",
        "core-removals.txt": "05f7df059e6bee94fd0c9e381dfb60f4ea917d075a216b60bb770c8aa70311f4",
    }
    assert {path.name: sha256(path.read_bytes()).hexdigest() for path in paths.values()} == expected
