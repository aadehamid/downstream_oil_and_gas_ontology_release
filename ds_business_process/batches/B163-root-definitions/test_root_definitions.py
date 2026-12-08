"""Exercise both reviewed root definitions and reproduce the release outputs."""

import csv
from pathlib import Path
import runpy

from rdflib import Graph, Literal
from rdflib.namespace import SKOS

HERE = Path(__file__).resolve().parent
BUILDER = runpy.run_path(str(HERE / "build_candidate.py"))
HISTORY = runpy.run_path(str(HERE.parent / "B161-external-affairs/test_external_affairs.py"))


def test_root_text_changes_leave_the_scheme_and_all_placements_intact():
    predecessor, _, approved, *_ = BUILDER["PREVIOUS"]["build"]()
    graph = Graph() + predecessor
    assert BUILDER["apply"](graph, approved) == approved
    terms = BUILDER["TERMS"]
    expected_removed = set()
    expected_added = set()
    with (HERE / "scope-transitions.csv").open(newline="", encoding="utf-8") as stream:
        for row in csv.DictReader(stream):
            term = terms[row["notation"]]
            predicate = SKOS[row["field"]]
            expected_removed.add((term, predicate, Literal(row["before"], lang="en")))
            expected_added.add((term, predicate, Literal(row["after"], lang="en")))
            expected_added.add((term, SKOS.changeNote, BUILDER["NOTE"]))
    assert set(predecessor - graph) == expected_removed
    assert set(graph - predecessor) == expected_added


def test_chain_reproduces_reviewed_root_outputs(tmp_path):
    HISTORY["check_core_outputs"](
        HERE / "build_candidate.py", HISTORY["CORE_OUTPUTS"], tmp_path,
        expected_commit="64e1249d5b504cf0d9cc9fea675041aaa7c86668",
    )
