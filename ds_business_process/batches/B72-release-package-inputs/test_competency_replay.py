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


def test_zero_result_query_checks_the_exact_control_and_the_clean_case(tmp_path):
    question = "q14b-processes-are-not-measures"
    actual_case = json.loads((replay.REGRESSION / "cases.json").read_bytes())["kpi"]
    case = {"modules": ["core", "kpi"], "queries": [question],
            "empty_result_controls": actual_case["empty_result_controls"]}
    modules = {"core": Graph(), "kpi": Graph()}

    for folder, suffix in (("queries", ".rq"), ("answers", ".csv"), ("control-answers", ".csv")):
        (tmp_path / folder).mkdir()
        relative = f"{folder}/{question}{suffix}"
        (tmp_path / relative).write_bytes((replay.REGRESSION / relative).read_bytes())
    assert replay.case_findings(case, modules, tmp_path) == []

    focus = URIRef("https://example.org/dsbp/regression/unexpected-published-overlap")
    modules["core"].add((focus, SKOS.inScheme, URIRef(replay.build_index.MODULE_NAMESPACE + "core")))
    modules["kpi"].add((focus, RDF.type, URIRef("https://w3id.org/ds-bp/ontology/MeasureDefinition")))
    assert any("not expected" in problem for problem in replay.case_findings(case, modules, tmp_path))
    modules["core"].remove((focus, None, None))
    modules["kpi"].remove((focus, None, None))

    # An overlap with the control's own IRI gives the control its exact expected
    # answer. The clean run must still fail.
    fixture = replay.PROJECT / case["empty_result_controls"][question]
    modules["core"].parse(fixture)
    findings = replay.case_findings(case, modules, tmp_path)
    assert len(findings) == 1 and findings[0].startswith("V9:")
    assert "returns 1 rows, not the 0" in findings[0]
    modules["core"] = Graph()

    release_answer = tmp_path / "answers" / f"{question}.csv"
    release_answer.write_text("process\nhttps://example.org/overlap\n")
    assert any("header-only release answer" in problem for problem in replay.case_findings(case, modules, tmp_path))
    release_answer.write_text("process\n")

    path = tmp_path / "queries" / f"{question}.rq"
    path.write_text("SELECT ?process WHERE { VALUES ?process {} }")
    assert any(problem.startswith(f"Control for {question}:")
               for problem in replay.case_findings(case, modules, tmp_path))

    path = tmp_path / "control-answers" / f"{question}.csv"
    path.write_text("process\n")
    assert any("nonempty control answer" in problem for problem in replay.case_findings(case, modules, tmp_path))
    path.unlink()
    with pytest.raises(ValueError, match=f"missing control answers: {question}"):
        replay.validate_query_coverage({"kpi": case}, tmp_path)


def test_market_recipe_replay_refuses_a_graph_with_a_missing_benchmark():
    cases = json.loads((replay.REGRESSION / "cases.json").read_bytes())
    recipe = cases["market-recipes"]
    module = replay.PROJECT / "ontology/market-data"
    data = Graph().parse(module / "market-data.ttl")
    shapes = Graph().parse(module / "market-data-shapes.ttl")
    assert replay.case_findings(recipe, {"market-data": data}, replay.REGRESSION,
                                shapes={"market-data": shapes}) == []

    benchmark = URIRef("https://w3id.org/ds-bp/ontology/benchmark")
    leg = next(data.subjects(benchmark, None))
    data.remove((leg, benchmark, None))
    with pytest.raises(ValueError, match="market-data: competency graph violates the packaged shapes"):
        replay.case_findings(recipe, {"market-data": data}, replay.REGRESSION,
                             shapes={"market-data": shapes})


@pytest.mark.parametrize("case_name", ["party", "nomination-receipt"])
def test_party_replay_rejects_a_fixture_that_adds_to_a_governed_hierarchy(case_name, tmp_path, monkeypatch):
    cases = json.loads((replay.REGRESSION / "cases.json").read_bytes())
    case = cases[case_name]
    ontology = replay.PROJECT / "ontology"
    modules = {name: Graph().parse(ontology / name / f"{name}.ttl") for name in case["modules"]}
    shapes = {"party": Graph().parse(ontology / "party/party-shapes.ttl")}
    assert replay.case_findings(case, modules, replay.REGRESSION, shapes=shapes) == []

    fixture = Graph().parse(replay.PROJECT / case["fixtures"][0])
    local_kind = URIRef(case["local_fixture_namespace"] + "unapproved-role")
    governed = URIRef("https://w3id.org/ds-bp/ontology/party-role/carrier")
    fixture.add((local_kind, SKOS.broadMatch, governed))
    fixture.serialize(tmp_path / "fixture.ttl", format="turtle")
    monkeypatch.setattr(replay, "PROJECT", tmp_path)
    altered = {**case, "fixtures": ["fixture.ttl"]}
    with pytest.raises(ValueError, match="fixture.ttl: Fixture changes a governed concept scheme"):
        replay.case_findings(altered, modules, replay.REGRESSION, shapes=shapes)


def test_every_registered_query_has_an_accurate_display_heading():
    cases = json.loads((replay.REGRESSION / "cases.json").read_bytes())
    headings = {
        name: replay.query_description((replay.REGRESSION / "queries" / f"{name}.rq").read_text())
        for case in cases.values() for name in case["queries"]
    }
    assert all(headings.values()), [name for name, heading in headings.items() if not heading]
    assert "does each match?" in headings["q60a-role-types"]
    assert "explicit topConceptOf" in headings["q02a-no-parent"]
    assert all("must be none" not in headings[name]
               for name in ("q03b-assignments-resolve", "q04b-raci-has-accountable"))


@pytest.mark.parametrize("arguments, diagnostic", [
    (["--question", "", "--limit", "5"], "--question needs a nonempty query name"),
    (["--question", "q01a-children", "--limit", "-1"], "--limit needs --question and a non-negative integer"),
])
def test_inspection_argument_errors_precede_package_access(arguments, diagnostic, monkeypatch, capsys):
    monkeypatch.setattr(replay.sys, "argv", ["replay_questions.py", *arguments])
    with pytest.raises(SystemExit) as failure:
        replay.main()
    assert failure.value.code == 2
    assert diagnostic in capsys.readouterr().err


def test_operator_errors_name_invalid_input(tmp_path):
    query = tmp_path / "invalid.rq"
    query.write_text("SELECT ?s WHERE {")
    with pytest.raises(ValueError, match=r"invalid\.rq: ParseException"):
        replay.show_question(Graph(), query, 1)
    with pytest.raises(ValueError, match="row limit must be non-negative"):
        replay.show_question(Graph(), query, -1)
    with pytest.raises(ValueError, match="row limit must be non-negative"):
        replay.run(None, None, question="q01a-children", limit=-1)
    graph = tmp_path / "invalid.ttl"
    graph.write_text("@prefix broken .")
    with pytest.raises(ValueError, match=r"invalid\.ttl: invalid Turtle"):
        replay.read_turtle(graph)


@pytest.mark.parametrize(("entry", "message"), [
    ({"fixtures": "fixture.ttl"}, "fixtures must be a list"),
    ({"fixtures": ["missing.ttl"]}, "Expected a project fixture file"),
    ({"fixtures": ["../outside.ttl"]}, "Expected a project fixture file"),
    ({"empty_result_controls": ["one"]}, "must map queries to fixture paths"),
    ({"empty_result_controls": {"another": "fixture.ttl"}}, "invalid empty-result control for another"),
    ({"empty_result_controls": {"one": 42}}, "Expected a project-relative fixture file"),
    ({"empty_result_controls": {"one": " "}}, "Expected a project-relative fixture file"),
    ({"empty_result_controls": {"one": "../outside.ttl"}}, "Expected a project fixture file"),
])
def test_registry_rejects_invalid_fixture_declarations(entry, message, tmp_path, monkeypatch):
    project = tmp_path / "project"
    project.mkdir()
    (tmp_path / "outside.ttl").touch()
    monkeypatch.setattr(replay, "PROJECT", project)
    case = {"queries": ["one"], **entry}
    with pytest.raises(ValueError, match=message):
        replay.validate_query_coverage({"case": case}, project)
