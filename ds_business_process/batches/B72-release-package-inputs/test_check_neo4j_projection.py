"""Verify Neo4j sync inputs and execute the read-only driver in an isolated fixture."""

import json
from pathlib import Path
import sys

import pytest

import check_neo4j_projection as sync
import neo4j_model_lifecycle as model


LOGIN = b"""NEO4J_URI=neo4j+s://example.test:7687
NEO4J_USERNAME=read_user
NEO4J_PASSWORD=fixture-only
NEO4J_DATABASE=ontology
"""
EXPECTED = "a" * 64
MODEL = {"source_commit": "verified-commit", "model_dataset_sha256": "d" * 64,
         "nodes": [{"labels": ["LogicalModel", "Model"], "props": {"uri": "urn:model"}}], "edges": []}


TECHNICAL = {
    "source_commit": "verified-commit",
    "technical_dataset_sha256": "e" * 64,
    "reference_sha256": "f" * 64,
    "loadable_sha256": "c" * 64,
    "graph": "https://example.test/observations/checked-capture",
    "nodes": [{"labels": ["Tech", "TechTable"], "props": {"uri": "urn:table"}}],
    "edges": [],
}


@pytest.fixture
def selection(tmp_path, monkeypatch):
    bundle, run = tmp_path / "bundle", tmp_path / "run"
    bundle.mkdir()
    run.mkdir()
    versions = {"robot": "1.9.10"}
    manifest = json.dumps({"versions": versions, "input_fingerprint": "verified"}).encode()

    def verified(bundle_path, index, run_path, *, preview):
        assert (bundle_path, run_path, index) == (bundle, run, tmp_path / "index.json")
        return "verified-commit", {"separator": "_"}, {sync.MANIFEST: "hash"}, b"receipt", {}

    def checked(root, name, digest):
        assert (root, name, digest) == (run, sync.MANIFEST, "hash")
        return manifest

    def skill(bundle, scratch, receipt, *, preview):
        assert receipt == b"receipt"
        scripts = scratch / "skills/ontology-to-lpg/scripts"
        scripts.mkdir(parents=True)
        (scripts / "build.py").write_text(
            'def check_report(manifest, report):\n'
            '    return [] if manifest["input_fingerprint"] == report["input_fingerprint"] else ["wrong input"]\n')
        (scripts / "load_verify.py").write_text(
            'def hash_graph(tx):\n'
            '    assert hasattr(tx, "run")\n'
            '    return "b" * 64, 12, 25, 2\n')
        (scripts / "neo4j.py").write_text(
            'from contextlib import nullcontext\n'
            'READ_ACCESS = "READ"\n'
            'read_calls = 0\n'
            'class Result:\n'
            '    def single(self, *, strict):\n'
            '        assert strict is True\n'
            '        return {"id": "database-one"}\n'
            'class Transaction:\n'
            '    def run(self, query):\n'
            '        if query == "CALL db.info() YIELD id RETURN id":\n'
            '            return Result()\n'
            '        from types import SimpleNamespace\n'
            '        if "MATCH (:LogicalModel|LogicalModelMarker)" in query:\n'
            '            return SimpleNamespace(single=lambda strict: {"logicalModel": True, "technicalGraph": True})\n'
            '        from neo4j_model_lifecycle import READ_NODES, READ_EDGES, READ_MARKERS, TECHNICAL\n'
            f'        plans = {{READ_NODES: {MODEL["nodes"]!r}, READ_EDGES: [], '
            f'READ_MARKERS: [{{"labels": ["LogicalModelMarker"], "props": {model.marker(MODEL)!r}, "linked": 0}}]}}\n'
            f'        plans[TECHNICAL.query(READ_NODES)] = {TECHNICAL["nodes"]!r}\n'
            '        plans[TECHNICAL.query(READ_EDGES)] = []\n'
            f'        plans[TECHNICAL.query(READ_MARKERS)] = [{{"labels": ["TechGraphMarker"], '
            f'"props": {model.marker(TECHNICAL, overlay=model.TECHNICAL)!r}, "linked": 0}}]\n'
            '        return SimpleNamespace(data=lambda: plans[query])\n'
            'class Session:\n'
            '    def execute_read(self, callback):\n'
            '        global read_calls\n'
            '        read_calls += 1\n'
            '        return callback(Transaction())\n'
            'class Driver:\n'
            '    def __enter__(self):\n'
            '        return self\n'
            '    def __exit__(self, kind, value, traceback):\n'
            '        if kind is None:\n'
            '            assert read_calls == 1\n'
            '    def session(self, *, database, default_access_mode):\n'
            '        assert database == "ontology" and default_access_mode == READ_ACCESS\n'
            '        return nullcontext(Session())\n'
            'class GraphDatabase:\n'
            '    @staticmethod\n'
            '    def driver(uri, *, auth, connection_timeout, max_transaction_retry_time):\n'
            '        assert uri == "neo4j+s://example.test:7687" and auth == ("read_user", "fixture-only")\n'
            '        return Driver()\n')

    monkeypatch.setattr(sync, "verified_inputs", verified)
    monkeypatch.setattr(sync, "checked_file", checked)
    monkeypatch.setattr(sync, "snapshot_skill", skill)
    report = tmp_path / "load.json"
    report.write_text(json.dumps({"versions": versions, "input_fingerprint": "verified",
                                  "determinism_hash_sorted": EXPECTED, "separator": "_"}))
    return bundle, tmp_path / "index.json", run, report


def test_file_only_plan_verifies_report_before_reading_a_store(selection):
    result = sync.check(*selection, preview=True)
    assert result["sourceCommit"] == "verified-commit"
    assert result["expectedGraphHash"] == EXPECTED
    assert result["planned"] is True
    assert "actualGraphHash" not in result


@pytest.mark.parametrize(("field", "value"), (("input_fingerprint", "different"), ("separator", "__")))
def test_rejects_report_for_different_projection(selection, field, value):
    report = selection[-1]
    contents = json.loads(report.read_text())
    report.write_text(json.dumps({**contents, field: value}))
    with pytest.raises(ValueError, match="load report did not pass"):
        sync.check(*selection, preview=True)


def test_reads_neo4j_in_read_access_and_reports_equal_or_different_hash(selection, tmp_path):
    login = tmp_path / "operator.env"
    login.write_bytes(LOGIN)
    first = sync.check(*selection, login_path=login)
    assert first["nodes"] == 12 and first["relationships"] == 25
    assert first["databaseId"] == "database-one"
    assert first["actualGraphHash"] == "b" * 64
    assert first["matches"] is False
    assert first["overlayPresence"] == {"logicalModel": True, "technicalGraph": True}
    assert "modelOverlay" not in first and "technicalOverlay" not in first
    assert "fixture-only" not in json.dumps(first)

    report = selection[-1]
    contents = json.loads(report.read_text())
    report.write_text(json.dumps({**contents, "determinism_hash_sorted": "b" * 64}))
    assert sync.check(*selection, login_path=login)["matches"] is True



@pytest.mark.parametrize("location", ("bundle", "run", "checkout", "alias"))
def test_login_paths_refuse_protected_locations_before_reading(tmp_path, monkeypatch, location):
    bundle, run, checkout = (tmp_path / name for name in ("bundle", "run", "checkout"))
    for directory in (bundle, run, checkout):
        directory.mkdir()
    fake_module = checkout / "ds_business_process/batches/B72-release-package-inputs/check_neo4j_projection.py"
    monkeypatch.setattr(sync, "__file__", str(fake_module))
    if location == "alias":
        alias = tmp_path / "bundle-alias"
        try:
            alias.symlink_to(bundle, target_is_directory=True)
        except OSError:
            pytest.skip("Directory aliases are unavailable on this workstation.")
        parent = alias
    else:
        parent = {"bundle": bundle, "run": run, "checkout": checkout}[location]
    login = parent / "operator.env"
    login.write_bytes(LOGIN)

    def unexpected_read(_path):
        pytest.fail("A login in a protected location must be refused before it is read.")

    monkeypatch.setattr(sync.indexer, "read_operator_file", unexpected_read)
    with pytest.raises(ValueError, match="outside the release, projection and source checkout"):
        sync.read_login(login, bundle, run)


@pytest.mark.parametrize("uri", (b"bolt://remote.test:7687", b"neo4j+ssc://example.test",
                                b"neo4j+s://user@example.test", b"neo4j+s://example.test?database=db"))
def test_refuses_unverified_tls_and_credential_bearing_addresses(uri):
    with pytest.raises(ValueError, match="verified TLS"):
        sync.login_values(LOGIN.replace(b"neo4j+s://example.test:7687", uri))


@pytest.mark.parametrize("name", [b"system", b"SYSTEM"])
def test_refuses_the_neo4j_system_database(name):
    with pytest.raises(ValueError, match="data database"):
        sync.login_values(LOGIN.replace(b"NEO4J_DATABASE=ontology", b"NEO4J_DATABASE=" + name))


def test_preview_has_no_store_connection_mode(selection, tmp_path):
    with pytest.raises(ValueError, match="file-only plan"):
        sync.check(*selection, preview=True, login_path=tmp_path / "does-not-exist")


def test_check_observes_verified_overlay_in_the_same_read_transaction(selection, monkeypatch, tmp_path):
    calls = []

    def selected(bundle, index, path, digest, *, preview):
        calls.append((path, digest, preview))
        return MODEL

    monkeypatch.setattr(sync, "plan", selected)
    dataset = tmp_path / "model.nq"
    selected_model = {"model_dataset": dataset, "model_sha256": MODEL["model_dataset_sha256"]}
    planned = sync.check(*selection, preview=True, **selected_model)
    assert planned["modelOverlay"] == {"expected": model.expectation(MODEL)}
    login = tmp_path / "operator.env"
    login.write_bytes(LOGIN)
    result = sync.check(*selection, login_path=login, **selected_model)
    assert result["matches"] is False  # reference graph differs independently
    assert result["modelOverlay"]["matches"] is True
    assert result["modelOverlay"]["observed"]["marker"] == model.marker(MODEL)
    assert calls == [(dataset, MODEL["model_dataset_sha256"], mode) for mode in (True, False)]


@pytest.mark.parametrize("drift", [False, True])
def test_cli_checks_both_overlays_in_one_read_transaction(selection, monkeypatch, tmp_path, capsys, drift):
    import project_technical_graph

    bundle, idx, projection, report = selection
    dataset = tmp_path / "tech.nq"
    commit = "verified-commit"
    digest = TECHNICAL["technical_dataset_sha256"]

    def plans(selected_bundle, index, run, source_commit, outputs, choices, *, preview):
        assert (selected_bundle, index, run, source_commit) == (bundle, idx, projection, commit)
        assert outputs[sync.MANIFEST] == "hash"
        assert choices == [(dataset, digest)]
        if drift:
            return [{**TECHNICAL, "nodes": []}]
        return [TECHNICAL]

    monkeypatch.setattr(project_technical_graph, "verified_plans", plans)
    monkeypatch.setattr(sync, "plan", lambda *args, **kw: MODEL)
    args = [
        "check_neo4j_projection.py", "--release-tree", str(bundle), "--index", str(idx),
        "--projection", str(projection), "--load-report", str(report),
        "--technical-dataset", str(dataset), "--technical-sha256", digest,
        "--model-dataset", str(tmp_path / "model.nq"), "--model-sha256", MODEL["model_dataset_sha256"],
    ]
    monkeypatch.setattr(sys, "argv", args + ["--plan", "--preview"])
    assert sync.main() == 0
    planned = json.loads(capsys.readouterr().out)
    assert planned["planned"] and "observed" not in planned["technicalOverlay"]
    assert planned["technicalOverlay"]["expected"]["marker"]["reference_sha256"] == TECHNICAL["reference_sha256"]

    report.write_text(json.dumps({**json.loads(report.read_text()), "determinism_hash_sorted": "b" * 64}))
    login = tmp_path / "operator.env"
    login.write_bytes(LOGIN)
    monkeypatch.setattr(sys, "argv", args + ["--login", str(login)])
    assert sync.main() == int(drift)
    checked = json.loads(capsys.readouterr().out)
    assert checked["databaseId"] == "database-one"
    assert checked["matches"] is True
    assert checked["modelOverlay"]["matches"] is True
    assert checked["technicalOverlay"]["matches"] is not drift
    assert checked["technicalOverlay"]["observed"]["marker"] == model.marker(TECHNICAL, overlay=model.TECHNICAL)
    assert "fixture-only" not in json.dumps(checked)


def test_partial_technical_selection_refuses_before_reading_rehearsal(tmp_path):
    inputs = [tmp_path / "not-present"] * 4
    with pytest.raises(ValueError, match="Technical Graph dataset and its reviewed"):
        sync.check(*inputs, technical_sha256="0" * 64)


def test_cli_reports_missing_technical_dependency_as_invalid_input(selection, monkeypatch, capsys):
    bundle, index, projection, report = selection
    monkeypatch.setattr(sys, "argv", [
        "check_neo4j_projection.py", "--release-tree", str(bundle), "--index", str(index),
        "--projection", str(projection), "--load-report", str(report),
        "--technical-dataset", "reviewed.nq", "--technical-sha256", "0" * 64, "--plan",
    ])

    def unavailable(*args, **kwargs):
        raise ModuleNotFoundError("No module named 'sqlglot'")

    monkeypatch.setattr(sync, "check", unavailable)
    with pytest.raises(SystemExit) as result:
        sync.main()
    assert result.value.code == 2
    assert "sqlglot" in capsys.readouterr().err
