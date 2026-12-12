"""Check fixed templates and the read boundary for two composite constituents."""

from copy import deepcopy
from hashlib import sha256
import json

import pytest

from check_composite_schema import constituents, inventory
from confirm_composite_roles import propose, read_schemas, verify
from render_composite_question import RenderError, render
from run_composite_question import ask, main
from test_check_composite_schema import Driver, LOGIN, ReadTransaction
from test_confirm_composite_roles import captured


@pytest.mark.parametrize(("question", "params"), [
    ("q1", {}), ("q4", {"system": "Source 'A'"}),
    ("q6", {"kpi": "Example measure", "sample": 3}), ("q7", {"terms": ["Example class"]}),
])
def test_registered_templates_render_with_exact_paths_and_parameterized_values(captured, question, params):
    schema = read_schemas(captured)
    mapping = propose(schema, "checked")
    verify(mapping, schema, "checked")
    aliases = {role: item["alias"] for role, item in captured["constituents"].items()}
    answer = render(question, mapping, params, aliases)
    assert "{{" not in answer.query and "//#" not in answer.query
    assert "USE graph.byName($reference_graph)" in answer.query
    assert "USE graph.byName($governance_graph)" in answer.query
    assert "(g)-[:`CONTAINS`|`HOSTS`*1..2]->(t:`Table`)" in answer.query
    assert "route[i][1] = type(relationships(heldRoute)[i])" in answer.query
    assert answer.params["system_to_table_paths"] == [mapping["bindings"]["system_to_table"]]
    assert all(value not in answer.query for value in params.values() if isinstance(value, str))
    assert all(answer.params[key] == value for key, value in params.items())


def test_q7_requires_a_complete_reason(captured):
    schema = read_schemas(captured)
    mapping = propose(schema, "checked")
    for role in ("policy.name", "system.classification", "table.classification"):
        mapping["bindings"][role] = None
    verify(mapping, schema, "checked")
    aliases = {role: item["alias"] for role, item in captured["constituents"].items()}
    with pytest.raises(RenderError, match="complete named-policy"):
        render("q7", mapping, {}, aliases)


def test_plan_binds_both_files_and_refuses_invalid_parameters(captured, tmp_path, capsys):
    schema = tmp_path / "schema.json"
    schema.write_text(json.dumps(captured), encoding="utf-8")
    sha = sha256(schema.read_bytes()).hexdigest()
    mapping = tmp_path / "mapping.json"
    mapping.write_text(json.dumps(propose(read_schemas(captured), sha)), encoding="utf-8")
    parameters = tmp_path / "parameters.json"
    parameters.write_text('{"system":"Example source"}', encoding="utf-8")
    args = ["plan", "q4", "--schema", str(schema), "--schema-sha256", sha,
            "--mapping", str(mapping), "--mapping-sha256", sha256(mapping.read_bytes()).hexdigest(),
            "--parameters", str(parameters)]
    assert main(args) == 0
    answer = json.loads(capsys.readouterr().out)
    assert answer["schemaSha256"] == sha and answer["parameters"]["system"] == "Example source"
    parameters.write_text('{"system":false}', encoding="utf-8")
    with pytest.raises(SystemExit):
        main(args)
    assert "Supply a text value for system" in capsys.readouterr().err


@pytest.mark.parametrize("drift", [False, True])
def test_question_runs_only_after_schema_check_in_same_transaction(captured, drift):
    aliases = constituents("operations", "reference", "governance")
    approved = {"composite": "operations", "constituents": inventory(ReadTransaction(), aliases)}
    if drift:
        approved = deepcopy(approved)
        approved["constituents"]["reference"]["databaseId"] = "different-database"
    query = render("q4", propose(read_schemas(captured), "checked"), {"system": "Example"}, aliases)

    class Answer(ReadTransaction):
        def run(self, statement, params=None, **kwargs):
            if statement != query.query:
                return super().run(statement, **kwargs)
            assert not drift and len(self.calls) == 8 and params is query.params
            self.calls.append((statement, params))

            class Result:
                def keys(self):
                    return ["label"]

                def __iter__(self):
                    return iter(())

            return Result()

    class QuestionDriver(Driver):
        def execute_read(self, function):
            assert function.timeout == 120
            self.reads += 1
            return function(self.transaction)

    tx = Answer()
    driver = QuestionDriver(tx)

    def connect(*args, **kwargs):
        return driver

    if drift:
        with pytest.raises(ValueError, match="changed"):
            ask(LOGIN, approved, query, aliases, driver_factory=connect)
        assert len(tx.calls) == 8
    else:
        assert ask(LOGIN, approved, query, aliases, driver_factory=connect) == (["label"], [])
        assert len(tx.calls) == 9
    assert driver.reads == 1 and driver.closed


def test_ask_cli_checks_inputs_before_invoking_driver(captured, tmp_path, monkeypatch, capsys):
    schema = tmp_path / "schema.json"
    mapping = tmp_path / "mapping.json"
    release = tmp_path / "release"
    login = tmp_path / "operator.env"
    release.mkdir()
    schema.write_text(json.dumps(captured), encoding="utf-8")
    schema_sha = sha256(schema.read_bytes()).hexdigest()
    mapping.write_text(json.dumps(propose(read_schemas(captured), schema_sha)), encoding="utf-8")
    mapping_sha = sha256(mapping.read_bytes()).hexdigest()
    login_values = {**LOGIN, "NEO4J_DATABASE": captured["composite"]}
    login.write_text("".join(f"{key}={value}\n" for key, value in login_values.items()), encoding="utf-8")
    calls = []

    def response(login, approved, query, aliases):
        assert login == login_values and approved == captured
        assert query.params["reference_graph"] == aliases["reference"]
        calls.append(query.question)
        return ["count"], [{"count": 2}]

    monkeypatch.setattr("run_composite_question.ask", response)
    args = ["ask", "q1", "--schema", str(schema), "--schema-sha256", schema_sha,
            "--mapping", str(mapping), "--mapping-sha256", mapping_sha,
            "--release-tree", str(release), "--login", str(login)]
    assert main(args) == 0
    answer = json.loads(capsys.readouterr().out)
    assert answer["mappingSha256"] == mapping_sha and answer["rows"] == [{"count": 2}]
    assert "reference_graph" not in answer["parameters"]
    assert main([*args, "--format", "csv"]) == 0
    assert capsys.readouterr().out == "count\n2\n"
    mapping.write_bytes(mapping.read_bytes() + b"\n")
    with pytest.raises(SystemExit):
        main(args)
    assert calls == ["q1", "q1"]


def test_selected_routes_are_kept_as_whole_paths(captured):
    graph = captured["constituents"]["governance"]["schema"]
    graph["relationships"].append(["DataSystem", "PUBLISHES", "Table"])
    schemas = read_schemas(captured)
    mapping = propose(schemas, "checked")
    route = mapping["bindings"]["system_to_table"]
    direct = [["DataSystem", "PUBLISHES", "Table"]]
    mapping["bindings"]["system_to_table"] = [route, direct]
    verify(mapping, schemas, "checked")
    aliases = {role: item["alias"] for role, item in captured["constituents"].items()}
    query = render("q1", mapping, {}, aliases)
    assert query.params["system_to_table_paths"] == [route, direct]
    assert "size(relationships(heldRoute)) = size(route)" in query.query
    assert "route[i][0] IN labels(nodes(heldRoute)[i])" in query.query
    assert "route[i][2] IN labels(nodes(heldRoute)[i + 1])" in query.query
