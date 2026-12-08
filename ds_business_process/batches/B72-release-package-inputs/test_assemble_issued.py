"""Rehearse the issued package workflow with synthetic ontology and approval data."""

from hashlib import sha256
import json
from pathlib import Path

import pytest
from rdflib import Graph, Literal, URIRef
from rdflib.namespace import DCTERMS, OWL, RDF, RDFS

import assemble_issued
import assemble_preview
import build_index


COMMIT = "a" * 40
CANDIDATE = "1.0.0-rc.3"
VERSION = "1.0.0"


@pytest.fixture
def planned_sources(tmp_path, monkeypatch):
    planned = {}
    for module in build_index.MODULES:
        ontology = URIRef(build_index.MODULE_NAMESPACE + module)
        definition = URIRef(f"https://example.org/fixture/{module}")
        graph = Graph()
        graph.add((ontology, RDF.type, OWL.Ontology))
        graph.add((ontology, DCTERMS.title, Literal(f"Fixture {module}", lang="en")))
        graph.add((ontology, DCTERMS.description, Literal("Synthetic release assembly fixture.", lang="en")))
        graph.add((definition, RDF.type, OWL.Class))
        graph.add((definition, RDFS.label, Literal("Example class", lang="en")))
        if module == "core":
            apqc = URIRef("https://w3id.org/ds-bp/ontology/source/apqc-pcf-7.2.2")
            graph.add((apqc, RDF.type, DCTERMS.BibliographicResource))
            graph.add((apqc, DCTERMS.rights, Literal("Used with attribution per the APQC/IBM license.", lang="en")))
        directory = tmp_path / module
        directory.mkdir()
        source = directory / f"{module}.ttl"
        graph.serialize(source, format="turtle")
        shapes = directory / f"{module}-shapes.ttl"
        shapes.write_text(
            f"<https://example.org/fixture/{module}/shape> a <http://www.w3.org/ns/shacl#NodeShape> .",
            encoding="utf-8",
        )
        planned[module] = (source, shapes, set() if module == "core" else {"core"})
    mapping = planned["party"][0].with_name(build_index.MAPPING_FILE)
    template = Path(build_index.__file__).parents[3] / "skills/ontology/templates/mappings.sssom.tsv"
    mapping.write_bytes(template.read_bytes())
    monkeypatch.setattr(assemble_preview, "inputs", lambda: planned)
    monkeypatch.setattr(assemble_preview, "git", lambda operation, *args: COMMIT if operation == "rev-parse" else "")
    monkeypatch.setattr(assemble_preview, "authority_bytes",
                        lambda *args: {"process-authority/office_lanes.json": b'{"lanes": []}\n'})
    return planned


def approval_for(preview_bytes):
    return {
        "format": 1, "sourceCommit": COMMIT, "previewIndexSha256": sha256(preview_bytes).hexdigest(),
        "issued": "2026-12-07",
        "approval": {
            "who": "Synthetic release reviewer",
            "recorded_in": "Synthetic acceptance fixture",
            "words": "Approve this synthetic test package only.",
        },
        "modules": {module: {
            "version": VERSION, "requires": {} if module == "core" else {"core": VERSION},
            "changes": ["Test fixture release: issue the reviewed synthetic definitions, minor."],
            "knownGaps": "none",
        } for module in sorted(build_index.MODULES)},
    }


@pytest.fixture
def preview_and_approval(tmp_path, planned_sources):
    preview = tmp_path / "preview"
    assemble_preview.assemble(preview, CANDIDATE)
    index = preview / "preview-index.json"
    approval = tmp_path / "approval.json"
    approval.write_bytes(json.dumps(approval_for(index.read_bytes()), separators=(",", ":")).encode())
    return preview, index, approval


def test_approved_cut_retains_content_and_records_issued_metadata(tmp_path, preview_and_approval):
    preview, index, approval = preview_and_approval
    approved_index = index.read_bytes()
    out = tmp_path / "issued"
    assemble_issued.assemble(preview, index, approval, out)
    after = build_index.verify_reviewed_index(out, out / "package-index.json")
    assert {row["version"] for row in after["inputs"]} == {VERSION}
    assert index.read_bytes() == approved_index
    assert (out / "release-approval.json").read_bytes() == approval.read_bytes()
    assert after["bundleFiles"]["release-approval.json"] == sha256(approval.read_bytes()).hexdigest()
    core = out / "releases/core" / VERSION
    manifest = json.loads((core / "manifest.json").read_bytes())
    assert manifest["approved_by"] == approval_for(approved_index)["approval"]
    assert manifest["issued"] == "2026-12-07"
    assert {"canonical-facts.csv", "counts.json"} <= manifest["files"].keys()
    mapping = build_index.MAPPING_FILE
    prior_mapping = preview / "releases/party" / CANDIDATE / mapping
    issued_mapping = out / "releases/party" / VERSION / mapping
    assert issued_mapping.read_bytes() == prior_mapping.read_bytes()
    issued_manifest = json.loads(issued_mapping.with_name("manifest.json").read_bytes())
    assert issued_manifest["files"][mapping] == sha256(prior_mapping.read_bytes()).hexdigest()
    with pytest.raises(ValueError, match="new output directory"):
        assemble_issued.assemble(preview, index, approval, out)


def test_cut_refuses_changed_source_and_leaves_no_output(tmp_path, preview_and_approval, planned_sources):
    preview, index, approval = preview_and_approval
    source = planned_sources["core"][0]
    graph = Graph().parse(source)
    graph.add((URIRef("https://example.org/fixture/core"), RDFS.label, Literal("Unreviewed label")))
    graph.serialize(source, format="turtle")
    out = tmp_path / "refused"
    with pytest.raises(ValueError, match="differs from the approved preview graph"):
        assemble_issued.assemble(preview, index, approval, out)
    assert not out.exists()


@pytest.mark.parametrize("change", ["commit", "index", "date", "words", "version", "missing"])
def test_cut_plan_checks_approval_scope(change):
    preview = {"commit": COMMIT, "inputs": [
        {"module": module, "version": CANDIDATE} for module in sorted(build_index.MODULES)
    ]}
    raw = build_index.document_bytes(preview)
    plan = approval_for(raw)
    if change == "commit":
        plan["sourceCommit"] = "b" * 40
    elif change == "index":
        plan["previewIndexSha256"] = "b" * 64
    elif change == "date":
        plan["issued"] = "2026-02-30"
    elif change == "words":
        plan["approval"]["words"] = ""
    elif change == "version":
        plan["modules"]["core"]["version"] = CANDIDATE
    else:
        del plan["modules"]["core"]
    with pytest.raises(ValueError):
        assemble_issued.cut_plan(build_index.document_bytes(plan), preview, raw)


def test_cut_refuses_output_under_approved_preview(tmp_path):
    preview = tmp_path / "preview"
    preview.mkdir()
    with pytest.raises(ValueError, match="outside the approved preview"):
        assemble_issued.assemble(preview, tmp_path / "index", tmp_path / "approval", preview / "issued")


def test_cut_refuses_a_shapes_change_and_leaves_no_output(tmp_path, preview_and_approval, planned_sources):
    preview, index, approval = preview_and_approval
    planned_sources["core"][1].write_text(
        "<https://example.org/FixtureShape> a <http://www.w3.org/ns/shacl#NodeShape> .",
        encoding="utf-8",
    )
    out = tmp_path / "refused"
    with pytest.raises(ValueError, match="shapes differ from the approved preview"):
        assemble_issued.assemble(preview, index, approval, out)
    assert not out.exists()


@pytest.mark.parametrize("change", ["edit", "remove"])
def test_cut_refuses_a_mapping_table_change(tmp_path, preview_and_approval, planned_sources, change):
    preview, index, approval = preview_and_approval
    mapping = planned_sources["party"][0].with_name(build_index.MAPPING_FILE)
    if change == "edit":
        mapping.write_bytes(mapping.read_bytes().replace(b"0.95", b"0.94"))
    else:
        mapping.unlink()
    out = tmp_path / "refused"
    with pytest.raises(ValueError, match="issued SSSOM mapping table differs from the approved preview"):
        assemble_issued.assemble(preview, index, approval, out)
    assert not out.exists()


def test_preview_refuses_a_malformed_mapping_table(tmp_path, planned_sources):
    mapping = planned_sources["party"][0].with_name(build_index.MAPPING_FILE)
    mapping.write_text("Malformed mapping table.\n", encoding="utf-8")
    out = tmp_path / "refused"
    with pytest.raises(ValueError, match="party: invalid SSSOM mapping table"):
        assemble_preview.assemble(out, CANDIDATE)
    assert not out.exists()


def test_cut_refuses_a_different_source_commit(tmp_path, preview_and_approval, monkeypatch):
    preview, index, approval = preview_and_approval
    monkeypatch.setattr(assemble_preview, "git", lambda operation, *args: "b" * 40 if operation == "rev-parse" else "")
    out = tmp_path / "refused"
    with pytest.raises(ValueError, match="approved preview's source commit"):
        assemble_issued.assemble(preview, index, approval, out)
    assert not out.exists()


def test_cut_refuses_changed_authority_files(tmp_path, preview_and_approval, monkeypatch):
    preview, index, approval = preview_and_approval
    monkeypatch.setattr(assemble_preview, "authority_bytes",
                        lambda *args: {"process-authority/office_lanes.json": b'{"lanes": ["other"]}\n'})
    out = tmp_path / "refused"
    with pytest.raises(ValueError, match="office_lanes.json: the issued file differs"):
        assemble_issued.assemble(preview, index, approval, out)
    assert not out.exists()
