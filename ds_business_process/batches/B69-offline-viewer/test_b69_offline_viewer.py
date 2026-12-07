"""Verify the offline preview preserves statements from each pinned document."""
import csv
import hashlib
import importlib.util
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import subprocess
import sys

import pytest
from rdflib import BNode, Graph, Literal, URIRef
from rdflib.compare import isomorphic
from rdflib.namespace import RDF, SKOS

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("b69_viewer", HERE / "build_candidate.py")
candidate = importlib.util.module_from_spec(spec)
spec.loader.exec_module(candidate)
reference_spec = importlib.util.spec_from_file_location("b69_reference", HERE / "build_reference.py")
reference = importlib.util.module_from_spec(reference_spec)
reference_spec.loader.exec_module(reference)


def resource(identifier):
    return BNode(identifier[2:]) if identifier.startswith("_:") else URIRef(identifier)


def test_preview_retains_source_membership_of_shared_and_anonymous_statements(tmp_path):
    owl_ontology = "<http://www.w3.org/2002/07/owl#Ontology>"
    inputs = [
        f'<{candidate.TERM_NAMESPACE}modules/first> a {owl_ontology} . '
        '<urn:item> <urn:shared> "same" ; <urn:constraint> _:node . _:node <urn:limit> "one"@en . '
        f'<urn:item> a <{SKOS.Concept}> ; <{SKOS.broader}> <urn:parent> ; <{SKOS.definition}> "A test concept." .',
        f'<{candidate.TERM_NAMESPACE}modules/second> a {owl_ontology} . '
        '<urn:item> <urn:shared> "same" ; <urn:constraint> _:node . _:node <urn:limit> "deux"@fr .',
    ]
    rows = []
    versions = {"first": "1.0.0", "second": "1.1.0"}
    for (module, version), contents in zip(versions.items(), inputs, strict=True):
        path = tmp_path / f"{module}.ttl"
        path.write_text(contents, encoding="utf-8")
        rows.append({"path": path.name, "module": module, "version": version,
                     "sha256": hashlib.sha256(path.read_bytes()).hexdigest()})
    index = {"inputs": rows, "modules": ["first", "second"], "commit": "1" * 40,
             "release": "Reference <candidate>", "preview": True}
    page, data = candidate.render(index, tmp_path)
    assert "<title>Reference &lt;candidate&gt;</title>" in page
    graphs = [Graph(), Graph()]
    for node in data["nodes"]:
        subject = resource(node["id"])
        for value in node["values"]:
            obj = resource(value["v"])
            if value["literal"]:
                obj = Literal(value["v"], lang=value["lang"], datatype=value["datatype"], normalize=False)
            for source in value["sourceIndices"]:
                graphs[source].add((subject, URIRef(value["p"]), obj))
    sources = [Graph().parse(data=text, format="turtle") for text in inputs]
    assert all(isomorphic(graph, source) for graph, source in zip(graphs, sources, strict=True))

    source_graph = sources[0] + sources[1]
    concepts = set(source_graph.subjects(RDF.type, SKOS.Concept))
    assert len(source_graph) < sum(map(len, sources))
    assert [(info["name"], info["version"]) for info in data["moduleInfo"]] == list(versions.items())
    reference_page, record_json = reference.render(index, tmp_path)
    record = json.loads(record_json)
    assert record["modules"] == [{"name": name, "version": version} for name, version in versions.items()]
    assert record["triples_available"] == len(source_graph)
    for rendered in (page, reference_page):
        payload = rendered.split('<script id="ontology-data" type="application/json">', 1)[1].split("</script>", 1)[0]
        published = json.loads(payload)
        assert published["triples"] == len(source_graph)
        assert published["counts"]["Concept"] == len(concepts)
        concept_nodes = [node for node in published["nodes"] if node["kind"] == "Concept"]
        assert {node["id"] for node in concept_nodes} == set(map(str, concepts))
        for predicate in (SKOS.broader, SKOS.definition):
            values = {(node["id"], value["v"]) for node in concept_nodes for value in node["values"]
                      if value["p"] == str(predicate)}
            assert values == {(str(s), str(o)) for s, o in source_graph.subject_objects(predicate)}

    index["modules"].append("missing")
    with pytest.raises(ValueError, match="module set differ"):
        candidate.render(index, tmp_path)
    index["modules"].pop()
    (tmp_path / rows[0]["path"]).write_text('<urn:changed> <urn:shared> "same" .', encoding="utf-8")
    with pytest.raises(ValueError, match="input hash differs"):
        candidate.render(index, tmp_path)


def test_reference_records_the_selected_ontology_header_and_exact_page(tmp_path):
    root = candidate.TERM_NAMESPACE
    header = root + "modules/party"
    path = tmp_path / "party.ttl"
    path.write_text(f'''<{header}> a <http://www.w3.org/2002/07/owl#Ontology> ;
      <http://purl.org/dc/terms/title> "Party"@en ;
      <http://purl.org/dc/terms/description> "The vocabulary for parties."@en ;
      <http://www.w3.org/2002/07/owl#imports> <{root}modules/core/1.0.0> .
    ''', encoding="utf-8")
    index = {"inputs": [{"path": path.name, "module": "party", "version": "1.0.0",
                         "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}],
             "modules": ["party"], "commit": "2" * 40, "release": "Candidate", "preview": True}
    page, text = reference.render(index, tmp_path)
    record = json.loads(text)
    assert record["source_commit"] == index["commit"]
    assert record["preview"] is True
    assert record["index_sha256"] == hashlib.sha256(page.encode()).hexdigest()
    assert json.dumps(root + "modules/core/1.0.0") in page
    assert json.dumps(header) in page


@pytest.mark.parametrize("builder, filenames", (
    (candidate, ("index.html",)),
    (reference, ("index.html", "build.json", "LICENSE.txt", "NOTICE.txt")),
))
def test_viewer_check_mode_compares_every_output_without_writing(tmp_path, builder, filenames):
    path = tmp_path / "core.ttl"
    path.write_text(
        f'<{candidate.TERM_NAMESPACE}modules/core> a <http://www.w3.org/2002/07/owl#Ontology> ;\n'
        '<http://purl.org/dc/terms/title> "Core" ; <http://purl.org/dc/terms/description> "Core processes." .\n',
        encoding="utf-8",
    )
    index = tmp_path / "index.json"
    index.write_text(json.dumps({
        "inputs": [{"path": path.name, "module": "core", "version": "1.0.0",
                    "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}],
        "modules": ["core"], "commit": "1" * 40, "release": "Candidate", "preview": True,
    }), encoding="utf-8")
    outputs = tmp_path / "viewer"
    target = outputs / "index.html" if builder is candidate else outputs
    args = ["--source", str(tmp_path), "--index", str(index), "--out", str(target)]
    with pytest.raises(ValueError, match="Use --preview with a preview index"):
        builder.main(args + ["--check"])
    args.append("--preview")
    assert builder.main(args + ["--check"]) == 1
    assert not outputs.exists()
    assert builder.main(args) == 0
    fresh = {name: (outputs / name).read_bytes() for name in filenames}
    assert builder.main(args + ["--check"]) == 0

    for name in filenames:
        file = outputs / name
        file.write_bytes(b"stale")
        assert builder.main(args + ["--check"]) == 1
        assert file.read_bytes() == b"stale"
        assert all((outputs / other).read_bytes() == fresh[other] for other in filenames if other != name)
        file.write_bytes(fresh[name])


def test_literals_cannot_change_the_template_and_legacy_headers_require_a_preview(tmp_path, monkeypatch):
    legacy = candidate.LEGACY_MODULE_ROOT + "core"
    path = tmp_path / "core.ttl"
    literal = "https://w3id.org/mpc/ontology/modules/party/"
    path.write_text(f'''<{legacy}> a <http://www.w3.org/2002/07/owl#Ontology> ;
      <http://purl.org/dc/terms/title> "{literal}"@en .''', encoding="utf-8")
    index = {"inputs": [{"path": path.name, "module": "core", "version": "1.0.0",
                         "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}],
             "modules": ["core"], "commit": "3" * 40, "release": "/* EMBEDDED_DATA */"}
    monkeypatch.setattr(candidate, "check_release_index", lambda *_: None)
    with pytest.raises(ValueError, match="No candidate ontology header"):
        candidate.render(index, tmp_path)
    index["preview"] = True
    page, data = candidate.render(index, tmp_path)
    assert "<title>/* EMBEDDED_DATA */</title>" in page
    assert data["nodes"][0]["label"] == literal
    assert data["moduleHeaders"] == {"core": legacy}


@pytest.mark.parametrize("header", ("legacy", "missing", "wrong_owner"))
def test_preview_requires_headers_from_their_own_module(tmp_path, header):
    root = candidate.TERM_NAMESPACE
    owl_ontology = "<http://www.w3.org/2002/07/owl#Ontology>"
    core = f"<{candidate.LEGACY_MODULE_ROOT}core> a {owl_ontology} ."
    party = "<urn:item> <urn:edge> <urn:other> ."
    if header == "legacy":
        party = f"<{candidate.LEGACY_MODULE_ROOT}party> a {owl_ontology} ."
    if header == "wrong_owner":
        core += f" <{root}modules/party> a {owl_ontology} ."
        party = f"<{root}modules/party> <http://purl.org/dc/terms/title> \"Party\" ."
    rows = []
    for module, content in (("core", core), ("party", party)):
        path = tmp_path / f"{module}.ttl"
        path.write_text(content, encoding="utf-8")
        rows.append({"path": path.name, "module": module, "version": "1.0.0",
                     "sha256": hashlib.sha256(path.read_bytes()).hexdigest()})
    index = {"inputs": rows, "modules": ["core", "party"], "commit": "4" * 40,
             "release": "Candidate", "preview": True}
    with pytest.raises(ValueError, match="No candidate ontology header for party"):
        candidate.build_data(index, tmp_path)


def test_candidate_viewer_parses_the_exact_bytes_it_verified(tmp_path, monkeypatch):
    file = tmp_path / "core.ttl"
    header = f"<{candidate.TERM_NAMESPACE}modules/core>"
    trusted = f'{header} a <http://www.w3.org/2002/07/owl#Ontology> ; <urn:predicate> "verified" .'.encode()
    file.write_bytes(trusted)
    index = {"inputs": [{"path": file.name, "module": "core", "version": "1.0.0",
                         "sha256": hashlib.sha256(trusted).hexdigest()}],
             "modules": ["core"], "commit": "a" * 40, "release": "Candidate", "preview": True}
    read_bytes = Path.read_bytes
    reads = []

    def read_changed_path(path):
        if path == file:
            reads.append(path)
            if len(reads) > 1:
                return b'<urn:subject> <urn:predicate> "changed after verification" .'
        return read_bytes(path)

    monkeypatch.setattr(Path, "read_bytes", read_changed_path)
    data = candidate.build_data(index, tmp_path)
    assert any(value["v"] == "verified" for node in data["nodes"] for value in node["values"])
    assert reads == [file]


def test_viewer_builders_run_without_predecessor_files(tmp_path):
    tools = tmp_path / "tools"
    shutil.copytree(HERE, tools, ignore=shutil.ignore_patterns("__pycache__"))
    file = tmp_path / "core.ttl"
    file.write_text(
        f'<{candidate.TERM_NAMESPACE}modules/core> a <http://www.w3.org/2002/07/owl#Ontology> ; '
        '<http://purl.org/dc/terms/title> "Core" ; <http://purl.org/dc/terms/description> "Core processes." .',
        encoding="utf-8",
    )
    index = tmp_path / "index.json"
    index.write_text(json.dumps({
        "inputs": [{"path": file.name, "module": "core", "version": "1.0.0",
                    "sha256": hashlib.sha256(file.read_bytes()).hexdigest()}],
        "modules": ["core"], "commit": "a" * 40, "release": "Candidate", "preview": True,
    }), encoding="utf-8")
    for script, output in (
        ("build_candidate.py", "viewer/index.html"), ("build_reference.py", "horoi_viewer"),
    ):
        command = [sys.executable, "-I", str(tools / script), "--source", str(tmp_path),
                   "--index", str(index), "--out", str(tmp_path / output), "--preview"]
        subprocess.run(command, cwd=tmp_path, check=True)
        subprocess.run(command + ["--check"], cwd=tmp_path, check=True)


def test_inputs_and_shared_builder_accept_relative_paths(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    root = Path("tree")
    root.mkdir()
    file = root / "core.ttl"
    content = b'<urn:subject> <urn:predicate> "value" .'
    file.write_bytes(content)
    index = {"inputs": [{"path": file.name, "module": "core", "version": "1.0.0",
                         "sha256": hashlib.sha256(content).hexdigest()}],
             "modules": ["core"], "commit": "a" * 40, "release": "Candidate", "preview": True}
    sources, verified = candidate.inputs(index, root)
    assert sources == [(file.resolve(), "core", "1.0.0", "ontology")]
    graph = candidate.viewer.build_data(root, sources, "Candidate", verified_contents=verified)
    assert graph["inputs"] == [{"path": "core.ttl", "sha256": hashlib.sha256(content).hexdigest(),
                                "module": "core", "version": "1.0.0", "role": "ontology"}]


def test_viewer_migration_ledger_records_sources_and_project_targets():
    repo = HERE.parents[2]
    ledger = repo / "ds_business_process/migration/viewer-files.csv"
    with ledger.open(newline="", encoding="utf-8") as stream:
        reader = csv.DictReader(stream)
        assert reader.fieldnames == [
            "path", "disposition", "kind", "target_path", "reason", "basis", "company_terms",
            "env_names", "old_ns_iris", "credential_like",
        ]
        rows = list(reader)
    paths = {row["path"] for row in rows}
    assert len(paths) == len(rows)
    with (HERE / "predecessor-viewer-sha256.csv").open(newline="", encoding="utf-8") as stream:
        frozen = list(csv.DictReader(stream))
    digests = {row["path"]: row["sha256"] for row in frozen}
    assert len(digests) == len(frozen)
    assert paths == digests.keys()
    commit = "ddf6b68b614c8ae5cdaeb935fe435562bf2678d0"
    roots = ("business_architecture/ontology/viewer", "viewer", "horoi_viewer")
    source_layout = (repo / roots[0]).is_dir()
    checkout_inventory_checked = False
    if shutil.which("git"):
        git = ["git", "--no-replace-objects", "-C", str(repo)]
        env = {name: value for name, value in os.environ.items() if not name.startswith("GIT_")}
        checkout = subprocess.run(git + ["rev-parse", "--show-toplevel"], capture_output=True, text=True, env=env)
        if checkout.returncode == 0 and Path(checkout.stdout.strip()).resolve() == repo.resolve():
            available = subprocess.run(git + ["cat-file", "-t", commit], capture_output=True, text=True, env=env)
            head = subprocess.run(git + ["ls-tree", "-rz", "--name-only", "HEAD", "--", *roots],
                                  capture_output=True, env=env)
            if source_layout or any(path.startswith(roots[0].encode() + b"/") for path in head.stdout.split(b"\0")):
                source_layout = True
                inventory = subprocess.check_output(
                    git + ["ls-files", "-z", "--cached", "--others", "--exclude-standard", "--", *roots], env=env,
                )
                assert paths == set(inventory.decode("utf-8").rstrip("\0").split("\0"))
                checkout_inventory_checked = True
            if available.returncode == 0:
                tracked = subprocess.check_output(git + ["ls-tree", "-rz", "--name-only", commit, "--", *roots], env=env)
                assert paths == set(tracked.decode("utf-8").rstrip("\0").split("\0"))
                for name, digest in digests.items():
                    data = subprocess.check_output(git + ["cat-file", "blob", f"{commit}:{name}"], env=env)
                    assert hashlib.sha256(data).hexdigest() == digest
    if source_layout:
        if not checkout_inventory_checked:
            original_paths = {
                file.relative_to(repo).as_posix() for folder in roots for file in (repo / folder).rglob("*")
                if file.is_file() and "__pycache__" not in file.parts and file.name != ".DS_Store"
            }
            assert paths == original_paths
        for name, digest in digests.items():
            assert hashlib.sha256((repo / name).read_bytes()).hexdigest() == digest, name

    built = set()
    for row in rows:
        target_path = PurePosixPath(row["target_path"])
        target = repo / target_path
        assert target_path.parts[0] == "ds_business_process" and ".." not in target_path.parts
        assert row["reason"].strip() and row["basis"].strip()
        if row["kind"] == "rebuilt":
            assert row["disposition"] == "migrate-generalized"
            assert "release assembly" in row["basis"]
            built.add(target_path.as_posix())
        else:
            assert target.is_relative_to(HERE) and target.is_file()
            if row["kind"] == "as-is":
                assert row["disposition"] == "migrate-as-is"
                assert hashlib.sha256(target.read_bytes()).hexdigest() == digests[row["path"]]
            elif PurePosixPath(row["path"]).suffix in {".py", ".mjs"}:
                assert (row["kind"], row["disposition"]) == ("excluded", "superseded")
            else:
                assert row["kind"] == "generalized" and row["disposition"] == "migrate-generalized"
    assert built == {"ds_business_process/viewer/index.html", "ds_business_process/horoi_viewer/index.html",
                     "ds_business_process/horoi_viewer/build.json"}


def test_release_and_preview_use_the_shared_package_index(tmp_path, monkeypatch):
    version = "1.0.0-rc.1"
    builder = candidate.package_index_builder()
    monkeypatch.setattr(builder, "MODULES", {"core", "party"})
    monkeypatch.setattr(candidate, "package_index_builder", lambda: builder)
    commit = "a" * 40
    core_iri = candidate.TERM_NAMESPACE + "modules/core"

    def package(module, *, addition=""):
        iri = candidate.TERM_NAMESPACE + f"modules/{module}"
        folder = tmp_path / "releases" / module / version
        folder.mkdir(parents=True, exist_ok=True)
        files = {
            f"{module}.ttl": f"""<{iri}> a <{candidate.OWL}Ontology> ;
              <{candidate.OWL}versionIRI> <{iri}/{version}> ;
              <{candidate.DCTERMS}title> "Title" ;
              <{candidate.DCTERMS}description> "Description." . {addition}""",
            "shapes.ttl": "<urn:shape> a <http://www.w3.org/ns/shacl#NodeShape> .",
            "catalog.ttl": "<urn:catalog> a <http://www.w3.org/ns/dcat#Catalog> .",
            "support.ttl": "<urn:context> <urn:label> <#local> .",
        }
        for name, text in files.items():
            (folder / name).write_text(text, encoding="utf-8")
        manifest = {
            "module": module, "version": version, "ontology_iri": iri,
            "version_iri": f"{iri}/{version}", "depends_on": {},
            "files": {name: hashlib.sha256((folder / name).read_bytes()).hexdigest() for name in files},
        }
        (folder / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
        return folder

    core = package("core")
    partial = builder.release_index(tmp_path, {"core": version}, commit)
    with pytest.raises(ValueError, match="complete package selection"):
        candidate.build_data(partial, tmp_path)
    assert candidate.build_data({**partial, "preview": True}, tmp_path)["preview"] is True
    review = {**partial, "preview": True}
    manifest = core / "manifest.json"
    original = manifest.read_bytes()
    manifest.write_bytes(original + b" ")
    with pytest.raises(ValueError, match="differ from the reviewed package index"):
        candidate.build_data(review, tmp_path)
    manifest.write_bytes(original)

    party = package("party")
    pins = {"core": version, "party": version}
    aggregate = tmp_path / "releases/catalog.ttl"
    aggregate.write_text("<urn:combined> a <http://www.w3.org/ns/dcat#Catalog> .", encoding="utf-8")
    reviewed = builder.release_index(tmp_path, pins, commit)
    for invalid in ("true", False):
        with pytest.raises(ValueError, match="marker must be true"):
            candidate.build_data({**reviewed, "preview": invalid}, tmp_path)
    with pytest.raises(ValueError, match="differ from the reviewed package index"):
        candidate.build_data({**reviewed, "release": "Unreviewed title"}, tmp_path)
    rendered = candidate.build_data(reviewed, tmp_path)
    assert rendered["preview"] is False
    assert {item["role"] for item in rendered["inputs"]} == {"ontology", "shapes", "catalog", "support"}
    assert any(item["path"] == "releases/catalog.ttl" for item in rendered["inputs"])
    nodes = {node["id"]: node for node in rendered["nodes"]}
    assert nodes["urn:shape"]["kind"] == "Constraint"
    assert nodes["urn:catalog"]["kind"] == "Metadata"
    assert nodes["urn:context"]["values"][0]["v"].endswith("/support.ttl#local")

    shapes = party / "shapes.ttl"
    original = shapes.read_bytes()
    shapes.write_bytes(original + b" # Changed")
    with pytest.raises(ValueError, match="Manifest hash"):
        candidate.build_data(reviewed, tmp_path)
    shapes.write_bytes(original)

    for prop, obj in (
        (candidate.DCTERMS_REQUIRES, "<urn:unreviewed>"),
        (candidate.DCTERMS + "title", '"Foreign title"'),
        (candidate.OWL + "versionIRI", f"<{core_iri}/{version}>"),
        (candidate.OWL + "versionInfo", '"Foreign version"'),
        (str(candidate.viewer.RDF.type), f"<{candidate.OWL}Class>"),
    ):
        package("party", addition=f"<{core_iri}> <{prop}> {obj} .")
        index = builder.release_index(tmp_path, pins, commit)
        for selection in (index, {**index, "preview": True}):
            with pytest.raises(ValueError, match="core ontology header has metadata asserted by another module"):
                candidate.build_data(selection, tmp_path)

    package("party")
    for suffix in (f"<{candidate.OWL}imports> <urn:unreviewed>", f"<{candidate.DCTERMS_REQUIRES}> <urn:unreviewed>"):
        package("core", addition=f"<{core_iri}> {suffix} .")
        index = builder.release_index(tmp_path, pins, commit)
        with pytest.raises(ValueError, match="must declare dependencies|dependencies differ"):
            candidate.build_data(index, tmp_path)


def test_viewer_outputs_cannot_replace_inputs(tmp_path):
    root = tmp_path / "bundle"
    package = root / "releases" / "core" / "1.0.0-rc.1"
    package.mkdir(parents=True)
    graph = package / "core.ttl"
    graph.touch()
    index_path = root / "package-index.json"
    index_path.touch()
    index = {"inputs": [{"path": graph.relative_to(root).as_posix()}]}
    for path in (graph, index_path, package / "new.html", root / "APQC-NOTICE.txt"):
        with pytest.raises(ValueError, match="protected input"):
            candidate.protect_outputs([path], index_path, index, root)
    link = tmp_path / "linked.html"
    try:
        link.symlink_to(graph)
    except OSError:
        pytest.skip("File links are unavailable.")
    with pytest.raises(ValueError, match="protected input"):
        candidate.protect_outputs([link], index_path, index, root)


def test_relative_iris_produce_the_same_page_after_moving_the_bundle(tmp_path):
    header = candidate.TERM_NAMESPACE + "modules/core"
    contents = f"<{header}> a <{candidate.OWL}Ontology> ; <urn:source> <#source> .".encode()
    row = {"path": "core copy.ttl", "module": "core", "version": "1.0.0",
           "sha256": hashlib.sha256(contents).hexdigest()}
    index = {"inputs": [row], "modules": ["core"], "commit": "1" * 40, "release": "Candidate", "preview": True}
    first = tmp_path / "first"
    first.mkdir()
    (first / row["path"]).write_bytes(contents)
    page, data = candidate.render(index, first)
    assert any(value["v"].endswith("core%20copy.ttl#source") for node in data["nodes"] for value in node["values"])
    moved = first.rename(tmp_path / "second")
    assert candidate.render(index, moved)[0] == page


def test_browser_requires_reviewed_release_inputs_before_opening_chrome(tmp_path):
    node = shutil.which("node")
    if node is None:
        pytest.skip("The browser rehearsal takes a local Node installation.")
    command = [node, str(HERE / "test_candidate_browser.mjs")]
    for arguments, message in (
        (["viewer.html", "reference.html"], "requires both pages, --source and the reviewed --index"),
        (["viewer.html", "--preview", "--core-preview"], "--core-preview"),
        (["viewer.html", "--preview", "--core-preview", ""], "must be non-empty"),
        (["viewer.html", "--preview", "--source", "."], "Pass --source and --index together"),
        (["viewer.html", "--unknown"], "--unknown"),
    ):
        result = subprocess.run(command + arguments, cwd=tmp_path, capture_output=True, text=True)
        assert result.returncode != 0
        assert message in result.stderr


def test_browser_refuses_preview_index_and_changed_notices_before_chrome(tmp_path):
    node = shutil.which("node")
    if node is None:
        pytest.skip("The browser rehearsal takes a local Node installation.")
    browser = [node, str(HERE / "test_candidate_browser.mjs")]
    index = tmp_path / "index.json"
    index.write_text('{"preview":true}', encoding="utf-8")
    reference = tmp_path / "horoi/index.html"
    reference.parent.mkdir()
    result = subprocess.run(
        browser + ["viewer.html", str(reference), "--source", str(tmp_path), "--index", str(index)],
        capture_output=True, text=True,
    )
    assert result.returncode != 0
    assert "Use --preview with a preview index only" in result.stderr
    for name in ("LICENSE.txt", "NOTICE.txt"):
        for authentic in ("LICENSE.txt", "NOTICE.txt"):
            (reference.parent / authentic).write_bytes((HERE / "assets" / f"horoi-{authentic}").read_bytes())
        (reference.parent / name).write_text("Changed bundled notice", encoding="utf-8")
        result = subprocess.run(browser + ["viewer.html", str(reference), "--preview"],
                                capture_output=True, text=True)
        assert result.returncode != 0
        assert f"{name} differs from the source" in result.stderr


def test_browser_rejects_a_partial_index_even_when_viewer_files_exist(tmp_path):
    node = shutil.which("node")
    if node is None:
        pytest.skip("The browser rehearsal takes a local Node installation.")
    index = tmp_path / "index.json"
    index.write_text(json.dumps({
        "modules": ["core"], "inputs": [{"module": "core", "version": "1.0.0-rc.1"}],
    }), encoding="utf-8")
    (tmp_path / "viewer.html").touch()
    reference = tmp_path / "horoi" / "index.html"
    reference.parent.mkdir()
    reference.touch()
    result = subprocess.run([
        node, str(HERE / "test_candidate_browser.mjs"), "viewer.html", str(reference),
        "--source", str(tmp_path), "--index", str(index), "--python", sys.executable,
    ], cwd=tmp_path, capture_output=True, text=True)
    assert result.returncode != 0
    assert "complete package selection" in result.stderr
