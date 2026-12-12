"""Exercise refusal and cleanup paths of the local Fuseki rehearsal."""

from argparse import Namespace
from hashlib import sha256
from http.client import RemoteDisconnected
import json
import subprocess
from types import SimpleNamespace

import pytest

import rehearse_fuseki as rehearsal
import sync_store_reports as sync


class BadStoreInput(Exception):
    pass


class Server:
    pid = 123

    def __init__(self):
        self.events = []
        self.returncode = None

    def poll(self):
        return self.returncode

    def terminate(self):
        self.events.append("terminate")

    def kill(self):
        self.events.append("kill")

    def wait(self, timeout=None):
        self.events.append("wait")
        if timeout is not None:
            raise subprocess.TimeoutExpired("test server", timeout)
        self.returncode = -9


@pytest.fixture
def run_inputs(tmp_path, monkeypatch):
    bundle = tmp_path / "bundle"
    bundle.mkdir()
    jar = tmp_path / "fuseki.jar"
    jar.write_bytes(b"test jar")
    args = Namespace(bundle=bundle, index=bundle / "preview-index.json", jar=jar,
                     work=tmp_path / "work", preview=True)
    server = Server()
    monkeypatch.setattr(rehearsal, "JAR_SHA256", sha256(jar.read_bytes()).hexdigest())
    monkeypatch.setattr(rehearsal, "release_dataset", lambda *a, **kw: (object(), "fixture-commit", SimpleNamespace(BadInput=BadStoreInput)))
    monkeypatch.setattr(rehearsal, "local_store", lambda *a, **kw: SimpleNamespace(query_url="test"))
    monkeypatch.setattr(rehearsal.subprocess, "Popen", lambda *a, **kw: server)
    monkeypatch.setattr(rehearsal, "wait_until_ready", lambda *a: None)
    monkeypatch.setattr(rehearsal, "check_core_taxonomy", lambda url, dataset, commit: 1)
    monkeypatch.setattr(rehearsal, "query", lambda *a, **kw: {"boolean": False})
    return args, server


@pytest.mark.parametrize(("publications", "failed"), [
    ((False, False), "first-load"),
    ((True, True), "repeat-load"),
])
def test_rehearsal_proves_first_write_and_repeat_no_write(run_inputs, monkeypatch, publications, failed):
    args, server = run_inputs
    results = iter(publications)

    def operate(store, expected, action, rdfstore):
        return True, {"published": next(results)} if action == "load" else {}

    monkeypatch.setattr(rehearsal, "operate", operate)
    with pytest.raises(ValueError, match=failed):
        rehearsal.rehearse(args)
    assert server.events == ["terminate", "wait", "kill", "wait"]
    assert json.loads((args.work / "first-load.json").read_text())["published"] is publications[0]
    assert (args.work / "repeat-load.json").exists() == (failed == "repeat-load")
    if failed == "repeat-load":
        observation = json.loads((args.work / "check.json").read_text())
        assert observation == {"commit": "fixture-commit", "preview": True, "action": "check"}
    assert not (args.work / "reset.json").exists()


def test_rehearsal_rejects_a_reset_that_did_not_clear_the_loaded_graph(run_inputs, monkeypatch):
    args, server = run_inputs
    reports = iter([{"published": True}, {}, {"published": False}, {"changed": False}])
    monkeypatch.setattr(rehearsal, "operate", lambda *a: (True, next(reports)))
    with pytest.raises(ValueError, match="Reset did not prove"):
        rehearsal.rehearse(args)
    assert server.returncode == -9


def test_rehearsal_refuses_a_bundle_path_via_a_directory_link(run_inputs, tmp_path):
    args, server = run_inputs
    alias = args.bundle / "outside"
    try:
        alias.symlink_to(tmp_path, target_is_directory=True)
    except (NotImplementedError, OSError):
        pytest.skip("creating a directory symlink requires filesystem support")
    args.work = alias / "new-folder"
    with pytest.raises(ValueError, match="protected input"):
        rehearsal.rehearse(args)
    assert not server.events
    assert not (tmp_path / "new-folder").exists()


def test_startup_retries_after_a_transient_response_failure(monkeypatch):
    queries = iter([RemoteDisconnected(), {"boolean": True}])

    def query(*a, **kw):
        result = next(queries)
        if isinstance(result, Exception):
            raise result
        return result

    monkeypatch.setattr(rehearsal, "query", query)
    monkeypatch.setattr(rehearsal.time, "sleep", lambda _: None)
    rehearsal.wait_until_ready(Server(), "test")
    assert next(queries, None) is None


def test_shutdown_error_preserves_the_original_rehearsal_failure(run_inputs, monkeypatch, capsys):
    args, _ = run_inputs

    def unavailable(*_):
        raise ValueError("original startup failure")

    def shutdown(*_):
        raise OSError("shutdown failure")

    monkeypatch.setattr(rehearsal, "wait_until_ready", unavailable)
    monkeypatch.setattr(rehearsal, "stop_server", shutdown)
    with pytest.raises(ValueError, match="original startup failure"):
        rehearsal.rehearse(args)
    assert "shutdown failure" in capsys.readouterr().err


def test_invalid_live_rdf_is_reported_after_cleanup(run_inputs, monkeypatch):
    args, server = run_inputs

    def unsupported(*_):
        raise BadStoreInput("unsupported term from Fuseki")

    monkeypatch.setattr(rehearsal, "operate", unsupported)
    with pytest.raises(ValueError, match="unsupported term from Fuseki") as caught:
        rehearsal.rehearse(args)
    assert isinstance(caught.value.__cause__, BadStoreInput)
    assert server.returncode == -9


@pytest.mark.parametrize(("field", "value"), [
    ("commit", "other-commit"), ("preview", False), ("preview", 1), ("action", "load"),
])
def test_report_writer_refuses_conflicting_observation_identity(tmp_path, field, value):
    with pytest.raises(ValueError, match="conflicts with the observed " + field):
        rehearsal.save_report(tmp_path, "check", {field: value}, commit="fixture-commit",
                              preview=True, action="check")
    assert not (tmp_path / "check.json").exists()


def test_saved_rehearsal_check_can_be_compared_with_the_selected_dataset(run_inputs, monkeypatch):
    args, _ = run_inputs
    expected = {"expected_hash": "q" * 64, "expected_quads": 1, "graph_counts": {"urn:graph": [1, 1]}}
    observed = dict(expected, hashes_equal=True, actual_hash=expected["expected_hash"], actual_quads=1)
    results = iter([(True, dict(observed, published=True)), (True, observed),
                    (True, dict(observed, published=False)), (True, {"changed": True, "actual_quads": 0})])
    monkeypatch.setattr(rehearsal, "operate", lambda *a: next(results))
    rehearsal.rehearse(args)

    for name, action in (("first-load", "load"), ("check", "check"),
                         ("repeat-load", "load"), ("reset", "reset")):
        saved = json.loads((args.work / (name + ".json")).read_text())
        assert (saved["commit"], saved["preview"], saved["action"]) == ("fixture-commit", True, action)
        status = sync.rdf_result("fuseki", saved, commit="fixture-commit", preview=True, expected=expected)
        if name == "check":
            assert status == "current"
            assert sync.rdf_result("fuseki", saved, commit="different", preview=True,
                                   expected=expected) == "different-selection"
            assert sync.rdf_result("fuseki", saved, commit="fixture-commit", preview=False,
                                   expected=expected) == "different-selection"
        else:
            assert status in {"missing-observation", "different-selection"}
