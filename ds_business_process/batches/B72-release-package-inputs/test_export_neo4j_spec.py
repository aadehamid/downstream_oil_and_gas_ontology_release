"""Verify metadata, endpoint references and provenance checks in the graph design export."""

from hashlib import sha256
import json
import sys
from types import SimpleNamespace

import pytest
from jsonschema import ValidationError
from rdflib import Graph

import export_neo4j_spec as exporter


def test_spec_keeps_properties_and_all_relationship_pairs():
    data = Graph().parse(data="""
        @prefix skos: <http://www.w3.org/2004/02/skos/core#> .
        <urn:example:Pump> skos:definition "Une pompe"@fr, "Moves liquid."@en ;
            skos:altLabel "Liquid pump"@en, "   "@en .
    """, format="turtle")
    schema = json.loads((exporter.indexed.preflight.PROJECT.parent / exporter.SCHEMA).read_bytes())
    nodes = {"ex_Pump": {"ex_tags": SimpleNamespace(base="STRING", listed=True, required=True)}}
    relations = {"ex_connects": {("ex_Pump", "ex_Tank"), ("ex_Filter", "ex_Tank")}}
    index = {"inputs": [{"module": "core", "version": "1.0.0"}]}
    doc = exporter.document(data, nodes, relations, ["not a predicate path", "not a predicate path"],
                            {"ex": "urn:example:"}, schema, index, {"sourceCommit": "example"})

    assert set(doc["nodes"]) == {"Resource", "ex_Pump", "ex_Tank", "ex_Filter"}
    pump = doc["nodes"]["ex_Pump"]
    assert pump["description"] == "Moves liquid."
    assert pump["aliases"] == ["Liquid pump"]
    assert pump["reference"] == "urn:example:Pump"
    assert pump["properties"]["ex_tags"] == {
        "type": "LIST<STRING>", "must_exist": True, "reference": "urn:example:tags",
    }
    assert {(rel["from"]["node"], rel["to"]["node"]) for rel in doc["relationships"].values()} == relations["ex_connects"]
    assert all(node in doc["nodes"] for rel in doc["relationships"].values()
               for node in (rel["from"]["node"], rel["to"]["node"]))
    assert doc["extensions"]["custom"]["rdfProjection"] == {
        "sourceCommit": "example", "left_out": ["not a predicate path"],
    }
    nodes["ex_Pump"]["ex_tags"].base = "TEXT"
    with pytest.raises(ValidationError):
        exporter.document(data, nodes, relations, [], {"ex": "urn:example:"}, schema, index, {})


def test_spec_checks_selected_shape_hash_before_parsing(tmp_path):
    path = tmp_path / "shapes.ttl"
    path.write_bytes(b"<item> <urn:predicate> <urn:target> .")
    record = {"path": path.name, "sha256": sha256(path.read_bytes()).hexdigest()}
    index = {"inputs": [{"module": "core", "version": "1.0.0"}],
             "packageRecords": {"core": {"shapes": record}}}
    [triple] = exporter.verified_graph(tmp_path, index, shapes=True)
    assert str(triple[0]) == f"{exporter.build_index.MODULE_NAMESPACE}core/1.0.0/item"
    path.write_bytes(b"<item> <urn:predicate> <urn:modified> .")
    with pytest.raises(ValueError, match="Indexed bytes changed"):
        exporter.verified_graph(tmp_path, index, shapes=True)


def test_verify_refuses_different_bytes_without_rewriting(tmp_path, monkeypatch):
    destination = tmp_path / "spec.json"
    index_path = tmp_path / "package-index.json"
    content = {"schema": "example"}
    expected = exporter.build_index.document_bytes(content)
    monkeypatch.setattr(exporter, "export", lambda *args, **kwargs: content)
    monkeypatch.setattr(sys, "argv", [
        "export_neo4j_spec.py", "--release-tree", str(tmp_path), "--index", str(index_path),
        "--out", str(destination), "--verify",
    ])
    destination.write_bytes(expected)
    exporter.main()
    destination.write_bytes(expected + b" ")
    with pytest.raises(SystemExit) as error:
        exporter.main()
    assert error.value.code == 1
    assert destination.read_bytes() == expected + b" "


def test_staged_spec_requires_exact_package_export(tmp_path, monkeypatch):
    index = tmp_path / "preview-index.json"
    index.write_bytes(b"selected preview")
    calls = []

    def verified_design(bundle, selection, *, preview, require_committed_exporter):
        calls.append((bundle, selection, preview, require_committed_exporter))
        return {"schema": "example"}

    monkeypatch.setattr(exporter, "design", verified_design)
    monkeypatch.setattr(sys, "argv", [
        "export_neo4j_spec.py", "--release-tree", str(tmp_path), "--index", str(index),
        "--stage", "--preview",
    ])
    assert not exporter.verified_staged(tmp_path, index.read_bytes(), preview=True)
    exporter.main()
    assert exporter.verified_staged(tmp_path, index.read_bytes(), preview=True) == {
        exporter.DESTINATION: exporter.DESTINATION,
    }
    assert calls == [(tmp_path, b"selected preview", True, True)] * 2
    destination = tmp_path / exporter.DESTINATION
    destination.write_bytes(b"changed")
    with pytest.raises(ValueError, match="differs from the verified package export"):
        exporter.verified_staged(tmp_path, index.read_bytes(), preview=True)
    with pytest.raises(SystemExit) as overwrite:
        exporter.main()
    assert overwrite.value.code == 2
    monkeypatch.setattr(sys, "argv", [*sys.argv, "--verify"])
    with pytest.raises(SystemExit) as mismatch:
        exporter.main()
    assert mismatch.value.code == 1
    assert destination.read_bytes() == b"changed"


def test_staging_refuses_projection_directory_symlink(tmp_path):
    release = tmp_path / "bundle"
    release.mkdir()
    (release / "projection").symlink_to(tmp_path, target_is_directory=True)
    with pytest.raises(ValueError, match="inside the assembled bundle"):
        exporter.verified_staged(release, b"index")
