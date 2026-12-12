"""Refuse unverified targets and bind operator actions to one checked reference graph."""

from contextlib import contextmanager
import json
from pathlib import Path
import sys

import pytest

import operate_neo4j_models as operator
from test_project_logical_model import package, rdfstore, reviewed_model, source


PLAN = {"source_commit": "reference", "model_dataset_sha256": "current",
        "nodes": [{"labels": ["LogicalModel", "Model"], "props": {"uri": "urn:model"}}], "edges": []}
REFERENCE = {"sourceCommit": "reference", "loadReportSha256": "verified-report",
             "expectedGraphHash": "verified-reference-hash", "planned": True}
ARGS = tuple(map(Path, ("bundle", "index", "projection", "load-report")))
MODEL = {"model_dataset": Path("model.nq"), "model_sha256": "current"}


@pytest.fixture
def verified(monkeypatch, tmp_path):
    @contextmanager
    def selection(*args, preview):
        assert args == ARGS
        yield tmp_path, b"manifest", b"load report", REFERENCE["sourceCommit"], "_", {}

    monkeypatch.setattr(operator, "verified_selection", selection)
    monkeypatch.setattr(operator, "observe", lambda *a, **kw: REFERENCE)

    def model(*args, preview):
        return dict(PLAN, model_dataset_sha256=args[3])
    monkeypatch.setattr(operator, "plan", model)
    report = tmp_path / "checked.json"
    report.write_text(json.dumps(dict(REFERENCE, planned=False, databaseId="checked-id", matches=True,
                                      actualGraphHash=REFERENCE["expectedGraphHash"], nodes=5, relationships=2)))
    return report


def test_plan_computes_both_overlay_expectations_without_a_login(verified, monkeypatch):
    monkeypatch.setattr(operator, "apply", lambda *a: pytest.fail("Connected to Neo4j"))
    result = operator.run(*ARGS, action="replace", **MODEL, previous_dataset=Path("prior.nq"),
                          previous_sha256="previous", preview=True)
    assert result["planned"]
    assert result["selection"]["marker"]["model_dataset_sha256"] == "current"
    assert result["previous"]["marker"]["model_dataset_sha256"] == "previous"


@pytest.mark.parametrize("mode", [
    {"action": "replace"},
    {"action": "reset", "previous_dataset": Path("previous.nq"), "previous_sha256": "previous"},
    {"action": "reset", "login_path": Path("private.env")},
    {"action": "load", "login_path": Path("private.env"), "check_report": Path("check.json"), "preview": True},
])
def test_invalid_operation_does_not_read_package_inputs(monkeypatch, mode):
    monkeypatch.setattr(operator, "verified_selection", lambda *a, **kw: pytest.fail("Read release"))
    with pytest.raises(ValueError):
        operator.run(*ARGS, **MODEL, **mode)


def test_live_request_binds_identity_and_reference_hash_to_receipt(verified, monkeypatch):
    monkeypatch.setattr(operator, "read_login", lambda *a: {"private": "fixture-only"})

    def apply(scratch, inputs):
        assert inputs["database_id"] == "checked-id"
        assert inputs["reference_hash"] == "verified-reference-hash"
        assert inputs["selection"] == PLAN
        assert inputs["action"] == "load"
        assert inputs["previous"] is None
        assert inputs["login"] == {"private": "fixture-only"}
        return {"state": "current", "changed": True}

    monkeypatch.setattr(operator, "apply", apply)
    result = operator.run(*ARGS, **MODEL, action="load", login_path=Path("private.env"), check_report=verified)
    assert result["result"] == {"state": "current", "changed": True}
    assert not result["planned"]
    assert "fixture-only" not in json.dumps(result)


def test_failing_or_unrelated_reference_receipt_is_refused_before_reading_login(verified, monkeypatch):
    check = json.loads(verified.read_text())
    verified.write_text(json.dumps(dict(check, loadReportSha256="an older report")))
    monkeypatch.setattr(operator, "read_login", lambda *a: pytest.fail("Read credentials"))
    with pytest.raises(ValueError, match="successful read-only reference check"):
        operator.run(*ARGS, **MODEL, action="reset", login_path=Path("private.env"), check_report=verified)


@pytest.mark.parametrize(("code", "output", "expected"), [
    (1, '{"refused":"Scope differs."}', "Scope differs"),
    (0, '{"state":"current","changed":true}', "Run a fresh read-only check"),
    (2, "not JSON", "Run a fresh read-only check"),
])
def test_worker_refusal_or_ambiguous_result_never_reports_success(monkeypatch, tmp_path, code, output, expected):
    from types import SimpleNamespace

    monkeypatch.setattr(operator.subprocess, "run", lambda *a, **kw: SimpleNamespace(returncode=code, stdout=output))
    exception = operator.RefusedOperation if code == 1 else operator.UnconfirmedOperation
    with pytest.raises(exception, match=expected):
        operator.apply(tmp_path, {"action": "load", "selection": PLAN})


@pytest.mark.parametrize("technical", [False, True])
def test_isolated_worker_routes_the_overlay_and_refuses_a_wrong_database(package, reviewed_model, tmp_path, technical):
    selected = TECHNICAL_PLAN if technical else operator.plan(*package, *reviewed_model, preview=True)
    scratch = tmp_path / "projection-worker"
    scripts = scratch / "skills/ontology-to-lpg/scripts"
    scripts.mkdir(parents=True)
    (scripts / "load_verify.py").write_text(
        'def hash_graph(tx):\n'
        '    return "verified-reference-hash", 1, 1, 0\n'
    )
    (scripts / "neo4j.py").write_text(
        'from contextlib import nullcontext\n'
        'from types import SimpleNamespace\n'
        'def unit_of_work(*, timeout):\n'
        '    assert timeout == 120\n'
        '    return lambda callback: callback\n'
        'class Transaction:\n'
        '    tech_queries = 0\n'
        '    def run(self, query):\n'
        '        if query == "CALL db.info() YIELD id RETURN id":\n'
        '            return SimpleNamespace(single=lambda strict: {"id":"checked-id"})\n'
        '        from neo4j_model_lifecycle import TECHNICAL, READ_MARKERS, READ_NODES, READ_EDGES\n'
        '        queries = (READ_MARKERS, READ_NODES, READ_EDGES)\n'
        f'        technical = {technical!r}\n'
        '        if query in queries:\n'
        '            return SimpleNamespace(data=list)\n'
        '        assert technical and query in tuple(TECHNICAL.query(item) for item in queries)\n'
        '        self.tech_queries += 1\n'
        '        return SimpleNamespace(data=list)\n'
        'class Session:\n'
        '    def execute_write(self, callback, *args, **kwargs):\n'
        '        tx = Transaction()\n'
        '        result = callback(tx, *args, **kwargs)\n'
        f'        assert tx.tech_queries == {3 if technical else 0}\n'
        '        return result\n'
        'class GraphDatabase:\n'
        '    @staticmethod\n'
        '    def driver(address, *, auth, connection_timeout, max_transaction_retry_time):\n'
        '        assert (address, auth) == ("bolt://127.0.0.1:7687", ("test","discard-this"))\n'
        '        def session(*, database):\n'
        '            assert database == "verified-graph"\n'
        '            return nullcontext(Session())\n'
        '        return nullcontext(SimpleNamespace(session=session))\n'
    )
    login = {"NEO4J_URI": "bolt://127.0.0.1:7687", "NEO4J_USERNAME": "test",
             "NEO4J_PASSWORD": "discard-this", "NEO4J_DATABASE": "verified-graph"}
    inputs = {"login": login, "database_id": "checked-id", "reference_hash": "verified-reference-hash",
              "action": "reset", "selection": selected, "previous": None, "technical": technical}
    report = operator.apply(scratch, inputs)
    assert report["state"] == "empty" and report["changed"] is False
    assert "discard-this" not in json.dumps(report)
    with pytest.raises(operator.RefusedOperation, match="database identity differs"):
        operator.apply(scratch, dict(inputs, database_id="different-id"))

    if technical:
        with pytest.raises(operator.RefusedOperation, match="fixed Logical Model differs"):
            operator.apply(scratch, dict(inputs, model_companion=PLAN))


TECHNICAL_PLAN = {
    "source_commit": "reference", "technical_dataset_sha256": "current-tech",
    "reference_sha256": "expected-rdf", "loadable_sha256": "expected-projection", "preview": True,
    "graph": "https://example.test/observations/initial",
    "nodes": [{"labels": ["Tech", "TechTable"], "props": {"uri": "urn:tech"}}], "edges": [],
}
TECHNICAL_ARGS = {"technical_dataset": Path("tech.nq"), "technical_sha256": "current-tech"}


@pytest.fixture
def technical_operation(verified, monkeypatch):
    import project_technical_graph

    def plans(bundle, index, projection, commit, outputs, choices, *, preview):
        assert commit == PLAN["source_commit"]
        assert choices[0] == (TECHNICAL_ARGS["technical_dataset"], TECHNICAL_ARGS["technical_sha256"])
        return [
            {**TECHNICAL_PLAN, "preview": preview, "technical_dataset_sha256": digest}
            for _, digest in choices
        ]

    monkeypatch.setattr(project_technical_graph, "verified_plans", plans)
    monkeypatch.setattr(operator.indexer, "operator_directory", lambda path: path)
    return verified


def test_technical_replace_plans_same_reference_and_fixed_model(technical_operation, monkeypatch):
    monkeypatch.setattr(operator, "apply", lambda *a: pytest.fail("Connected to Neo4j"))
    report = operator.run(*ARGS, action="replace", **MODEL, **TECHNICAL_ARGS,
                          previous_dataset=Path("prior.nq"), previous_sha256="prior-tech", preview=True)
    assert report["planned"]
    assert report["selection"]["marker"]["technical_dataset_sha256"] == "current-tech"
    assert report["previous"]["marker"]["technical_dataset_sha256"] == "prior-tech"
    assert report["modelCompanion"] == operator.expectation(PLAN)


def test_technical_mutation_sends_the_reviewed_scope_and_companion(technical_operation, monkeypatch):
    monkeypatch.setattr(operator, "read_login", lambda *args: {})

    def apply(scratch, inputs):
        assert inputs["technical"] is True and inputs["model_companion"] == PLAN
        assert inputs["selection"] == {**TECHNICAL_PLAN, "preview": False}
        assert inputs["database_id"] == "checked-id" and inputs["reference_hash"] == "verified-reference-hash"
        return {"state": "current", "changed": True}

    monkeypatch.setattr(operator, "apply", apply)
    report = operator.run(*ARGS, action="load", **MODEL, **TECHNICAL_ARGS, login_path=Path("private.env"),
                          check_report=technical_operation)
    assert not report["planned"] and report["modelCompanion"] == operator.expectation(PLAN)


def test_technical_replace_rejects_previous_model_arguments(monkeypatch, capsys):
    monkeypatch.setattr(operator, "run", lambda *a, **kw: pytest.fail("Opened operator inputs"))
    monkeypatch.setattr(sys, "argv", [
        "operate_neo4j_models.py", "replace", "--release-tree", "bundle", "--index", "index",
        "--projection", "run", "--load-report", "load", "--technical-dataset", "tech.nq",
        "--technical-sha256", "current-tech", "--previous-model-dataset", "wrong.nq",
        "--previous-model-sha256", "wrong", "--plan",
    ])
    with pytest.raises(SystemExit) as rejected:
        operator.main()
    assert rejected.value.code == 2
    assert "overlay being changed" in capsys.readouterr().err


def test_planned_technical_replacement_with_different_namespace_exits_two(technical_operation, monkeypatch, capsys):
    import project_technical_graph

    def plan_pair(*args, **kwargs):
        previous = dict(TECHNICAL_PLAN, graph="https://another.test/observations/previous")
        return [TECHNICAL_PLAN, previous]

    monkeypatch.setattr(project_technical_graph, "verified_plans", plan_pair)
    monkeypatch.setattr(operator, "read_login", lambda *a: pytest.fail("Read credentials"))
    monkeypatch.setattr(operator, "apply", lambda *a: pytest.fail("Connected to Neo4j"))
    monkeypatch.setattr(sys, "argv", [
        "operate_neo4j_models.py", "replace", "--release-tree", "bundle", "--index", "index",
        "--projection", "projection", "--load-report", "load-report", "--technical-dataset", "tech.nq",
        "--technical-sha256", "current-tech", "--previous-technical-dataset", "previous.nq",
        "--previous-technical-sha256", "prior-tech", "--plan", "--preview",
    ])
    with pytest.raises(SystemExit) as refusal:
        operator.main()
    assert refusal.value.code == 2
    received = capsys.readouterr()
    assert not received.out and "same deployment namespace" in received.err
