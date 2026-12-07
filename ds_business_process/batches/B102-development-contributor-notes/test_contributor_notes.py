"""Check that the contributor notes carry no assignments of formal authority."""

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
NUMBERS = {*range(493, 505), *range(512, 522)}
RELEASE_FILES = {
    "--out": PROJECT / "ontology/core/core.ttl",
    "--map-out": PROJECT / "migration/core-process-map.csv",
    "--approved-out": PROJECT / "migration/core-approved.txt",
    "--term-map-out": PROJECT / "migration/core-term-map.csv",
    "--source-map-out": PROJECT / "migration/core-source-map.csv",
    "--fact-map-out": PROJECT / "migration/core-fact-map.csv",
    "--removals-out": PROJECT / "migration/core-removals.txt",
}


def process(number):
    return PROCESS[f"DSBP-P-{number:06}"]


@pytest.fixture(scope="module")
def builder():
    return runpy.run_path(str(HERE / "build_candidate.py"))


@pytest.fixture(scope="module")
def predecessor():
    path = HERE.parent / "B101-innovation-planning-evidence/build_candidate.py"
    return runpy.run_path(str(path))["build"]()


def test_exactly_the_twenty_two_notes_change(predecessor):
    before = predecessor[0]
    after = Graph().parse(RELEASE_FILES["--out"])
    for delta in (before - after, after - before):
        assert len(delta) == 22
        assert set(delta.predicates()) == {SKOS.note}
        assert set(delta.subjects()) == {process(number) for number in NUMBERS}


def test_participants_and_control_interfaces_are_distinct():
    graph = Graph().parse(RELEASE_FILES["--out"])
    for number in NUMBERS:
        note = str(graph.value(process(number), SKOS.note, any=False))
        participants = note.split("Participating functions include ", 1)[1].split(".", 1)[0]
        assert len(set(participants.split(", "))) >= 2
        main = note.split("Names participating functional domains only;", 1)[0]
        forbidden = ("approve", "approval", "owns", "decides", "determine", "responsible", "accountable",
                     "consulted", "informed", "authority")
        assert not any(word in main.lower() for word in forbidden)
    development = str(graph.value(process(503), SKOS.note))
    assert "Engineering and Operations" in development.split("Control or interface input", 1)[0]
    assert "Regulatory" in development.split("Control or interface input", 1)[1]
    portfolio = str(graph.value(process(514), SKOS.note))
    assert "Commercial & Marketing" in portfolio.split("Control or interface input", 1)[0]
    assert "Finance" in portfolio.split("Control or interface input", 1)[1]


@pytest.mark.parametrize("defect", ["missing", "duplicate", "already recorded"])
def test_bad_trace_fails_before_the_graph_changes(predecessor, builder, defect):
    original, rows, approved, *_ = predecessor
    graph = Graph()
    graph += original
    traces = [dict(row) for row in rows]
    selected = next(row for row in traces if row["new_iri"] == str(process(493)))
    if defect == "missing":
        traces.remove(selected)
    elif defect == "duplicate":
        traces.append(selected.copy())
    else:
        selected["note"] += " (DSBP-DEC-0226)"
    before = set(graph)
    with pytest.raises(ValueError, match="Unexpected contributor trace"):
        builder["apply"](graph, traces, approved)
    assert set(graph) == before


def test_current_core_and_migration_reproduce(tmp_path):
    paths = {flag: tmp_path / original.name for flag, original in RELEASE_FILES.items()}
    args = [arg for flag, path in paths.items() for arg in (flag, str(path))]
    subprocess.run([sys.executable, str(HERE / "build_candidate.py"), *args], check=True)
    for flag, path in paths.items():
        assert path.read_bytes() == RELEASE_FILES[flag].read_bytes(), path.name
    with paths["--map-out"].open(newline="", encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    assert len(rows) == 707
    assert sum("DSBP-DEC-0226" in row["note"] for row in rows) == 22
