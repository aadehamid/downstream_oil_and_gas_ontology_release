"""Prove that a reset depends on a read-only snapshot of the whole database."""

from contextlib import contextmanager
import json
from pathlib import Path
from secrets import token_urlsafe
from types import SimpleNamespace

import pytest

import reset_neo4j_projection as reset


class Transaction:
    def __init__(self):
        self.identity = {"id": "database-one", "name": "projection"}
        self.nodes = [{"id": "0", "labels": ["Resource"], "props": {"uri": "urn:item"}},
                      {"id": "1", "labels": ["Deployment"], "props": {"uri": "urn:companion"}}]
        self.edges = [{"s": "0", "o": "1", "t": "EXEMPLIFIES", "props": {}}]
        self.constraints = [{"name": "resource_uri", "properties": ["uri"]}]
        self.writes = 0

    def run(self, query):
        if query.startswith("CALL db.info()"):
            return SimpleNamespace(single=lambda strict: self.identity)
        if query.startswith("SHOW CONSTRAINTS"):
            return SimpleNamespace(data=lambda: self.constraints)
        if query.startswith("SHOW INDEXES"):
            return SimpleNamespace(data=list)
        assert query == "MATCH (node) DETACH DELETE node"
        self.writes += 1
        self.nodes.clear()
        self.edges.clear()
        return SimpleNamespace(consume=lambda: None)


def apply(tx, *, action, previous=None):
    def hash_graph(transaction):
        nodes = sum("Resource" in node["labels"] for node in transaction.nodes)
        return ("reference" if nodes else "empty"), nodes, 0, 0

    return reset.transact(tx, action=action, name="projection", expected_hash="reference", previous=previous,
                          hash_graph=hash_graph, dump=lambda graph: (graph.nodes, graph.edges))


def test_inspect_and_verified_reset_preserve_schema_and_confirm_empty_result():
    tx = Transaction()
    inspection = apply(tx, action="inspect")
    assert inspection["nodes"] == 1 and inspection["totalNodes"] == 2
    assert inspection["totalRelationships"] == 1 and tx.writes == 0
    assert inspection["labelCounts"] == [{"labels": ["Deployment"], "count": 1},
                                          {"labels": ["Resource"], "count": 1}]
    result = apply(tx, action="reset", previous=inspection)
    assert result["changed"] is True and tx.writes == 1
    assert result["after"]["totalNodes"] == result["after"]["totalRelationships"] == 0
    assert result["after"]["databaseSchemaSha256"] == inspection["databaseSchemaSha256"]
    assert not apply(tx, action="reset", previous=inspection)["changed"] and tx.writes == 1


@pytest.mark.parametrize("drift, message", [
    ("id", "identity or schema"),
    ("schema", "identity or schema"),
    ("other-node", "content differs"),
    ("other-edge", "content differs"),
])
def test_refuses_drift_before_any_write(drift, message):
    tx = Transaction()
    inspection = apply(tx, action="inspect")
    if drift == "id":
        tx.identity["id"] = "database-two"
    elif drift == "schema":
        tx.constraints[0]["properties"] = ["another-key"]
    elif drift == "other-node":
        tx.nodes[1]["props"]["uri"] = "urn:changed"
    else:
        tx.edges[0]["props"]["name"] = "new"
    with pytest.raises(reset.RefusedReset, match=message):
        apply(tx, action="reset", previous=inspection)
    assert tx.writes == 0


def test_inspection_rejects_different_reference_or_database():
    expected = {"sourceCommit": "commit", "loadReportSha256": "load", "expectedGraphHash": "hash"}
    valid = {**expected, "actualGraphHash": "hash", "planned": False, "matches": True, "databaseId": "db",
             "databaseName": "projection", "nodes": 5, "relationships": 4, "totalNodes": 6, "totalRelationships": 4,
             "databaseContentSha256": "a" * 64, "databaseSchemaSha256": "b" * 64}
    reset.validate_inspection(valid, expected, "projection")
    for change in ({"loadReportSha256": "different"}, {"databaseName": "different"},
                   {"databaseId": None}, {"databaseId": ""}, {"databaseId": " "},
                   {"databaseContentSha256": "unknown"}, {"totalNodes": 0}, {"matches": False}):
        with pytest.raises(ValueError, match="saved inspection"):
            reset.validate_inspection({**valid, **change}, expected, "projection")
    del valid["databaseId"]
    with pytest.raises(ValueError, match="saved inspection"):
        reset.validate_inspection(valid, expected, "projection")


def test_preview_plan_never_reads_login_or_store(monkeypatch, tmp_path):
    @contextmanager
    def selection(*args, preview):
        assert preview
        yield tmp_path, b"manifest", b"report", "commit", "_", {}

    monkeypatch.setattr(reset, "verified_selection", selection)
    monkeypatch.setattr(reset, "observe", lambda *a, **kw: {"planned": True})
    monkeypatch.setattr(reset, "apply", lambda *a: pytest.fail("Opened a store"))
    paths = tuple(map(Path, ("bundle", "index", "projection", "report")))
    assert reset.run(*paths, action="inspect", preview=True) == {"planned": True}
    with pytest.raises(ValueError, match="file-only inspection"):
        reset.run(*paths, action="inspect", preview=True, login_path=Path("private.env"))


def test_worker_outcome_requires_a_confirmable_report(monkeypatch, tmp_path):
    monkeypatch.setattr(reset.subprocess, "run", lambda *a, **kw: SimpleNamespace(returncode=0, stdout="[]"))
    with pytest.raises(reset.UnconfirmedReset):
        reset.apply(tmp_path, {"action": "reset"})
    monkeypatch.setattr(reset.subprocess, "run", lambda *a, **kw: SimpleNamespace(returncode=1, stdout=json.dumps(
        {"refused": "Scope changed."})))
    with pytest.raises(reset.RefusedReset, match="Scope changed"):
        reset.apply(tmp_path, {"action": "reset"})


def test_isolated_worker_inspects_in_read_mode_and_refuses_a_different_database(tmp_path):
    scripts = tmp_path / "skills/ontology-to-lpg/scripts"
    scripts.mkdir(parents=True)
    (scripts / "load_verify.py").write_text(
        'def dump(tx):\n    return [], []\n'
        'def hash_graph(tx):\n    return "empty-hash", 0, 0, 0\n')
    (scripts / "neo4j.py").write_text(
        'from contextlib import nullcontext\n'
        'from types import SimpleNamespace\n'
        'READ_ACCESS = "READ"\n'
        'def unit_of_work(*, timeout):\n'
        '    assert timeout == 120\n'
        '    return lambda function: function\n'
        'class Transaction:\n'
        '    def run(self, query):\n'
        '        if query.startswith("CALL db.info()"):\n'
        '            return SimpleNamespace(single=lambda strict: {"id":"checked-id","name":"checked-name"})\n'
        '        assert query.startswith(("SHOW CONSTRAINTS", "SHOW INDEXES"))\n'
        '        return SimpleNamespace(data=list)\n'
        'class GraphDatabase:\n'
        '    @staticmethod\n'
        '    def driver(uri, *, auth, connection_timeout, max_transaction_retry_time):\n'
        '        assert max_transaction_retry_time == 0 and connection_timeout == 5\n'
        '        if uri == "refused-connection":\n'
        '            raise RuntimeError(auth[1])\n'
        '        def session(*, database, default_access_mode):\n'
        '            assert default_access_mode == READ_ACCESS\n'
        '            def execute_read(function, **kwargs):\n'
        '                return function(Transaction(), **kwargs)\n'
        '            return nullcontext(SimpleNamespace(execute_read=execute_read))\n'
        '        return nullcontext(SimpleNamespace(session=session))\n')
    test_secret = token_urlsafe()
    login = {"NEO4J_URI": "bolt://127.0.0.1:7687", "NEO4J_DATABASE": "checked-name",
             "NEO4J_USERNAME": "operator", "NEO4J_PASSWORD": test_secret}
    request = {"login": login, "expected_hash": "empty-hash", "previous": None, "action": "inspect"}
    report = reset.apply(tmp_path, request)
    assert report["databaseId"] == "checked-id" and report["totalNodes"] == 0
    assert test_secret not in json.dumps(report)
    with pytest.raises(reset.RefusedReset, match="configured Neo4j database"):
        reset.apply(tmp_path, dict(request, login=dict(login, NEO4J_DATABASE="different-name")))
    with pytest.raises(reset.UnconfirmedReset, match="did not confirm") as error:
        reset.apply(tmp_path, dict(request, login=dict(login, NEO4J_URI="refused-connection")))
    assert test_secret not in str(error.value)
