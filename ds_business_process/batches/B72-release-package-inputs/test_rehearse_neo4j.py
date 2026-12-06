from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace

import pytest

import rehearse_neo4j as rehearsal


def test_stages_only_pinned_plugins(tmp_path, monkeypatch):
    source = tmp_path / "downloads"
    source.mkdir()
    jars = {sha256(b"apoc").hexdigest(): "apoc.jar", sha256(b"n10s").hexdigest(): "n10s.jar"}
    monkeypatch.setattr(rehearsal, "PLUGIN_DIGESTS", jars)
    (source / "download-apoc.jar").write_bytes(b"apoc")
    (source / "download-n10s.jar").write_bytes(b"n10s")
    rehearsal.stage_plugins(source, tmp_path / "pinned")
    assert {file.name: file.read_bytes() for file in (tmp_path / "pinned").iterdir()} == {
        "apoc.jar": b"apoc", "n10s.jar": b"n10s",
    }
    (source / "extra.jar").write_bytes(b"other")
    with pytest.raises(ValueError, match="only the two pinned"):
        rehearsal.stage_plugins(source, tmp_path / "unexpected")
    assert not (tmp_path / "unexpected").exists()


def test_rejects_store_rehearsal_over_remote_docker(monkeypatch):
    monkeypatch.delenv("DOCKER_CONTEXT", raising=False)
    monkeypatch.setenv("DOCKER_HOST", "ssh://example.com")
    with pytest.raises(ValueError, match="local Docker socket"):
        rehearsal.require_local_docker()


def test_taxonomy_checks_the_indexed_answer(monkeypatch):
    pairs = {("DSBP-P-000001", "DSBP-P-000002")}

    class Driver:
        def execute_query(self, _, **params):
            assert params["broader"] == "skos_broader"
            assert params["retired"] == "owl_deprecated"
            assert params["database_"] == "neo4j"
            return SimpleNamespace(records=[{"parent": parent, "child": child} for parent, child in pairs])

    assert rehearsal.verify_taxonomy(Driver(), pairs, "_") == 1
    with pytest.raises(ValueError, match="1 missing, 1 extra"):
        rehearsal.verify_taxonomy(Driver(), {("DSBP-P-000002", "DSBP-P-000001")}, "_")


def test_plan_does_not_start_containers_or_keep_login_files(tmp_path, monkeypatch):
    for name in ("run", "pack", "plugins"):
        (tmp_path / name).mkdir()
    work = tmp_path / "work"
    args = SimpleNamespace(bundle=tmp_path / "pack", run=tmp_path / "run", index=tmp_path / "index.json",
                           plugins=tmp_path / "plugins", work=work, preview=True, plan=True)

    def reject_docker(*args, **kwargs):
        raise AssertionError("The file-only plan tried to start Docker.")

    monkeypatch.setattr(rehearsal, "docker", reject_docker)
    monkeypatch.setattr(rehearsal, "verified_inputs",
                        lambda *args, **kwargs: ("a" * 40, {}, {"projection/run-manifest.json": "hash"}))
    monkeypatch.setattr(rehearsal, "stage_plugins", lambda *args: None)
    monkeypatch.setattr(rehearsal.indexed, "OUTPUTS", ("run-manifest.json",))
    monkeypatch.setattr(rehearsal.indexed, "committed_files",
                        lambda *args: {rehearsal.ANSWER: b"parent,child\nDSBP-P-000001,DSBP-P-000002\n"})
    monkeypatch.setattr(rehearsal, "checked_file", lambda *args: b"manifest")

    def checked_plan(command, *, check):
        assert command[-3:] == ["--only", rehearsal.STEPS, "--plan"] and check
        assert (work / "source.env").is_file() and (work / "target.env").is_file()
        assert Path(command[2]).name == "run_projection.py"

    monkeypatch.setattr(rehearsal.subprocess, "run", checked_plan)
    rehearsal.execute(args)
    assert not list(work.glob("*.env"))
    assert (work / "projection" / "run-manifest.json").read_bytes() == b"manifest"
    assert (work / "rehearsal.json").is_file()
