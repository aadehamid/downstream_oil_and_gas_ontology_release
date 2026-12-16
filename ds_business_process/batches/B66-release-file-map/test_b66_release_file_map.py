"""Check the frozen inventory and successor-file requirements."""

import ast
import builtins
import csv
import hashlib
import importlib.util
from io import BytesIO
import json
import os
from pathlib import Path
import re
import runpy
import subprocess
import sys
from zipfile import ZipFile

import pytest
from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import DCTERMS, OWL, RDF, RDFS, SKOS

DCAT = Namespace("http://www.w3.org/ns/dcat#")

HERE = Path(__file__).resolve().parent
SPEC = importlib.util.spec_from_file_location("file_migration", HERE / "build_files_map.py")
builder = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(builder)


def row(old, target, disposition="migrate-generalized", kind="generalized"):
    return {
        **dict.fromkeys(builder.COLUMNS, ""),
        "path": old,
        "target_path": target,
        "disposition": disposition,
        "kind": kind,
        "reason": "Tested predecessor disposition.",
        "basis": "Release criterion.",
    }



def scan_for_release_1_0_0():
    """The scanner with release 1.0.0's company-terms register, whose rules these tests were written for. From 1.0.1
    the default scanner applies the newer register (DSBP-DEC-0429), which B269's tests check."""
    path = HERE.parents[1] / "validation" / "migrated_text.py"
    spec = importlib.util.spec_from_file_location("dsbp_migrated_text_1_0_0", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.MigratedTextScan(terms_path=HERE.parents[1] / "registers" / "company-terms.csv")

def test_issued_ontology_path_preserves_exact_exclusion_approval(monkeypatch):
    preview = "releases/core/1.0.0-rc.2/core.ttl"
    issued = "releases/core/1.0.0/core.ttl"
    exclusions = [
        row("archived", "", "exclude", "excluded"),
        row("predecessor.ttl", preview, "superseded", "excluded"),
    ]
    saved = builder.map_text(exclusions).encode()
    monkeypatch.setattr(builder, "committed_blob", lambda *args: saved)
    current = [exclusions[0], dict(exclusions[1], target_path=issued)]
    source = (builder.REPO, "source-commit", {builder.APPROVED_EXCLUSIONS})

    with pytest.raises(ValueError, match="approved exclusion list differs"):
        builder.verify_owner_exclusions(current, *source)
    builder.verify_owner_exclusions(current, *source, preview_targets={issued: preview})

    for changed in (
        [current[1]],
        [*current, row("new", "", "exclude", "excluded")],
        [current[0], dict(current[1], reason="Changed explanation.")],
        [current[0], dict(current[1], target_path="releases/core/1.0.0/core-shapes.ttl")],
    ):
        with pytest.raises(ValueError, match="approved exclusion list differs"):
            builder.verify_owner_exclusions(changed, *source, preview_targets={issued: preview})


@pytest.mark.parametrize(("problem", "message"), [
    (None, ""),
    ("unmarked", "marked preview"),
    ("wrong receipt", "bind the approved cut plan"),
    ("wrong preview", "approve this exact preview index"),
    ("wrong version", "versions must match the approved cut plan"),
    ("wrong source", "versions must match the approved cut plan"),
    ("changed graph", "differs from the approved preview graph"),
    ("changed shapes", "shapes differ from the approved preview"),
])
def test_approved_preview_mapping_binds_the_cut_plan_and_graphs(tmp_path, monkeypatch, problem, message):
    monkeypatch.syspath_prepend(str(HERE.parent / "B72-release-package-inputs"))
    import assemble_issued

    monkeypatch.setattr(assemble_issued.build_index, "MODULES", {"core"})
    before, after = tmp_path / "preview", tmp_path / "issued"
    commit = "a" * 40

    def stage(root, version):
        local = root / "releases/core" / version
        local.mkdir(parents=True)
        relative = local.relative_to(root).as_posix()
        (local / "core.ttl").write_text("<urn:example:core> <urn:example:label> 'Core' .")
        (local / "core-shapes.ttl").write_text("<urn:example:shape> <urn:example:label> 'Core shape' .")
        (local / "manifest.json").write_text('{"files": {}, "depends_on": {}}')
        return {
            "commit": commit,
            "inputs": [{"module": "core", "version": version, "path": relative + "/core.ttl"}],
            "packageRecords": {"core": {
                "shapes": {"path": relative + "/core-shapes.ttl"},
                "manifest": {"path": relative + "/manifest.json"},
            }},
        }

    prior = stage(before, "1.0.0-rc.2")
    current = stage(after, "1.0.0")
    prior_bytes = json.dumps(prior).encode()
    receipt = {
        "format": 1, "sourceCommit": commit, "issued": "2026-12-10",
        "previewIndexSha256": hashlib.sha256(prior_bytes).hexdigest(),
        "approval": {"who": "Fixture owner", "recorded_in": "Fixture", "words": "Approve fixture."},
        "modules": {"core": {"version": "1.0.0", "requires": {}, "changes": [], "knownGaps": ""}},
    }
    if problem == "wrong preview":
        receipt["previewIndexSha256"] = "b" * 64
    receipt_bytes = json.dumps(receipt).encode()
    (after / "release-approval.json").write_bytes(receipt_bytes)
    current["bundleFiles"] = {"release-approval.json": hashlib.sha256(receipt_bytes).hexdigest()}
    prior_graph = prior["inputs"][0]["path"]
    issued_graph = current["inputs"][0]["path"]

    if problem == "wrong receipt":
        current["bundleFiles"]["release-approval.json"] = "b" * 64
    elif problem == "wrong version":
        current["inputs"][0]["version"] = "1.0.1"
    elif problem == "wrong source":
        current["commit"] = "b" * 40
    elif problem == "changed graph":
        (after / issued_graph).write_text("<urn:example:core> <urn:example:label> 'Changed' .")
    elif problem == "changed shapes":
        (after / current["packageRecords"]["core"]["shapes"]["path"]).write_text("")

    def verified_preview(root, index, *, preview, expected_commit):
        assert root == before and index == before / "preview-index.json"
        assert preview is True and expected_commit == commit
        return {"releases/core/core.ttl": prior_graph}, problem != "unmarked", prior_bytes

    monkeypatch.setattr(builder, "indexed_targets", verified_preview)
    current_bytes = json.dumps(current).encode()
    if problem:
        with pytest.raises(ValueError, match=message):
            builder.approved_preview_targets(before, after, current_bytes, commit)
    else:
        assert builder.approved_preview_targets(before, after, current_bytes, commit) == {
            issued_graph: prior_graph,
        }


@pytest.mark.parametrize("flags", [
    ["--inventory"],
    ["--inventory", "--preview", "--release-tree", "bundle", "--package-index", "index"],
])
def test_approved_preview_requires_a_final_audit(monkeypatch, capsys, flags):
    monkeypatch.setattr(sys, "argv", ["build_files_map.py", "--approved-preview", "preview", *flags])
    with pytest.raises(SystemExit) as failure:
        builder.main()
    assert failure.value.code == 2
    assert "--approved-preview requires a final issued file map" in capsys.readouterr().err


def test_known_tree_and_unique_working_dispositions():
    before = builder.baseline_paths(builder.REPO)
    assert len(before) == 1004
    ledgers = sorted((builder.PROJECT / "migration").glob("*-files.csv"))
    # Without the local map there are no ledgers; this then skips with the map reason.
    assert ledgers, "the migration map's file ledgers are missing"
    rows = builder.collect(ledgers)
    paths = [entry["path"] for entry in rows]
    assert len(paths) == len(set(paths))
    assert set(paths) <= before
    _, _, findings = builder.audit(rows, before, builder.REPO)
    # The source-only inventory has no assembled package targets.
    assert not [finding for finding in findings if not finding.startswith("Missing or unsafe target:")]


@pytest.mark.parametrize("extension", ("md", "html"))
def test_projection_overview_migrates_to_matching_format_without_private_content(extension):
    predecessor = f"business_architecture/ontology/projection/README.{extension}"
    target = f"ds_business_process/projection/README.{extension}"
    rows = builder.collect([builder.PROJECT / "migration" / "projection-files.csv"])
    row = next(entry for entry in rows if entry["path"] == predecessor)
    assert (row["disposition"], row["kind"], row["target_path"]) == (
        "migrate-generalized", "generalized", target,
    )
    resolved, missing, findings = builder.audit(
        [row], {predecessor}, builder.REPO, text_scan=builder.migrated_text_scan(),
    )
    assert not missing and not findings
    assert all(resolved[0][column] == 0 for column in builder.COLUMNS[-4:])


@pytest.mark.parametrize(("original", "successor"), (
    ("logical_models.py", "operate_neo4j_models.py"),
    ("test_logical_models.py", "test_project_logical_model.py"),
    ("sync_stores.py", "sync_store_reports.py"),
    ("test_sync_stores.py", "test_sync_store_reports.py"),
))
def test_model_store_dispositions_have_verified_neutral_successors(original, successor):
    predecessor = f"business_architecture/ontology/projection/{original}"
    target = f"ds_business_process/batches/B72-release-package-inputs/{successor}"
    rows = builder.collect([builder.PROJECT / "migration" / "projection-files.csv"])
    entry = next(entry for entry in rows if entry["path"] == predecessor)
    assert (entry["disposition"], entry["kind"], entry["target_path"]) == (
        "migrate-generalized", "generalized", target,
    )
    assert predecessor in builder.baseline_paths(builder.REPO)
    resolved, missing, findings = builder.audit(
        [entry], {predecessor}, builder.REPO, text_scan=builder.migrated_text_scan(),
    )
    assert not missing and not findings
    assert all(resolved[0][column] == 0 for column in builder.COLUMNS[-4:])


def test_model_store_migration_links_use_real_projection_headings():
    guide = (HERE / "README.md").read_text(encoding="utf-8").split("### Store procedures in the predecessor", 1)[1]
    guide = guide.split("## Predecessor competency questions", 1)[0]
    projection = (builder.PROJECT / "projection" / "README.md").read_text(encoding="utf-8")
    headings = {re.sub(r"[^a-z0-9 -]", "", heading.lower()).replace(" ", "-")
                for heading in re.findall(r"^#{1,6} (.+)$", projection, re.MULTILINE)}
    links = set(re.findall(r"projection/README\.md#([^)]*)", guide))
    assert {"operate-a-logical-model-overlay-after-approval", "compare-the-store-check-reports",
            "rehearse-a-logical-model-overlay", "first-databricks-load"} <= links
    assert links <= headings


@pytest.mark.parametrize(("predecessor", "alias", "relative"), (
    ("core/2.4.0/shapes.ttl", "releases/core/shapes.ttl", "releases/core/1.0.0-rc.2/shapes.ttl"),
    ("catalog.ttl", "releases/catalog.ttl", "releases/catalog.ttl"),
))
def test_package_alias_resolves_only_to_the_verified_target(tmp_path, predecessor, alias, relative):
    file = tmp_path / relative
    file.parent.mkdir(parents=True)
    file.write_text("assembled artifact")
    old = f"business_architecture/ontology/releases/{predecessor}"
    rows = [row(old, alias)]
    resolved, missing, findings = builder.audit(
        rows, {old}, tmp_path, tmp_path, {alias: relative})
    assert not missing and not findings
    assert resolved[0]["target_path"] == relative
    assert builder.audit(rows, {old}, tmp_path, tmp_path)[2]


def test_text_scan_uses_verified_package_bytes_and_sanitizes_findings(tmp_path):
    predecessor = "business_architecture/ontology/releases/core/2.4.0/counts.json"
    alias, relative = "releases/core/counts.json", "releases/core/1.0.0/counts.json"
    repo, release = tmp_path / "repo", tmp_path / "bundle"
    for root in (repo, release):
        (root / relative).parent.mkdir(parents=True)
    (repo / relative).write_text("{}")
    value = "synthetic-sensitive-value-123"
    (release / relative).write_text(json.dumps({"description": "XPIMS", "password": value}))
    resolved, missing, findings = builder.audit(
        [row(predecessor, alias)], {predecessor}, repo, release, {alias: relative},
        text_scan=builder.migrated_text_scan(),
    )
    assert not missing
    assert resolved[0]["company_terms"] == resolved[0]["credential_like"] == 1
    [finding] = findings
    assert f"(bundle): {relative}" in finding
    assert value not in finding


def test_text_scan_uses_source_blob_and_ignores_exclusions(tmp_path):
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    target, old, excluded = "runbook.md", "old.md", "private.md"
    (tmp_path / target).write_text("Use the neutral store.")
    subprocess.run(["git", "-C", str(tmp_path), "add", target], check=True)
    treeish = builder.baseline_git(tmp_path, "write-tree").decode().strip()
    tree = builder.tree_entries(tmp_path, treeish)
    (tmp_path / target).write_text("Use MPC or XPIMS.")
    scan = builder.migrated_text_scan()
    rows = [row(old, target), row(excluded, "", "exclude", "excluded")]
    resolved, missing, findings = builder.audit(
        rows, {old, excluded}, tmp_path, source_tree=tree, text_scan=scan,
    )
    assert not missing and not findings
    assert resolved[0]["company_terms"] == 0
    assert resolved[1]["company_terms"] == ""
    resolved, _, findings = builder.audit(rows, {old, excluded}, tmp_path, text_scan=scan)
    assert resolved[0]["company_terms"] == 2
    assert findings == [f"V5 migrated text (source): {target}: company_terms=2"]


def test_regulatory_evidence_brief_covers_every_frozen_source():
    ledger = builder.PROJECT / "migration/feedstock-regulatory-evidence-files.csv"
    migration, = builder.collect([ledger])
    assert (migration["disposition"], migration["kind"], migration["basis"]) == (
        "migrate-generalized", "generalized", "DSBP-DEC-0281")
    old = builder.committed_blob(builder.REPO, builder.BASELINE, migration["path"]).decode("utf-8")
    source_ids = {line.split("|")[1].strip() for line in old.splitlines()
                  if line.startswith(("| RG-", "| SD-"))}
    assert len(source_ids) == 6
    current = (builder.REPO / migration["target_path"]).read_text(encoding="utf-8")
    assert source_ids <= set(re.findall(r"\b(?:RG|SD)-\d{2}\b", current))
    assert "origin requirement is enacted" in current
    assert "proposes detailed feedstock and eligibility substantiation" in current
    resolved, missing, findings = builder.audit(
        [migration], {migration["path"]}, builder.REPO, text_scan=builder.migrated_text_scan())
    assert not missing and not findings
    assert all(resolved[0][column] == 0 for column in builder.COLUMNS[-4:])


def test_legacy_viewer_support_exclusion_matches_the_frozen_comparison_and_sources():
    path = "scripts/epm_source_descriptions.py"
    migration, = builder.collect([builder.PROJECT / "migration/viewer-support-files.csv"])
    assert (migration["path"], migration["disposition"], migration["kind"], migration["target_path"]) == (
        path, "exclude", "excluded", "")
    assert migration["basis"] == "DSBP-DEC-0280 (proposed; owner approval pending)"
    assert "private source omitted from the reference release" in migration["reason"]
    _, missing, findings = builder.audit([migration], {path}, builder.REPO)
    assert not missing and not findings

    helper = ast.parse(builder.committed_blob(builder.REPO, builder.BASELINE, path))
    titles = {node.targets[0].id: ast.literal_eval(node.value)
              for node in helper.body if isinstance(node, ast.Assign)
              and isinstance(node.targets[0], ast.Name)}
    assert titles["OLD_TITLE"] != titles["NEW_TITLE"]
    original = builder.committed_blob(
        builder.REPO, builder.BASELINE, "business_architecture/ontology/viewer/build.py").decode()
    viewer = ast.parse(original)
    call, = (node for node in ast.walk(viewer) if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
             and node.func.id == "neutral_source_description")
    compare, = (node for node in ast.walk(viewer) if isinstance(node, ast.If)
                and isinstance(node.test, ast.Name) and node.test.id == "compare" and call in ast.walk(node))
    assert "expected_inputs" in ast.get_source_segment(original, compare)
    assert "data = build_data(compare)" in ast.get_source_segment(original, compare)

    packages = {"party": "2.1.0", "system": "1.5.0", "integration": "2.5.0", "ref-mpc": "1.3.0"}
    for module, version in packages.items():
        old = f"business_architecture/ontology/releases/{module}/{version}/{module}.ttl"
        archived = Graph().parse(data=builder.committed_blob(builder.REPO, builder.BASELINE, old), format="turtle")
        source, = (iri for iri in archived.subjects(RDF.type, DCTERMS.BibliographicResource)
                   if str(iri).endswith("/decision-owner-customer-inputs-2026-10-27"))
        archived_titles = {str(title) for title in archived.objects(source, DCTERMS.title)}
        assert archived_titles == (set() if module == "integration" else {titles["NEW_TITLE"]})
        if module != "ref-mpc":
            active = Graph().parse(builder.PROJECT / f"ontology/{module}/{module}.ttl")
            assert all(not str(term).endswith("/decision-owner-customer-inputs-2026-10-27")
                       for triple in active for term in triple)
            assert set(titles.values()).isdisjoint(str(title) for title in active.objects(None, DCTERMS.title))
        if module in {"party", "system"}:
            mapping = builder.PROJECT / f"migration/{module}-term-map.csv"
            with mapping.open(encoding="utf-8", newline="") as stream:
                record, = (row for row in csv.DictReader(stream) if row["baseline_iri"] == str(source))
                assert (record["status"], record["new_iri"]) == ("excluded", "")


@pytest.mark.parametrize(("field", "value", "message"), [
    ("kind", "as-is", "Invalid exclusion"),
    ("target_path", "wrong.py", "Invalid exclusion"),
    ("basis", "", "Missing reason or basis"),
    ("reason", "", "Missing reason or basis"),
    ("disposition", "unknown", "Unknown disposition"),
])
def test_legacy_viewer_support_ledger_refuses_a_broken_exclusion(field, value, message):
    migration, = builder.collect([builder.PROJECT / "migration/viewer-support-files.csv"])
    migration[field] = value
    _, _, findings = builder.audit([migration], {migration["path"]}, builder.REPO)
    assert any(finding.startswith(message) for finding in findings)


def source_register_rows(*rows):
    registry = builder.PROJECT / "registers/sources.csv"
    header = registry.read_text(encoding="utf-8").splitlines()[0]
    padding = "," * (len(header.split(",")) - 3)
    return header + "\n" + "".join(f"{key},{address},{aliases}{padding}\n" for key, address, aliases in rows)


def test_core_source_trace_exempts_only_the_verified_citation_fields(tmp_path):
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    trace = builder.CORE_TRACE
    core, register = builder.CORE_TRACE_INPUTS
    address = "https://www.sec.gov/Archives/edgar/data/12345/mpc-annual.htm"
    system = "https://example.org/XPIMS"
    graph = f"""
        @prefix skos: <http://www.w3.org/2004/02/skos/core#> .
        @prefix owl: <http://www.w3.org/2002/07/owl#> .
        @prefix dct: <http://purl.org/dc/terms/> .
        <urn:scheme> a owl:Ontology .
        <urn:process> skos:inScheme <urn:scheme> ; skos:notation "DSBP-P-000001" ;
            dct:source <{address}>, <{system}> .
    """
    header = "process_id,relation,target,source_key,source_status,source_flag\n"
    rows = (
        f"DSBP-P-000001,source,{address},marathon-filing,read,\n"
        f"DSBP-P-000001,source,{address},marathon-filing,read,XPIMS\n"
        f"DSBP-P-000002,source,{address},marathon-filing,read,\n"
        f"DSBP-P-000001,comparison,{address},marathon-filing,read,\n"
        f"DSBP-P-000001,source,{address},marathon-other,read,\n"
        f"DSBP-P-000001,source,{system},public-filing,read,\n"
    )
    for name, contents in (
        (trace, header + rows),
        (core, graph),
        (register, source_register_rows(("marathon-filing", address, ""), ("public-filing", system, ""))),
    ):
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(contents, encoding="utf-8")
    subprocess.run(["git", "-C", str(tmp_path), "add", "."], check=True)
    tree = builder.tree_entries(tmp_path, builder.baseline_git(tmp_path, "write-tree").decode().strip())
    # The working copy must not add a citation to the committed scan.
    (tmp_path / core).write_text(graph + f"""
        <urn:other> skos:inScheme <urn:scheme> ; skos:notation "DSBP-P-000002" ;
            dct:source <{address}> .
    """, encoding="utf-8")
    migration = row("old.csv", trace)
    scan = builder.migrated_text_scan()
    committed, _, findings = builder.audit([migration], {"old.csv"}, tmp_path, source_tree=tree, text_scan=scan)
    inventory, _, _ = builder.audit([migration], {"old.csv"}, tmp_path, text_scan=scan)
    assert committed[0]["company_terms"] == 10
    assert inventory[0]["company_terms"] == 9
    assert findings == [f"V5 migrated text (source): {trace}: company_terms=10"]


@pytest.mark.parametrize("defect", ["columns", "address", "key", "empty-key", "notation", "ontology"])
def test_core_source_trace_fails_closed_on_ambiguous_citation_inputs(defect):
    scan = builder.migrated_text_scan()
    address = "https://www.sec.gov/Archives/edgar/data/12345/mpc-annual.htm"
    graph = f"""
        @prefix skos: <http://www.w3.org/2004/02/skos/core#> .
        @prefix owl: <http://www.w3.org/2002/07/owl#> .
        @prefix dct: <http://purl.org/dc/terms/> .
        <urn:scheme> a owl:Ontology .
        <urn:process> skos:inScheme <urn:scheme> ; skos:notation "DSBP-P-000001" ;
            dct:source <{address}> .
    """
    register = source_register_rows(("filing", address, ""))
    if defect == "columns":
        register = register.replace("key,address,", "key,unknown,")
    elif defect == "address":
        register = source_register_rows(("filing", address, ""), ("duplicate", "", address))
    elif defect == "key":
        register = source_register_rows(("filing", address, ""), ("filing", "", ""))
    elif defect == "empty-key":
        register = source_register_rows(("", address, ""))
    elif defect == "notation":
        graph += '<urn:process> skos:notation "DSBP-P-000002" .'
    else:
        graph += "<urn:other> a owl:Ontology ."
    trace = "process_id,relation,target,source_key,source_status,source_flag\n"
    trace += f"DSBP-P-000001,source,{address},filing,read,\n"
    with pytest.raises(ValueError, match="could not verify the Core source trace"):
        scan(builder.CORE_TRACE, trace.encode(), core_trace_inputs=(graph, register.encode()))


def test_text_scan_applies_rdf_citation_and_example_rules():
    scan = scan_for_release_1_0_0()
    graph = b"""
        @prefix skos: <http://www.w3.org/2004/02/skos/core#> .
        @prefix dct: <http://purl.org/dc/terms/> .
        <urn:process> dct:source <https://marathonpetroleum.com/report> ;
            skos:example "Marathon" .
        <https://marathonpetroleum.com/report> dct:title "Marathon report" .
    """
    assert scan("concepts.ttl", graph)["company_terms"] == 0
    assert scan("concepts.ttl", graph.replace(b'"Marathon" .', b'"XPIMS" .'))["company_terms"] == 1
    with pytest.raises(ValueError, match="could not parse local RDF"):
        scan("concepts.jsonld", b'{"@context":"https://example.org/external"}')


def test_rdf_scan_checks_turtle_comments_and_unused_namespaces():
    scan = scan_for_release_1_0_0()
    turtle = b'''@prefix skos: <http://www.w3.org/2004/02/skos/core#> .
@prefix unused: <https://example.org/XPIMS/> . # XPIMS
<urn:example:term> skos:example """A documented illustration.
# Marathon
""" .
'''
    assert scan("ontology.ttl", turtle)["company_terms"] == 2


def test_rdf_scan_checks_jsonld_context_names_and_named_graph_content():
    scan = builder.migrated_text_scan()
    document = {
        "@context": {"unused": "https://example.org/XPIMS/"},
        "@id": "https://example.org/XPIMS/graph",
        "@graph": [{"@id": "urn:example:term", "http://www.w3.org/2004/02/skos/core#prefLabel": "XPIMS"}],
    }
    assert scan("ontology.jsonld", json.dumps(document).encode())["company_terms"] == 3


def test_rdf_scan_checks_datatypes_and_language_tags():
    scan = builder.migrated_text_scan()
    turtle = b"""
        <urn:example:term> <urn:example:predicate> "1"^^<https://example.org/xpimsCode> ;
            <http://www.w3.org/2004/02/skos/core#example> "sample"@en-x-xpims .
    """
    assert scan("ontology.ttl", turtle)["company_terms"] == 2


def test_credential_finding_does_not_skip_rdf_validation():
    scan = scan_for_release_1_0_0()
    sample = b"# -----BEGIN PRIVATE KEY-----\n"
    with pytest.raises(ValueError, match="could not parse local RDF"):
        scan("ontology.ttl", sample + b"not a Turtle statement")
    graph = b'<urn:s> <http://www.w3.org/2004/02/skos/core#example> "Marathon" .'
    assert scan("ontology.ttl", sample + graph) == {
        "company_terms": 0, "env_names": 0, "old_ns_iris": 0, "credential_like": 1,
    }


def test_rml_source_must_be_a_verified_sibling_file(tmp_path):
    release = tmp_path / "bundle"
    mapping = "skills/ontology/templates/example.rml.ttl"
    source = "skills/ontology/templates/example.csv"
    path = release / mapping
    path.parent.mkdir(parents=True)
    (release / source).write_text("id,term\n1,Pump\n", encoding="utf-8")
    declaration = '<urn:map> <http://semweb.mmlab.be/ns/rml#source> "example.csv" .\n'
    path.write_text(declaration, encoding="utf-8")
    scan = builder.migrated_text_scan()
    migrated = row(mapping, mapping)

    def check(verified):
        resolved, missing, findings = builder.audit(
            [migrated], {mapping}, tmp_path, release, verified, text_scan=scan)
        assert not missing
        return resolved[0]["company_terms"], findings

    assert check({mapping: mapping, source: source}) == (0, [])
    assert check({mapping: mapping})[0] == 1
    assert check({mapping: mapping, "skills/example.csv": "skills/example.csv"})[0] == 1

    path.write_text(declaration + '<urn:map> <http://purl.org/dc/terms/description> "example.csv" .\n',
                    encoding="utf-8")
    assert check({mapping: mapping, source: source})[0] == 1


def test_verified_value_stream_citations_keep_the_rdf_company_name_exception(tmp_path):
    export = "process-authority/value_stream_order_to_cash.json"
    predecessor = "business_architecture/business_process/value_stream_order_to_cash.json"
    public = "https://www.sec.gov/Archives/edgar/data/12345/mpc-annual.htm"
    data = {
        "sources": [public],
        "capabilities": [{"sources": [public]}],
        "stages": [{"sources": [public], "processes": [{"sources": [public]}]}],
    }
    release = tmp_path / "bundle"
    path = release / export
    path.parent.mkdir(parents=True)
    migrated = row(predecessor, f"ds_business_process/{export}", kind="rebuilt")
    scan = builder.migrated_text_scan()

    def audit():
        path.write_text(json.dumps(data), encoding="utf-8")
        resolved, missing, findings = builder.audit(
            [migrated], {predecessor}, tmp_path, release, {export: export}, text_scan=scan)
        assert not missing
        return resolved[0], findings

    result, findings = audit()
    assert not findings and result["company_terms"] == 0
    assert scan(export, path.read_bytes())["company_terms"] == 4

    data["description"] = public
    data["unexpected"] = {"sources": [public]}
    data["sources"] += ["https://example.org/XPIMS", "https://w3id.org/ds-bp/ontology/term/mpc"]
    result, findings = audit()
    assert result["company_terms"] == 4
    assert findings == [f"V5 migrated text (bundle): {export}: company_terms=4"]


def test_verified_viewer_preserves_rdf_context_and_scans_the_rest_of_the_page(tmp_path):
    public = "https://www.sec.gov/Archives/edgar/data/12345/mpc-annual.htm"
    dct = "http://purl.org/dc/terms/"
    skos = "http://www.w3.org/2004/02/skos/core#"

    def value(predicate, text, literal=False):
        return {"p": predicate, "v": text, "literal": literal, "lang": None, "datatype": None}

    concept = {
        "id": "urn:example:process",
        "label": "Process",
        "values": [value(dct + "source", public), value(skos + "example", "Marathon", literal=True)],
    }
    source = {
        "id": public,
        "label": "Marathon annual report",
        "values": [value(dct + "title", "Marathon annual report", literal=True)],
    }
    payload = {"nodes": [concept, source]}
    release = tmp_path / "bundle"
    output = "viewer/index.html"
    path = release / output
    path.parent.mkdir(parents=True)
    migrated = row(output, f"ds_business_process/{output}", kind="rebuilt")
    scan = scan_for_release_1_0_0()

    def audit(html=""):
        page = f'{html}<script id="ontology-data" type="application/json">{json.dumps(payload)}</script>'
        path.write_text(page, encoding="utf-8")
        resolved, missing, findings = builder.audit(
            [migrated], {output}, tmp_path, release, {output: output}, text_scan=scan)
        assert not missing
        return resolved[0], findings

    result, findings = audit()
    assert not findings and result["company_terms"] == 0
    assert scan(output, path.read_bytes())["company_terms"] > 0

    concept["values"].append(value(skos + "example", "XPIMS", literal=True))
    concept["values"].append(value(dct + "relation", public))
    source["label"] = "Marathon internal dashboard"
    payload["caption"] = "XPIMS"
    result, findings = audit("<h1>Marathon</h1>")
    assert result["company_terms"] == 5
    assert findings == [f"V5 migrated text (bundle): {output}: company_terms=5"]


def test_viewer_preserves_minted_source_titles_without_exempting_literal_metadata():
    public_record = "https://w3id.org/ds-bp/ontology/source/annual-report"
    dct = "http://purl.org/dc/terms/"
    title = {"p": dct + "title", "v": "Marathon annual report", "literal": True, "lang": "en", "datatype": None}
    payload = {"nodes": [
        {"id": "urn:example:process", "label": "Process", "values": [
            {"p": dct + "source", "v": public_record, "literal": False, "lang": None, "datatype": None},
        ]},
        {"id": public_record, "label": title["v"], "values": [title]},
    ]}
    scan = builder.migrated_text_scan()

    def company_terms():
        html = f'<script id="ontology-data" type="application/json">{json.dumps(payload)}</script>'
        return scan("viewer/index.html", html.encode(), verified_viewer=True)["company_terms"]

    assert company_terms() == 0
    title["lang"] = "en-x-xpims"
    assert company_terms() == 1
    payload["nodes"][0]["values"][0]["datatype"] = "https://example.org/xpims"
    with pytest.raises(ValueError, match="could not read the verified viewer"):
        company_terms()


def test_text_scan_detects_legacy_names_and_rejects_unknown_binary_data():
    scan = scan_for_release_1_0_0()
    assert scan("operator.md", b"https://w3id.org/mpc/ontology/ and KPI_STORE_NEO4J_USER") == {
        "company_terms": 1, "env_names": 1, "old_ns_iris": 1, "credential_like": 0,
    }
    assert scan("settings", b"NEO4J_PASSWORD=change-me\n")["credential_like"] == 0
    assert scan("settings", b"NEO4J_PASSWORD=alphabeticsecret\n")["credential_like"] == 1
    assert scan("image.png", b"\x89PNG\r\n\x1a\n")["company_terms"] == ""
    with pytest.raises(ValueError, match="recognized binary signature"):
        scan("image.png", b"hidden text")
    with pytest.raises(ValueError, match="UTF-8 text"):
        scan("unknown", b"\xff")


def workbook_bytes(parts):
    output = BytesIO()
    with ZipFile(output, "w") as archive:
        archive.writestr("[Content_Types].xml", '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"/>')
        archive.writestr("xl/workbook.xml", '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"/>')
        for name, contents in parts.items():
            archive.writestr(name, contents)
    return output.getvalue()


def test_text_scan_reads_workbook_cells_relationships_and_xml_comments():
    content = workbook_bytes({
        "xl/sharedStrings.xml": "<sst><si><r><t>XP</t></r><r><t>&#73;MS</t></r></si></sst>",
        "_rels/.rels": '<Relationships><Relationship Target="https://w3id.org/mpc/ontology/"/></Relationships>',
        "docProps/custom.xml": "<Properties><!-- KPI_STORE_NEO4J_URI --></Properties>",
    })
    assert scan_for_release_1_0_0()("example.xlsx", content) == {
        "company_terms": 2, "env_names": 1, "old_ns_iris": 1, "credential_like": 0,
    }


@pytest.mark.parametrize(("parts", "message"), [
    ({"xl/worksheets/sheet1.xml": "<worksheet>"}, "could not read workbook content"),
    ({"xl/media/image.png": "arbitrary content"}, "invalid workbook image"),
    ({"xl/unknown.bin": "uninspected content"}, "unsupported workbook part"),
])
def test_text_scan_rejects_unreadable_workbook_parts(parts, message):
    with pytest.raises(ValueError, match=message):
        builder.migrated_text_scan()("broken.xlsx", workbook_bytes(parts))


def test_text_scan_rejects_zip_magic_without_a_workbook():
    with pytest.raises(ValueError, match="could not read workbook content"):
        builder.migrated_text_scan()("broken.xlsx", b"PK\x03\x04payload")


@pytest.mark.parametrize("predecessor", (
    "catalog.ttl", "core/2.4.0/core.ttl", "core/2.4.0/counts.json", "market-data/1.1.0/new-artifact.csv",
))
@pytest.mark.parametrize("target", ("docs/summary.md", "skills/ontology/SKILL.md", "ds_business_process/viewer/index.html"))
def test_package_artifact_cannot_be_credited_as_another_kind_of_file(tmp_path, predecessor, target):
    bogus = tmp_path / target
    bogus.parent.mkdir(parents=True)
    bogus.write_text("valid file unrelated to the package artifact")
    old = f"business_architecture/ontology/releases/{predecessor}"
    alias = target.removeprefix("ds_business_process/")
    with pytest.raises(ValueError, match="Package artifact target does not match its predecessor"):
        builder.audit([row(old, target)], {old}, tmp_path, tmp_path, {alias: target})


def test_process_authority_export_requires_the_verified_release_copy(tmp_path):
    filename = "downstream_process_map.json"
    old = f"business_architecture/business_process/{filename}"
    working = f"ds_business_process/process-authority/{filename}"
    checkout_file = tmp_path / working
    checkout_file.parent.mkdir(parents=True)
    checkout_file.write_text("working export", encoding="utf-8")
    release = tmp_path / "bundle"
    artifact = f"process-authority/{filename}"
    output = release / artifact
    output.parent.mkdir(parents=True)
    output.write_text("packaged export", encoding="utf-8")

    rows = [row(old, working)]
    _, _, findings = builder.audit(rows, {old}, tmp_path, release, {})
    assert findings == [f"Missing or unsafe target: {old} -> {working}"]
    resolved, missing, findings = builder.audit(rows, {old}, tmp_path, release, {artifact: artifact})
    assert not missing and not findings
    assert resolved[0]["target_path"] == artifact


def test_predecessor_authority_export_cannot_map_to_an_unrelated_verified_export(tmp_path):
    old = "business_architecture/business_process/downstream_process_map.json"
    wrong = "ds_business_process/process-authority/office_lanes.json"
    _, _, findings = builder.audit([row(old, wrong)], {old}, tmp_path, tmp_path, {})
    assert f"Invalid assembled process authority disposition: {old} -> {wrong}" in findings
    assert f"Target is reserved for a verified process authority export: {old} -> {wrong}" in findings


def test_authority_audit_checks_generator_inputs_against_the_indexed_commit(tmp_path, monkeypatch):
    monkeypatch.setattr(builder, "REPO", tmp_path)
    committed = {}
    for relative in builder.AUTHORITY_GENERATOR_INPUTS:
        name = f"ds_business_process/{relative}"
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        committed[name] = relative.encode("utf-8")
        path.write_bytes(committed[name])

    def read_commit(repo, commit, path):
        assert repo == tmp_path and commit == "a" * 40
        return committed[path]

    monkeypatch.setattr(builder, "committed_blob", read_commit)
    builder.verify_authority_generator_source("a" * 40)
    (tmp_path / "ds_business_process/process-authority/office_lanes.json").write_text("changed")
    with pytest.raises(ValueError, match="generator input differs from the indexed commit"):
        builder.verify_authority_generator_source("a" * 40)


@pytest.mark.parametrize("use_symlink", [False, True])
def test_reports_each_missing_duplicate_and_unexpected_path(tmp_path, use_symlink, make_symlink):
    target = tmp_path / "valid.txt"
    target.write_text("target")
    if use_symlink:
        make_symlink(tmp_path / "copy.txt", target)
    rows = [row("one", "valid.txt"), row("one", "copy.txt"), row("unknown", "../outside.txt")]
    _, missing, findings = builder.audit(rows, {"one", "two"}, tmp_path)
    assert missing == ["two"]
    assert findings == [
        "Unknown predecessor path: unknown",
        "Duplicate disposition: one",
        "Missing or unsafe target: one -> copy.txt",
        "Missing or unsafe target: unknown -> ../outside.txt",
    ]


def test_as_is_uses_the_frozen_blob_bytes(monkeypatch, tmp_path):
    target = tmp_path / "current.txt"
    target.write_bytes(b"frozen\n")
    original = bytes(target.read_bytes())
    monkeypatch.setattr(builder, "baseline_git", lambda *args: original)
    rows = [row("old.txt", "current.txt", "migrate-as-is", "as-is")]
    assert not builder.audit(rows, {"old.txt"}, tmp_path)[2]
    target.write_bytes(b"different\n")
    assert builder.audit(rows, {"old.txt"}, tmp_path)[2] == [
        "As-is target differs from the predecessor: old.txt",
    ]


def test_only_preview_inventory_accepts_a_preview_skill_receipt(tmp_path):
    repo = tmp_path / "source"
    release = tmp_path / "release"
    original = repo / "ds_business_process/migration/skills-source.json"
    assembled = release / "migration/skills-source.json"
    skill = release / "skills/demo/SKILL.md"
    for file in (original, assembled, skill):
        file.parent.mkdir(parents=True, exist_ok=True)
    skill.write_bytes(b"# Example\n")
    record = {
        "preview": True,
        "files": [{"path": "skills/demo/SKILL.md", "mode": "100644",
                   "sha256": hashlib.sha256(skill.read_bytes()).hexdigest()}],
    }
    for path in (original, assembled):
        path.write_bytes(json.dumps(record).encode())
    with pytest.raises(ValueError, match="only in a preview package"):
        builder.verified_skill_targets(release, repo, None)
    assert builder.verified_skill_targets(release, repo, None, preview=True) == {
        "skills/demo/SKILL.md": "100644"
    }
    record["preview"] = False
    for path in (original, assembled):
        path.write_bytes(json.dumps(record).encode())
    assert builder.verified_skill_targets(release, repo, None) == {
        "skills/demo/SKILL.md": "100644"
    }


@pytest.mark.skipif(os.name == "nt", reason="The test uses POSIX executable bits")
def test_as_is_keeps_the_frozen_executable_mode(monkeypatch, tmp_path):
    target = tmp_path / "tool.sh"
    text = b"#!/bin/sh\n"
    target.write_bytes(text)
    target.chmod(0o644)
    monkeypatch.setattr(builder, "baseline_git", lambda *args: text)
    rows = [row("old.sh", "tool.sh", "migrate-as-is", "as-is")]
    modes = {"old.sh": b"100755"}
    assert builder.audit(rows, {"old.sh"}, tmp_path, predecessor_modes=modes)[2] == [
        "As-is target changes the predecessor's Git file mode: old.sh",
    ]
    target.chmod(0o755)
    assert not builder.audit(rows, {"old.sh"}, tmp_path, predecessor_modes=modes)[2]


def test_older_ledger_resolves_its_shapes_by_selected_package():
    old = "business_architecture/ontology/releases/lane/1.1.0/shapes.ttl"
    target = "ds_business_process/ontology/lane/lane-shapes.ttl"
    assert builder.package_alias(row(old, target)) == "releases/lane/shapes.ttl"
    with pytest.raises(ValueError, match="Package artifact target does not match its predecessor"):
        builder.package_alias(row(old, "ds_business_process/ontology/core/core.ttl"))
    with pytest.raises(ValueError, match="Invalid package artifact disposition"):
        builder.package_alias(row(old, target, "migrate-as-is", "as-is"))


def test_superseded_rows_can_reference_a_successor_but_exclusions_cannot(tmp_path):
    target = "ds_business_process/migration/current.txt"
    counterpart = tmp_path / target
    counterpart.parent.mkdir(parents=True)
    counterpart.write_text("successor")
    rows = [
        row("one", target, "superseded", "excluded"),
        row("two", "", "superseded", "excluded"),
    ]
    resolved, missing, findings = builder.audit(rows, {"one", "two"}, tmp_path)
    assert not missing and not findings
    assert resolved[0]["target_path"] == target
    counterpart.unlink()
    assert builder.audit(rows, {"one", "two"}, tmp_path)[2] == [f"Missing or unsafe target: one -> {target}"]
    assert builder.audit([row("one", target, "exclude", "excluded")], {"one"}, tmp_path)[2] == [
        "Invalid exclusion: one",
    ]


def test_final_audit_checks_committed_targets_for_migrations_and_supersessions(tmp_path):
    target = "ds_business_process/current.txt"
    artifact = tmp_path / target
    artifact.parent.mkdir()
    artifact.write_text("successor")
    rows = [row("one", target), row("two", target, "superseded", "excluded")]
    assert builder.audit(rows, {"one", "two"}, tmp_path, source_tree={})[2] == [
        f"Target is not a regular file at the source commit: one -> {target}",
        f"Target is not a regular file at the source commit: two -> {target}",
    ]
    assert not builder.audit(rows, {"one", "two"}, tmp_path, source_tree={target: (b"100644", b"blob", b"id")})[2]


@pytest.mark.parametrize("state", (
    "inventory", "unapproved", "untracked", "stale", "partial", "wrong-order", "crlf", "approved", "v5-fail",
    "bundle-swap", "index-swap", "private-index-swap",
))
def test_file_map_requires_the_exact_approved_exclusions_only_at_final_cut(
        tmp_path, monkeypatch, capsys, state):
    project = tmp_path / "ds_business_process"
    migration = project / "migration"
    migration.mkdir(parents=True)
    release = tmp_path / "release"
    release.mkdir()
    target = "current.txt"
    (tmp_path / target).write_text("current")
    alias = "releases/core/core.ttl"
    resolved_target = "releases/core/1.0.0-rc.2/core.ttl"
    (release / resolved_target).parent.mkdir(parents=True)
    (release / resolved_target).write_text("verified package")
    index = tmp_path / "package-index.json"
    index.write_bytes(b"index")
    rows = [
        row("unchanged", target),
        row("archived", "", "exclude", "excluded"),
        row("superseded", alias, "superseded", "excluded"),
    ]
    shard = migration / "test-files.csv"
    builder.write_map(shard, rows)
    tracked = {target, shard.relative_to(tmp_path).as_posix()}
    if state in {"stale", "partial", "wrong-order", "crlf", "approved", "v5-fail",
                 "bundle-swap", "index-swap", "private-index-swap"}:
        tracked.add(builder.APPROVED_EXCLUSIONS)
    expected = (
        b"path,disposition,kind,target_path,reason,basis,company_terms,env_names,old_ns_iris,credential_like\n"
        b"archived,exclude,excluded,,Tested predecessor disposition.,Release criterion.,,,,\n"
        b"superseded,superseded,excluded,releases/core/1.0.0-rc.2/core.ttl,Tested predecessor disposition.,Release criterion.,,,,\n"
    )
    header, archived, superseded = expected.splitlines(keepends=True)
    committed = {
        "stale": expected.replace(resolved_target.encode(), alias.encode()),
        "partial": header + archived,
        "wrong-order": header + superseded + archived,
        "crlf": expected.replace(b"\n", b"\r\n"),
    }.get(state, expected)
    if state == "untracked":
        (tmp_path / builder.APPROVED_EXCLUSIONS).write_bytes(expected)
    def git(repo, *args):
        if args == ("rev-parse", "HEAD"):
            return b"source-commit"
        if args == ("status", "--porcelain", "--untracked-files=no"):
            return b""
        if args == ("rev-parse", "--path-format=absolute", "--git-dir", "--git-common-dir"):
            return f"{tmp_path / '.git'}\n{tmp_path / '.git'}\n".encode()
        if args == ("rev-parse", "--verify", "--end-of-options", "source-commit^{commit}"):
            return b"source-commit"
        if args == ("cat-file", "blob", "id"):
            return b"XPIMS" if state == "v5-fail" else b"current"
        pytest.fail(f"Unexpected Git call: {args}")

    reads = []

    def committed_blob(repo, ref, path):
        assert repo == tmp_path and ref == "source-commit"
        if path.removeprefix("ds_business_process/") in builder.TEXT_CHECK_INPUTS:
            return (HERE.parents[1] / path.removeprefix("ds_business_process/")).read_bytes()
        reads.append(path)
        return committed if path == builder.APPROVED_EXCLUSIONS else shard.read_bytes()

    monkeypatch.setattr(builder, "committed_blob", committed_blob)
    monkeypatch.setattr(builder, "REPO", tmp_path)
    monkeypatch.setattr(builder, "PROJECT", project)
    monkeypatch.setattr(builder, "baseline_git", git)
    monkeypatch.setattr(builder, "tree_entries", lambda repo, ref: {path: (b"100644", b"blob", b"id") for path in tracked})
    monkeypatch.setattr(builder, "baseline_modes", lambda repo: {item["path"]: b"100644" for item in rows})
    def indexed_targets(selected_release, selected_index, **kw):
        assert selected_index.read_bytes() == b"index"
        if state in {"bundle-swap", "index-swap"}:
            assert selected_release != release and selected_index != index
            if state == "bundle-swap":
                (release / resolved_target).write_text("changed after verification")
            else:
                index.write_bytes(b"changed after verification")
            assert selected_index.read_bytes() == b"index"
            assert (selected_release / resolved_target).read_text() == "verified package"
        if state == "private-index-swap":
            selected_index.write_bytes(b"changed snapshot index")
        return {alias: resolved_target}, False, b"index"

    monkeypatch.setattr(builder, "indexed_targets", indexed_targets)
    for name in ("verified_viewer_targets", "verified_skill_targets", "verified_intake_targets"):
        monkeypatch.setattr(builder, name, lambda *a, **kw: {})

    final = tmp_path / "files.csv"
    review = tmp_path / "exclusions-for-review.csv"
    args = ["build_files_map.py", "--release-tree", str(release), "--package-index", str(index),
            "--out", str(final)]
    if state == "inventory":
        args.extend(["--inventory", "--exclusions-out", str(review)])
    monkeypatch.setattr(sys, "argv", args)
    if state == "v5-fail":
        assert builder.main() == 1
        assert "V5 migrated text (source): current.txt: company_terms=1" in capsys.readouterr().out
        assert not final.exists()
    elif state in {"bundle-swap", "index-swap", "private-index-swap"}:
        with pytest.raises(SystemExit) as exc:
            builder.main()
        assert exc.value.code == 1
        message = ("audit snapshot changed during verification" if state == "private-index-swap"
                   else "bundle or index changed during verification")
        assert message in capsys.readouterr().err
        assert not final.exists()
    elif state not in {"inventory", "approved"}:
        with pytest.raises(SystemExit) as exc:
            builder.main()
        assert exc.value.code == 1
        message = ("needs the owner's approved exclusion list" if state in {"unapproved", "untracked"}
                   else "differs from the current ledger rows")
        assert message in capsys.readouterr().err
        assert not final.exists()
    else:
        assert builder.main() == 0
        if state == "inventory":
            assert review.read_bytes() == expected
            assert not final.exists()
            assert not reads
        else:
            assert final.is_file()
            assert reads == [shard.relative_to(tmp_path).as_posix(), builder.APPROVED_EXCLUSIONS]


def test_committed_migration_ledger_ignores_working_bytes_and_repository_environment(tmp_path, monkeypatch):
    builder.baseline_git(tmp_path, "init", "-q")
    shard = tmp_path / "test-files.csv"
    saved = [row("predecessor", "successor")]
    builder.write_map(shard, saved)
    builder.baseline_git(tmp_path, "add", "test-files.csv")
    builder.baseline_git(tmp_path, "-c", "user.name=Test", "-c", "user.email=test@example.org",
                         "commit", "-qm", "fixture")
    commit = builder.baseline_git(tmp_path, "rev-parse", "HEAD").decode().strip()
    builder.baseline_git(tmp_path, "update-index", "--assume-unchanged", "test-files.csv")
    builder.write_map(shard, [row("unreviewed", "replacement")])
    monkeypatch.setenv("GIT_DIR", str(tmp_path / "wrong-repository"))
    assert not builder.baseline_git(tmp_path, "status", "--porcelain")
    builder.verify_commit(tmp_path, commit)
    assert builder.collect(["test-files.csv"], lambda path: builder.committed_blob(
        tmp_path, commit, path)) == saved
    tree = builder.baseline_git(tmp_path, "rev-parse", "HEAD^{tree}").decode().strip()
    with pytest.raises((subprocess.CalledProcessError, ValueError)):
        builder.verify_commit(tmp_path, tree)


def test_final_text_scan_uses_the_committed_policy(tmp_path):
    builder.baseline_git(tmp_path, "init", "-q")
    files = {f"ds_business_process/{name}": (HERE.parents[1] / name).read_bytes()
             for name in builder.TEXT_CHECK_INPUTS}
    files["successor.txt"] = b"XPIMS"
    for relative, data in files.items():
        target = tmp_path / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        builder.baseline_git(tmp_path, "add", relative)
    builder.baseline_git(tmp_path, "-c", "user.name=Test", "-c", "user.email=test@example.org",
                         "commit", "-qm", "fixture")
    commit = builder.baseline_git(tmp_path, "rev-parse", "HEAD").decode().strip()
    policy = [f"ds_business_process/{path}" for path in builder.TEXT_CHECK_INPUTS]
    builder.baseline_git(tmp_path, "update-index", "--assume-unchanged", *policy)
    for relative in policy:
        (tmp_path / relative).write_text("would disable or break the checker")
    assert not builder.baseline_git(tmp_path, "status", "--porcelain")
    resolved, missing, findings = builder.audit_selection(
        [row("old.txt", "successor.txt")], {"old.txt"}, tmp_path, None, None, commit,
        builder.tree_entries(tmp_path, commit), {},
    )
    assert not missing
    assert resolved[0]["company_terms"] == 1
    assert findings == ["V5 migrated text (source): successor.txt: company_terms=1"]


@pytest.mark.parametrize("scan_text", [True, False])
@pytest.mark.parametrize("mutation", ["file bytes", "empty directory"])
def test_audit_reads_only_the_bundle_snapshot(tmp_path, monkeypatch, scan_text, mutation):
    release = tmp_path / "bundle"
    predecessor = "business_architecture/ontology/releases/core/2.4.0/counts.json"
    alias, versioned = "releases/core/counts.json", "releases/core/1.0.0/counts.json"
    artifact = release / versioned
    artifact.parent.mkdir(parents=True)
    artifact.write_bytes(b'{"definition": "XPIMS"}')
    index = release / "preview-index.json"
    index.write_bytes(b"index")
    scanned = []

    def verify(snapshot, selected_index, **kwargs):
        assert snapshot != release and selected_index.read_bytes() == b"index"
        assert (snapshot / versioned).read_bytes() == b'{"definition": "XPIMS"}'
        if mutation == "file bytes":
            artifact.write_bytes(b"{}")
        else:
            (release / "unexpected-empty").mkdir()
        return {alias: versioned}, True, b"index"

    def scan(name, payload):
        scanned.append((name, payload))
        return {}

    monkeypatch.setattr(builder, "indexed_targets", verify)
    monkeypatch.setattr(builder, "migrated_text_scan", lambda: scan)
    for name in ("verified_viewer_targets", "verified_intake_targets", "verified_skill_targets"):
        monkeypatch.setattr(builder, name, lambda *a, **kw: {})
    with pytest.raises(ValueError, match="bundle or index changed"):
        builder.audit_selection(
            [row(predecessor, alias)], {predecessor}, tmp_path, release, index, "",
            None, {}, inventory=True, preview=True, scan_text=scan_text,
        )
    assert scanned == ([(versioned, b'{"definition": "XPIMS"}')] if scan_text else [])


@pytest.mark.parametrize("changed", [None, "original", "snapshot"])
def test_final_audit_keeps_the_approved_preview_receipt(tmp_path, monkeypatch, changed):
    checkout, release, preview = (tmp_path / name for name in ("checkout", "release", "prior"))
    for root in (checkout, release, preview):
        root.mkdir()
    index = release / "package-index.json"
    index.write_bytes(b"issued index")
    prior_index = preview / "preview-index.json"
    prior_index.write_bytes(b"approved index")
    prior_graph = "releases/core/1.0.0-rc.2/core.ttl"
    issued_graph = "releases/core/1.0.0/core.ttl"
    original = row("predecessor", prior_graph, "superseded", "excluded")
    resolved = [dict(original, target_path=issued_graph)]
    source_tree = {builder.APPROVED_EXCLUSIONS: object()}

    def committed_blob(repo, commit, path):
        assert (repo, commit) == (checkout, "commit")
        return builder.map_text([original]).encode() if path == builder.APPROVED_EXCLUSIONS else b""

    def paired_targets(selected_preview, selected_release, issued_index, commit):
        assert selected_preview != preview and selected_release != release
        assert issued_index == b"issued index" and commit == "commit"
        snapshot = selected_preview / prior_index.name
        assert snapshot.read_bytes() == b"approved index"
        if changed:
            target = prior_index if changed == "original" else snapshot
            target.write_bytes(b"replacement")
        return {issued_graph: prior_graph}

    for name in ("verified_viewer_targets", "verified_intake_targets", "verified_skill_targets"):
        monkeypatch.setattr(builder, name, lambda *args, **kwargs: {})
    monkeypatch.setattr(builder, "committed_blob", committed_blob)
    monkeypatch.setattr(builder, "migrated_text_scan", lambda *args: None)
    monkeypatch.setattr(builder, "indexed_targets", lambda *args, **kwargs: ({}, False, b"issued index"))
    monkeypatch.setattr(builder, "audit", lambda *args, **kwargs: (resolved, [], []))
    monkeypatch.setattr(builder, "approved_preview_targets", paired_targets)

    def run():
        return builder.audit_selection(
            [original], {"predecessor"}, checkout, release, index, "commit", source_tree, {},
            approved_preview=preview,
        )

    if changed:
        with pytest.raises(ValueError, match="approved preview changed"):
            run()
    else:
        assert run() == (resolved, [], [])


@pytest.mark.parametrize("inside", ["checkout", "aliased bundle"])
def test_audit_refuses_protected_scratch_without_creating_a_directory(tmp_path, monkeypatch, inside, make_symlink):
    checkout = tmp_path / "checkout"
    release = tmp_path / "bundle"
    checkout.mkdir()
    release.mkdir()
    if inside == "aliased bundle":
        bundle = tmp_path / "bundle-alias"
        make_symlink(bundle, release, target_is_directory=True)
        scratch = bundle
    else:
        bundle = release
        scratch = checkout
    monkeypatch.setenv("TMPDIR", str(scratch))

    def no_directory(*args, **kwargs):
        pytest.fail("The audit must check the scratch root before making a directory.")

    monkeypatch.setattr(builder.tempfile, "TemporaryDirectory", no_directory)
    with pytest.raises(ValueError, match="outside the checkout and release tree"):
        builder.audit_selection([], set(), checkout, bundle, release / "index.json", "", None, {}, inventory=True)


def test_projection_audit_requires_jsonschema_only_for_a_staged_spec(tmp_path, monkeypatch):
    original = builtins.__import__

    def unavailable(name, *args, **kwargs):
        if name == "export_neo4j_spec":
            raise ModuleNotFoundError("fixture dependency unavailable", name="jsonschema")
        return original(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", unavailable)
    assert builder.verified_projection_targets(tmp_path, b"index", preview=True) == {}
    artifact = tmp_path / builder.NEO4J_SPEC
    artifact.parent.mkdir()
    artifact.write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError, match="requires jsonschema"):
        builder.verified_projection_targets(tmp_path, b"index", preview=True)


def test_final_targets_use_committed_bytes_and_git_modes(tmp_path, monkeypatch):
    builder.baseline_git(tmp_path, "init", "-q")
    old = tmp_path / "old.txt"
    old.write_bytes(b"frozen\n")
    builder.baseline_git(tmp_path, "add", "old.txt")
    identity = ("-c", "user.name=Test", "-c", "user.email=test@example.org")
    builder.baseline_git(tmp_path, *identity, "commit", "-qm", "predecessor")
    monkeypatch.setattr(builder, "BASELINE", builder.baseline_git(tmp_path, "rev-parse", "HEAD").decode().strip())
    successor = tmp_path / "successor.txt"
    successor.write_bytes(old.read_bytes())
    builder.baseline_git(tmp_path, "add", "successor.txt")
    blob = builder.baseline_git(tmp_path, "rev-parse", ":successor.txt").decode().strip()
    builder.baseline_git(tmp_path, "update-index", "--add", "--cacheinfo", f"120000,{blob},fake-link")
    builder.baseline_git(tmp_path, "update-index", "--chmod=+x", "successor.txt")
    builder.baseline_git(tmp_path, *identity, "commit", "-qm", "successor")
    source = builder.tree_entries(tmp_path, "HEAD")
    successor.write_bytes(b"unreviewed working contents")
    (tmp_path / "fake-link").write_bytes(old.read_bytes())
    as_is = row("old.txt", "successor.txt", "migrate-as-is", "as-is")
    assert builder.audit([as_is], {"old.txt"}, tmp_path, source_tree=source)[2] == []
    assert builder.audit([as_is], {"old.txt"}, tmp_path, source_tree=source,
                         predecessor_modes={"old.txt": b"100644"})[2] == [
        "As-is target changes the predecessor's Git file mode: old.txt",
    ]
    link = row("old.txt", "fake-link")
    assert builder.audit([link], {"old.txt"}, tmp_path, source_tree=source)[2] == [
        "Target is not a regular file at the source commit: old.txt -> fake-link",
    ]


def test_final_skill_bundle_uses_the_committed_receipt(tmp_path):
    repo = tmp_path / "source"
    repo.mkdir()
    builder.baseline_git(repo, "init", "-q")
    path = "skills/demo/SKILL.md"
    bundle = tmp_path / "bundle"
    skill = bundle / path
    assembled_receipt = bundle / "migration/skills-source.json"
    committed_receipt = repo / builder.SKILL_RECEIPT
    for item in (skill, committed_receipt, assembled_receipt):
        item.parent.mkdir(parents=True, exist_ok=True)

    def edit(content):
        skill.write_bytes(content)
        receipt = json.dumps({"preview": False, "files": [{
            "path": path, "mode": "100644", "sha256": hashlib.sha256(content).hexdigest(),
        }]}).encode()
        for item in (committed_receipt, assembled_receipt):
            item.write_bytes(receipt)

    edit(b"committed skill")
    builder.baseline_git(repo, "add", builder.SKILL_RECEIPT)
    builder.baseline_git(repo, "-c", "user.name=Test", "-c", "user.email=test@example.org",
                         "commit", "-qm", "committed receipt")
    commit = builder.baseline_git(repo, "rev-parse", "HEAD").decode().strip()
    assert builder.verified_skill_targets(bundle, repo, commit) == {path: "100644"}
    edit(b"altered after commit")
    with pytest.raises(ValueError, match="assembled skill receipt differs"):
        builder.verified_skill_targets(bundle, repo, commit)


def test_superseded_skill_records_the_verified_successor_path(tmp_path):
    assembled = tmp_path / "assembled"
    target = "skills/ontology/scripts/current.py"
    successor = assembled / target
    successor.parent.mkdir(parents=True)
    successor.write_text("checked file")
    old = "skills/ontology/scripts/previous.py"
    proposed = row(old, target, "superseded", "excluded")
    resolved, missing, findings = builder.audit(
        [proposed], {old}, tmp_path, assembled, {target: target})
    assert not missing and not findings
    assert resolved[0]["target_path"] == target


@pytest.mark.parametrize("relative", [
    "ds_business_process/migration/OWNER-APPROVED-EXCLUSIONS.CSV",
    "ds_business_process/migration/SKILLS-SOURCE.JSON",
    "ds_business_process/migration/NEW-files.CSV",
    "ds_business_process/ontology/core/Core.ttl",
    "release/releases/catalog.ttl",
    "alternate.txt",
])
def test_review_export_cannot_overwrite_inputs(tmp_path, monkeypatch, relative):
    monkeypatch.setattr(builder, "PROJECT", tmp_path / "ds_business_process")
    output = tmp_path / relative
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text("input evidence")
    release = tmp_path / "release"
    release.mkdir(exist_ok=True)
    tracked = {"ds_business_process/ontology/core/core.ttl"}
    rows = [row("legacy.txt", "alternate.txt")]
    with pytest.raises(ValueError, match="input files|protected input|migration ledger|tracked source|migration successor"):
        builder.protect_map_output(output, tmp_path, release, None, tracked, rows, review=True)
    assert output.read_text() == "input evidence"


@pytest.mark.parametrize("replace_fails", (False, True))
def test_atomic_file_map_write_closes_its_file_before_replacement(tmp_path, monkeypatch, replace_fails):
    destination = tmp_path / "files.csv"
    destination.write_bytes(b"previous output")
    opened = []
    create = builder.tempfile.NamedTemporaryFile
    replace = Path.replace

    def capture(*args, **kwargs):
        stream = create(*args, **kwargs)
        opened.append(stream)
        return stream

    def require_closed(path, target):
        assert opened[0].closed
        if replace_fails:
            raise PermissionError("simulated replacement failure")
        return replace(path, target)

    monkeypatch.setattr(builder.tempfile, "NamedTemporaryFile", capture)
    monkeypatch.setattr(Path, "replace", require_closed)
    proposed = [row("predecessor", "successor")]
    if replace_fails:
        with pytest.raises(PermissionError, match="simulated replacement failure"):
            builder.write_map(destination, proposed)
        assert destination.read_bytes() == b"previous output"
    else:
        builder.write_map(destination, proposed)
        assert b"predecessor,migrate-generalized,generalized,successor" in destination.read_bytes()
    assert list(tmp_path.iterdir()) == [destination]


def test_viewer_migration_requires_a_verified_release_output(tmp_path):
    output = "viewer/index.html"
    tracked = f"ds_business_process/{output}"
    local = tmp_path / tracked
    local.parent.mkdir(parents=True)
    local.write_text("working preview")
    release = tmp_path / "release"
    saved = release / output
    saved.parent.mkdir(parents=True)
    saved.write_text("verified release page")
    rows = [row(output, tracked, kind="rebuilt")]
    assert builder.audit(rows, {output}, tmp_path, release, source_tree={tracked: (b"100644", b"blob", b"id")})[2] == [
        f"Missing or unsafe target: {output} -> {tracked}",
    ]
    resolved, missing, findings = builder.audit(
        rows, {output}, tmp_path, release, {output: output}, source_tree={})
    assert not missing and not findings
    assert resolved[0]["target_path"] == output
    rows[0]["target_path"] = "draft/index.html"
    assert builder.audit(rows, {output}, tmp_path, release, {output: output})[2] == [
        f"Invalid assembled viewer disposition: {output}",
    ]


@pytest.mark.parametrize("target", ["projection/offline/indexed-projection.json",
                                    "projection/neo4j-spec.json",
                                    "ds_business_process/intake/kpi-intake-form.xlsx"])
def test_unrelated_predecessor_cannot_claim_reserved_release_output(tmp_path, target):
    local = tmp_path / target
    local.parent.mkdir(parents=True)
    local.write_text("unverified working copy")
    old = "legacy/live-store-result.json"
    assert any("Target is reserved" in finding for finding in
               builder.audit([row(old, target, kind="rebuilt")], {old}, tmp_path, source_tree={target: (b"100644", b"blob", b"id")})[2])


def test_verifier_refuses_to_credit_partial_or_stale_viewers(tmp_path, monkeypatch):
    index = tmp_path / "preview-index.json"
    index.write_text("{}")
    assert builder.verified_viewer_targets(tmp_path, index, preview=True) == {}
    page = tmp_path / "horoi_viewer/index.html"
    page.parent.mkdir()
    page.write_text("page")
    with pytest.raises(ValueError, match="Missing or unsafe viewer output"):
        builder.verified_viewer_targets(tmp_path, index, preview=True)
    for name in ("build.json", "LICENSE.txt", "NOTICE.txt"):
        page.with_name(name).write_text(name)
    calls = []

    def check(argv, **kwargs):
        calls.append(argv)
        return subprocess.CompletedProcess(argv, 0, "", "")

    monkeypatch.setattr(builder.subprocess, "run", check)
    assert builder.verified_viewer_targets(tmp_path, index, preview=True) == {
        "horoi_viewer/build.json": "horoi_viewer/build.json",
        "horoi_viewer/index.html": "horoi_viewer/index.html",
    }
    assert len(calls) == 1
    assert calls[0][-3:] == [str(page.parent), "--check", "--preview"]
    monkeypatch.setattr(builder.subprocess, "run",
                        lambda argv, **kwargs: subprocess.CompletedProcess(argv, 1, "", "stale"))
    with pytest.raises(ValueError, match="Assembled viewer failed verification"):
        builder.verified_viewer_targets(tmp_path, index, preview=True)


@pytest.mark.parametrize("target", ("viewer/index.html", "ds_business_process/viewer/index.html",
                                   "skills/ontology/SKILL.md"))
def test_related_migration_cannot_use_unverified_source_copies(tmp_path, target):
    saved = tmp_path / target
    saved.parent.mkdir(parents=True)
    saved.write_text("unverified source copy")
    rows = [row("old-tool", target, "superseded", "excluded")]
    assert builder.audit(rows, {"old-tool"}, tmp_path, source_tree={target: (b"100644", b"blob", b"id")})[2] == [
        f"Missing or unsafe target: old-tool -> {target}",
    ]



def test_package_alias_rejects_a_different_modules_graph():
    old = "business_architecture/ontology/releases/core/2.4.0/core.ttl"
    with pytest.raises(ValueError, match="target does not match its predecessor"):
        builder.package_alias(row(old, "releases/party/party.ttl"))
    with pytest.raises(ValueError, match="disposition"):
        builder.package_alias(row(old, "releases/core/core.ttl", "migrate-as-is", "as-is"))


@pytest.fixture
def indexed_core_package(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(builder.REPO / "skills/ontology/scripts"))
    monkeypatch.syspath_prepend(str(HERE.parent / "B72-release-package-inputs"))
    import build_catalog
    import build_index
    import build_package
    from core_reports import write_reports

    sources = {
        "core.ttl": b"""@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix dcterms: <http://purl.org/dc/terms/> .
<https://w3id.org/ds-bp/ontology/modules/core> a owl:Ontology ;
    dcterms:title "Core"@en ;
    dcterms:description "A fixture package."@en .
<https://example.org/VerifiedClass> a owl:Class .
""",
        "core-shapes.ttl": b"# No instance constraints for this test package.\n",
        "stage_core.py": (builder.REPO / builder.CORE_STAGE).read_bytes(),
        build_index.MAPPING_FILE: (builder.REPO / "skills/ontology/templates/mappings.sssom.tsv").read_bytes(),
    }
    for name, contents in sources.items():
        (tmp_path / name).write_bytes(contents)
    monkeypatch.setattr(builder, "verify_commit", lambda repo, commit: None)
    monkeypatch.setattr(builder, "committed_blob", lambda repo, commit, path: sources[Path(path).name])
    original_git = builder.baseline_git

    def git(repo, *args):
        if args[:2] == ("--literal-pathspecs", "ls-tree") and "a" * 40 in args:
            return f"ds_business_process/ontology/core/{build_index.MAPPING_FILE}\0".encode()
        return original_git(repo, *args)

    monkeypatch.setattr(builder, "baseline_git", git)
    version = "1.0.0-rc.2"
    source = "a" * 40
    release = tmp_path.resolve() / "releases"
    answers_path = tmp_path / "answers.yaml"
    answers_path.write_text(json.dumps({
        "module": "core", "version": version,
        "ontology_iri": "https://w3id.org/ds-bp/ontology/modules/core",
        "title": "Core", "description": "A fixture package.",
        "sources": ["core.ttl"], "shapes": ["core-shapes.ttl"], "requires": {},
        "rights": "Candidate fixture", "changes": ["Create the verification fixture."],
        "known_gaps": "none",
    }), encoding="utf-8")
    answers = build_package.read_answers(answers_path)
    assert build_package.write(answers, release) == []
    from assemble_preview import write_mapping

    folder = release / "core" / version
    write_reports(folder)
    write_mapping(tmp_path / "core.ttl", folder)
    catalog, findings = build_catalog.build(release, "Release catalog", "A fixture release.")
    assert findings == []
    (release / "catalog.ttl").write_text(catalog, encoding="utf-8")

    def index():
        path = tmp_path.resolve() / "preview-index.json"
        content = build_index.release_index(tmp_path, {"core": version}, source)
        path.write_bytes(build_index.document_bytes({**content, "preview": True}))
        return path

    return tmp_path.resolve(), release / "core" / version, index, build_package


def test_release_json_migrates_to_the_bundled_verified_index(indexed_core_package):
    root, _, reseal, _ = indexed_core_package
    bundled = reseal()
    supplied = root / "operator-index.json"
    supplied.write_bytes(bundled.read_bytes())
    old = "release.json"
    rows = [row(old, "package-index.json", kind="rebuilt")]

    files, preview, _ = builder.indexed_targets(root, supplied, preview=True)
    resolved, missing, findings = builder.audit(rows, {old}, root, root, files)
    assert preview and not missing and not findings
    assert resolved[0]["target_path"] == "preview-index.json"

    bundled.write_text("{}", encoding="utf-8")
    files, _, _ = builder.indexed_targets(root, supplied, preview=True)
    assert builder.audit(rows, {old}, root, root, files)[2] == [
        "Missing or unsafe target: release.json -> package-index.json",
    ]


def test_release_json_resolves_verified_unmarked_index(indexed_core_package, monkeypatch):
    root, _, reseal, _ = indexed_core_package
    index = json.loads(reseal().read_bytes())
    index.pop("preview")
    builder_module = builder.package_index_builder()
    # The fixture has one module. Verify the unmarked route with its complete fixture selection.
    monkeypatch.setattr(builder_module, "MODULES", {"core"})
    monkeypatch.setattr(builder, "package_index_builder", lambda: builder_module)
    candidate = root / "package-index.json"
    candidate.write_bytes(builder_module.document_bytes(index))
    files, preview, _ = builder.indexed_targets(root, candidate, expected_commit=index["commit"])
    resolved, missing, findings = builder.audit(
        [row("release.json", "package-index.json", kind="rebuilt")], {"release.json"}, root, root, files,
    )
    assert not preview and not missing and not findings
    assert resolved[0]["target_path"] == "package-index.json"


def test_release_index_audit_does_not_fall_back_to_a_source_tree_file(tmp_path):
    (tmp_path / "package-index.json").write_text("{}", encoding="utf-8")
    old = "release.json"
    _, _, findings = builder.audit(
        [row(old, "package-index.json", kind="rebuilt")], {old}, tmp_path, tmp_path, {},
    )
    assert findings == ["Missing or unsafe target: release.json -> package-index.json"]


@pytest.mark.parametrize(("target", "kind", "disposition"), (
    ("release.json", "rebuilt", "migrate-generalized"),
    ("preview-index.json", "rebuilt", "migrate-generalized"),
    ("ds_business_process/package-index.json", "rebuilt", "migrate-generalized"),
    ("package-index.json", "generalized", "migrate-generalized"),
    ("", "excluded", "exclude"),
))
def test_release_record_requires_the_canonical_rebuilt_disposition(tmp_path, target, kind, disposition):
    index = tmp_path / "package-index.json"
    index.write_bytes(b"{}")
    old = "release.json"
    record = row(old, target, disposition=disposition, kind=kind)
    _, _, findings = builder.audit([record], {old}, tmp_path, tmp_path, {index.name: index.name})
    assert findings == [f"Invalid assembled release index disposition: {old} -> {target}"]


def test_release_index_audit_refuses_a_symlink_to_the_verified_index(indexed_core_package):
    root, _, reseal, _ = indexed_core_package
    bundled = reseal()
    supplied = root / "operator-index.json"
    bundled.rename(supplied)
    try:
        bundled.symlink_to(supplied.name)
    except (NotImplementedError, OSError):
        pytest.skip("Symbolic links are unavailable on this host.")
    files, _, _ = builder.indexed_targets(root, supplied, preview=True)
    assert "package-index.json" not in files


@pytest.mark.parametrize("target", (
    "package-index.json", "preview-index.json",
    "ds_business_process/package-index.json", "ds_business_process/preview-index.json",
))
def test_release_index_names_are_reserved_for_the_predecessor_release_record(tmp_path, target):
    old = "other.json"
    _, _, findings = builder.audit([row(old, target, kind="rebuilt")], {old}, tmp_path)
    assert f"Target is reserved for the predecessor release record: {old} -> {target}" in findings


@pytest.mark.parametrize("path", [
    "business_architecture/ontology/build/output/step3-taxonomy.ttl",
    "business_architecture/ontology/step4/baseline/step3-taxonomy.ttl",
])
def test_historical_taxonomy_cannot_claim_the_current_package_as_its_rebuild(path):
    with pytest.raises(ValueError, match="Package artifact target does not match"):
        builder.package_alias(row(path, "releases/core/core.ttl", kind="rebuilt"))
    report = "ds_business_process/migration/core-structure-report.md"
    assert builder.package_alias(row(path, report, disposition="superseded", kind="excluded")) is None


def test_prefixed_package_target_cannot_fall_back_to_a_source_tree_file(tmp_path):
    old = "some-file"
    target = "ds_business_process/releases/core/core.ttl"
    with pytest.raises(ValueError, match="Package artifact target does not match"):
        builder.audit([row(old, target)], {old}, tmp_path)


def test_prefixed_skill_target_needs_a_verified_skill_copy(tmp_path):
    old = "some-file"
    target = "ds_business_process/skills/ontology/SKILL.md"
    decoy = tmp_path / target
    decoy.parent.mkdir(parents=True)
    decoy.write_text("source tree copy", encoding="utf-8")
    _, _, findings = builder.audit([row(old, target)], {old}, tmp_path, tmp_path, {})
    assert findings == [f"Missing or unsafe target: {old} -> {target}"]


def test_indexed_targets_rejects_a_different_committed_staging_transform(indexed_core_package, monkeypatch):
    root, _, reseal, _ = indexed_core_package
    original = builder.committed_blob

    def source_blob(repo, commit, path):
        contents = original(repo, commit, path)
        if commit == "a" * 40 and path == builder.CORE_STAGE:
            return contents + b"\n# Different staging revision.\n"
        return contents

    monkeypatch.setattr(builder, "committed_blob", source_blob)
    with pytest.raises(ValueError, match="Core staging differs"):
        builder.indexed_targets(root, reseal(), preview=True)


@pytest.mark.parametrize("change", ["edit", "remove"])
def test_indexed_targets_rejects_a_resealed_mapping_change(indexed_core_package, change):
    root, package, reseal, _ = indexed_core_package
    mapping = package / "mappings.sssom.tsv"
    manifest_path = package / "manifest.json"
    manifest = json.loads(manifest_path.read_bytes())
    if change == "edit":
        content = mapping.read_bytes().replace(b"0.95", b"0.94")
        mapping.write_bytes(content)
        manifest["files"][mapping.name] = hashlib.sha256(content).hexdigest()
    else:
        mapping.unlink()
        del manifest["files"][mapping.name]
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(ValueError, match="packaged SSSOM mapping table differs from the source commit"):
        builder.indexed_targets(root, reseal(), preview=True)


def test_indexed_targets_rejects_a_resealed_catalog_that_drops_a_dataset(indexed_core_package):
    root, _, reseal, _ = indexed_core_package
    index_path = reseal()
    files, marked, index_bytes = builder.indexed_targets(root, index_path, preview=True)
    assert index_bytes == index_path.read_bytes()
    assert marked and files["releases/catalog.ttl"] == "releases/catalog.ttl"

    catalog = root / "releases/catalog.ttl"
    graph = Graph().parse(catalog)
    assert len(list(graph.triples((None, DCAT.dataset, None)))) == 1
    graph.remove((None, DCAT.dataset, None))
    graph.serialize(catalog, format="turtle")
    with pytest.raises(ValueError, match="collection catalog does not match"):
        builder.indexed_targets(root, reseal(), preview=True)


def test_indexed_targets_rejects_a_resealed_graph_that_drops_a_source_fact(indexed_core_package):
    root, folder, reseal, package_tools = indexed_core_package
    files, _, _ = builder.indexed_targets(root, reseal(), preview=True)
    assert "releases/core/core.ttl" in files

    ontology = folder / "core.ttl"
    graph = Graph().parse(ontology)
    fact = (URIRef("https://example.org/VerifiedClass"), RDF.type, OWL.Class)
    assert fact in graph
    graph.remove(fact)
    graph.serialize(ontology, format="turtle")
    jsonld = folder / "core.jsonld"
    jsonld.write_text(package_tools.jsonld(package_tools.stable_graph(graph)), encoding="utf-8")
    manifest_path = folder / "manifest.json"
    manifest = json.loads(manifest_path.read_bytes())
    manifest["triples"] = len(graph)
    for artifact in (ontology, jsonld):
        manifest["files"][artifact.name] = hashlib.sha256(artifact.read_bytes()).hexdigest()
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(ValueError, match="ontology graph differs from the source commit"):
        builder.indexed_targets(root, reseal(), preview=True)


def test_indexed_targets_rejects_resealed_core_without_either_report(indexed_core_package):
    import build_catalog

    root, folder, reseal, _ = indexed_core_package
    files, _, _ = builder.indexed_targets(root, reseal(), preview=True)
    manifest_path = folder / "manifest.json"
    manifest = json.loads(manifest_path.read_bytes())
    catalog_path = folder / "catalog.ttl"
    catalog = Graph().parse(catalog_path)
    for name in ("canonical-facts.csv", "counts.json"):
        assert f"releases/core/{name}" in files
        del manifest["files"][name]
        (folder / name).unlink()
        distribution = next(subject for subject in catalog.subjects(RDF.type, DCAT.Distribution)
                            if str(subject).endswith(f"/{name}"))
        catalog.remove((None, DCAT.distribution, distribution))
        catalog.remove((distribution, None, None))
    catalog.serialize(catalog_path, format="turtle")
    manifest["files"]["catalog.ttl"] = hashlib.sha256(catalog_path.read_bytes()).hexdigest()
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")

    collection, findings = build_catalog.build(root / "releases", "Release catalog", "A fixture release.")
    assert not findings
    (root / "releases/catalog.ttl").write_text(collection, encoding="utf-8")

    with pytest.raises(ValueError, match="must list both current graph-derived reports"):
        builder.indexed_targets(root, reseal(), preview=True)


def test_core_stage_uses_the_committed_transform_and_rejects_a_different_indexed_version(tmp_path):
    builder.baseline_git(tmp_path, "init", "-q")
    path = tmp_path / builder.CORE_STAGE
    path.parent.mkdir(parents=True)

    def commit_stage(source):
        path.write_text(source, encoding="utf-8")
        builder.baseline_git(tmp_path, "add", builder.CORE_STAGE)
        builder.baseline_git(tmp_path, "-c", "user.name=Test", "-c", "user.email=test@example.org",
                             "commit", "-qm", "Stage fixture")
        return builder.baseline_git(tmp_path, "rev-parse", "HEAD").decode("ascii").strip()

    earlier = commit_stage("def prepare_core(graph):\n    return 'earlier'\n")
    current = commit_stage("def prepare_core(graph):\n    return 'current'\n")
    path.write_text("def prepare_core(graph):\n    return 'dirty'\n", encoding="utf-8")

    assert builder.indexed_core_stage(tmp_path, current)(None) == "current"
    with pytest.raises(ValueError, match="Core staging differs"):
        builder.indexed_core_stage(tmp_path, earlier)


@pytest.mark.parametrize("review", [True, False])
def test_file_map_output_preserves_linked_worktree_metadata(tmp_path, monkeypatch, review):
    repo = tmp_path / "source"
    repo.mkdir()
    monkeypatch.setenv("GIT_DIR", str(tmp_path / "unrelated-git-dir"))
    builder.baseline_git(repo, "init", "-q")
    (repo / "input.txt").write_text("tracked input")
    builder.baseline_git(repo, "add", "input.txt")
    builder.baseline_git(repo, "-c", "user.name=Test", "-c", "user.email=test@example.org",
                         "commit", "-qm", "fixture")
    worktree = tmp_path / "worktree"
    builder.baseline_git(repo, "worktree", "add", "-q", "--detach", str(worktree), "HEAD")
    private, common = builder.git_metadata_dirs(worktree)
    assert private != common
    assert common == (repo / ".git").resolve()
    assert not (tmp_path / "unrelated-git-dir").exists()
    for output in (worktree / ".git", private / "HEAD", common / "config", common.with_name(".GIT") / "index"):
        with pytest.raises(ValueError, match="Git metadata|protected input"):
            builder.protect_map_output(output, worktree, None, None, set(), [],
                                       review=review, git_dirs=(private, common))


def test_final_map_protects_tracked_sources_through_checkout_aliases(tmp_path, monkeypatch):
    repo = tmp_path / "source"
    repo.mkdir()
    (repo / "input.txt").write_text("tracked")
    alias = tmp_path / "alias"
    try:
        alias.symlink_to(repo, target_is_directory=True)
    except (NotImplementedError, OSError):
        pytest.skip("creating a directory symlink requires filesystem support")
    index = tmp_path / "index.json"
    index.write_text("index")
    for output, message in ((repo / "input.txt", "tracked source"),
                            (index, "separately from their input files")):
        with pytest.raises(ValueError, match=message):
            builder.protect_map_output(output, alias, None, index, {"input.txt"}, [], review=False)


def test_ontology_open_items_migration_traces_every_predecessor_section():
    source = "business_architecture/ontology/OPEN-ITEMS.md"
    old = builder.baseline_git(builder.REPO, "show", f"{builder.BASELINE}:{source}").decode()
    headings = {line.removeprefix("## ") for line in old.splitlines() if line.startswith("## ")}
    assert headings
    guide = (builder.PROJECT / "KNOWN-OPEN-ITEMS.md").read_text(encoding="utf-8")
    trace = guide.split("## Trace to the predecessor ontology guide\n", 1)[1]
    for heading in headings:
        assert f"| {heading} |" in trace

    paths = {source, source.removesuffix(".md") + ".html"}
    rows = [row for row in builder.collect([builder.PROJECT / "migration/operator-guide-files.csv"])
            if row["path"] in paths]
    assert {row["target_path"] for row in rows} == {
        "ds_business_process/KNOWN-OPEN-ITEMS.md", "ds_business_process/KNOWN-OPEN-ITEMS.html",
    }
    _, missing, findings = builder.audit(rows, paths, builder.REPO, text_scan=builder.migrated_text_scan())
    assert not missing and not findings


def test_apqc_crosscheck_migration_separates_scope_history_and_scores(tmp_path):
    ontology = "business_architecture/ontology"
    build = f"{ontology}/build/apqc_crosscheck.py"
    output = f"{ontology}/build/output/apqc_crosscheck_results.json"
    report = f"{ontology}/apqc-crosscheck-report.md"
    scope = f"{ontology}/apqc-scope-decisions.md"
    workbook = "business_architecture/reference/APQC-PCF-Downstream-Petroleum-v7.2.2.xlsx"
    process_map = "business_architecture/business_process/downstream_process_map.json"

    def frozen(relative):
        return builder.baseline_git(builder.REPO, "show", f"{builder.BASELINE}:{relative}")

    for relative in (build, workbook, process_map):
        target = tmp_path / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(frozen(relative))
    replay = subprocess.run([sys.executable, str(tmp_path / build)], check=True, capture_output=True, text=True)
    assert "PCF elements loaded: 2012" in replay.stderr
    assert "Repo nodes: 707" in replay.stderr
    for identifier in (12894, 12895, 12897, 12893, 10153, 20085):
        assert f"{identifier}: FOUND " in replay.stdout
    assert "10006: NOT FOUND in 7.2.2" in replay.stdout

    archived = {row["label"]: row for row in json.loads(frozen(output))}
    rebuilt = {row["label"]: row for row in json.loads((tmp_path / output).read_bytes())}
    assert len(archived) == 74 and archived.keys() == rebuilt.keys()
    assert all(archived[label]["n"] == rebuilt[label]["n"] for label in archived)
    scores_changed = sum(archived[label]["avg"] != rebuilt[label]["avg"] for label in archived)
    gaps_changed = sum(archived[label]["gaps"] != rebuilt[label]["gaps"] for label in archived)
    assert (scores_changed, gaps_changed) == (19, 48)
    assert "(680 nodes, L0–L6)" in frozen(report).decode()

    old_scope = frozen(scope).decode().split("## Summary (", 1)[1]
    guide = builder.PROJECT / "regression/README.md"
    trace = guide.read_text(encoding="utf-8").split("### Predecessor APQC review\n", 1)[1].split("\n## ", 1)[0]
    assert f"matches the archive's {len(archived)} groups" in trace
    assert f"Average scores change in {scores_changed} groups, and gap details change in {gaps_changed} groups." in trace
    scope_rows = re.findall(r"^\| (\d+) \| [^|]+ \| (IN SCOPE|OUT — boundary note) \|", old_scope, re.M)
    assert len(scope_rows) == 7
    dispositions = {"IN SCOPE": "In scope", "OUT — boundary note": "Outside scope"}
    assert re.findall(r"^\| (\d+) \| [^|]+ \| ([^|]+) \|", trace, re.M) == [
        (number, dispositions[status]) for number, status in scope_rows
    ]

    paths = {report, scope, build, output}
    rows = [row for row in builder.collect([builder.PROJECT / "migration/apqc-edition-files.csv"])
            if row["path"] in paths]
    assert len(rows) == len(paths)
    assert {row["path"]: row["disposition"] for row in rows} == {
        report: "migrate-generalized", scope: "migrate-generalized",
        build: "superseded", output: "superseded",
    }
    scan = builder.migrated_text_scan()
    _, missing, findings = builder.audit(rows, paths, builder.REPO, text_scan=scan)
    assert not missing and not findings
    html = guide.with_suffix(".html")
    assert not any(scan(html.relative_to(builder.REPO).as_posix(), html.read_bytes()).values())


def test_business_closeout_migration_preserves_each_numbered_point():
    source = "business_architecture/ontology/business-closeout"
    guide = "ds_business_process/KNOWN-OPEN-ITEMS"
    pairs = {f"{source}.{extension}": f"{guide}.{extension}" for extension in ("md", "html")}
    old_markdown, old_html = (
        builder.baseline_git(builder.REPO, "show", f"{builder.BASELINE}:{predecessor}").decode()
        for predecessor in pairs
    )
    points = re.findall(r"^\| (\d+) \|", old_markdown, re.MULTILINE)
    assert points == [str(number) for number in range(1, 19)]
    assert points == re.findall(r'<tr><td class="num">(\d+)</td>', old_html)

    current = (builder.REPO / f"{guide}.md").read_text(encoding="utf-8")
    trace = current.split("### Earlier business closeout questions\n", 1)[1].split(
        "### Earlier module changelog questions\n", 1
    )[0]
    assert re.findall(r"^\| (\d+) \|", trace, re.MULTILINE) == points
    for topic in ("Supply Chain ontology mapping", "Resolvable identifiers", "Held process rows"):
        assert f"| {topic} |" in trace

    rows = [row for row in builder.collect([builder.PROJECT / "migration/operator-guide-files.csv"])
            if row["path"] in pairs]
    assert len(rows) == len(pairs)
    assert {row["path"]: row["target_path"] for row in rows} == pairs
    _, missing, findings = builder.audit(rows, set(pairs), builder.REPO, text_scan=builder.migrated_text_scan())
    assert not missing and not findings


# A trace row names its predecessor heading, except where that heading carries
# the predecessor's product name, which the shipped guides leave out.
RENAMED_TRACE_ROWS = {"What KPI Store does": "What the release does"}


@pytest.mark.parametrize(("guide", "trace_heading", "extensions"), (
    ("HANDOUT", "handout", {"md", "html"}),
    ("README", "release overview", {"md"}),
    ("HOW-TO-UPDATE", "update guide", {"md", "html"}),
))
def test_root_operator_guide_preserves_the_predecessor_section_trace(guide, trace_heading, extensions):
    archived = builder.baseline_git(builder.REPO, "show", f"{builder.BASELINE}:{guide}.md")
    headings = {line.removeprefix("## ") for line in archived.decode().splitlines() if line.startswith("## ")}
    assert headings
    current = (builder.PROJECT / f"{guide}.md").read_text(encoding="utf-8")
    trace = current.split(f"## Trace to the predecessor {trace_heading}\n", 1)[1]
    for heading in headings:
        assert f"| {RENAMED_TRACE_ROWS.get(heading, heading)} |" in trace

    paths = {f"{guide}.{extension}" for extension in extensions}
    rows = [row for row in builder.collect([builder.PROJECT / "migration/operator-guide-files.csv"])
            if row["path"] in paths]
    assert {row["target_path"] for row in rows} == {f"ds_business_process/{path}" for path in paths}
    _, missing, findings = builder.audit(rows, paths, builder.REPO, text_scan=builder.migrated_text_scan())
    assert not missing and not findings


def test_business_glossary_migration_covers_every_predecessor_term():
    source = "business_architecture/domain/business-glossary"
    archived = builder.baseline_git(builder.REPO, "show", f"{builder.BASELINE}:{source}.md")
    target = "ds_business_process/BUSINESS-GLOSSARY"
    current = (builder.REPO / f"{target}.md").read_text(encoding="utf-8")

    def terms(markdown):
        return [line.split("|")[1].strip() for line in markdown.splitlines()
                if line.startswith("| ") and not line.startswith(("| Term |", "| ---"))]

    assert terms(archived.decode())
    assert terms(current) == terms(archived.decode())
    paths = {f"{source}.md", f"{source}.html"}
    rows = [row for row in builder.collect([builder.PROJECT / "migration/operator-guide-files.csv"])
            if row["path"] in paths]
    assert {row["target_path"] for row in rows} == {f"{target}.md", f"{target}.html"}
    _, missing, findings = builder.audit(rows, paths, builder.REPO, text_scan=builder.migrated_text_scan())
    assert not missing and not findings


def test_data_domain_register_migration_preserves_the_predecessor_domains():
    source = "business_architecture/domain/data-domain-register.md"
    target = "ds_business_process/DATA-DOMAIN-REGISTER.md"
    old = builder.baseline_git(builder.REPO, "show", f"{builder.BASELINE}:{source}").decode()
    current = (builder.REPO / target).read_text(encoding="utf-8")

    def domains(markdown):
        section = markdown.split("## Domains\n", 1)[1].split("\n## ", 1)[0]
        return [line.split("|")[1].strip().strip("*") for line in section.splitlines()
                if line.startswith("| ") and not line.startswith(("| Domain |", "| ---"))]

    assert domains(old) and domains(old) == domains(current)
    rows = [row for row in builder.collect([builder.PROJECT / "migration/operator-guide-files.csv"])
            if row["path"] == source]
    assert [row["target_path"] for row in rows] == [target]
    _, missing, findings = builder.audit(rows, {source}, builder.REPO, text_scan=builder.migrated_text_scan())
    assert not missing and not findings


def test_market_data_and_commercial_risk_draft_migration_covers_predecessor_sections():
    source = "business_architecture/domain/market-data-and-commercial-risk-draft.md"
    target = "ds_business_process/MARKET-DATA-AND-COMMERCIAL-RISK.md"
    old = builder.baseline_git(builder.REPO, "show", f"{builder.BASELINE}:{source}").decode()
    current = (builder.REPO / target).read_text(encoding="utf-8")
    headings = [line for line in old.splitlines() if line.startswith("## ")]
    assert headings and headings == [line for line in current.splitlines() if line.startswith("## ")]

    rows = [row for row in builder.collect([builder.PROJECT / "migration/operator-guide-files.csv"])
            if row["path"] == source]
    assert [row["target_path"] for row in rows] == [target]
    _, missing, findings = builder.audit(rows, {source}, builder.REPO, text_scan=builder.migrated_text_scan())
    assert not missing and not findings


def test_projection_skill_run_migration_traces_guides_and_test():
    source = "business_architecture/ontology/projection/skill-run"
    expected = {
        f"{source}/README.md": "ds_business_process/projection/README.md",
        f"{source}/README.html": "ds_business_process/projection/README.html",
        f"{source}/test_skill_run.py": "ds_business_process/batches/B72-release-package-inputs/test_indexed_projection.py",
    }
    archived = builder.baseline_git(builder.REPO, "show", f"{builder.BASELINE}:{source}/README.md").decode()
    headings = [line.removeprefix("## ") for line in archived.splitlines() if line.startswith("## ")]
    current = (builder.REPO / expected[f"{source}/README.md"]).read_text(encoding="utf-8")
    trace = current.split("## Trace to the predecessor skill run\n", 1)[1].split("\n## ", 1)[0]
    assert headings and all(f"| {heading} |" in trace for heading in headings)

    rows = [row for row in builder.collect([builder.PROJECT / "migration/projection-inputs-files.csv"])
            if row["path"] in expected]
    assert {row["path"]: row["target_path"] for row in rows} == expected
    _, missing, findings = builder.audit(rows, set(expected), builder.REPO, text_scan=builder.migrated_text_scan())
    assert not missing and not findings


def test_core_vocabulary_alias_selects_the_core_package_graph():
    predecessor = "business_architecture/ontology/release/core-vocabulary.ttl"
    assert builder.package_alias(row(predecessor, "releases/core/core.ttl")) == "releases/core/core.ttl"
    with pytest.raises(ValueError, match="Package artifact target does not match"):
        builder.package_alias(row(predecessor, "releases/kpi/kpi.ttl"))


def test_core_vocabulary_preserves_the_protected_release_with_reviewed_changes():
    def frozen(path):
        return Graph().parse(data=builder.committed_blob(builder.REPO, builder.BASELINE, path), format="turtle")

    base = "business_architecture/ontology"
    vocabulary = frozen(f"{base}/release/core-vocabulary.ttl")
    released = frozen(f"{base}/releases/core/2.4.0/core.ttl")
    vocabulary_terms = set(vocabulary.subjects())
    assert len(vocabulary_terms) == 65
    with (builder.PROJECT / "migration/core-term-map.csv").open(newline="", encoding="utf-8") as stream:
        rows = [entry for entry in csv.DictReader(stream) if URIRef(entry["baseline_iri"]) in vocabulary_terms]
    assert len(rows) == len(vocabulary_terms)
    assert {URIRef(entry["baseline_iri"]) for entry in rows} == vocabulary_terms
    successors = {URIRef(entry["baseline_iri"]): URIRef(entry["new_iri"]) for entry in rows}
    assert len(set(successors.values())) == len(vocabulary_terms)

    core = Graph().parse(builder.PROJECT / "ontology/core/core.ttl")
    assert all((term, RDF.type, None) in released for term in vocabulary_terms)
    expected = {
        (successors[term], successors.get(predicate, predicate), successors.get(value, value))
        for term in vocabulary_terms for predicate, value in released.predicate_objects(term)
        if predicate != DCTERMS.bibliographicCitation
    }
    reviewed = Graph().parse(
        builder.PROJECT / "batches/B189-core-definition-evidence/core-definition-evidence.ttl"
    )
    follow_up = Graph().parse(
        builder.PROJECT / "batches/B191-core-party-reference-evidence/core-reviewed-evidence.ttl"
    )
    reviewed += follow_up
    operating_mode = Namespace("https://w3id.org/ds-bp/ontology/")
    operating_terms = {operating_mode.OperatingMode, operating_mode["operating-mode/continuous"]}
    assert operating_terms <= set(successors.values())
    mode_answers = builder.PROJECT / "regression/answers/q115-operating-mode-boundaries.csv"
    with mode_answers.open(newline="", encoding="utf-8") as stream:
        mode_definitions = {
            URIRef(item["term"]): Literal(item["definition"], lang="en")
            for item in csv.DictReader(stream) if URIRef(item["term"]) in operating_terms
        }
    assert set(mode_definitions) == operating_terms
    for term, definition in mode_definitions.items():
        reviewed.set((term, SKOS.definition, definition))
    process_kind = operating_mode["concept-kind/process"]
    assert process_kind in successors.values()
    with (builder.PROJECT / "regression/answers/q115b-process-kind-cadence.csv").open(
        newline="", encoding="utf-8",
    ) as stream:
        process_definition, = {item["definition"] for item in csv.DictReader(stream)}
    reviewed.set((process_kind, SKOS.definition, Literal(process_definition, lang="en")))
    changed_definitions = {
        triple for triple in expected
        if triple[1] == SKOS.definition and any(
            value != triple[2] for value in reviewed.objects(triple[0], SKOS.definition)
        )
    }
    assert len(changed_definitions) == 24
    changed_terms = {term for term, _, _ in changed_definitions}
    for entry in rows:
        term = URIRef(entry["new_iri"])
        assert entry["status"] == ("modified" if term in changed_terms else "retained")
        if term in changed_terms:
            assert set(core.objects(term, SKOS.definition)) == set(reviewed.objects(term, SKOS.definition))
            decision = "DSBP-DEC-0323" if (term, SKOS.definition, None) in follow_up else "DSBP-DEC-0321"
            if term in operating_terms:
                decision = "DSBP-DEC-0380"
            elif term == process_kind:
                decision = "DSBP-DEC-0386"
            assert decision in entry["note"]
    assert expected - set(core) == changed_definitions
    stage = runpy.run_path(str(builder.REPO / builder.CORE_STAGE))["prepare_core"]
    staged = stage(core)
    neutral = Namespace("https://w3id.org/ds-bp/ontology/")
    revised_ranges = {
        (neutral[name], RDFS.range, RDF.langString) for name in ("plannedChildNote", "priorPreferredLabel")
    }
    assert expected - set(staged) == revised_ranges | changed_definitions

    legacy_property = URIRef("https://w3id.org/mpc/ontology/modules/core/responsibleDomain")
    provisional, = vocabulary.objects(legacy_property, SKOS.definition)
    assert set(vocabulary - released) == {(legacy_property, SKOS.definition, provisional)}
    assert (legacy_property, OWL.deprecated, Literal(True)) in released
    assert (successors[legacy_property], OWL.deprecated, Literal(True)) in core
    assert (
        URIRef("https://w3id.org/ds-bp/ontology/businessDomain"), RDF.type, OWL.ObjectProperty,
    ) in core
