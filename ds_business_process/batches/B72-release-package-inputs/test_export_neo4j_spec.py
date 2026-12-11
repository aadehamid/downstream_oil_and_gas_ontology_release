"""Verify metadata, endpoint references and provenance checks in the graph design export."""

from hashlib import sha256
import json
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest
from jsonschema import ValidationError
from rdflib import Graph
from rdflib.exceptions import ParserError

import export_neo4j_spec as exporter


@pytest.fixture
def mapper_inputs(tmp_path):
    bundle = tmp_path / "bundle"
    files = []
    checkout = exporter.indexed.preflight.PROJECT.parent
    for name in sorted(exporter.MAPPER_FILES):
        content = (checkout / name).read_bytes()
        copied = bundle / name
        copied.parent.mkdir(parents=True, exist_ok=True)
        copied.write_bytes(content)
        files.append({"path": name, "sha256": sha256(content).hexdigest()})
    profile = json.dumps({"rule4": "4a", "rule4_reason": "fixture", "own_namespaces": ["urn:example:"],
                          "prefixes": {"ex": "urn:example:"}})
    return bundle, json.dumps({"files": files}).encode(), profile.encode()


def test_mapper_uses_verified_scripts_in_a_fresh_process(mapper_inputs, monkeypatch):
    monkeypatch.setitem(sys.modules, "build", None)
    monkeypatch.setitem(sys.modules, "check_projection_rules", None)
    monkeypatch.setenv("PYTHONPATH", str(Path(__file__).parent))
    shapes = Graph().parse(data="""
        @prefix sh: <http://www.w3.org/ns/shacl#> .
        @prefix xsd: <http://www.w3.org/2001/XMLSchema#> .
        @prefix ex: <urn:example:> .
        ex:PumpShape sh:targetClass ex:Pump ;
            sh:property [ sh:path ex:name ; sh:datatype xsd:string ; sh:minCount 1 ; sh:maxCount 1 ] .
    """, format="turtle")
    nodes, relationships, _, prefixes = exporter.map_elements(*mapper_inputs, Graph(), shapes)
    assert prefixes == {"ex": "urn:example:"}
    assert not relationships
    assert nodes == {"ex_Pump": {"ex_name": exporter.PropertyType("STRING", False, True)}}


def test_mapper_refuses_missing_receipt_files_and_bundle_scratch(mapper_inputs, monkeypatch):
    bundle, receipt, profile = mapper_inputs
    with pytest.raises(ValueError, match="missing Neo4j mapper files"):
        exporter.map_elements(bundle, b'{"files":[]}', profile, Graph(), Graph())
    monkeypatch.setenv("TMPDIR", str(bundle))
    with pytest.raises(ValueError, match="temporary workspace must|needs a temporary workspace"):
        exporter.map_elements(bundle, receipt, profile, Graph(), Graph())


def test_mapping_honors_active_class_and_endpoint_restrictions(mapper_inputs):
    shapes = Graph().parse(data="""
        @prefix sh: <http://www.w3.org/ns/shacl#> .
        @prefix xsd: <http://www.w3.org/2001/XMLSchema#> .
        @prefix ex: <urn:example:> .
        ex:ExportedShape sh:targetClass ex:Allowed, ex:Subclass, ex:Unrelated ;
            sh:property [ sh:path ex:link ; sh:class ex:Target ],
                        [ sh:path ex:label ; sh:datatype xsd:string ],
                        [ sh:path ex:blocked ; sh:datatype xsd:string ],
                        [ sh:path ex:inactive ; sh:datatype xsd:string ; sh:deactivated true ] .
        ex:Restrictions sh:targetClass ex:Allowed ;
            sh:property [ sh:path ex:blocked ; sh:maxCount 0 ] .
        ex:Endpoints sh:targetSubjectsOf ex:link ; sh:class ex:Allowed .
        ex:Receivers sh:targetObjectsOf ex:link ; sh:class ex:Target .
        ex:InactiveShape sh:targetClass ex:Excluded ; sh:deactivated true ;
            sh:property [ sh:path ex:inactive ; sh:datatype xsd:string ] .
        ex:ByIdentity sh:targetNode ex:Example ; sh:node ex:ExportedShape .
    """, format="turtle")
    data = Graph().parse(data="""
        <urn:example:Subclass> <http://www.w3.org/2000/01/rdf-schema#subClassOf> <urn:example:Allowed> .
    """, format="turtle")
    scope = exporter.active_mapping_shapes(shapes)
    nodes, relationships, omissions, prefixes = exporter.map_elements(*mapper_inputs, data, scope[0])
    nodes, relationships, omissions = exporter.checked_elements(data, scope, nodes, relationships, omissions, prefixes)

    assert set(relationships["ex_link"]) == {("ex_Allowed", "ex_Target"), ("ex_Subclass", "ex_Target")}
    assert "ex_Excluded" not in nodes
    assert all("ex_inactive" not in properties for properties in nodes.values())
    assert set(nodes["ex_Allowed"]) == set(nodes["ex_Subclass"]) == {"ex_label"}
    assert set(nodes["ex_Unrelated"]) == {"ex_label", "ex_blocked"}
    assert any("urn:example:ByIdentity: sh:targetNode" in item for item in omissions)
    assert any("ex_Unrelated.ex_link to ex_Target: omitted" in item for item in omissions)
    assert any("sh:maxCount 0 prohibits urn:example:blocked" in item for item in omissions)


def test_mapping_keeps_alternatives_and_applies_same_focus_restrictions(mapper_inputs):
    shapes = Graph().parse(data="""
        @prefix sh: <http://www.w3.org/ns/shacl#> .
        @prefix owl: <http://www.w3.org/2002/07/owl#> .
        @prefix xsd: <http://www.w3.org/2001/XMLSchema#> .
        @prefix ex: <urn:example:> .
        ex:BaseShape sh:targetClass ex:Record ;
            sh:property [ sh:path ex:region ; sh:datatype xsd:string ],
                        [ sh:path ex:currency ; sh:datatype xsd:string ],
                        [ sh:path ex:directlyBlocked ; sh:datatype xsd:string ],
                        [ sh:path ex:universallyBlocked ; sh:datatype xsd:string ],
                        [ sh:path ex:link ; sh:class ex:Target ] ;
            sh:xone ( [ sh:property [ sh:path ex:region ; sh:maxCount 0 ] ]
                      [ sh:property [ sh:path ex:currency ; sh:maxCount 0 ] ] ) .
        ex:Implicit a owl:Class, sh:PropertyShape ;
            sh:path ex:implicitField ; sh:datatype xsd:string .
        ex:DirectBlock sh:targetClass ex:Record ; sh:path ex:directlyBlocked ; sh:maxCount 0 .
        ex:SubjectBlock sh:targetSubjectsOf ex:universallyBlocked ;
            sh:and ( [ sh:property [ sh:path ex:universallyBlocked ; sh:maxCount 0 ] ] ) .
        ex:OtherPath sh:targetSubjectsOf ex:other ;
            sh:property [ sh:path ex:region ; sh:maxCount 0 ] .
        ex:PropertyEndpoint sh:targetSubjectsOf ex:link ; sh:path ex:secondary ;
            sh:class ex:ValueOnly .
        ex:InactiveRoot sh:targetClass ex:Record ; sh:deactivated true ;
            sh:or ( ex:InactiveChild ) .
        ex:InactiveChild sh:property [ sh:path ex:region ; sh:maxCount 0 ] ; sh:in ( ex:Unused ) .
        ex:ComplexPath sh:targetClass ex:Record ;
            sh:property [ sh:path ( ex:link ex:indirect ) ; sh:maxCount 0 ] .
    """, format="turtle")
    scope = exporter.active_mapping_shapes(shapes)
    data = Graph()
    nodes, relationships, omissions, prefixes = exporter.map_elements(*mapper_inputs, data, scope[0])
    nodes, relationships, omissions = exporter.checked_elements(data, scope, nodes, relationships, omissions, prefixes)

    assert set(nodes["ex_Record"]) == {"ex_region", "ex_currency"}
    assert set(nodes["ex_Implicit"]) == {"ex_implicitField"}
    assert relationships["ex_link"] == [("ex_Record", "ex_Target")]
    assert any("BaseShape: sh:xone requires packaged SHACL validation" in item for item in omissions)
    assert any("complex sh:path" in item for item in omissions)
    assert not any("InactiveChild" in item for item in omissions)
    assert not any("prohibits urn:example:region" in item or "prohibits urn:example:currency" in item
                   for item in omissions)


def test_relationship_uses_required_subclass_from_conjunctive_endpoint(mapper_inputs):
    shapes = Graph().parse(data="""
        @prefix sh: <http://www.w3.org/ns/shacl#> .
        @prefix xsd: <http://www.w3.org/2001/XMLSchema#> .
        @prefix ex: <urn:example:> .
        ex:Shape sh:targetClass ex:Source ;
            sh:property [ sh:path ex:link ; sh:class ex:Target ],
                        [ sh:path ex:label ; sh:datatype xsd:string ] .
        ex:SubclassShape sh:targetClass ex:SpecificSource ;
            sh:property [ sh:path ex:label ; sh:datatype xsd:string ; sh:minCount 1 ] .
        ex:SourceRestriction sh:targetSubjectsOf ex:link, ex:label ;
            sh:node [ sh:class ex:SpecificSource ] .
        ex:TargetRestriction sh:targetObjectsOf ex:link ; sh:class ex:Target .
        ex:SamePath sh:targetSubjectsOf ex:link ; sh:path ex:link ; sh:class ex:SpecificTarget .
    """, format="turtle")
    data = Graph().parse(data="""
        @prefix ex: <urn:example:> .
        @prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
        ex:SpecificSource rdfs:subClassOf ex:Source .
        ex:SpecificTarget rdfs:subClassOf ex:Target .
    """, format="turtle")
    scope = exporter.active_mapping_shapes(shapes)
    nodes, relationships, omissions, prefixes = exporter.map_elements(*mapper_inputs, data, scope[0])
    nodes, relationships, _ = exporter.checked_elements(data, scope, nodes, relationships, omissions, prefixes)
    assert not nodes["ex_Source"]
    assert nodes["ex_SpecificSource"] == {"ex_label": exporter.PropertyType("STRING", False, True)}
    assert relationships == {"ex_link": [("ex_SpecificSource", "ex_SpecificTarget")]}


def test_mapper_keeps_loader_cardinality_and_property_value_focus(mapper_inputs):
    data = Graph().parse(data='<urn:example:instance> <urn:example:label> "One" .', format="turtle")
    shapes = Graph().parse(data="""
        @prefix sh: <http://www.w3.org/ns/shacl#> .
        @prefix xsd: <http://www.w3.org/2001/XMLSchema#> .
        @prefix ex: <urn:example:> .
        ex:RecordShape sh:targetClass ex:Record ;
            sh:property [ sh:path ex:label ; sh:datatype xsd:string ],
                        [ sh:path ex:illegal ; sh:datatype xsd:string ],
                        [ sh:path ex:overlap ; sh:class ex:First, ex:Second ] .
        ex:ByIdentity sh:targetNode ex:instance ;
            sh:node [ sh:property [ sh:path ex:label ; sh:maxCount 1 ] ] .
        ex:DirectProperty sh:targetClass ex:Record ; sh:path ex:link ; sh:class ex:Target ;
            sh:property ex:Nested, ex:Deactivated .
        ex:TargetShape sh:targetClass ex:Target ; sh:property ex:Nested .
        ex:Nested sh:path ex:inner ; sh:datatype xsd:string .
        ex:Deactivated sh:path ex:ignored ; sh:datatype xsd:string ; sh:deactivated true .
        ex:Prohibition sh:targetClass ex:Record ; sh:path ex:illegal ; sh:maxCount 1, 0 .
    """, format="turtle")
    scope = exporter.active_mapping_shapes(shapes)
    nodes, relationships, omissions, prefixes = exporter.map_elements(
        *mapper_inputs, data, scope[0], loader_shapes=shapes)
    nodes, relationships, omissions = exporter.checked_elements(data, scope, nodes, relationships, omissions, prefixes)
    assert nodes["ex_Record"] == {"ex_label": exporter.PropertyType("STRING", False, False)}
    assert set(nodes["ex_Target"]) == {"ex_inner"}
    assert relationships == {"ex_link": [("ex_Record", "ex_Target")]}
    assert any("DirectProperty: sh:property requires packaged SHACL validation" in note for note in omissions)
    assert any("multiple sh:class or sh:datatype constraints on urn:example:overlap" in note for note in omissions)
    assert not any("non-predicate path" in note for note in omissions)


def test_loader_cardinality_and_omission_notes_use_the_same_property_types(mapper_inputs):
    data = Graph().parse(data='<urn:example:instance> <urn:example:label> "One" .', format="turtle")
    shapes = Graph().parse(data="""
        @prefix sh: <http://www.w3.org/ns/shacl#> .
        @prefix xsd: <http://www.w3.org/2001/XMLSchema#> .
        @prefix ex: <urn:example:> .
        ex:RecordShape sh:targetClass ex:Record ;
            sh:property [ sh:path ex:label ; sh:datatype xsd:string ],
                        [ sh:path ex:label ; sh:datatype xsd:string ; sh:minCount 1 ] .
        ex:ByIdentity sh:targetNode ex:instance ;
            sh:node [ sh:property [ sh:path ex:label ; sh:maxCount 1 ] ] .
    """, format="turtle")
    positives, *_ = exporter.active_mapping_shapes(shapes)
    nodes, _, omissions, _ = exporter.map_elements(*mapper_inputs, data, positives, loader_shapes=shapes)
    assert not nodes["ex_Record"]["ex_label"].listed
    differing_mapping, = [note for note in omissions if "second property shape" in note]
    assert "STRING" in differing_mapping and "LIST" not in differing_mapping


def test_shape_notes_cover_ambiguous_paths_and_invalid_counts(mapper_inputs):
    shapes = Graph().parse(data="""
        @prefix sh: <http://www.w3.org/ns/shacl#> .
        @prefix xsd: <http://www.w3.org/2001/XMLSchema#> .
        @prefix ex: <urn:example:> .
        ex:RecordShape sh:targetClass ex:Record ;
            sh:property [ sh:path ex:badMax ; sh:datatype xsd:string ],
                        [ sh:path ex:badMin ; sh:datatype xsd:string ; sh:minCount "one" ],
                        [ sh:path ex:ambiguous, ( ex:ambiguous ex:label ) ; sh:datatype xsd:string ] .
        ex:NegativeMax sh:targetSubjectsOf ex:badMax ; sh:path ex:badMax ; sh:maxCount -1 .
    """, format="turtle")
    data = Graph()
    scope = exporter.active_mapping_shapes(shapes)
    nodes, relationships, omissions, prefixes = exporter.map_elements(*mapper_inputs, data, scope[0])
    nodes, _, omissions = exporter.checked_elements(data, scope, nodes, relationships, omissions, prefixes)
    assert not nodes["ex_Record"]
    assert any("expected one sh:path" in note for note in omissions)
    assert any("complex sh:path" in note for note in omissions)
    assert any("non-integer count on urn:example:badMin" in note for note in omissions)
    assert any("sh:maxCount -1 prohibits urn:example:badMax" in note for note in omissions)


def test_mapper_reads_utf8_temp_directory_in_ascii_locale(mapper_inputs, tmp_path, monkeypatch):
    scratch = tmp_path / "répétition"
    scratch.mkdir()
    monkeypatch.setenv("TMPDIR", str(scratch))
    monkeypatch.setenv("LC_ALL", "C")
    monkeypatch.setenv("PYTHONCOERCECLOCALE", "0")
    monkeypatch.setenv("PYTHONUTF8", "0")
    data = Graph().parse(data='<urn:example:résumé> <urn:example:libellé> "Été" .', format="turtle")
    shapes = Graph().parse(data="""
        @prefix sh: <http://www.w3.org/ns/shacl#> .
        @prefix xsd: <http://www.w3.org/2001/XMLSchema#> .
        @prefix ex: <urn:example:> .
        ex:Shape sh:targetClass ex:Résumé ;
            sh:property [ sh:path ex:libellé ; sh:datatype xsd:string ] .
    """, format="turtle")
    nodes, relationships, _, prefixes = exporter.map_elements(*mapper_inputs, data, shapes)
    assert (relationships, prefixes) == ({}, {"ex": "urn:example:"})
    assert nodes == {"ex_Résumé": {"ex_libellé": exporter.PropertyType("STRING", True, False)}}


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


@pytest.mark.parametrize("error", [ParserError, TypeError])
def test_input_failures_use_status_two(tmp_path, monkeypatch, capsys, error):
    def rejected(*_args, **_kwargs):
        raise error("content from an invalid input")

    monkeypatch.setattr(exporter, "export", rejected)
    monkeypatch.setattr(sys, "argv", [
        "export_neo4j_spec.py", "--release-tree", str(tmp_path), "--index", str(tmp_path / "index"),
        "--out", str(tmp_path / "spec.json"), "--verify",
    ])
    with pytest.raises(SystemExit) as failure:
        exporter.main()
    assert failure.value.code == 2
    assert capsys.readouterr().err == "Could not read the Neo4j specification inputs.\n"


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


def test_staging_refuses_projection_directory_symlink(tmp_path, make_symlink):
    release = tmp_path / "bundle"
    release.mkdir()
    make_symlink(release / "projection", tmp_path, target_is_directory=True)
    with pytest.raises(ValueError, match="inside the assembled bundle"):
        exporter.verified_staged(release, b"index")
