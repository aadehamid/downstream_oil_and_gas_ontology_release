"""Verify the definition-only change and the fact record's SHACL contract."""

from pathlib import Path
import runpy
from types import SimpleNamespace

import pytest
from pyshacl import validate
from rdflib import Graph, Literal, Namespace
from rdflib.namespace import SKOS

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
HISTORY = runpy.run_path(
    str(HERE.parent / "B260-forecourt-market-sensing/test_forecourt_market_sensing.py")
)
B261_FILES = HISTORY["B260_FILES"]
B261_REVISION = "bf109f492547dc660b9438568e74c166b94bced6"
AT_REVISION = HISTORY["AT_REVISION"]
BUILD = runpy.run_path(str(HERE / "build_candidate.py"))
TERMS = BUILD["TERMS"]
SH = Namespace("http://www.w3.org/ns/shacl#")
FACT = TERMS["fact/DSBP-F-000001"]


def test_build_reproduces_the_canonical_fact_snapshot(tmp_path):
    outputs = {flag: tmp_path / path.name for flag, path in B261_FILES.items()}
    arguments = {flag.removeprefix("--").replace("-", "_"): path for flag, path in outputs.items()}
    BUILD["WRITER"]["write_outputs"](BUILD["build"](), SimpleNamespace(**arguments), canonical_end=True)
    for flag, path in outputs.items():
        assert path.read_bytes() == AT_REVISION(B261_REVISION, B261_FILES[flag]), path.name


def test_only_reviewed_definitions_and_change_notes_differ():
    path = PROJECT / "ontology/core/core.ttl"
    original = HISTORY["replay_snapshot"](HISTORY["B260_REVISION"], path)
    previous = Graph().parse(data=original, format="turtle")
    current = Graph().parse(data=AT_REVISION(B261_REVISION, path), format="turtle")
    removed, added = set(), set()
    for row in BUILD["definitions"]():
        term = TERMS[row["term"]]
        removed.add((term, SKOS.definition, Literal(row["old_definition"], lang="en")))
        added.add((term, SKOS.definition, Literal(row["new_definition"], lang="en")))
        added.add((term, SKOS.changeNote, BUILD["CHANGE"]))
    assert set(previous - current) == removed
    assert set(current - previous) == added


@pytest.fixture(scope="module")
def packaged_core():
    stage = runpy.run_path(str(HERE.parent / "B70-core-release-shapes/stage_core.py"))["prepare_core"]
    return stage(Graph().parse(PROJECT / "ontology/core/core.ttl"))


@pytest.mark.parametrize("change", [
    "none", "subject missing", "object missing", "predicate outside vocabulary",
    "direct triple missing", "two flags", "flag is a string",
])
def test_canonical_fact_cardinality_and_direct_triple(packaged_core, change):
    graph = Graph()
    graph += packaged_core
    shapes = Graph().parse(PROJECT / "ontology/core/core-shapes.ttl")
    subject, predicate, obj = [graph.value(FACT, p, any=False) for p in
                               (TERMS.factSubject, TERMS.factPredicate, TERMS.factObject)]
    assert (subject, predicate, obj) in graph
    flag = TERMS.linksToAncestor
    graph.remove((FACT, flag, None))
    expected_path = None
    if change == "subject missing":
        expected_path = TERMS.factSubject
        graph.remove((FACT, expected_path, subject))
    elif change == "object missing":
        expected_path = TERMS.factObject
        graph.remove((FACT, expected_path, obj))
    elif change == "predicate outside vocabulary":
        expected_path = TERMS.factPredicate
        graph.set((FACT, expected_path, SKOS.related))
    elif change == "direct triple missing":
        graph.remove((subject, predicate, obj))
    elif change == "two flags":
        expected_path = flag
        graph.add((FACT, flag, Literal(True)))
        graph.add((FACT, flag, Literal(False)))
    elif change == "flag is a string":
        expected_path = flag
        graph.add((FACT, flag, Literal("true")))

    conforms, report, message = validate(graph, shacl_graph=shapes, focus_nodes=[str(FACT)])
    assert conforms is (change == "none"), message
    if expected_path:
        assert expected_path in set(report.objects(None, SH.resultPath)), message
    if change == "direct triple missing":
        assert "describes a direct triple that the graph holds" in message
