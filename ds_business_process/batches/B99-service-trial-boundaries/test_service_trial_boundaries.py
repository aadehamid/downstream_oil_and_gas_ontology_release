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


@pytest.fixture(scope="module")
def prior():
    path = HERE.parent / "B98-development-contributors/build_candidate.py"
    return runpy.run_path(str(path))["build"]()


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
    assert "not a required development method for every service change" in scope
    assert "no organizational ownership or reporting-line rule" in scope
    note = Literal("B99 clarifies the service trial scope approved in DSBP-DEC-0222.", lang="en")
    assert (PROCESS, SKOS.changeNote, note) in current


def test_only_the_prior_label_predicate_uses_the_old_label(snapshot):
    graph = snapshot[0]
    old = "Conduct Product Development"
    occurrences = {(subject, predicate) for subject, predicate, obj in graph
                   if isinstance(obj, Literal) and old in str(obj)}
    assert occurrences == {(PROCESS, DS.priorPreferredLabel)}
    assert not list(graph.objects(PROCESS, SKOS.altLabel))


def test_editorial_note_retains_each_limit_and_the_prior_label_is_in_the_trace(snapshot):
    current = snapshot[0]
    editorial = str(current.value(PROCESS, SKOS.editorialNote, any=False))
    for limit in ("wider deployment remained prospective", "no results by feature or customer",
                  "employee-only", "no results for public customers or fuel purchases", "optional",
                  "leave trial methods and organizational placement to the operator"):
        assert limit in editorial
    traces = [row for row in snapshot[1] if row["new_iri"] == str(PROCESS)]
    assert len(traces) == 1 and traces[0]["status"] == "modified"
    assert "prior label Conduct Product Development" in traces[0]["note"]
    assert "prototype and pilot evidence (DSBP-DEC-0222)" in traces[0]["note"]
    assert "; named participating functions (DSBP-DEC-0223)" in traces[0]["note"]


def test_only_the_authorized_annotations_change_and_previous_source_links_hold(snapshot, prior):
    current, previous = snapshot[0], prior[0]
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


def test_only_one_predecessor_trace_changes(snapshot, prior):
    assert snapshot[2:] == prior[2:]
    old = {row["baseline_iri"]: row for row in prior[1]}
    current = {row["baseline_iri"]: row for row in snapshot[1]}
    assert len(current) == 707 and current.keys() == old.keys()
    changed = [row for row in current if current[row] != old[row]]
    assert len(changed) == 1 and current[changed[0]]["new_iri"] == str(PROCESS)
    assert {key for key in current[changed[0]] if current[changed[0]][key] != old[changed[0]][key]} == {"note"}


@pytest.mark.parametrize("defect", ["conflicting", "missing", "already present"])
def test_bad_predecessor_fails_before_mutation(defect):
    graph = Graph().parse(HERE / "remove.ttl")
    message = "Unexpected preceding service development statement"
    if defect == "missing":
        graph.remove((PROCESS, DS.primaryPurpose, None))
    elif defect == "conflicting":
        graph.add((PROCESS, DS.primaryPurpose, Literal("Different purpose", lang="en")))
    else:
        graph.add((PROCESS, SKOS.changeNote, Literal(
            "B99 clarifies the service trial scope approved in DSBP-DEC-0222.", lang="en")))
        message = "The service trial correction is already present"
    before = set(graph)
    with pytest.raises(ValueError, match=message):
        runpy.run_path(str(HERE / "build_candidate.py"))["apply"](graph)
    assert set(graph) == before


def test_duplicate_service_trace_fails_before_mutation(prior, monkeypatch):
    load = runpy.run_path
    graph = Graph()
    graph += prior[0]
    rows = [dict(row) for row in prior[1]]
    rows.append(next(row.copy() for row in rows if row["new_iri"] == str(PROCESS)))
    before = set(graph)

    def load_with_bad_trace(path):
        if Path(path).parent.name == "B98-development-contributors":
            return {"build": lambda: (graph, rows, *prior[2:])}
        return load(path)

    monkeypatch.setattr(runpy, "run_path", load_with_bad_trace)
    with pytest.raises(ValueError, match="Unexpected preceding service development trace"):
        load(str(HERE / "build_candidate.py"))["build"]()
    assert set(graph) == before
