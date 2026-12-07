"""Check Technical Graph row completeness and the Neo4j namespace boundary."""

from collections import defaultdict
import json

import pyoxigraph as ox
import pytest
from rdflib.namespace import RDF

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
    assert json.dumps(rows) == json.dumps(project(dataset, loadable))
    props = {node["props"]["uri"]: node for node in rows["nodes"]}
    assert all(node["labels"][0] == "Tech" and "Resource" not in node["labels"] for node in rows["nodes"])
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
