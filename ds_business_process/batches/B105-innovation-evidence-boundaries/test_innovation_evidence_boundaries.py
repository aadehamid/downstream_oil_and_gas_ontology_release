"""Exercise the evidence, classification and migration boundaries."""

import csv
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
def predecessor():
    path = HERE.parent / "B104-supplier-safety-scope-consolidation/build_candidate.py"
    return runpy.run_path(str(path))["build"]()


def test_operator_evidence_states_the_precise_limits():
    graph = Graph().parse(RELEASE_FILES["--out"])
    needs = str(graph.value(NEEDS, SKOS.editorialNote, any=False))
    for fragment in ("heavy-oil upgrading", "catalysts", "one operator", "customer, consumer and channel"):
        assert fragment in needs
    plans = str(graph.value(PLANS, SKOS.editorialNote, any=False))
    for fragment in ("preliminary roadmaps", "refinery decarbonization", "investment authorization",
                     "resources, dependencies, sequencing and collaboration"):
        assert fragment in plans


def test_partner_note_leaves_classification_open():
    graph = Graph().parse(RELEASE_FILES["--out"])
    assert not list(graph.objects(PARTNERS, DS.businessDomain))
    assert not list(graph.objects(PARTNERS, DS.responsibleDomain))
    note = str(graph.value(PARTNERS, SKOS.note, any=False))
    for fragment in ("external research partners", "Legal and procurement support", "classification remains open"):
        assert fragment in note


def test_only_authorized_evidence_and_classification_properties_change(predecessor):
    before = predecessor[0]
    current = Graph().parse(RELEASE_FILES["--out"])
    removed, added = before - current, current - before
    assert set(added.subjects()) == set(removed.subjects()) == {NEEDS, PLANS, PARTNERS}
    assert len(removed) == 5 and len(added) == 4
    assert set(removed.predicates()) == {SKOS.note, SKOS.editorialNote, DS.businessDomain, DS.responsibleDomain}
    assert set(added.predicates()) == {SKOS.note, SKOS.editorialNote, SKOS.changeNote}
    with RELEASE_FILES["--map-out"].open(newline="", encoding="utf-8") as stream:
        rows = {row["baseline_iri"]: row for row in csv.DictReader(stream)}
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


def test_core_and_migration_outputs_reproduce(tmp_path):
    paths = {flag: tmp_path / original.name for flag, original in RELEASE_FILES.items()}
    args = [arg for flag, path in paths.items() for arg in (flag, str(path))]
    subprocess.run([sys.executable, str(HERE / "build_candidate.py"), *args], check=True)
    for flag, path in paths.items():
        assert path.read_bytes() == RELEASE_FILES[flag].read_bytes(), path.name
