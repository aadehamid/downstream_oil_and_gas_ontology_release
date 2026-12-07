"""Check that the contributor notes carry no assignments of formal authority."""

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
NUMBERS = {*range(493, 505), *range(512, 522)}
SNAPSHOT_FILES = {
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


@pytest.fixture(scope="module")
def snapshot(builder):
    return builder["build"]()


def test_exactly_the_twenty_two_notes_change(predecessor, snapshot):
    before, after = predecessor[0], snapshot[0]
    for delta in (before - after, after - before):
        assert len(delta) == 22
        assert set(delta.predicates()) == {SKOS.note}
        assert set(delta.subjects()) == {process(number) for number in NUMBERS}


def test_participants_and_control_interfaces_are_distinct(snapshot):
    graph = snapshot[0]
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


def test_b102_reproduces_the_recorded_snapshot(tmp_path, snapshot):
    paths = {flag: tmp_path / file.name for flag, file in SNAPSHOT_FILES.items()}
    args = [arg for flag, path in paths.items() for arg in (flag, str(path))]
    subprocess.run([sys.executable, str(HERE / "build_candidate.py"), *args], check=True)
    # B102 outputs recorded at 63df822.
    expected = {
        "core.ttl": "98693b8f8febee661b39a2d4423106925507986a0cf0247ccf7332b4382e5498",
        "core-process-map.csv": "2bcd9a2c767b0e61eb8a42d2121308fa020246242a2bcc1664e71d9dff470309",
        "core-approved.txt": "a33b313ad852c8c6131350c3a32b4877b2dd5f6a691d1187bf43c168637e3c25",
        "core-term-map.csv": "2348870649aea4c4208097ba757bc750d3729e5b7007d3daee6592a4a9aa2a91",
        "core-source-map.csv": "9419f2b14258f38b1115eba52676b2c675487e73b4137f62b848d1506a598fe1",
        "core-fact-map.csv": "525a413be1ee59c1e69c0c6bf5c23ae66ea9eaa6afed090686764ba4d781dbc3",
        "core-removals.txt": "05f7df059e6bee94fd0c9e381dfb60f4ea917d075a216b60bb770c8aa70311f4",
    }
    assert {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in paths.values()} == expected
    assert len(snapshot[1]) == 707
    assert sum("DSBP-DEC-0226" in row["note"] for row in snapshot[1]) == 22
