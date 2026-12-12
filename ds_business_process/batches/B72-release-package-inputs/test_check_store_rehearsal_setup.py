"""Check the rehearsal preflight against pinned local files."""

from hashlib import sha256
import json

import pytest

import check_store_rehearsal_setup as setup
import rehearse_fuseki
import rehearse_neo4j
import retain_projection_outputs
import run_indexed_projection


@pytest.fixture
def local_inputs(tmp_path, monkeypatch):
    index = tmp_path / "preview-index.json"
    index.write_text(json.dumps({"commit": "a" * 40, "inputs": [{"version": "1.0.0-rc.1"}]}))
    skill = json.dumps({"files": [{
        "path": run_indexed_projection.DRIVER, "sha256": sha256(
            ("ROBOT_SHA256 = " + repr(sha256(b"robot").hexdigest())).encode()
        ).hexdigest(),
    }]}).encode()
    driver = tmp_path / run_indexed_projection.DRIVER
    driver.parent.mkdir(parents=True)
    driver.write_text("ROBOT_SHA256 = " + repr(sha256(b"robot").hexdigest()))
    robot, fuseki = tmp_path / "robot.jar", tmp_path / "fuseki.jar"
    robot.write_bytes(b"robot")
    fuseki.write_bytes(b"fuseki")
    plugins = tmp_path / "plugins"
    plugins.mkdir()
    pinned = {}
    for name in ("apoc.jar", "neosemantics.jar"):
        (plugins / name).write_text(name)
        pinned[sha256(name.encode()).hexdigest()] = name
    monkeypatch.setattr(rehearse_fuseki, "JAR_SHA256", sha256(b"fuseki").hexdigest())
    monkeypatch.setattr(rehearse_neo4j, "PLUGIN_DIGESTS", pinned)
    monkeypatch.setattr(retain_projection_outputs, "verify_selection", lambda *a, **kw: skill)
    monkeypatch.setattr(run_indexed_projection, "committed_projection", lambda item: (None, {"tool": "hash"}, skill))
    monkeypatch.setattr(run_indexed_projection, "operator_tools", lambda: {"tool": "hash"})
    monkeypatch.setattr(setup, "tool_version", lambda args: 'openjdk version "21.0.8"' if args[0] == "java" else args[0])
    monkeypatch.setattr(setup, "version", setup.PYTHON_PACKAGES.__getitem__)
    return tmp_path, index, robot, fuseki, plugins


def test_setup_checks_local_package_and_tool_identities(local_inputs):
    result = setup.verify_setup(*local_inputs, preview=True)
    assert result["sourceCommit"] == "a" * 40
    assert result["indexSha256"] == sha256(local_inputs[1].read_bytes()).hexdigest()
    assert result["phase"] == "preview"
    assert result["pythonPackages"] == setup.PYTHON_PACKAGES
    assert set(result["artifacts"]) == {"robot", "fuseki", "apoc.jar", "neosemantics.jar"}
    assert result["artifacts"]["apoc.jar"] == sha256(b"apoc.jar").hexdigest()


@pytest.mark.parametrize(("position", "message"), [
    (2, "checksum differs from the staged driver pin"),
    (3, "Fuseki jar hash differs"),
    (4, "only the two pinned Neo4j jars"),
])
def test_setup_refuses_replaced_jars(local_inputs, position, message):
    path = local_inputs[position]
    if position == 4:
        path /= "apoc.jar"
    path.write_bytes(b"other")
    with pytest.raises(ValueError, match=message):
        setup.verify_setup(*local_inputs, preview=True)


def test_setup_refuses_a_java_version_below_21(local_inputs, monkeypatch):
    monkeypatch.setattr(setup, "tool_version", lambda args: 'openjdk version "17.0.12"')
    with pytest.raises(ValueError, match="Java 21"):
        setup.verify_setup(*local_inputs, preview=True)


def test_setup_refuses_a_different_checkout(local_inputs, monkeypatch):
    monkeypatch.setattr(run_indexed_projection, "operator_tools", lambda: {"tool": "modified"})
    with pytest.raises(ValueError, match="must match the source commit"):
        setup.verify_setup(*local_inputs, preview=True)


@pytest.mark.parametrize("installed", [None, "6.3.0"])
def test_setup_refuses_a_missing_or_different_driver(local_inputs, monkeypatch, installed):
    def version(name):
        if name != "neo4j":
            return setup.PYTHON_PACKAGES[name]
        if installed is None:
            raise setup.PackageNotFoundError(name)
        return installed

    monkeypatch.setattr(setup, "version", version)
    with pytest.raises(ValueError, match=r"neo4j==6\.4\.1"):
        setup.verify_setup(*local_inputs, preview=True)
