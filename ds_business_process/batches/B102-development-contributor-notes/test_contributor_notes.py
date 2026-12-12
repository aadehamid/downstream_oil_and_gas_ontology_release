"""Check that the contributor notes carry no assignments of formal authority."""

import hashlib
import re
from pathlib import Path
import runpy
import subprocess
import sys

import pytest
from rdflib import Graph, Literal, Namespace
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
        value = graph.value(process(number), SKOS.note, any=False)
        assert value.language == "en"
        match = re.fullmatch(
            r"Cross-functional domain detail: Participating functions include (.+) as applicable\."
            r"(?: Control or interface input can come from (.+)\.)?"
            r" Names participating functional domains only; formal RACI assignments, company posts, "
            r"and decision authority belong to the Organization module or the company layer\.",
            str(value),
        )
        assert match is not None, number
        participants = [name.strip().casefold() for name in match[1].split(", ")]
        interfaces = [name.strip().casefold() for name in match[2].split(", ")] if match[2] else []
        assert len(participants) >= 2 and len(participants + interfaces) == len(set(participants + interfaces))
        forbidden = r"\b(?:approv\w*|owns?|decides?|decisions?|determines?|responsible|accountable|consulted|informed|authority)\b"
        assert not any(re.search(forbidden, name) for name in participants + interfaces)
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


@pytest.mark.parametrize("defect", ["missing approval", "extra note", "wrong domain"])
def test_bad_predecessor_facts_fail_before_the_graph_changes(predecessor, builder, defect):
    original, rows, approved, *_ = predecessor
    graph = Graph()
    graph += original
    node = process(493)
    domain = builder["DS"].businessDomain
    if defect == "missing approval":
        approved = approved - {"DSBP-P-000493"}
        reason = "missing from the Core approved list"
    elif defect == "extra note":
        graph.add((node, SKOS.note, Literal("Another note", lang="en")))
        reason = "Unexpected predecessor note or domain"
    else:
        graph.remove((node, domain, None))
        reason = "Unexpected predecessor note or domain"
    before = set(graph)
    with pytest.raises(ValueError, match=reason):
        builder["apply"](graph, rows, approved)
    assert set(graph) == before


@pytest.mark.parametrize("invalid", ["Marketing | marketing", "Marketing | determines budget"])
def test_invalid_participants_are_rejected(builder, tmp_path, monkeypatch, invalid):
    table = (HERE / "contributors.csv").read_text(encoding="utf-8")
    first = "DSBP-P-000493,Product and Service Development | Commercial & Marketing,"
    assert first in table
    (tmp_path / "contributors.csv").write_text(table.replace(first, f"DSBP-P-000493,{invalid},"))
    notes = builder["contributor_notes"]
    monkeypatch.setitem(notes.__globals__, "HERE", tmp_path)
    with pytest.raises(ValueError, match="Invalid scope of named functions"):
        notes()


def test_only_the_named_predecessor_notes_change(predecessor, snapshot):
    assert predecessor[2:] == snapshot[2:]
    prior = {row["baseline_iri"]: row for row in predecessor[1]}
    current = {row["baseline_iri"]: row for row in snapshot[1]}
    assert prior.keys() == current.keys()
    moved = {str(process(number)) for number in NUMBERS}
    for ident, before in prior.items():
        after = current[ident]
        if before["new_iri"] in moved:
            assert {key for key in before if before[key] != after[key]} == {"note"}
            assert after["note"].startswith(before["note"] + "; ")
            assert "(DSBP-DEC-0226)" in after["note"]
        else:
            assert before == after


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
