"""Verify the scope and primary-source limits agreed in DSBP-DEC-0222."""

import csv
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


def test_scope_keeps_optional_trials_distinct_from_approval_and_service_operations(current):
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


def test_editorial_note_retains_each_limit_and_the_prior_label_is_in_the_trace(current):
    editorial = str(current.value(PROCESS, SKOS.editorialNote, any=False))
    for limit in ("wider deployment remained prospective", "no results by feature or customer",
                  "employee-only", "no results for public customers or fuel purchases", "optional"):
        assert limit in editorial
    with RELEASE_FILES["--map-out"].open(newline="", encoding="utf-8") as stream:
        traces = [row for row in csv.DictReader(stream) if row["new_iri"] == str(PROCESS)]
    assert len(traces) == 1 and traces[0]["status"] == "modified"
    assert "prior label Conduct Product Development" in traces[0]["note"]
    assert "prototype and pilot evidence (DSBP-DEC-0222)" in traces[0]["note"]


def test_only_the_authorized_annotations_change_and_previous_source_links_hold(current):
    previous_path = HERE.parent / "B98-development-contributors/build_candidate.py"
    previous = runpy.run_path(str(previous_path))["build"]()[0]
    added = current - previous
    removed = previous - current
    replaced = {SKOS.definition, SKOS.scopeNote, SKOS.editorialNote, DS.primaryPurpose}
    assert set(removed.predicates()) == replaced and len(removed) == 4
    assert set(added.predicates()) == replaced | {SKOS.changeNote} and len(added) == 5
    assert set(added.subjects()) == set(removed.subjects()) == {PROCESS}
    assert set(current.objects(PROCESS, DCTERMS.source)) == set(previous.objects(PROCESS, DCTERMS.source))


def test_current_outputs_reproduce(tmp_path):
    paths = {flag: tmp_path / source.name for flag, source in RELEASE_FILES.items()}
    args = [arg for flag, path in paths.items() for arg in (flag, str(path))]
    subprocess.run([sys.executable, str(HERE / "build_candidate.py"), *args], check=True)
    assert {flag: path.read_bytes() for flag, path in paths.items()} == {
        flag: path.read_bytes() for flag, path in RELEASE_FILES.items()
    }


def test_conflicting_predecessor_fails_before_mutation():
    graph = Graph().parse(HERE / "remove.ttl")
    graph.add((PROCESS, DS.primaryPurpose, Literal("Different purpose", lang="en")))
    previous = set(graph)
    with pytest.raises(ValueError, match="Unexpected preceding service development statement"):
        runpy.run_path(str(HERE / "build_candidate.py"))["apply"](graph)
    assert set(graph) == previous
