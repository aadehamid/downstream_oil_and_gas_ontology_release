"""Check Technical Graph row completeness and the Neo4j namespace boundary."""

from collections import defaultdict
from hashlib import sha256
import json
import sys

import pyoxigraph as ox
import pytest
from rdflib.namespace import RDF

import project_technical_graph as projection
from project_technical_graph import project
from test_export_technical_discovery import DEPLOY
from test_load_fuseki import rdfstore
from test_technical_deployment_mapping import DESIGN, MEASURE, approved
from test_technical_execution_evidence import recorded
from test_technical_rdf_stores import selection


def rdf_triples(plan):
    """Recover the RDF statements from the Neo4j row representation."""
    nodes = {node["props"]["uri"]: node["props"] for node in plan["nodes"]}
    lines = []
    statements = defaultdict(dict)
    for uri, props in nodes.items():
        for rdf_type in props.get("rdf_types", []):
            lines.append(f"<{uri}> <{RDF.type}> <{rdf_type}> .")
        for value in props.get("rdf_literals", []):
            lines.append(f"<{uri}> {value} .")
    for row in plan["edges"]:
        endpoint = nodes.get(row["o"], {}).get("reference_iri", row["o"])
        if not row["p"] and row["t"] in {"STATEMENT_SUBJECT", "STATEMENT_OBJECT"}:
            statements[row["s"]][row["t"]] = endpoint
        else:
            lines.append(f"<{row['s']}> <{row['p']['predicate']}> <{endpoint}> .")
    for statement, endpoints in statements.items():
        lines.append(f"<{endpoints['STATEMENT_SUBJECT']}> <{nodes[statement]['predicate']}> "
                     f"<{endpoints['STATEMENT_OBJECT']}> .")
    return {ox.Triple(row.subject, row.predicate, row.object)
            for row in ox.parse("\n".join(lines), format=ox.RdfFormat.N_TRIPLES)}


def test_preserves_verified_technical_triples_without_minting_reference_nodes(selection):
    path, _, _, _, _ = selection
    dataset = ox.Dataset(ox.parse(path=path, format=ox.RdfFormat.N_QUADS))
    loadable = (f"<{MEASURE}> <https://example.org/p> <https://example.org/o> .\n"
                f"<{DESIGN}> <https://example.org/p> <https://example.org/o> .\n").encode()
    rows = project(dataset, loadable)
    reordered = ox.Dataset(reversed(list(dataset)))
    assert json.dumps(rows) == json.dumps(project(reordered, loadable))
    props = {node["props"]["uri"]: node for node in rows["nodes"]}
    assert all(
        node["labels"][0] == "Tech" and all(label.startswith("Tech") for label in node["labels"])
        for node in rows["nodes"]
    )
    assert props[str(DEPLOY) + "asset/example.sales.orders"]["props"]["names"] == ["Example.Sales.Orders"]
    names = [node["props"]["names"] for node in rows["nodes"] if "names" in node["props"]]
    assert all(isinstance(values, list) and values == sorted(set(values)) for values in names)
    assert str(MEASURE) not in props and str(DESIGN) not in props
    assert any(link["ontology"] and link["o"] == str(MEASURE) and link["t"] == "IMPLEMENTS" for link in rows["edges"])
    assert any(link["ontology"] and link["o"] == str(DESIGN) and link["t"] == "STATEMENT_SUBJECT"
               for link in rows["edges"])
    assert rdf_triples(rows) == {ox.Triple(row.subject, row.predicate, row.object) for row in dataset}


def test_local_design_and_evidence_urls_are_represented_without_reference_resources(selection):
    path, _, _, _, _ = selection
    dataset = ox.Dataset(ox.parse(path=path, format=ox.RdfFormat.N_QUADS))
    rows = project(dataset, b"")
    assert all(not edge["ontology"] for edge in rows["edges"])
    proxies = {node["props"]["reference_iri"] for node in rows["nodes"] if "TechReference" in node["labels"]}
    assert str(DESIGN) in proxies
    assert "https://docs.databricks.com/aws/en/admin/system-tables/lineage" in proxies
    assert rdf_triples(rows) == {ox.Triple(row.subject, row.predicate, row.object) for row in dataset}


def test_technical_subject_cannot_alias_a_reference_resource(selection):
    path, _, _, _, _ = selection
    dataset = ox.Dataset(ox.parse(path=path, format=ox.RdfFormat.N_QUADS))
    loadable = f"<https://example.org/reference> <https://example.org/p> <{DEPLOY}asset/example.sales.orders> ."
    with pytest.raises(ValueError, match="identities must be distinct"):
        project(dataset, loadable.encode())


def test_rejects_an_unhandled_rdf_object(selection):
    path, _, _, _, _ = selection
    dataset = ox.Dataset(ox.parse(path=path, format=ox.RdfFormat.N_QUADS))
    row = next(iter(dataset))
    dataset.add(ox.Quad(ox.NamedNode(str(DEPLOY) + "asset"), row.predicate, ox.BlankNode(), row.graph_name))
    with pytest.raises(ValueError, match="IRI or literal objects"):
        project(dataset, b"")


@pytest.mark.parametrize("problem, message", [
    (None, None),
    ("commit", "different source commits"),
    ("digest", "differs from its reviewed SHA-256"),
    ("receipt", "receipt must include projection/loadable.nt"),
])
def test_cli_uses_verified_input_bindings(selection, tmp_path, monkeypatch, capsys, problem, message):
    path, reference_digest, dataset, commit, library = selection
    bundle = tmp_path / "package"
    run = tmp_path / "run"
    offline = run / projection.LOADABLE
    offline.parent.mkdir(parents=True)
    bundle.mkdir()
    offline.write_text(f"<{MEASURE}> <https://example.org/p> <https://example.org/o> .\n")
    loadable_digest = sha256(offline.read_bytes()).hexdigest()
    index = bundle / "preview-index.json"
    technical_digest = sha256(path.read_bytes()).hexdigest()
    outputs = {} if problem == "receipt" else {projection.LOADABLE: loadable_digest}

    def verify_inputs(selected_bundle, selected_index, selected_run, *, preview):
        assert (selected_bundle, selected_index, selected_run) == (bundle.resolve(), index, run.resolve())
        assert preview is True
        return commit, None, outputs, None, None

    def release_dataset(selected_bundle, selected_index, *, preview):
        assert (selected_bundle, selected_index) == (bundle.resolve(), index)
        assert preview is True
        return dataset, "foreign" if problem == "commit" else commit, library

    monkeypatch.setattr(projection, "verified_inputs", verify_inputs)
    monkeypatch.setattr(projection, "release_dataset", release_dataset)
    monkeypatch.setattr(sys, "argv", [
        "project_technical_graph.py", "--release-tree", str(bundle), "--index", str(index),
        "--projection", str(run), "--technical-dataset", str(path),
        "--technical-sha256", "0" * 64 if problem == "digest" else technical_digest, "--preview",
    ])
    if problem:
        with pytest.raises(SystemExit) as raised:
            projection.main()
        assert raised.value.code == 2
        captured = capsys.readouterr()
        assert message in captured.err and not captured.out
        return

    projection.main()
    result = json.loads(capsys.readouterr().out)
    assert result["source_commit"] == commit
    assert result["preview"] is True
    assert result["reference_sha256"] == reference_digest
    assert result["technical_dataset_sha256"] == technical_digest
    assert result["loadable_sha256"] == loadable_digest
    assert any(edge["ontology"] and edge["o"] == str(MEASURE) for edge in result["edges"])


@pytest.mark.parametrize("iri, label", [
    ("https://example.test/links/inModel", "IN_MODEL"),
    ("http://www.w3.org/ns/prov#wasGeneratedBy", "WAS_GENERATED_BY"),
    ("urn:example:describes", "DESCRIBES"),
])
def test_projection_relationship_type_uses_predicate_local_name(iri, label):
    assert projection.edge_type(iri) == label


def test_projection_preserves_rdf_scalar_type_precision_and_language(selection):
    path, _, _, _, _ = selection
    dataset = ox.Dataset(ox.parse(path=path, format=ox.RdfFormat.N_QUADS))
    graph = next(iter(dataset)).graph_name
    item = ox.NamedNode(str(DEPLOY) + "fixture/typed-observation")
    xsd = "http://www.w3.org/2001/XMLSchema#"
    values = (
        ox.Literal("1234567.123456789123456789", datatype=ox.NamedNode(xsd + "decimal")),
        ox.Literal("2026-12-04T01:02:03.123456+02:00", datatype=ox.NamedNode(xsd + "dateTime")),
        ox.Literal("Observation", language="fr"),
    )
    for counter, value in enumerate(values):
        dataset.add(ox.Quad(item, ox.NamedNode(f"urn:example:field{counter}"), value, graph))
    rows = project(dataset, b"")
    assert {triple.object for triple in rdf_triples(rows) if triple.subject == item} == set(values)
