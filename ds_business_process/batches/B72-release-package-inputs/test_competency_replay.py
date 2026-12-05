"""Check that every query and expected answer are represented in the release replay."""

import json

import pytest
from rdflib import Graph, URIRef
from rdflib.namespace import RDF

import replay_questions as replay


def test_registry_covers_every_current_query_exactly_once():
    cases = json.loads((replay.REGRESSION / "cases.json").read_bytes())
    replay.validate_query_coverage(cases, replay.REGRESSION)


def test_registry_refuses_duplicate_queries_and_missing_answers(tmp_path):
    for name in ("queries", "answers"):
        (tmp_path / name).mkdir()
    for name in ("one", "two"):
        (tmp_path / "queries" / f"{name}.rq").touch()
    (tmp_path / "answers/one.csv").touch()
    cases = {"first": {"queries": ["one"]}, "second": {"queries": ["one"]}}
    with pytest.raises(ValueError) as failure:
        replay.validate_query_coverage(cases, tmp_path)
    assert str(failure.value).splitlines() == [
        "unassigned queries: two", "duplicate assignments: one", "missing answers: two",
    ]


def test_named_module_is_visible_only_in_its_named_graph():
    role = URIRef("https://example.org/example-party")
    facts = (role, RDF.type, URIRef("https://example.org/ExampleParty"))
    case = {"modules": [], "named_modules": ["party"]}
    graph = replay.scoped_graph(case, {"party": Graph().add(facts)})
    assert facts not in graph.default_graph
    assert facts in graph.graph(URIRef(replay.build_index.MODULE_NAMESPACE + "party"))
