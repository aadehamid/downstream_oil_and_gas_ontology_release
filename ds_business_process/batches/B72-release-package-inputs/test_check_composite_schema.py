"""Check composite routing, read-only execution and reviewed schema drift."""

from hashlib import sha256
import json

from neo4j import READ_ACCESS
import pytest

import check_composite_schema as schema


LOGIN = {"NEO4J_URI": "bolt://127.0.0.1:7687", "NEO4J_USERNAME": "reader",
         "NEO4J_PASSWORD": "fixture-password", "NEO4J_DATABASE": "operations"}


class Records(list):
    def single(self, *, strict):
        assert strict and len(self) == 1
        return self[0]


class ReadTransaction:
    def __init__(self, same_database=False):
        self.calls = []
        self.same_database = same_database

    def run(self, query, *, graph):
        self.calls.append((query, graph))
        assert graph in {"operations.reference", "operations.governance"}
        if query == schema.IDENTITY:
            return Records([{"id": "same" if self.same_database else graph, "name": graph.partition(".")[2]}])
        if query == schema.SCHEMA["labels"][0]:
            return [{"label": "Version"}, {"label": "System"}, {"label": "Version"}]
        if query == schema.SCHEMA["properties"][0]:
            return [{"label": "System", "key": "uri"}]
        assert query == schema.SCHEMA["relationships"][0]
        return [{"start": "Version", "type": "SOURCE", "end": "System"}]


class Driver:
    def __init__(self, transaction):
        self.transaction = transaction
        self.reads = 0
        self.closed = False

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.closed = True

    def session(self, *, database, default_access_mode):
        assert database == "operations" and default_access_mode == READ_ACCESS
        return self

    def execute_read(self, function, aliases):
        assert function.timeout == 120
        self.reads += 1
        return function(self.transaction, aliases)


def test_capture_reads_both_parameterized_aliases_in_one_read_transaction():
    tx = ReadTransaction()
    driver = Driver(tx)

    def connect(uri, *, auth, connection_timeout, max_transaction_retry_time):
        assert uri == LOGIN["NEO4J_URI"] and auth == ("reader", "fixture-password")
        assert connection_timeout == 5 and max_transaction_retry_time == 0
        return driver

    observed = schema.capture(LOGIN, "reference", "governance", driver_factory=connect)
    assert (driver.reads, driver.closed) == (1, True)
    for role in ("reference", "governance"):
        entry = observed["constituents"][role]
        assert entry["alias"] == f"operations.{role}" and entry["databaseId"] == f"operations.{role}"
        assert entry["schema"]["labels"] == [["System"], ["Version"]]
        assert entry["schema"]["properties"] == [["System", "uri"]]
        assert entry["schema"]["relationships"] == [["Version", "SOURCE", "System"]]
    assert {statement for statement, _ in tx.calls} == {schema.IDENTITY, *(q for q, _ in schema.SCHEMA.values())}
    assert len(tx.calls) == 8


@pytest.mark.parametrize(("aliases", "message"), [
    (("reference", "REFERENCE"), "distinct constituent aliases"),
    (("reference", "other.governance"), "plain names"),
])
def test_same_alias_and_qualified_alias_are_refused(aliases, message):
    with pytest.raises(ValueError, match=message):
        schema.constituents("operations", *aliases)


def test_two_aliases_must_resolve_to_distinct_database_identities():
    aliases = schema.constituents("operations", "reference", "governance")
    with pytest.raises(ValueError, match="same database"):
        schema.inventory(ReadTransaction(same_database=True), aliases)


def test_check_fails_closed_for_digest_mismatch_and_detects_schema_drift(tmp_path, monkeypatch, capsys):
    bundle = tmp_path / "release"
    bundle.mkdir()
    login_path = tmp_path / "operator.env"
    login_path.write_text("".join(f"{key}={value}\n" for key, value in LOGIN.items()))
    aliases = schema.constituents("operations", "reference", "governance")
    observed = {"format": 1, "composite": "operations", "constituents": schema.inventory(ReadTransaction(), aliases)}
    approved = tmp_path / "approved.json"
    approved.write_text(json.dumps(observed))
    digest = sha256(approved.read_bytes()).hexdigest()
    args = ["check", "--release-tree", str(bundle), "--login", str(login_path),
            "--reference-alias", "reference", "--governance-alias", "governance",
            "--approved-schema", str(approved), "--approved-sha256"]

    def refused(*_):
        pytest.fail("A mismatched digest must fail before connecting.")

    monkeypatch.setattr(schema, "capture", refused)
    with pytest.raises(SystemExit) as error:
        schema.main([*args, "0" * 64])
    assert error.value.code == 2
    assert "differs from its reviewed SHA-256" in capsys.readouterr().err

    monkeypatch.setattr(schema, "capture", lambda *_: observed)
    assert schema.main([*args, digest]) == 0
    assert json.loads(capsys.readouterr().out)["matches"] is True
    observed["constituents"]["governance"]["schema"]["labels"].remove(["Version"])
    assert schema.main([*args, digest]) == 1
    assert json.loads(capsys.readouterr().out)["matches"] is False
