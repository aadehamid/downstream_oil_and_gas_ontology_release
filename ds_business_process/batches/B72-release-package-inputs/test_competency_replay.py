"""Check that every query and expected answer are represented in the release replay."""

import json

import pytest
from rdflib import Graph, Literal, URIRef
from rdflib.namespace import RDF, SKOS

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


def test_question_displays_named_graph_labels_unbound_values_and_full_count(tmp_path, capsys):
    first = URIRef("https://example.org/a")
    second = URIRef("https://example.org/b")
    party = Graph().add((first, SKOS.prefLabel, Literal("First party")))
    party.add((second, SKOS.prefLabel, Literal("Second party")))
    graph = replay.scoped_graph({"modules": [], "named_modules": ["party"]}, {"party": party})
    query = tmp_path / "inspect.rq"
    query.write_text(
        "# Which parties have labels?\n"
        f"SELECT ?party ?missing WHERE {{ GRAPH <{replay.build_index.MODULE_NAMESPACE}party> "
        "{ ?party <http://www.w3.org/2004/02/skos/core#prefLabel> ?label } } ORDER BY ?party\n"
    )
    replay.show_question(graph, query, limit=1)
    assert capsys.readouterr().out.splitlines() == [
        "Which parties have labels?", "2 row(s)", "  party | missing", "  First party | -",
    ]
