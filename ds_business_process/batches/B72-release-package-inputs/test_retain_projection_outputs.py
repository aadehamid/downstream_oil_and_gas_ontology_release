"""Verify the release copies are bound to the selected offline run."""

from hashlib import sha256
import json

import pytest
from rdflib import Graph
from rdflib.namespace import RDF

import retain_projection_outputs as retention


DRIVER_BYTES = f'ROBOT_SHA256 = "{"b" * 64}"\n'.encode()
SKILL_RECEIPT = retention.build_index.document_bytes({
    "files": [{"path": retention.indexed.DRIVER, "sha256": sha256(DRIVER_BYTES).hexdigest()}],
})


PROFILE_BYTES = b"{}"


def tool_hashes():
    return dict.fromkeys(retention.indexed.operator_tool_paths(), "b" * 64)


@pytest.fixture
def receipt_only(monkeypatch):
    monkeypatch.setattr(retention, "verify_selection", lambda *args, **kwargs: SKILL_RECEIPT)
    monkeypatch.setattr(retention.indexed, "committed_projection",
                        lambda index: (PROFILE_BYTES, tool_hashes(), SKILL_RECEIPT))


def make_receipt(root):
    index = json.dumps({
        "preview": True, "commit": "a" * 40, "inputs": [],
        "packageRecords": {"core": {"shapes": {"path": "releases/core/shapes.ttl", "sha256": "b" * 64}}},
    }).encode()
    skill = SKILL_RECEIPT
    source = root / "migration"
    source.mkdir()
    (source / "skills-source.json").write_bytes(skill)
    driver = root / retention.indexed.DRIVER
    driver.parent.mkdir(parents=True)
    driver.write_bytes(DRIVER_BYTES)
    path = root / retention.DESTINATION
    path.mkdir(parents=True)
    inferred = f"<urn:s> <{RDF.type}> <urn:o> .\n".encode()
    (path / retention.INFERRED).write_bytes(inferred)
    receipt = {
        "phase": "preview", "sourceCommit": "a" * 40,
        "derivedInputsSha256": "b" * 64, "runConfigSha256": "b" * 64, "robotSha256": "b" * 64,
        "runtime": {"java": ["java version"], **{key: "test" for key in retention.RUNTIME_FIELDS - {"java"}}},
        "operatorTools": tool_hashes(), "profileSha256": sha256(PROFILE_BYTES).hexdigest(),
        "sourceIndexSha256": sha256(index).hexdigest(),
        "skillReceiptSha256": sha256(skill).hexdigest(),
        "packageRecords": {"source-records/releases/core/shapes.ttl": "b" * 64},
        "steps": list(retention.indexed.STEPS),
        "outputs": {f"projection/{name}": sha256(inferred).hexdigest() for name in retention.indexed.OUTPUTS},
    }
    return index, path, receipt


def test_retained_files_are_checked_and_a_missing_folder_is_unresolved(tmp_path, receipt_only):
    assert retention.verified_retained(tmp_path, b"") == {}
    index, path, receipt = make_receipt(tmp_path)
    (path / retention.RECEIPT).write_bytes(retention.build_index.document_bytes(receipt))
    assert set(retention.verified_retained(tmp_path, index)) == {
        f"{retention.DESTINATION}/{name}" for name in (retention.RECEIPT, retention.INFERRED)
    }
    (path / retention.INFERRED).write_bytes(b"changed")
    with pytest.raises(ValueError, match="inferred RDF differs"):
        retention.verified_retained(tmp_path, index)


@pytest.mark.parametrize("key,value,message", [
    ("sourceCommit", "c" * 40, "does not match"),
    ("sourceIndexSha256", "c" * 64, "does not match"),
    ("phase", "issued", "does not match"),
    ("skillReceiptSha256", "c" * 64, "does not match"),
    ("steps", ["project"], "does not match"),
    ("packageRecords", {}, "does not match"),
    ("outputs", {"../unexpected": "b" * 64}, "complete offline output set"),
    ("robotSha256", "c" * 64, "differs from the staged driver pin"),
    ("runtime", {}, "incomplete tool or input provenance"),
    ("operatorTools", {"unrecognized.py": "a" * 64}, "incomplete tool or input provenance"),
    ("operatorTools", dict.fromkeys(tool_hashes(), "a" * 64), "differ from the selected source commit"),
    ("profileSha256", "c" * 64, "differ from the selected source commit"),
    ("storeReport", {}, "complete, canonical"),
])
def test_retained_projection_rejects_changed_proof(tmp_path, receipt_only, key, value, message):
    index, path, receipt = make_receipt(tmp_path)
    receipt[key] = value
    (path / retention.RECEIPT).write_bytes(retention.build_index.document_bytes(receipt))
    with pytest.raises(ValueError, match=message):
        retention.verified_retained(tmp_path, index)


@pytest.mark.parametrize("modules, selected_preview, preview, problem", [
    ({"core"}, True, True, "complete reference package selection"),
    (retention.build_index.MODULES, False, True, "marked preview index"),
    (retention.build_index.MODULES, True, True, None),
])
def test_selection_checks_phase_and_complete_modules(tmp_path, monkeypatch, modules, selected_preview, preview, problem):
    monkeypatch.setattr(retention.preflight, "PROJECT", tmp_path)
    path = tmp_path / "migration/skills-source.json"
    path.parent.mkdir()
    path.write_bytes(b"receipt")
    index = {"modules": list(modules), "preview": selected_preview}
    monkeypatch.setattr(retention.build_index, "verify_index_bytes", lambda *args, **kwargs: index)
    calls = []
    monkeypatch.setattr(retention.preflight.skills, "verify",
                        lambda release, receipt, **opts: calls.append((release, receipt, opts)))
    if problem:
        with pytest.raises(ValueError, match=problem):
            retention.verify_selection(tmp_path, b"index", preview=preview)
        assert calls == []
    else:
        assert retention.verify_selection(tmp_path, b"index", preview=preview) == b"receipt"
        assert calls == [(tmp_path, path, {"allow_preview": preview})]


def test_retained_projection_directory_rejects_a_store_report(tmp_path, receipt_only):
    index, path, receipt = make_receipt(tmp_path)
    (path / retention.RECEIPT).write_bytes(retention.build_index.document_bytes(receipt))
    (path / "projection-report.json").write_text("{}")
    with pytest.raises(ValueError, match="Unexpected files"):
        retention.verified_retained(tmp_path, index)


def test_transfer_checks_the_recorded_plan_and_rdf_in_a_moved_run(tmp_path, monkeypatch):
    release = tmp_path / "release"
    release.mkdir()
    index_bytes, _, receipt = make_receipt(release)
    index = json.loads(index_bytes)
    content_path = "releases/core/core.ttl"
    graph_iri = retention.build_index.MODULE_NAMESPACE + "core/1.0.0-rc.1"
    data = (f"<{retention.build_index.MODULE_NAMESPACE}core> a <http://www.w3.org/2002/07/owl#Ontology> ; "
            f"<http://www.w3.org/2002/07/owl#versionIRI> <{graph_iri}> .\n").encode()
    asserted = f"<urn:asserted> <{RDF.type}> <urn:category> .\n".encode()
    data += asserted
    (release / content_path).parent.mkdir(parents=True)
    (release / content_path).write_bytes(data)
    index["inputs"] = [{"module": "core", "version": "1.0.0-rc.1", "path": content_path,
                        "sha256": sha256(data).hexdigest()}]
    index["modules"] = ["core"]
    shape = b"# SHACL"
    shape_path = "source-records/releases/core/shapes.ttl"
    index["packageRecords"]["core"]["shapes"]["sha256"] = sha256(shape).hexdigest()
    receipt["packageRecords"][shape_path] = sha256(shape).hexdigest()
    index_bytes = retention.build_index.document_bytes(index)
    receipt["sourceIndexSha256"] = sha256(index_bytes).hexdigest()
    run = tmp_path / "moved"
    run.mkdir()

    def write(name, value):
        path = run / name
        path.parent.mkdir(parents=True, exist_ok=True)
        content = value if isinstance(value, bytes) else retention.build_index.document_bytes(value)
        path.write_bytes(content)
        return sha256(content).hexdigest()

    recorded = tmp_path / "original"
    manifest_settings = {"versions": {"robot": "1.9.10", "reasoner": "ELK (through ROBOT)"},
                         "rule4": "4a", "rule4_reason": "Test profile", "release_exceptions": {}}
    authored = tmp_path / "checkout/ds_business_process" / retention.REFERENCE_PROFILE
    authored.parent.mkdir(parents=True)
    authored.write_bytes(retention.build_index.document_bytes(manifest_settings))
    monkeypatch.setattr(retention.preflight, "PROJECT", tmp_path / "checkout/ds_business_process")
    profile = {**manifest_settings, "packages": {"core": "1.0.0-rc.1"}}
    profile_hash = write("derived/projection-config.json", profile)
    expected_profile = retention.build_index.document_bytes(profile)
    receipt["profileSha256"] = profile_hash
    derived_hash = write("derived/core.ttl", data)
    write(shape_path, shape)
    proof = {"sourceIndexSha256": receipt["sourceIndexSha256"], "skillReceiptSha256": receipt["skillReceiptSha256"],
             "phase": "preview", "preview": True, "sourceCommit": index["commit"], "designExitStatus": 0,
             "authority": "https://example.org", "profile": "projection-config.json", "profileSha256": profile_hash,
             "files": [{"module": "core", "source": content_path, "sourceSha256": sha256(data).hexdigest(),
                        "graph": graph_iri, "path": "core.ttl", "sha256": derived_hash, "minted": 0}]}
    receipt["derivedInputsSha256"] = write("derived/derived-inputs.json", proof)
    config = retention.indexed.offline_config(
        recorded / "projection", recorded / "derived/projection-config.json",
        [recorded / "derived/core.ttl"], [recorded / shape_path], tmp_path / "robot.jar")
    receipt["runConfigSha256"] = write("offline-run.json", config)
    written = {"mode": "files", "default_shapes": False, "catalogs": [],
               "data": [{"path": str(recorded / "derived/core.ttl"), "sha256": derived_hash,
                         "graph": graph_iri, "graph_from": "owl:versionIRI"}],
               "shapes": [{"path": str(recorded / shape_path), "sha256": sha256(shape).hexdigest()}]}
    project = {"inputs": {"../derived/core.ttl": derived_hash}, "shapes": {"../" + shape_path: sha256(shape).hexdigest()},
               **manifest_settings, "shapes_fingerprint": sha256(shape).hexdigest(),
               "loadable_triples": 3, "inferred_triples": 1}
    inferred = f"<urn:s> <{RDF.type}> <urn:o> .\n".encode()
    loadable = b"".join(line + b"\n" for line in sorted(
        Graph().parse(data=data, format="turtle").serialize(format="nt", encoding="utf-8").splitlines()))
    project["input_fingerprint"] = sha256(loadable + inferred).hexdigest()
    for name in retention.indexed.OUTPUTS:
        receipt["outputs"][f"projection/{name}"] = write(f"projection/{name}", b"")
    receipt["outputs"]["projection/merged.ttl"] = write("projection/merged.ttl", data)
    receipt["outputs"]["projection/reasoned.ttl"] = write("projection/reasoned.ttl", data + inferred)
    receipt["outputs"]["projection/loadable.nt"] = write("projection/loadable.nt", loadable)
    receipt["outputs"]["projection/run-manifest.json"] = write("projection/run-manifest.json", written)
    receipt["outputs"]["projection/projection-manifest.json"] = write("projection/projection-manifest.json", project)
    receipt["outputs"]["projection/inferred.nt"] = write("projection/inferred.nt", inferred)
    write("package-index.json", index_bytes)
    write("skills-source.json", SKILL_RECEIPT)
    write(retention.RECEIPT, receipt)
    index_path = release / "preview-index.json"
    index_path.write_bytes(index_bytes)
    monkeypatch.setattr(retention, "verify_selection", lambda *args, **kwargs: SKILL_RECEIPT)
    monkeypatch.setattr(retention.indexed, "committed_projection",
                        lambda index: (expected_profile, tool_hashes(), SKILL_RECEIPT))
    monkeypatch.setattr(retention.indexed, "operator_tools", lambda: receipt["operatorTools"])
    monkeypatch.setattr(retention, "normalized_manifest_settings", lambda *args, **kwargs: manifest_settings)
    saved = release / retention.DESTINATION
    for child in saved.iterdir():
        child.unlink()
    saved.rmdir()

    proof["profileSha256"] = write("derived/projection-config.json", {**profile, "rule4": "4b"})
    receipt["derivedInputsSha256"] = write("derived/derived-inputs.json", proof)
    write(retention.RECEIPT, receipt)
    with pytest.raises(ValueError, match="other than the committed projection profile"):
        retention.retain(run, release, index_path, preview=True)

    proof["profileSha256"] = write("derived/projection-config.json", profile)
    receipt["derivedInputsSha256"] = write("derived/derived-inputs.json", proof)

    changed = f"<urn:x> <{RDF.type}> <urn:o> .\n".encode()
    receipt["outputs"]["projection/inferred.nt"] = write("projection/inferred.nt", changed)
    write(retention.RECEIPT, receipt)
    with pytest.raises(ValueError, match="do not match the projection manifest"):
        retention.retain(run, release, index_path, preview=True)
    assert not saved.exists()

    project["input_fingerprint"] = sha256(loadable + changed).hexdigest()
    receipt["outputs"]["projection/projection-manifest.json"] = write("projection/projection-manifest.json", project)
    write(retention.RECEIPT, receipt)
    with pytest.raises(ValueError, match="differs from the kept inferences of the recorded reasoned graph"):
        retention.retain(run, release, index_path, preview=True)
    assert not saved.exists()

    project["input_fingerprint"] = sha256(loadable + inferred).hexdigest()
    receipt["outputs"]["projection/projection-manifest.json"] = write("projection/projection-manifest.json", project)
    receipt["outputs"]["projection/inferred.nt"] = write("projection/inferred.nt", inferred)
    config["neo4j_env"] = "fixtures.env"
    receipt["runConfigSha256"] = write("offline-run.json", config)
    write(retention.RECEIPT, receipt)
    with pytest.raises(ValueError, match="differs from the file-only plan"):
        retention.retain(run, release, index_path, preview=True)
    assert not saved.exists()

    del config["neo4j_env"]
    receipt["runConfigSha256"] = write("offline-run.json", config)

    receipt["outputs"]["projection/reasoned.ttl"] = write("projection/reasoned.ttl", b"@prefix broken")
    write(retention.RECEIPT, receipt)
    with pytest.raises(ValueError, match="Invalid recorded projection Turtle: projection/reasoned.ttl"):
        retention.retain(run, release, index_path, preview=True)

    project["inferred_triples"] = 0
    project["input_fingerprint"] = sha256(loadable).hexdigest()
    receipt["outputs"]["projection/projection-manifest.json"] = write("projection/projection-manifest.json", project)
    receipt["outputs"]["projection/inferred.nt"] = write("projection/inferred.nt", b"")
    for reasoned in (b"", data.removesuffix(asserted)):
        receipt["outputs"]["projection/reasoned.ttl"] = write("projection/reasoned.ttl", reasoned)
        write(retention.RECEIPT, receipt)
        with pytest.raises(ValueError, match="reasoned graph is empty or omits asserted"):
            retention.retain(run, release, index_path, preview=True)

    project["inferred_triples"] = 1
    project["input_fingerprint"] = sha256(loadable + inferred).hexdigest()
    receipt["outputs"]["projection/projection-manifest.json"] = write("projection/projection-manifest.json", project)
    receipt["outputs"]["projection/inferred.nt"] = write("projection/inferred.nt", inferred)
    receipt["outputs"]["projection/reasoned.ttl"] = write("projection/reasoned.ttl", data + inferred)
    write(retention.RECEIPT, receipt)
    monkeypatch.setattr(retention.indexed, "operator_tools", lambda: {})
    with pytest.raises(ValueError, match="retention checkout differs"):
        retention.retain(run, release, index_path, preview=True)
    monkeypatch.setattr(retention.indexed, "operator_tools", lambda: receipt["operatorTools"])
    assert retention.retain(run, release, index_path, preview=True) == saved
    assert (saved / retention.INFERRED).read_bytes() == inferred
    retained_before = {file.name: file.read_bytes() for file in saved.iterdir()}
    write("projection/inferred.nt", b"broken later run")
    with pytest.raises(ValueError, match="differs from the recorded bytes"):
        retention.retain(run, release, index_path, preview=True)
    assert {file.name: file.read_bytes() for file in saved.iterdir()} == retained_before


def test_canonical_inference_file_can_be_empty():
    assert len(retention.verified_ntriples(b"")) == 0
    with pytest.raises(ValueError, match="sorted canonical triples"):
        retention.verified_ntriples(b"\n")


def test_manifest_normalization_uses_staged_projection_config_rules(tmp_path):
    root = retention.Path(retention.preflight.__file__).resolve().parents[3]
    rows = []
    for name in retention.preflight.CHECKER_TOOLS:
        content = (root / name).read_bytes()
        destination = tmp_path / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(content)
        rows.append({"path": name, "sha256": sha256(content).hexdigest()})
    receipt = json.dumps({"files": rows}).encode()
    profile = {"rule4": "4a", "rule4_reason": "Café",
               "prefixes": {"ex": "https://example.org/"}, "own_namespaces": ["https://example.org/"]}
    settings = retention.normalized_manifest_settings(tmp_path, json.dumps(profile, ensure_ascii=False).encode(), receipt)
    assert settings["versions"] == {} and settings["release_exceptions"] == {}
    assert settings["rule4_reason"] == "Café"
    profile["release_exceptions"] = {"Unknown type <https://example.org/Term>": "Add source type"}
    settings = retention.normalized_manifest_settings(tmp_path, json.dumps(profile, ensure_ascii=False).encode(), receipt)
    assert settings["release_exceptions"] == {"Unknown type ex:Term": "Add source type"}


@pytest.mark.parametrize("use_symlink", (False, True))
def test_manifest_normalization_refuses_scratch_before_probing_the_evidence(
    tmp_path, monkeypatch, use_symlink, make_symlink,
):
    run = tmp_path / "run"
    run.mkdir()
    target = run
    if use_symlink:
        outside = tmp_path / "outside"
        outside.mkdir()
        target = run / "scratch-alias"
        make_symlink(target, outside, target_is_directory=True)
    before = run.stat().st_mtime_ns
    monkeypatch.setenv("TMPDIR", str(target))
    with pytest.raises(ValueError, match="protected input"):
        retention.normalized_manifest_settings(tmp_path / "release", b"{}", b'{"files":[]}', run=run)
    assert run.stat().st_mtime_ns == before
    assert list(run.iterdir()) == ([target] if use_symlink else [])
    if use_symlink:
        assert list(outside.iterdir()) == []
