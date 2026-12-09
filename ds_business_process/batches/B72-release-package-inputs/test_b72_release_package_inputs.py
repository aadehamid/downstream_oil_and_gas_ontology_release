"""Verify the package selection shared by release consumers."""
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import subprocess
import sys

import pytest
from pyshacl import validate
from rdflib import Graph, Namespace
from rdflib.namespace import RDF, RDFS, SH

from compare_bundles import compare


SCRIPT = Path(__file__).with_name("build_index.py")
SPEC = importlib.util.spec_from_file_location("b72_index", SCRIPT)
INDEX = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(INDEX)
COMMIT = "a" * 40
CANDIDATE = "1.0.0-rc.1"


def write_package(tree, module, version, *, dependencies=None, data=None):
    folder = tree / "releases" / module / version
    folder.mkdir(parents=True)
    iri = INDEX.MODULE_NAMESPACE + module
    if data is None:
        data = (f"@prefix owl: <http://www.w3.org/2002/07/owl#> .\n"
                f"<{iri}> a owl:Ontology ; owl:versionIRI <{iri}/{version}> .\n").encode()
    files = {}
    for name in (f"{module}.ttl", "catalog.ttl", "shapes.ttl", "CHANGELOG.md"):
        payload = data if name == f"{module}.ttl" else f"# {module}/{version}/{name}\n".encode()
        (folder / name).write_bytes(payload)
        files[name] = sha256(payload).hexdigest()
    manifest = {"module": module, "version": version, "ontology_iri": iri,
                "version_iri": f"{iri}/{version}", "files": files, "depends_on": dependencies or {}}
    (folder / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    return folder


@pytest.fixture
def full_selection(tmp_path):
    tree = tmp_path / "tree"
    pins = dict.fromkeys(INDEX.MODULES, CANDIDATE)
    for module, version in pins.items():
        dependencies = {} if module == "core" else {"core": version}
        write_package(tree, module, version, dependencies=dependencies)
    return tree, INDEX.release_index(tree, pins, COMMIT)


def comparison_bundle(root, version, commit, *, preview=False, extra_core=b""):
    pins = dict.fromkeys(INDEX.MODULES, version)
    for module in pins:
        dependencies = {} if module == "core" else {"core": version}
        folder = write_package(root, module, version, dependencies=dependencies)
        if module == "core" and extra_core:
            data = folder / "core.ttl"
            data.write_bytes(data.read_bytes() + extra_core)
            manifest = folder / "manifest.json"
            metadata = json.loads(manifest.read_bytes())
            metadata["files"][data.name] = sha256(data.read_bytes()).hexdigest()
            manifest.write_text(json.dumps(metadata), encoding="utf-8")
    index = INDEX.release_index(root, pins, commit)
    if preview:
        index["preview"] = True
    name = "preview-index.json" if preview else "package-index.json"
    (root / name).write_bytes(INDEX.document_bytes(index))


def test_preview_comparison_names_exact_changes_and_refuses_tampered_bundle(tmp_path):
    before, after = tmp_path / "previous", tmp_path / "proposed"
    comparison_bundle(before, CANDIDATE, COMMIT, preview=True)
    comparison_bundle(after, CANDIDATE, "b" * 40, preview=True, extra_core=b"# corrected Core\n")
    result = compare(before, after, preview=True)
    assert result["previousCommit"] == COMMIT
    assert result["proposedCommit"] == "b" * 40
    assert result["previousIndexSha256"] == sha256((before / "preview-index.json").read_bytes()).hexdigest()
    assert result["proposedIndexSha256"] == sha256((after / "preview-index.json").read_bytes()).hexdigest()
    assert result["changedBundleFiles"] == []
    assert result["changedModules"] == {
        "core": {"previousVersion": CANDIDATE, "proposedVersion": CANDIDATE, "changedFiles": ["core.ttl"]},
    }

    graph = after / "releases/core" / CANDIDATE / "core.ttl"
    graph.write_bytes(graph.read_bytes() + b"# unreviewed bytes\n")
    with pytest.raises(ValueError, match="Manifest hash does not match"):
        compare(before, after, preview=True)


def test_issued_comparison_refuses_reissued_package_bytes(tmp_path):
    before, after = tmp_path / "previous", tmp_path / "proposed"
    comparison_bundle(before, "1.0.0", COMMIT)
    assert compare(before, before)["changedModules"] == {}
    comparison_bundle(after, "1.0.0", "b" * 40, extra_core=b"# changed issued Core\n")
    with pytest.raises(ValueError, match="issued package 1.0.0 changed"):
        compare(before, after)


def test_correction_plan_reads_issued_index_without_writing_the_bundle(tmp_path):
    before = tmp_path / "previous"
    comparison_bundle(before, "1.0.0", COMMIT)
    original = {file: file.read_bytes() for file in before.rglob("*") if file.is_file()}
    command = [sys.executable, str(SCRIPT.with_name("package_impact.py")), "core", "--from-issued", str(before)]
    result = subprocess.run(command, check=True, capture_output=True, text=True)
    source, *rows = result.stdout.splitlines()
    assert source == f"# Previous issued Git commit {COMMIT}"
    assert dict(row.split() for row in rows) == dict.fromkeys(INDEX.MODULES, "1.0.1-correction.1")
    assert {file: file.read_bytes() for file in before.rglob("*") if file.is_file()} == original

    graph = before / "releases/core/1.0.0/core.ttl"
    graph.write_bytes(graph.read_bytes() + b"# altered bytes\n")
    result = subprocess.run(command, check=False, capture_output=True, text=True)
    assert result.returncode == 1
    assert result.stdout == ""
    assert "Manifest hash does not match" in result.stderr


def test_ordinary_release_plan_cli_names_the_selected_version_and_dependent_patches(tmp_path):
    before = tmp_path / "previous"
    comparison_bundle(before, "1.0.0", COMMIT)
    command = [sys.executable, str(SCRIPT.with_name("package_impact.py")), "core", "--from-issued", str(before)]
    result = subprocess.run([*command, "--issued-version", "1.1.0"], check=True, capture_output=True, text=True)
    source, *rows = result.stdout.splitlines()
    assert source == f"# Previous issued Git commit {COMMIT}"
    assert dict(row.split() for row in rows) == {**dict.fromkeys(INDEX.MODULES, "1.0.1"), "core": "1.1.0"}


def test_upgrade_orders_issued_corrections_and_preview_revisions_numerically(tmp_path):
    before, after = tmp_path / "previous", tmp_path / "proposed"
    comparison_bundle(before, "1.0.0", COMMIT)
    comparison_bundle(after, "1.0.0-correction.1", "b" * 40)
    assert compare(before, after, upgrade=True)["changedModules"]["core"]["proposedVersion"] == "1.0.0-correction.1"
    assert compare(after, before)["changedModules"]["core"]["proposedVersion"] == "1.0.0"
    with pytest.raises(ValueError, match="must advance beyond"):
        compare(after, before, upgrade=True)

    preview_before, preview_after = tmp_path / "old-preview", tmp_path / "new-preview"
    comparison_bundle(preview_before, "1.0.0-rc.9", COMMIT, preview=True)
    comparison_bundle(preview_after, "1.0.0-rc.10", "b" * 40, preview=True)
    assert compare(preview_before, preview_after, preview=True, upgrade=True)["changedModules"]["core"][
        "proposedVersion"
    ] == "1.0.0-rc.10"


def test_preview_upgrade_refuses_changed_bytes_at_an_unchanged_pin(tmp_path):
    before, after = tmp_path / "previous", tmp_path / "proposed"
    comparison_bundle(before, CANDIDATE, COMMIT, preview=True)
    comparison_bundle(after, CANDIDATE, "b" * 40, preview=True, extra_core=b"# changed preview\n")
    with pytest.raises(ValueError, match="must advance beyond"):
        compare(before, after, preview=True, upgrade=True)


def test_issued_comparison_refuses_unmarked_candidate_versions(tmp_path):
    bundle = tmp_path / "unmarked"
    comparison_bundle(bundle, CANDIDATE, COMMIT)
    with pytest.raises(ValueError, match="requires issued package versions"):
        compare(bundle, bundle)


def test_index_binds_all_graphs_and_exact_manifest_bytes(full_selection):
    tree, document = full_selection
    assert document["modules"] == sorted(INDEX.MODULES)
    assert INDEX.verify_index(tree, document) == document
    for row in document["inputs"]:
        records = [row, *document["packageRecords"][row["module"]].values()]
        assert len(records) == 4
        for source in records:
            assert sha256((tree / source["path"]).read_bytes()).hexdigest() == source["sha256"]


@pytest.mark.parametrize("marker", [False, None, 1, "true"])
def test_preview_requires_a_true_marker_and_explicit_permission(tmp_path, marker):
    write_package(tmp_path, "core", CANDIDATE)
    document = INDEX.release_index(tmp_path, {"core": CANDIDATE}, COMMIT)
    with pytest.raises(ValueError, match="complete package selection"):
        INDEX.verify_index(tmp_path, document, allow_preview=True)
    with pytest.raises(ValueError, match="preview marker"):
        INDEX.verify_index(tmp_path, {**document, "preview": marker}, allow_preview=True)
    document["preview"] = True
    with pytest.raises(ValueError, match="Use --preview"):
        INDEX.verify_index(tmp_path, document)
    assert INDEX.verify_index(tmp_path, document, allow_preview=True) == document


def test_preview_refuses_an_issued_or_mixed_selection(tmp_path):
    write_package(tmp_path, "core", "1.0.0")
    document = INDEX.release_index(tmp_path, {"core": "1.0.0"}, COMMIT)
    with pytest.raises(ValueError, match="candidate package versions"):
        INDEX.verify_index(tmp_path, {**document, "preview": True}, allow_preview=True)
    write_package(tmp_path, "party", CANDIDATE)
    with pytest.raises(ValueError, match="cannot mix"):
        INDEX.release_index(tmp_path, {"core": "1.0.0", "party": CANDIDATE}, COMMIT)


@pytest.mark.parametrize("field", ["shapes", "catalog"])
def test_package_manifest_cannot_hide_unreviewed_support(full_selection, field):
    tree, reviewed = full_selection
    selected = reviewed["packageRecords"]["core"]
    changed = tree / selected[field]["path"]
    changed.write_bytes(changed.read_bytes() + b"# New statements\n")
    with pytest.raises(ValueError, match="Manifest hash does not match"):
        INDEX.verify_index(tree, reviewed)
    manifest_path = tree / selected["manifest"]["path"]
    manifest = json.loads(manifest_path.read_bytes())
    manifest["files"][changed.name] = sha256(changed.read_bytes()).hexdigest()
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(ValueError, match="differ from the reviewed package index"):
        INDEX.verify_index(tree, reviewed)


@pytest.mark.parametrize(("key", "value", "error"), [
    ("version_iri", "urn:other-package", "identity does not match"),
    ("depends_on", {"core": "1.0.0"}, "dependencies do not match"),
])
def test_package_identity_and_dependencies_are_checked(full_selection, key, value, error):
    tree, reviewed = full_selection
    manifest_path = tree / reviewed["packageRecords"]["party"]["manifest"]["path"]
    manifest = json.loads(manifest_path.read_bytes())
    manifest[key] = value
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(ValueError, match=error):
        INDEX.verify_index(tree, reviewed)


def test_unselected_package_and_symlinked_input_are_rejected(tmp_path):
    core = write_package(tmp_path, "core", CANDIDATE)
    unselected = write_package(tmp_path, "party", CANDIDATE)
    pins = {"core": CANDIDATE}
    with pytest.raises(ValueError, match="outside selected packages: party"):
        INDEX.release_index(tmp_path, pins, COMMIT)
    unselected.parent.rename(tmp_path / "outside")
    file = core / "core.ttl"
    moved = file.rename(tmp_path / "original.ttl")
    try:
        file.symlink_to(moved)
    except OSError:
        pytest.skip("This workstation does not allow symlinks.")
    with pytest.raises(ValueError, match="regular file"):
        INDEX.release_index(tmp_path, pins, COMMIT)


@pytest.mark.parametrize("directory", ["archive", "PREVIOUS", "history", "party"])
def test_empty_unselected_directories_are_not_release_packages(tmp_path, directory):
    write_package(tmp_path, "core", CANDIDATE)
    (tmp_path / "releases" / directory).mkdir()
    with pytest.raises(ValueError, match=f"outside selected packages: {directory}"):
        INDEX.release_index(tmp_path, {"core": CANDIDATE}, COMMIT)


@pytest.mark.parametrize("name", ["previous/README.md", "core/CHANGELOG-2.0.0.md", "release-history.csv"])
def test_archive_files_cannot_enter_the_active_package_tree(tmp_path, name):
    write_package(tmp_path, "core", CANDIDATE)
    archive = tmp_path / "releases" / name
    archive.parent.mkdir(parents=True, exist_ok=True)
    archive.write_text("Earlier release material")
    with pytest.raises(ValueError, match="outside selected packages"):
        INDEX.release_index(tmp_path, {"core": CANDIDATE}, COMMIT)


def test_file_only_projection_recipe_uses_same_inputs(full_selection, tmp_path):
    tree, reviewed = full_selection
    template = tmp_path / "template.json"
    run = tmp_path / "run.json"
    settings = {"projection_config": "projection.json", "out": "output"}
    template.write_text(json.dumps(settings), encoding="utf-8")
    result = INDEX.projection_run(reviewed, tree, template, run)
    assert result["candidate"] is True
    assert result["data"] == ["tree/" + row["path"] for row in reviewed["inputs"]]
    assert result["shapes"] == ["tree/" + reviewed["packageRecords"][m]["shapes"]["path"]
                                for m in reviewed["modules"]]
    assert result["release_graphs"] == ["shapes", "catalog"]
    with pytest.raises(ValueError, match="complete unmarked"):
        INDEX.projection_run({**reviewed, "preview": True}, tree, template, run)
    for forbidden in ("jena", "neo4j_env", "databricks"):
        template.write_text(json.dumps({**settings, forbidden: "unused"}), encoding="utf-8")
        with pytest.raises(ValueError, match="does not allow these store settings"):
            INDEX.projection_run(reviewed, tree, template, run)


def test_cli_retains_byte_exact_index_and_protects_package_files(tmp_path):
    tree = tmp_path / "tree"
    package = write_package(tree, "core", CANDIDATE)
    pins = tmp_path / "pins.txt"
    pins.write_text(f"core {CANDIDATE}\n", encoding="utf-8")
    index_path = tmp_path / "index.json"
    command = [sys.executable, str(SCRIPT), "--source", str(tree), "--pins", str(pins),
               "--commit", COMMIT, "--preview", "--out"]
    subprocess.run([*command, str(index_path)], check=True, capture_output=True)
    subprocess.run([*command, str(index_path), "--verify"], check=True, capture_output=True)
    crlf = index_path.read_bytes().replace(b"\n", b"\r\n")
    index_path.write_bytes(crlf)
    stale = subprocess.run([*command, str(index_path), "--verify"], capture_output=True)
    assert stale.returncode != 0 and b"Selection changed" in stale.stderr
    assert index_path.read_bytes() == crlf
    protected = package / "core.ttl"
    original = protected.read_bytes()
    refused = subprocess.run([*command, str(protected)], capture_output=True)
    assert refused.returncode != 0 and b"protected input" in refused.stderr
    assert protected.read_bytes() == original


def test_generated_candidate_inputs_reach_the_projection_driver(full_selection, tmp_path, monkeypatch):
    tree, reviewed = full_selection
    pins = tmp_path / "pins.txt"
    pins.write_text("".join(f"{module} {CANDIDATE}\n" for module in reviewed["modules"]), encoding="utf-8")
    template = tmp_path / "template.json"
    template.write_text(json.dumps({
        "projection_config": "projection.json", "out": "output", "robot_jar": "robot.jar",
    }), encoding="utf-8")
    (tmp_path / "robot.jar").touch()
    projection = tmp_path / "projection.json"
    projection.write_text(json.dumps({"packages": dict.fromkeys(reviewed["modules"], CANDIDATE)}), encoding="utf-8")
    run = tmp_path / "run.json"
    index = tmp_path / "index.json"
    subprocess.run([sys.executable, str(SCRIPT), "--source", str(tree), "--pins", str(pins),
                    "--commit", COMMIT, "--out", str(index), "--store-template", str(template),
                    "--store-run", str(run)], check=True, capture_output=True)
    assert json.loads(index.read_bytes()) == reviewed
    runner = SCRIPT.resolve().parents[3] / "skills/ontology-to-lpg/scripts/run_projection.py"
    command = [sys.executable, str(runner), "--config", str(run), "--only", "project", "--plan"]
    plan = subprocess.run(command, capture_output=True, text=True, check=True)
    assert "project: runs" in plan.stdout
    monkeypatch.syspath_prepend(str(runner.parent))
    runner_spec = importlib.util.spec_from_file_location("b72_projection_driver", runner)
    module = importlib.util.module_from_spec(runner_spec)
    runner_spec.loader.exec_module(module)
    config = module.read_config(run)
    driver = module.Driver(config)
    assert driver.data == [str(tree / row["path"]) for row in reviewed["inputs"]]
    assert driver.shapes == [str(tree / reviewed["packageRecords"][name]["shapes"]["path"])
                             for name in reviewed["modules"]]
    projection.write_text(json.dumps({"packages": {"core": CANDIDATE}}), encoding="utf-8")
    with pytest.raises(module.Failed, match="has a release .* but no pin"):
        module.Driver(config)
    assert not Path(config["out"]).exists()


@pytest.mark.parametrize("name", INDEX.BUNDLE_FILES)
def test_reviewed_index_binds_top_level_bundle_files(tmp_path, name):
    pins = {"core": CANDIDATE}
    write_package(tmp_path, "core", CANDIDATE)
    file = tmp_path / name
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_bytes(b"reviewed")
    document = {**INDEX.release_index(tmp_path, pins, COMMIT), "preview": True}
    reviewed = INDEX.document_bytes(document)
    assert INDEX.verify_index_bytes(tmp_path, reviewed, allow_preview=True) == document
    with pytest.raises(ValueError, match="exact bytes"):
        INDEX.verify_index_bytes(tmp_path, reviewed.replace(b"  ", b" "), allow_preview=True)
    file.write_bytes(b"changed")
    with pytest.raises(ValueError, match="differ from the reviewed"):
        INDEX.verify_index_bytes(tmp_path, reviewed, allow_preview=True)
    file.unlink()
    with pytest.raises(ValueError, match="differ from the reviewed"):
        INDEX.verify_index_bytes(tmp_path, reviewed, allow_preview=True)


def test_bundle_outputs_cannot_overwrite_other_inputs_or_use_links(tmp_path):
    bundle = tmp_path / "bundle"
    write_package(bundle, "core", CANDIDATE)
    pins = bundle / "pins.txt"
    pins.write_text(f"core {CANDIDATE}\n", encoding="utf-8")
    command = [sys.executable, str(SCRIPT), "--source", str(bundle), "--pins", str(pins),
               "--commit", COMMIT, "--preview", "--out"]
    notice = bundle / "APQC-NOTICE.txt"
    extra = bundle / "other.txt"
    for path in (notice, extra):
        path.write_bytes(b"keep")
        attempted = subprocess.run([*command, str(path)], capture_output=True)
        assert attempted.returncode and b"protected" in attempted.stderr
        assert path.read_bytes() == b"keep"

    target = bundle / "package-index.json"
    subprocess.run([*command, str(target)], check=True, capture_output=True)
    link = tmp_path / "linked-index.json"
    try:
        link.symlink_to(target)
    except OSError:
        pytest.skip("This workstation does not allow symlinks.")
    attempted = subprocess.run([*command, str(link), "--verify"], capture_output=True)
    assert attempted.returncode and b"protected input" in attempted.stderr
    with pytest.raises(ValueError, match="regular file"):
        INDEX.verify_reviewed_index(bundle, link, allow_preview=True)


def test_case_sensitive_files_can_have_distinct_paths(tmp_path):
    lower = tmp_path / "index.json"
    upper = tmp_path / "INDEX.json"
    lower.touch()
    upper.touch()
    if lower.samefile(upper):
        pytest.skip("This volume uses case-insensitive file names.")
    assert not INDEX.same_path(lower, upper)


def replace_package_file(file, content):
    file.write_text(content, encoding="utf-8")
    manifest = file.with_name("manifest.json")
    document = json.loads(manifest.read_bytes())
    document["files"][file.name] = sha256(file.read_bytes()).hexdigest()
    manifest.write_text(json.dumps(document), encoding="utf-8")


def test_combined_shapes_apply_core_targets_to_data_product(full_selection, tmp_path):
    tree, reviewed = full_selection
    pins = {row["module"]: row["version"] for row in reviewed["inputs"]}
    core = tree / reviewed["packageRecords"]["core"]["shapes"]["path"]
    product = tree / next(row["path"] for row in reviewed["inputs"] if row["module"] == "data-product")
    index = tmp_path / "index.json"

    replace_package_file(core, """
        @prefix sh: <http://www.w3.org/ns/shacl#> .
        @prefix dct: <http://purl.org/dc/terms/> .
        <urn:test:source> a sh:NodeShape ;
            sh:targetObjectsOf dct:references ;
            sh:class dct:BibliographicResource .
    """)
    header = '<urn:test:data-product> <http://purl.org/dc/terms/references> <urn:test:version> .\n'
    record = '<urn:test:version> a <http://purl.org/dc/terms/BibliographicResource> .\n'
    cmd = [sys.executable, str(SCRIPT.with_name("check_combined_shapes.py")),
           "--release-tree", str(tree), "--index", str(index), "--preview"]
    replace_package_file(product, header + record)
    index.write_bytes(INDEX.document_bytes({**INDEX.release_index(tree, pins, COMMIT), "preview": True}))
    passing = subprocess.run(cmd, capture_output=True, text=True)
    assert passing.returncode == 0, passing.stderr
    replace_package_file(product, header)
    index.write_bytes(INDEX.document_bytes({**INDEX.release_index(tree, pins, COMMIT), "preview": True}))
    failing = subprocess.run(cmd, capture_output=True, text=True)
    assert failing.returncode == 1
    assert "Violation on urn:test:version" in failing.stderr


def test_package_shape_check_requires_a_declared_dependency(full_selection, tmp_path):
    tree, original = full_selection
    pins = {row["module"]: row["version"] for row in original["inputs"]}
    root = tree / "releases"
    core = root / "core" / CANDIDATE
    product = root / "data-product" / CANDIDATE
    replace_package_file(core / "core.ttl", '<urn:test:required> a <urn:test:Resource> .')
    replace_package_file(product / "data-product.ttl", '<urn:test:uses> <urn:test:requires> <urn:test:required> .')
    replace_package_file(product / "shapes.ttl", """
        @prefix sh: <http://www.w3.org/ns/shacl#> .
        <urn:test:dependency> a sh:NodeShape ;
            sh:targetObjectsOf <urn:test:requires> ;
            sh:class <urn:test:Resource> .
    """)
    index = tmp_path / "index.json"
    cmd = [sys.executable, str(SCRIPT.with_name("check_combined_shapes.py")),
           "--release-tree", str(tree), "--index", str(index), "--preview"]

    def replay(*flags):
        reviewed = {**INDEX.release_index(tree, pins, COMMIT), "preview": True}
        index.write_bytes(INDEX.document_bytes(reviewed))
        return subprocess.run([*cmd, *flags], capture_output=True, text=True)

    result = replay("--package-closures")
    assert result.returncode == 0, result.stderr
    manifest = product / "manifest.json"
    document = json.loads(manifest.read_bytes())
    document["depends_on"].clear()
    manifest.write_text(json.dumps(document), encoding="utf-8")
    result = replay()
    assert result.returncode == 0, result.stderr
    result = replay("--package-closures")
    assert result.returncode == 1
    assert "data-product" in result.stderr and "Violation on urn:test:required" in result.stderr


def test_combined_reference_shapes_detect_legacy_cross_module_defects():
    from assemble_preview import MODULE_DIR, core_stage

    shapes = Graph()
    data = Graph()
    for module in sorted(INDEX.MODULES):
        graph = Graph().parse(MODULE_DIR / module / f"{module}.ttl")
        data += core_stage.prepare_core(graph) if module == "core" else graph
        shapes.parse(MODULE_DIR / module / f"{module}-shapes.ttl")
    data.parse(MODULE_DIR.parent / "batches/B60-data-product/fixtures/data-products.ttl")
    conforms, _, message = validate(data, shacl_graph=shapes, advanced=True)
    assert conforms, message

    dsbp = Namespace("https://w3id.org/ds-bp/ontology/")
    fixture = Namespace("https://example.org/data-product-fixture/")
    invalid_product = fixture.unknownProduct
    data.add((fixture.reviewProcess, dsbp.produces, invalid_product))
    for parent in (dsbp.Person, dsbp.Organization):
        data.add((fixture[f"CustomerUnder{parent.split('/')[-1]}"], RDFS.subClassOf, parent))
    conforms, report, message = validate(data, shacl_graph=shapes, advanced=True)
    assert not conforms, message
    results = list(report.subjects(RDF.type, SH.ValidationResult))
    assert len(results) == 3
    product = Namespace(str(dsbp) + "modules/data-product/shapes/")
    produces, = (rule for rule in shapes.objects(product.ProcessDataProductLinks, SH.property)
                 if (rule, SH.path, dsbp.produces) in shapes)
    customer = Namespace(str(dsbp) + "modules/party/shapes/").NoCustomerSubclass
    assert {
        tuple(report.value(result, field) for field in (SH.focusNode, SH.sourceShape, SH.resultPath,
                                                        SH.value, SH.sourceConstraintComponent, SH.resultSeverity))
        for result in results
    } == {
        (fixture.reviewProcess, produces, dsbp.produces, invalid_product, SH.ClassConstraintComponent, SH.Violation),
        (fixture.CustomerUnderPerson, customer, None, fixture.CustomerUnderPerson, SH.SPARQLConstraintComponent,
         SH.Violation),
        (fixture.CustomerUnderOrganization, customer, None, fixture.CustomerUnderOrganization,
         SH.SPARQLConstraintComponent, SH.Violation),
    }



@pytest.fixture
def projection_tools(monkeypatch, tmp_path):
    import projection_preflight as preflight

    project = tmp_path / "source" / "ds_business_process"
    receipt = project / "migration" / "skills-source.json"
    receipt.parent.mkdir(parents=True)
    monkeypatch.setattr(preflight, "PROJECT", project)
    return preflight, receipt


def install_projection_tools(tree, receipt, paths, *, preview, contents=None):
    files = []
    for name in sorted(paths):
        path = tree / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes((contents or {}).get(name, b"# fixture tool\n"))
        files.append({"path": name, "sha256": sha256(path.read_bytes()).hexdigest(), "mode": "100644"})
    content = INDEX.document_bytes({"preview": preview, "files": files})
    receipt.write_bytes(content)
    assembled = tree / "migration" / "skills-source.json"
    assembled.parent.mkdir(exist_ok=True)
    assembled.write_bytes(content)


def test_projection_preflight_uses_only_verified_inputs(full_selection, tmp_path, monkeypatch, projection_tools):
    preflight, receipt = projection_tools
    tree, reviewed = full_selection
    reviewed["preview"] = True
    index = tmp_path / "index.json"
    index.write_bytes(INDEX.document_bytes(reviewed))
    profile = tmp_path / "profile.json"
    profile.write_text('{"rule4": "4a"}', encoding="utf-8")
    install_projection_tools(tree, receipt, preflight.CHECKER_TOOLS, preview=True)
    calls = []

    def run(root, script, args):
        config = Path(args[args.index("--config") + 1])
        assert json.loads(config.read_bytes())["packages"] == dict.fromkeys(INDEX.MODULES, CANDIDATE)
        assert script == root / preflight.CHECKER
        assert root != tree
        assert "--candidate" in args
        assert [Path(path) for path in args[-len(INDEX.MODULES):]] == [
            root / row["path"] for row in reviewed["inputs"]
        ]
        assert [Path(args[i + 1]) for i, value in enumerate(args) if value == "--shapes"] == [
            root / reviewed["packageRecords"][module]["shapes"]["path"] for module in reviewed["modules"]
        ]
        assert (root / preflight.CHECKER).read_bytes() == (tree / preflight.CHECKER).read_bytes()
        calls.append(args)
        return 1

    monkeypatch.setattr(preflight, "run_check", run)
    with pytest.raises(ValueError, match="Use --preview"):
        preflight.check(tree, index, profile)
    assert preflight.check(tree, index, profile, preview=True) == 1
    (tree / reviewed["inputs"][0]["path"]).write_text("# edited\n", encoding="utf-8")
    with pytest.raises(ValueError, match="Manifest hash does not match"):
        preflight.check(tree, index, profile, preview=True)
    assert len(calls) == 1


def test_projection_refuses_profile_drift(full_selection, tmp_path, monkeypatch,
                                                                    projection_tools):
    preflight, receipt = projection_tools
    tree, document = full_selection
    source = tmp_path / "operator"
    source.mkdir()
    index = source / "index.json"
    index.write_bytes(INDEX.document_bytes(document))
    profile = source / "profile.json"
    profile.write_text("{}", encoding="utf-8")
    install_projection_tools(tree, receipt, preflight.CHECKER_TOOLS, preview=False)

    def changed_profile(root, script, args):
        profile.write_text('{"rule4": "4a"}', encoding="utf-8")
        return 0

    monkeypatch.setattr(preflight, "run_check", changed_profile)
    with pytest.raises(ValueError, match="projection profile changed"):
        preflight.check(tree, index, profile, candidate=True)


def test_operator_inputs_accept_directory_aliases_and_require_regular_files(tmp_path):
    source = tmp_path / "operator"
    source.mkdir()
    profile = source / "profile.json"
    profile.write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError, match="existing directory"):
        INDEX.read_operator_file(profile / "absent")
    alias = tmp_path / "alias"
    leaf = source / "profile-link"
    try:
        alias.symlink_to(source, target_is_directory=True)
        leaf.symlink_to(profile)
    except OSError:
        pytest.skip("This workstation does not allow symlinks.")
    assert INDEX.read_operator_file(alias / profile.name) == b"{}"
    with pytest.raises(ValueError, match="Expected a regular file"):
        INDEX.read_operator_file(alias / leaf.name)


def test_projection_preflight_requires_candidate_and_reviewed_tools(full_selection, tmp_path, projection_tools):
    preflight, receipt = projection_tools
    tree, document = full_selection
    index = tmp_path / "candidate-index.json"
    index.write_bytes(INDEX.document_bytes(document))
    profile = tmp_path / "profile.json"
    profile.write_text("{}", encoding="utf-8")
    install_projection_tools(tree, receipt, preflight.CHECKER_TOOLS, preview=True)

    with pytest.raises(ValueError, match="Use --candidate"):
        preflight.check(tree, index, profile)
    with pytest.raises(ValueError, match="marked preview"):
        preflight.check(tree, index, profile, preview=True)
    with pytest.raises(ValueError, match="preview skill receipt"):
        preflight.check(tree, index, profile, candidate=True)
    install_projection_tools(tree, receipt, preflight.CHECKER_TOOLS, preview=False)
    with pytest.raises(ValueError, match="outside|protected"):
        with pytest.MonkeyPatch.context() as env:
            env.setenv("TMPDIR", str(tree))
            preflight.check(tree, index, profile, candidate=True)
    for name in preflight.CHECKER_TOOLS - {preflight.CHECKER}:
        (tree / name).unlink()
    install_projection_tools(tree, receipt, {preflight.CHECKER}, preview=False)
    with pytest.raises(ValueError, match="omits tools"):
        preflight.check(tree, index, profile, candidate=True)


def test_projection_runner_distinguishes_findings_from_execution_failure(tmp_path, monkeypatch):
    import projection_preflight as preflight

    monkeypatch.chdir(tmp_path)
    checker = Path("checker.py")
    scratch = tmp_path / "scratch"
    scratch.mkdir()
    checker.write_text(
        "from pathlib import Path\nimport sys\ndef main(args):\n"
        "    assert sys.flags.isolated and sys.dont_write_bytecode and sys.flags.utf8_mode\n"
        "    assert Path.cwd() == Path(args[0])\n    return 1\n", encoding="utf-8")
    assert preflight.run_check(scratch, checker, [str(scratch)]) == 1
    for body in ("raise RuntimeError('fixture checker failure')", "raise SystemExit()", "raise SystemExit(1)",
                 "return None", "return False", "return '1'", "return 256", "return 257"):
        checker.write_text(f"def main(args):\n    {body}\n", encoding="utf-8")
        with pytest.raises(ValueError, match="did not complete its check"):
            preflight.run_check(scratch, checker, [])


@pytest.mark.parametrize("phase,version,flag,expected", [
    ("preview", CANDIDATE, "--preview", 1),
    ("candidate", CANDIDATE, "--candidate", 0),
    ("issued", "1.0.0", None, 0),
])
def test_projection_cli_checks_the_phase_and_binds_derived_output(
        tmp_path, monkeypatch, projection_tools, phase, version, flag, expected):
    from assemble_preview import REPO

    preflight, receipt = projection_tools
    tree = tmp_path / "bundle"
    pins = dict.fromkeys(INDEX.MODULES, version)
    for module in pins:
        iri = INDEX.MODULE_NAMESPACE + module
        data = (f"@prefix owl: <http://www.w3.org/2002/07/owl#> .\n"
                f"<{iri}> a owl:Ontology ; owl:versionIRI <{iri}/{version}> .\n")
        if module == "core":
            data += "<urn:fixture:owner> <urn:fixture:link> _:node .\n"
        write_package(tree, module, version, data=data.encode())
    document = INDEX.release_index(tree, pins, COMMIT)
    if phase == "preview":
        document["preview"] = True
    index = tmp_path / "index.json"
    index.write_bytes(INDEX.document_bytes(document))
    profile = tmp_path / "profile.json"
    profile.write_text("{}", encoding="utf-8")
    output = tmp_path / "derived"
    tools = preflight.CHECKER_TOOLS | {preflight.SHACL_CHECKER, preflight.derived.SKOLEMIZER}
    install_projection_tools(tree, receipt, tools, preview=phase == "preview", contents={
        preflight.CHECKER: (
            "from pathlib import Path\n"
            "def main(args):\n"
            "    assert '--releases' not in args and '--candidate' not in args\n"
            "    core = next(Path(arg) for arg in args if Path(arg).name == 'core.ttl')\n"
            "    assert core.parent.name == 'data'\n"
            "    assert b'https://example.org/.well-known/genid/' in core.read_bytes()\n"
            f"    return {expected}\n"
        ).encode(),
        preflight.SHACL_CHECKER: (REPO / preflight.SHACL_CHECKER).read_bytes(),
        preflight.derived.SKOLEMIZER: (REPO / preflight.derived.SKOLEMIZER).read_bytes(),
    })
    args = ["projection_preflight.py", "--release-tree", str(tree), "--index", str(index),
            "--profile", str(profile), "--skolem-authority", "https://example.org", "--derived-out", str(output)]
    monkeypatch.setattr(sys, "argv", args + ([flag] if flag else []))
    assert preflight.main() == expected
    manifest = json.loads((output / "derived-inputs.json").read_bytes())
    assert (manifest["phase"], manifest["preview"], manifest["designExitStatus"]) == (phase, phase == "preview", expected)
    assert manifest["sourceIndexSha256"] == sha256(index.read_bytes()).hexdigest()
    assert json.loads((output / manifest["profile"]).read_bytes())["packages"] == pins
    assert sum(row["minted"] for row in manifest["files"]) == 1
    assert len(manifest["files"]) == len(pins)
    for row in manifest["files"]:
        assert sha256((output / row["path"]).read_bytes()).hexdigest() == row["sha256"]
    monkeypatch.setattr(sys, "argv", args + ["--preview", "--candidate"])
    with pytest.raises(SystemExit) as error:
        preflight.main()
    assert error.value.code == 2


def test_projection_publishes_only_verified_files_and_keeps_the_effective_profile(tmp_path):
    import projection_preflight as preflight

    stage = tmp_path / "stage"
    stage.mkdir()
    (stage / "core.ttl").write_bytes(b"# derived fixture\n")
    records = [{"path": "core.ttl", "sha256": sha256((stage / "core.ttl").read_bytes()).hexdigest()}]
    profile = b'{"packages":{"core":"1.0.0-rc.1"}}\n'
    manifest = {"profile": "projection-config.json", "profileSha256": sha256(profile).hexdigest()}
    output = tmp_path / "derived"
    unexpected = stage / "unknown.ttl"
    unexpected.write_bytes(b"")
    with pytest.raises(ValueError, match="inventory changed"):
        preflight.publish(stage, output, records, profile, manifest)
    assert not output.exists()
    unexpected.unlink()
    output.mkdir()
    with pytest.raises(FileExistsError):
        preflight.publish(stage, output, records, profile, manifest)
    assert not list(output.iterdir())
    output.rmdir()
    preflight.publish(stage, output, records, profile, manifest)
    assert {path.name for path in output.iterdir()} == {"core.ttl", "projection-config.json", "derived-inputs.json"}
    assert sha256((output / manifest["profile"]).read_bytes()).hexdigest() == manifest["profileSha256"]

@pytest.mark.parametrize("class_name,direct,inverse", [
    ("Leg", ("benchmark",), ("leg",)),
    ("PartyRole", ("roleType",), ("plays",)),
    ("PartyRelationship", ("fromRole", "toRole"), ()),
    ("SiteBrandAssignment", ("assignsBrand", "appliesTo"), ()),
    ("CustomerClass", ("classValue",), ("classifiedAs",)),
    ("ReportedMeasure", ("reportsMeasure", "reportedVersion"), ()),
    ("CheckObservation", ("evaluates", "forVersion", "inRun"), ()),
])
def test_projection_checks_qualified_relation_ends(monkeypatch, class_name, direct, inverse):
    from assemble_preview import MODULE_DIR, REPO

    monkeypatch.syspath_prepend(str(REPO / "skills/ontology-to-lpg/scripts"))
    import check_projection_rules as rules

    cfg = rules.Config(json.loads((MODULE_DIR.parent / "projection/reference-profile.json").read_bytes()))
    shapes = Graph()
    for module in ("core", "organization", "value-stream", "market-data", "party", "technical-graph"):
        shapes.parse(MODULE_DIR / module / f"{module}-shapes.ttl")

    term = Namespace("https://w3id.org/ds-bp/ontology/")
    fixture = Namespace("https://example.org/qualified-relation/")
    endpoints = [(fixture.record, term[name], fixture["end-" + name]) for name in direct]
    endpoints.extend((fixture["end-" + name], term[name], fixture.record) for name in inverse)
    data = Graph()
    data.add((fixture.record, RDF.type, term[class_name]))
    for edge in endpoints:
        data.add(edge)
    if class_name == "SiteBrandAssignment":
        for agreement in (fixture.firstAgreement, fixture.secondAgreement):
            data.add((agreement, term.authorizesBrandAtSite, fixture.record))
    assert not rules.check_rule_4a(data, shapes, cfg)
    for subject, predicate, obj in endpoints:
        data.remove((subject, predicate, obj))
        findings = rules.check_rule_4a(data, shapes, cfg)
        assert len(findings) == 1 and "0 " in findings[0][1] and cfg.short(predicate) in findings[0][1]
        data.add((subject, predicate, obj))
        extra = ((subject, predicate, fixture.additional) if subject == fixture.record
                 else (fixture.additional, predicate, obj))
        data.add(extra)
        findings = rules.check_rule_4a(data, shapes, cfg)
        assert len(findings) == 1 and "2 " in findings[0][1] and cfg.short(predicate) in findings[0][1]
        data.remove(extra)


def test_reference_projection_has_applied_cardinalities_for_used_properties():
    from assemble_preview import MODULE_DIR, REPO

    project = MODULE_DIR.parent
    checker = REPO / "skills/ontology-to-lpg/scripts/check_projection_rules.py"
    command = [sys.executable, str(checker), "--config", str(project / "projection/reference-profile.json")]
    modules = sorted(INDEX.MODULES)
    for name in modules:
        command += ["--shapes", str(MODULE_DIR / name / f"{name}-shapes.ttl")]
    command += [str(MODULE_DIR / name / f"{name}.ttl") for name in modules]
    checked = subprocess.run(command, capture_output=True, text=True)
    assert checked.returncode in (0, 1), checked.stdout + checked.stderr
    assert not any(line.startswith(("FAIL rule-2:", "FAIL rule-4a:"))
                   for line in checked.stdout.splitlines()), checked.stdout


def test_projection_reversal_preserves_literal_spellings(tmp_path):
    import derived_projection_inputs as derived

    location = (tmp_path / "data.ttl").resolve()
    prefix = derived.genid_prefix("https://example.org")
    subject = f"<{prefix}{'a' * 32}>"
    predicate = "<urn:test:coefficient>"
    integer = "<http://www.w3.org/2001/XMLSchema#integer>"
    source = derived.read_graph(f'_:record {predicate} "01"^^{integer} .', location)
    unchanged = derived.read_graph(f'{subject} {predicate} "01"^^{integer} .', location)
    assert len(derived.reverse(source, unchanged, prefix)) == 1
    rewritten = derived.read_graph(f'{subject} {predicate} "1"^^{integer} .', location)
    with pytest.raises(ValueError, match="does not recover the source"):
        derived.reverse(source, rewritten, prefix)


@pytest.mark.parametrize("problem,message", [
    ("@prefix broken", "Invalid Turtle"),
    ("# No ontology header", "ontology identity"),
])
def test_projection_cli_reports_invalid_package_data_as_operational_error(
        full_selection, tmp_path, monkeypatch, projection_tools, capsys, problem, message):
    preflight, receipt = projection_tools
    tree, reviewed = full_selection
    row = next(row for row in reviewed["inputs"] if row["module"] == "core")
    replace_package_file(tree / row["path"], problem)
    pins = {row["module"]: row["version"] for row in reviewed["inputs"]}
    index = tmp_path / "index.json"
    index.write_bytes(INDEX.document_bytes(INDEX.release_index(tree, pins, COMMIT)))
    profile = tmp_path / "profile.json"
    profile.write_text("{}", encoding="utf-8")
    install_projection_tools(tree, receipt, preflight.CHECKER_TOOLS, preview=False)
    monkeypatch.setattr(sys, "argv", ["projection_preflight.py", "--release-tree", str(tree),
                                     "--index", str(index), "--profile", str(profile), "--candidate"])
    with pytest.raises(SystemExit) as stopped:
        preflight.main()
    assert stopped.value.code == 2
    assert message in capsys.readouterr().err


def test_projection_accepts_a_temporary_directory_alias(full_selection, tmp_path, monkeypatch, projection_tools):
    preflight, receipt = projection_tools
    tree, document = full_selection
    index = tmp_path / "candidate-index.json"
    index.write_bytes(INDEX.document_bytes(document))
    profile = tmp_path / "profile.json"
    profile.write_text("{}", encoding="utf-8")
    real_work = tmp_path / "work"
    real_work.mkdir()
    alias = tmp_path / "temporary"
    try:
        alias.symlink_to(real_work, target_is_directory=True)
    except OSError:
        pytest.skip("This workstation does not allow symlinks.")
    monkeypatch.setenv("TMPDIR", str(alias))
    install_projection_tools(tree, receipt, preflight.CHECKER_TOOLS, preview=False)

    def inspect(root, script, args):
        assert root.parent == real_work.resolve()
        assert script.parent.is_relative_to(root)
        return 0

    monkeypatch.setattr(preflight, "run_check", inspect)
    assert preflight.check(tree, index, profile, candidate=True) == 0
    assert not list(real_work.iterdir())

    tools = preflight.CHECKER_TOOLS | {preflight.SHACL_CHECKER, preflight.derived.SKOLEMIZER}
    install_projection_tools(tree, receipt, tools, preview=False)

    def stage_output(bundle, selection, authority, folder, *, skolemizer):
        data = b"# verified stand-in graph\n"
        (folder / "core.ttl").write_bytes(data)
        return [{"path": "core.ttl", "sha256": sha256(data).hexdigest()}]

    monkeypatch.setattr(preflight.derived, "write_graphs", stage_output)
    output = alias / "derived"
    assert preflight.check(tree, index, profile, candidate=True, authority="https://example.org",
                           derived_out=output) == 0
    assert (real_work / "derived" / "derived-inputs.json").is_file()


def test_preview_notes_explain_the_party_change_and_each_rebuilt_dependency():
    from assemble_preview import CHANGE_NOTES, inputs, preview_change_lines

    notes = json.loads(CHANGE_NOTES.read_bytes())
    version = "1.0.0-rc.6"
    before = "1.0.0-rc.5"
    planned = inputs()
    cohort = {"party", "integration", "kpi", "logical-model", "market-data",
              "technical-graph", "transport-mode", "value-stream"}
    versions = {module: version if module in cohort else "1.0.0-rc.3" for module in planned}
    for module in cohort:
        requires = {dependency: versions[dependency] for dependency in planned[module][2]}
        lines = preview_change_lines(notes, module, version, requires)
        assert len(lines) >= 1
        if module == "party":
            assert "Major" in lines[0] and "DSBP-DEC-0279" in lines[0]
            assert any("DSBP-DEC-0282" in line for line in lines)
            assert any("filing" in line for line in lines)
            assert any(f"organization {requires['organization']}" in line and "GLEIF" in line for line in lines)
            without_organization = {name: pin for name, pin in requires.items() if name != "organization"}
            with pytest.raises(ValueError, match="dependency pins"):
                preview_change_lines(notes, module, version, without_organization)
        else:
            assert lines[0].startswith("Dependency pins")
            assert all(f"{name} {version}" in lines[0] for name in requires if name in cohort)
        assert preview_change_lines(notes, module, before, requires) == [
            "Package the working module for file-only review."
        ]
        with pytest.raises(ValueError, match="dependency pins"):
            preview_change_lines(notes, module, version, {**requires, "core": before})
