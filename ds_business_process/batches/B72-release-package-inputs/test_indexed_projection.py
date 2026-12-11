"""Keep a projection completion record tied to its exact package evidence and outputs."""

from hashlib import sha256
import json
import os
from pathlib import Path

import pytest
from rdflib import Graph, Namespace, URIRef
from rdflib.namespace import DCTERMS, SKOS

import run_indexed_projection as indexed


REPO = Path(__file__).resolve().parents[3]


def digest(data):
    return sha256(data).hexdigest()


@pytest.mark.parametrize(("change", "message"), [
    (None, None),
    ("preflight-index", "different source index or skill receipt"),
    ("preflight-receipt", "different source index or skill receipt"),
    ("preflight-phase", "differs from the indexed package selection"),
    ("preflight-subset", "differs from the indexed package selection"),
    ("preflight-missing-preview", "differs from the indexed package selection"),
    ("preflight-boolean-status", "differs from the indexed package selection"),
    ("preflight-status", "did not pass the projection design checks"),
    ("runner-config", "indexed projection inputs changed"),
    ("runner-manifest", "driver's manifests name a different input selection"),
    ("runner-output", "Expected a regular file: .*loadable.nt"),
])
def test_completion_binds_projected_files_to_verified_package(tmp_path, monkeypatch, change, message):
    bundle = tmp_path / "bundle"
    bundle.mkdir()
    source = tmp_path / "project" / "ds_business_process"
    receipt = source / "migration/skills-source.json"
    receipt.parent.mkdir(parents=True)
    tool = indexed.DRIVER
    source_tool = bundle / tool
    source_tool.parent.mkdir(parents=True)
    source_tool.write_bytes(b"# Fixture tool")
    receipt.write_text(json.dumps({"files": [{"path": tool, "sha256": digest(source_tool.read_bytes()),
                                              "mode": "100755"}]}), encoding="utf-8")
    index_path = bundle / "preview-index.json"
    index_path.write_text("{}", encoding="utf-8")
    shape = bundle / "releases/core/1.0.0-rc.1/shapes.ttl"
    shape.parent.mkdir(parents=True)
    shape.write_text("# Indexed SHACL", encoding="utf-8")
    source_name = "releases/core/1.0.0-rc.1/core.ttl"
    graph = indexed.build_index.MODULE_NAMESPACE + "core/1.0.0-rc.1"
    index = {"commit": "a" * 40, "modules": ["core"], "inputs": [
        {"path": source_name, "module": "core", "sha256": digest(b"# source"), "version": "1.0.0-rc.1"}],
        "packageRecords": {
        "core": {"shapes": {"path": shape.relative_to(bundle).as_posix(), "sha256": digest(shape.read_bytes())}},
    }}
    monkeypatch.setattr(indexed.preflight, "PROJECT", source)
    monkeypatch.setattr(indexed.build_index, "verify_index_bytes", lambda *a, **kw: index)
    monkeypatch.setattr(indexed.build_index, "verify_index", lambda *a, **kw: index)
    monkeypatch.setattr(indexed.preflight.skills, "verify", lambda *a, **kw: {})
    tools = {"preflight.py": "fixture hash"}
    profile_path = tmp_path / "profile"
    profile_path.write_bytes(b"{}")
    effective = indexed.preflight.effective_profile(b"{}", {"core": "1.0.0-rc.1"})
    monkeypatch.setattr(indexed, "operator_tools", lambda: tools)
    monkeypatch.setattr(indexed, "committed_projection", lambda _: (effective, tools, receipt.read_bytes()))
    monkeypatch.setattr(indexed, "runtime", lambda: {"python": "fixture"})
    calls = []

    def preflight(*args, derived_out, **kwargs):
        derived_out.mkdir()
        (derived_out / "core.ttl").write_bytes(b"# derived")
        (derived_out / "projection-config.json").write_bytes(effective)
        row = {"path": "core.ttl", "sha256": digest(b"# derived"), "module": "core", "source": source_name,
               "sourceSha256": digest(b"# source"), "graph": graph}
        proof = {"sourceIndexSha256": ("0" * 64 if change == "preflight-index"
                                      else digest(index_path.read_bytes())),
                 "skillReceiptSha256": ("0" * 64 if change == "preflight-receipt" else digest(receipt.read_bytes())),
                 "profile": "projection-config.json", "profileSha256": digest(effective),
                 "files": [] if change == "preflight-subset" else [row],
                 "phase": "issued" if change == "preflight-phase" else "preview",
                 "sourceCommit": index["commit"], "preview": True,
                 "designExitStatus": False if change == "preflight-boolean-status" else 0}
        if change == "preflight-missing-preview":
            del proof["preview"]
        (derived_out / "derived-inputs.json").write_text(json.dumps(proof), encoding="utf-8")
        return 1 if change == "preflight-status" else 0

    def driver(argv, **kwargs):
        assert argv[-2:] == ["--only", "project,graph-type"]
        assert Path(argv[2]).read_bytes() == source_tool.read_bytes()
        if os.name != "nt":
            assert Path(argv[2]).stat().st_mode & 0o100
        assert "PYTHONPATH" not in kwargs["env"]
        config_file = Path(argv[4])
        config = json.loads(config_file.read_text(encoding="utf-8"))
        calls.append(config)
        assert config["separator"] == "_"
        assert list(map(Path, config["files"])) == [out / "derived/core.ttl"]
        assert list(map(Path, config["shapes"])) == [out / "source-records/releases/core/1.0.0-rc.1/shapes.ttl"]
        projection = Path(config["out"])
        projection.mkdir()
        for name in indexed.OUTPUTS:
            if name != "loadable.nt" or change != "runner-output":
                (projection / name).write_text(name, encoding="utf-8")
        derived, = map(Path, config["files"])
        copied, = map(Path, config["shapes"])
        (projection / "run-manifest.json").write_text(json.dumps({
            "mode": "files", "default_shapes": False, "catalogs": [],
            "data": [] if change == "runner-manifest" else [
                {"path": str(derived), "sha256": digest(derived.read_bytes()), "graph": graph,
                 "graph_from": "owl:versionIRI"}],
            "shapes": [{"path": str(copied), "sha256": digest(copied.read_bytes())}],
        }), encoding="utf-8")
        (projection / "projection-manifest.json").write_text(json.dumps({
            "inputs": {Path(os.path.relpath(derived, projection)).as_posix(): digest(derived.read_bytes())},
            "shapes": {Path(os.path.relpath(copied, projection)).as_posix(): digest(copied.read_bytes())},
        }), encoding="utf-8")
        if change == "runner-config":
            config_file.write_text("{}", encoding="utf-8")

    monkeypatch.setattr(indexed.preflight, "check", preflight)
    monkeypatch.setattr(indexed.subprocess, "run", driver)
    robot = tmp_path / "robot.jar"
    robot.write_bytes(b"fixture")
    out = tmp_path / "out"
    args = (bundle, index_path, profile_path, "https://example.org", robot, out)
    completion = out / "indexed-projection.json"
    if change is not None:
        with pytest.raises(ValueError, match=message):
            indexed.run(*args, preview=True)
        assert not completion.exists()
        assert bool(calls) == change.startswith("runner-")
        return
    indexed.run(*args, preview=True)
    record = json.loads(completion.read_bytes())
    config_bytes = (out / "offline-run.json").read_bytes()
    config = json.loads(config_bytes)
    assert config == {
        "mode": "files",
        "store_mode": "external",
        "projection_config": str(out / "derived" / "projection-config.json"),
        "files": [str(out / "derived" / "core.ttl")],
        "shapes": [str(out / "source-records" / shape.relative_to(bundle))],
        "robot_jar": str(robot.resolve()),
        "out": str(out / "projection"),
        "separator": "_",
    }
    assert record["runConfigSha256"] == digest(config_bytes)
    assert record["phase"] == "preview"
    assert record["sourceCommit"] == index["commit"]
    assert record["sourceIndexSha256"] == digest(index_path.read_bytes())
    assert record["outputs"]["projection/loadable.nt"] == digest(b"loadable.nt")
    assert record["robotSha256"] == digest(b"fixture")
    assert record["profileSha256"] == digest(effective)
    assert record["packageRecords"]["source-records/releases/core/1.0.0-rc.1/shapes.ttl"] == digest(shape.read_bytes())
    with pytest.raises(FileExistsError):
        indexed.run(*args, preview=True)
    assert len(calls) == 1

def test_indexed_copy_rejects_changed_package_bytes(tmp_path):
    (tmp_path / "catalog.ttl").write_bytes(b"changed")
    output = tmp_path / "copy.ttl"
    with pytest.raises(ValueError, match="Indexed bytes changed: catalog.ttl"):
        indexed.checked_copy(tmp_path, "catalog.ttl", digest(b"original"), output)
    assert not output.exists()


def test_projection_provenance_is_read_from_the_indexed_git_tree(tmp_path, monkeypatch):
    project = tmp_path / "ds_business_process"
    tool = tmp_path / "tool.py"
    files = {
        tool: b"# committed tool",
        project / indexed.REFERENCE_PROFILE: b"{}",
        project / indexed.SKILL_SOURCE: b"committed recipe",
    }
    for path, content in files.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
    git = indexed.preflight.skills.git
    git(tmp_path, "init", "-q")
    git(tmp_path, "add", ".")
    git(tmp_path, "-c", "user.name=Test", "-c", "user.email=test@example.org", "commit", "-qm", "Projected inputs")
    commit = git(tmp_path, "rev-parse", "HEAD").decode().strip()
    monkeypatch.setattr(indexed.preflight, "PROJECT", project)
    monkeypatch.setattr(indexed, "operator_tool_paths", lambda: {"tool.py": tool})
    for path in files:
        path.write_bytes(b"dirty working file")
    index = {"commit": commit, "inputs": [{"module": "core", "version": "1.0.0"}]}
    profile, tools, recipe = indexed.committed_projection(index)
    assert json.loads(profile) == {"packages": {"core": "1.0.0"}}
    assert tools == {"tool.py": digest(files[tool])}
    assert recipe == b"committed recipe"


def test_projection_provenance_requires_the_commit_object(tmp_path, monkeypatch):
    def git(*args):
        return indexed.preflight.skills.git(tmp_path, *args).decode().strip()

    git("init", "-q")
    git("config", "user.name", "Projection tests")
    git("config", "user.email", "projection-tests@example.invalid")
    profile = tmp_path / "profile.json"
    profile.write_bytes(b"{}")
    git("add", profile.name)
    git("commit", "-qm", "Record projection input")
    commit = git("rev-parse", "HEAD")
    tree = git("rev-parse", "HEAD^{tree}")
    git("tag", "-am", "Projection tag", "proof")
    tag = git("rev-parse", "proof")
    hex_ref = "b" * 40
    git("update-ref", f"refs/heads/{hex_ref}", commit)
    monkeypatch.setattr(indexed.preflight, "PROJECT", tmp_path / "ds_business_process")

    assert indexed.committed_files(commit, [profile.name]) == {profile.name: b"{}"}
    for ref in (tree, tag, hex_ref):
        with pytest.raises(ValueError, match="(commit object|Cannot read the committed projection inputs)"):
            indexed.committed_files(ref, [profile.name])



def test_operator_tool_hashes_accept_an_alias_above_the_checkout(tmp_path, monkeypatch, make_symlink):
    source = Path(indexed.__file__).resolve()
    root = source.parents[3]
    alias = tmp_path / "checkout-alias"
    make_symlink(alias, root, target_is_directory=True)
    expected = indexed.operator_tools()
    monkeypatch.setattr(indexed, "__file__", str(alias / source.relative_to(root)))
    assert indexed.operator_tools() == expected


def test_operator_tool_hashes_reject_a_symlinked_file(tmp_path, monkeypatch, make_symlink):
    original = tmp_path / "original.py"
    original.write_text("# Fixture", encoding="utf-8")
    alias = tmp_path / "aliased.py"
    make_symlink(alias, original)
    monkeypatch.setattr(indexed, "operator_tool_paths", lambda: {"tool.py": alias})
    with pytest.raises(ValueError, match="Expected a regular file"):
        indexed.operator_tools()


def test_saved_walks_have_the_reference_edges_they_exercise():
    project = indexed.preflight.PROJECT
    walks = json.loads((project / "projection/exploration-walks.json").read_text())["queries"]
    ds = Namespace(indexed.build_index.MODULE_NAMESPACE.removesuffix("modules/"))
    edges = {
        ds["process/DSBP-P-000010"]: ("kpi", ds.informsProcess, True, 2),
        ds["stream/order-to-cash"]: ("value-stream", ds.hasStage, False, 3),
        ds["measure/DSBP-M-000030"]: ("kpi", ds.isMeasureOf, False, 2),
        ds["process/DSBP-P-000230"]: ("core", SKOS.broader, False, 2),
        ds["role-type/credit-analyst"]: ("organization", SKOS.inScheme, False, 2),
        ds["measure/DSBP-M-000004"]: ("kpi", ds.isMeasureOf, False, 2),
        ds["modules/data-product"]: ("data-product", DCTERMS.references, False, 2),
        ds["value-stream-process/deal-negotiation-capture"]: ("value-stream", ds.realizes, False, 2),
        ds["system-capability/terminal-automation"]: ("system", ds.capabilityUsedIn, False, 2),
        ds["lane/front-office"]: ("lane", SKOS.inScheme, False, 2),
        ds["lifecycle-stage/onboarding"]: ("party", ds.stageProcess, False, 2),
        ds["series/crack-nymex-3-2-1"]: ("market-data", ds.leg, False, 2),
        ds.isMeasureOf: ("integration", ds.placementKind, False, 2),
    }
    assert len(walks) == len(edges) == len({entry["name"] for entry in walks})
    assert {URIRef(entry["iri"]) for entry in walks} == set(edges)
    graphs = {
        module: Graph().parse(project / f"ontology/{module}/{module}.ttl")
        for module in {edge[0] for edge in edges.values()}
    }
    for entry in walks:
        assert entry["name"].strip()
        start = URIRef(entry["iri"])
        module, predicate, incoming, hops = edges[start]
        assert entry["hops"] == hops
        graph = graphs[module]
        neighbors = graph.subjects(predicate, start) if incoming else graph.objects(start, predicate)
        assert any(isinstance(neighbor, URIRef) for neighbor in neighbors), entry["name"]


def test_offline_skill_run_carries_the_selected_paths_without_store_settings(tmp_path):
    profile = tmp_path / "derived" / "projection-config.json"
    output = tmp_path / "projection"
    robot = tmp_path / "robot.jar"
    files = [tmp_path / "derived" / name for name in ("core.ttl", "kpi.ttl")]
    shapes = [tmp_path / "source-records" / name for name in ("core-shapes.ttl", "kpi-shapes.ttl")]

    config = indexed.offline_config(output, profile, files, shapes, robot)
    assert config == {
        "mode": "files",
        "store_mode": "external",
        "projection_config": str(profile),
        "files": [str(path) for path in files],
        "shapes": [str(path) for path in shapes],
        "robot_jar": str(robot),
        "out": str(output),
        "separator": "_",
    }
    assert not output.exists()


def test_reference_rule_rejects_two_processes_for_one_measure_link(monkeypatch):
    monkeypatch.syspath_prepend(str(REPO / "skills/ontology-to-lpg/scripts"))
    from check_projection_rules import Config, check_rule_4a
    from rdflib.namespace import RDF

    profile = Config(json.loads((REPO / "ds_business_process/projection/reference-profile.json").read_bytes()))
    dsbp = Namespace("https://w3id.org/ds-bp/ontology/")
    link = dsbp.MeasurePlacementFixture
    shapes = Graph().parse(REPO / "ds_business_process/ontology/value-stream/value-stream-shapes.ttl")
    data = Graph()
    data.add((link, RDF.type, dsbp.MeasureLink))
    data.add((link, dsbp.measure, dsbp.ExampleMeasure))
    data.add((dsbp.FirstProcess, dsbp.measureLink, link))
    assert not any("MeasurePlacementFixture" in issue for _, issue in check_rule_4a(data, shapes, profile))
    data.add((dsbp.SecondProcess, dsbp.measureLink, link))
    assert ("rule-4a", "Rule 4a: dsbp:MeasurePlacementFixture is the object of 2 dsbp:measureLink links; "
                       "it needs exactly one") in check_rule_4a(data, shapes, profile)


@pytest.mark.parametrize(("ledger", "concept"), [("core", "ScopedSequence"), ("party", "DataFlow")])
def test_predecessor_only_relationship_is_excluded_from_the_reference_profile(ledger, concept):
    import csv

    project = REPO / "ds_business_process"
    with (project / f"migration/{ledger}-term-map.csv").open(newline="", encoding="utf-8") as stream:
        rows = list(csv.reader(stream))
    row, = (row for row in rows[1:] if row[0].rsplit("/", 1)[-1] == concept)
    assert not row[1] and row[2] == "excluded"
    profile = json.loads((project / "projection/reference-profile.json").read_bytes())
    assert f"dsbp:{concept}" not in {record["class"] for record in profile["qualified_relations"]}


def test_reference_rules_refuse_a_term_without_a_prefix_for_lpg_naming(monkeypatch):
    monkeypatch.syspath_prepend(str(REPO / "skills/ontology-to-lpg/scripts"))
    from check_projection_rules import Config, check_rule_3
    from rdflib import Literal

    profile = Config(json.loads((REPO / "ds_business_process/projection/reference-profile.json").read_bytes()))
    dsbp = Namespace("https://w3id.org/ds-bp/ontology/")
    data = Graph()
    data.add((dsbp.Subject, dsbp["nested/predicate"], Literal("value")))
    assert ("rule-3", f"Rule 3: no fixed prefix for the namespace {dsbp}nested/") in check_rule_3(
        data, Graph(), profile,
    )


def test_reference_projection_names_the_approved_qudt_predicates(monkeypatch):
    monkeypatch.syspath_prepend(str(REPO / "skills/ontology-to-lpg/scripts"))
    from check_projection_rules import Config, check_rule_3

    project = REPO / "ds_business_process"
    profile = Config(json.loads((project / "projection/reference-profile.json").read_bytes()))
    authored = Graph().parse(project / "ontology/kpi/kpi.ttl")
    qudt = Namespace("http://qudt.org/schema/qudt/")
    unit_links = Graph()
    for triple in authored.triples((None, qudt.hasUnit, None)):
        unit_links.add(triple)
    assert unit_links
    assert not check_rule_3(unit_links, Graph(), profile)


def test_projection_validation_applies_sparql_targets_to_inferred_facts(monkeypatch):
    monkeypatch.syspath_prepend(str(REPO / "skills/ontology-to-lpg/scripts"))
    from check_projection_rules import Config
    from rdflib.namespace import RDF
    from validate_data import run

    profile = Config(json.loads((REPO / "ds_business_process/projection/reference-profile.json").read_bytes()))
    data = Graph().parse(data="""
        @prefix dsbp: <https://w3id.org/ds-bp/ontology/> .
        dsbp:Example dsbp:note "A synthetic instance" .
    """, format="turtle")
    shapes = Graph().parse(data="""
        @prefix dsbp: <https://w3id.org/ds-bp/ontology/> .
        @prefix sh: <http://www.w3.org/ns/shacl#> .
        dsbp:FixtureShape a sh:NodeShape ;
            sh:target [
                a sh:SPARQLTarget ;
                sh:select "SELECT ?this WHERE { ?this a <https://w3id.org/ds-bp/ontology/FixtureType> }"
            ] ;
            sh:property [ sh:path dsbp:requiredValue ; sh:minCount 1 ] .
    """, format="turtle")
    assert run(data, shapes, profile)[0]
    dsbp = Namespace("https://w3id.org/ds-bp/ontology/")
    inferred = Graph()
    inferred.add((dsbp.Example, RDF.type, dsbp.FixtureType))
    conforms, report, _ = run(data + inferred, shapes, profile)
    assert not conforms and "requiredValue" in report
