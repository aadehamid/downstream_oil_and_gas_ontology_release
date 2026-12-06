"""Check the frozen inventory and successor-file requirements."""

import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest
from rdflib import Graph, Namespace, URIRef
from rdflib.namespace import OWL, RDF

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


def test_known_tree_and_unique_working_dispositions():
    before = builder.baseline_paths(builder.REPO)
    rows = builder.collect(sorted((builder.PROJECT / "migration").glob("*-files.csv")))
    paths = [entry["path"] for entry in rows]
    assert len(before) == 1004
    assert len(paths) == len(set(paths))
    assert set(paths) <= before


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


def test_reports_each_missing_duplicate_and_unexpected_path(tmp_path):
    target = tmp_path / "valid.txt"
    target.write_text("target")
    (tmp_path / "copy.txt").symlink_to(target)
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
    assert builder.audit(rows, {"one", "two"}, tmp_path, tracked_targets=set())[2] == [
        f"Target not recorded at the source commit: one -> {target}",
        f"Target not recorded at the source commit: two -> {target}",
    ]
    assert not builder.audit(rows, {"one", "two"}, tmp_path, tracked_targets={target})[2]


@pytest.mark.parametrize("state", ("inventory", "unapproved", "stale", "approved"))
def test_file_map_requires_the_exact_approved_exclusions_only_at_final_cut(
        tmp_path, monkeypatch, state):
    project = tmp_path / "ds_business_process"
    migration = project / "migration"
    migration.mkdir(parents=True)
    release = tmp_path / "release"
    release.mkdir()
    target = "current.txt"
    (tmp_path / target).write_text("current")
    rows = [
        row("unchanged", target),
        row("archived", "", "exclude", "excluded"),
        row("superseded", target, "superseded", "excluded"),
    ]
    shard = migration / "test-files.csv"
    builder.write_map(shard, rows)
    tracked = {target, shard.relative_to(tmp_path).as_posix()}
    if state in {"stale", "approved"}:
        tracked.add(builder.APPROVED_EXCLUSIONS)
    expected = builder.map_text(builder.excluded_rows(rows)).encode()
    committed = expected.replace(b"Tested predecessor disposition.", b"Different rationale.", 1) \
        if state == "stale" else expected
    git_calls = []

    def git(repo, *args):
        git_calls.append(args)
        if args == ("rev-parse", "HEAD"):
            return b"source-commit"
        if args == ("status", "--porcelain", "--untracked-files=no"):
            return b""
        if args == ("cat-file", "blob", f"source-commit:{builder.APPROVED_EXCLUSIONS}"):
            return committed
        pytest.fail(f"Unexpected Git call: {args}")

    monkeypatch.setattr(builder, "REPO", tmp_path)
    monkeypatch.setattr(builder, "PROJECT", project)
    monkeypatch.setattr(builder, "baseline_git", git)
    monkeypatch.setattr(builder, "tree_paths", lambda repo, ref: tracked)
    monkeypatch.setattr(builder, "baseline_modes", lambda repo: {item["path"]: b"100644" for item in rows})
    monkeypatch.setattr(builder, "indexed_targets", lambda *a, **kw: ({}, False, b"index"))
    for name in ("verified_viewer_targets", "verified_skill_targets", "verified_intake_targets"):
        monkeypatch.setattr(builder, name, lambda *a, **kw: {})

    final = tmp_path / "files.csv"
    review = tmp_path / "exclusions-for-review.csv"
    args = ["build_files_map.py", "--release-tree", str(release), "--package-index", "unused",
            "--out", str(final)]
    if state == "inventory":
        args.extend(["--inventory", "--exclusions-out", str(review)])
    monkeypatch.setattr(sys, "argv", args)
    if state in {"unapproved", "stale"}:
        with pytest.raises(SystemExit) as exc:
            builder.main()
        assert exc.value.code == 1
        assert not final.exists()
    else:
        assert builder.main() == 0
        if state == "inventory":
            assert review.read_bytes() == expected
            assert not final.exists()
            assert not any(call[0] == "cat-file" for call in git_calls)
        else:
            assert final.is_file()
            assert ("cat-file", "blob", f"source-commit:{builder.APPROVED_EXCLUSIONS}") in git_calls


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
    assert builder.audit(rows, {output}, tmp_path, release, tracked_targets={tracked})[2] == [
        f"Missing or unsafe target: {output} -> {tracked}",
    ]
    resolved, missing, findings = builder.audit(
        rows, {output}, tmp_path, release, {output: output}, tracked_targets=set())
    assert not missing and not findings
    assert resolved[0]["target_path"] == output
    rows[0]["target_path"] = "draft/index.html"
    assert builder.audit(rows, {output}, tmp_path, release, {output: output})[2] == [
        f"Invalid assembled viewer disposition: {output}",
    ]


@pytest.mark.parametrize("target", ["projection/offline/indexed-projection.json",
                                    "ds_business_process/intake/kpi-intake-form.xlsx"])
def test_unrelated_predecessor_cannot_claim_reserved_release_output(tmp_path, target):
    local = tmp_path / target
    local.parent.mkdir(parents=True)
    local.write_text("unverified working copy")
    old = "legacy/live-store-result.json"
    assert any("Target is reserved" in finding for finding in
               builder.audit([row(old, target, kind="rebuilt")], {old}, tmp_path, tracked_targets={target})[2])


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
    assert builder.audit(rows, {"old-tool"}, tmp_path, tracked_targets={target})[2] == [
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
    }
    for name, contents in sources.items():
        (tmp_path / name).write_bytes(contents)
    monkeypatch.setattr(builder, "baseline_git", lambda repo, command, path: sources[Path(path).name])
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
    write_reports(release / "core" / version)
    catalog, findings = build_catalog.build(release, "Release catalog", "A fixture release.")
    assert findings == []
    (release / "catalog.ttl").write_text(catalog, encoding="utf-8")

    def index():
        path = tmp_path.resolve() / "preview-index.json"
        content = build_index.release_index(tmp_path, {"core": version}, source)
        path.write_bytes(build_index.document_bytes({**content, "preview": True}))
        return path

    return tmp_path.resolve(), release / "core" / version, index, build_package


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
