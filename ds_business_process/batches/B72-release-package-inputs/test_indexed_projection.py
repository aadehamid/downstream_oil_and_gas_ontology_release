"""Keep a projection completion record tied to its exact package evidence and outputs."""

from hashlib import sha256
import json
from pathlib import Path

import pytest

import run_indexed_projection as indexed


def digest(data):
    return sha256(data).hexdigest()


@pytest.mark.parametrize("change", [None, "preflight-index", "runner-config", "runner-output"])
def test_completion_binds_projected_files_to_verified_package(tmp_path, monkeypatch, change):
    bundle = tmp_path / "bundle"
    bundle.mkdir()
    source = tmp_path / "project" / "ds_business_process"
    receipt = source / "migration/skills-source.json"
    receipt.parent.mkdir(parents=True)
    receipt.write_text('{"files": []}', encoding="utf-8")
    index_path = bundle / "preview-index.json"
    index_path.write_text("{}", encoding="utf-8")
    shape = bundle / "releases/core/1.0.0-rc.1/shapes.ttl"
    shape.parent.mkdir(parents=True)
    shape.write_text("# Indexed SHACL", encoding="utf-8")
    index = {"commit": "a" * 40, "modules": ["core"], "packageRecords": {
        "core": {"shapes": {"path": shape.relative_to(bundle).as_posix(), "sha256": digest(shape.read_bytes())}},
    }}
    monkeypatch.setattr(indexed.preflight, "PROJECT", source)
    monkeypatch.setattr(indexed.build_index, "verify_index_bytes", lambda *a, **kw: index)
    monkeypatch.setattr(indexed.build_index, "verify_index", lambda *a, **kw: index)
    monkeypatch.setattr(indexed.preflight.skills, "verify", lambda *a, **kw: {})
    calls = []

    def preflight(*args, derived_out, **kwargs):
        derived_out.mkdir()
        (derived_out / "core.ttl").write_bytes(b"# derived")
        (derived_out / "profile.json").write_bytes(b"{}")
        proof = {"sourceIndexSha256": ("0" * 64 if change == "preflight-index"
                                      else digest(index_path.read_bytes())),
                 "skillReceiptSha256": digest(receipt.read_bytes()), "profile": "profile.json",
                 "profileSha256": digest(b"{}"), "files": [{"path": "core.ttl", "sha256": digest(b"# derived")}],
                 "phase": "preview"}
        (derived_out / "derived-inputs.json").write_text(json.dumps(proof), encoding="utf-8")
        return 0

    def driver(argv, **kwargs):
        assert argv[-2:] == ["--only", "project,graph-type"]
        config_file = Path(argv[4])
        config = json.loads(config_file.read_text(encoding="utf-8"))
        calls.append(config)
        assert list(map(Path, config["files"])) == [out / "derived/core.ttl"]
        assert list(map(Path, config["shapes"])) == [out / "source-records/releases/core/1.0.0-rc.1/shapes.ttl"]
        projection = Path(config["out"])
        projection.mkdir()
        for name in indexed.OUTPUTS:
            if name != "loadable.nt" or change != "runner-output":
                (projection / name).write_text(name, encoding="utf-8")
        if change == "runner-config":
            config_file.write_text("{}", encoding="utf-8")

    monkeypatch.setattr(indexed.preflight, "check", preflight)
    monkeypatch.setattr(indexed.subprocess, "run", driver)
    robot = tmp_path / "robot.jar"
    robot.write_bytes(b"fixture")
    out = tmp_path / "out"
    args = (bundle, index_path, tmp_path / "profile", "https://example.org", robot, out)
    completion = out / "indexed-projection.json"
    if change is not None:
        with pytest.raises((ValueError, OSError)):
            indexed.run(*args, preview=True)
        assert not completion.exists()
        assert bool(calls) == (change != "preflight-index")
        return
    indexed.run(*args, preview=True)
    record = json.loads(completion.read_bytes())
    assert record["phase"] == "preview"
    assert record["sourceCommit"] == index["commit"]
    assert record["sourceIndexSha256"] == digest(index_path.read_bytes())
    assert record["outputs"]["projection/loadable.nt"] == digest(b"loadable.nt")
    assert record["robotSha256"] == digest(b"fixture")
    assert record["packageRecords"]["source-records/releases/core/1.0.0-rc.1/shapes.ttl"] == digest(shape.read_bytes())
    with pytest.raises(FileExistsError):
        indexed.run(*args, preview=True)
    assert len(calls) == 1
