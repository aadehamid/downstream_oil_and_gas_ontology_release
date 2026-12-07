"""Preserve the observed evidence without promoting it to version lineage."""

from hashlib import sha256
import json
from pathlib import Path
import sys

import pytest
from rdflib import Dataset, Literal, Namespace, URIRef
from rdflib.namespace import CSVW, DCAT, DCTERMS, PROV, RDF, RDFS

from export_technical_discovery import DS, export, main

DEPLOY = Namespace("https://example.org/deployment/")
SOURCE = DEPLOY["asset/example.sales.orders"]
TARGET = DEPLOY["asset/example.sales.sales_view"]


def observation_graph(data):
    dataset = Dataset().parse(data=data, format="nquads")
    graph, = [item for item in dataset.graphs() if str(item.identifier).startswith(f"{DEPLOY}observations/")]
    assert len(dataset) == len(graph)
    return graph


def discovery():
    name = "example.sales.sales_view"
    table = {"table_catalog": "Example", "table_schema": "Sales", "table_name": "Orders", "table_type": "MANAGED"}
    definition = Path(__file__).with_name("metric-view-fixtures") / "table-source.yaml"
    return {
        "tables": {"example.sales.orders": table,
                   name: dict(table, table_name="Sales_View", table_type="METRIC_VIEW")},
        "table_edges": [{"source": "example.sales.orders", "target": name, "last_event_us": 1700000000000123,
                         "entities": [{"workspace": "fixture", "kind": "JOB", "id": "observed-id"}]}],
        "metric_views": {name: {"status": "observed", "view_text": definition.read_text(),
                               "source_name": None, "measure_columns": []}},
    }


def test_reports_distinct_evidence_roles_and_keeps_the_capture_identity():
    raw = json.dumps(discovery()).encode()
    data = export(raw, str(DEPLOY))
    assert data == export(raw, str(DEPLOY))
    graph = observation_graph(data)
    assert (SOURCE, RDF.type, DS.Table) in graph
    assert (TARGET, RDF.type, DS.View) in graph
    assert (TARGET, RDFS.label, Literal("Example.Sales.Sales_View")) in graph
    relations = {role: relation for relation in graph.objects(TARGET, DCAT.qualifiedRelation)
                 for role in graph.objects(relation, DCAT.hadRole)}
    assert set(relations) == {DEPLOY["profile/reported-lineage-source"], DEPLOY["profile/declared-metric-source"]}
    capture = DEPLOY[f"discovery/databricks/{sha256(raw).hexdigest()}"]
    for relation in relations.values():
        assert (relation, DCTERMS.relation, SOURCE) in graph
        assert (relation, DCTERMS.source, capture) in graph
    reported = relations[DEPLOY["profile/reported-lineage-source"]]
    assert str(graph.value(reported, DEPLOY["profile/lastReportedLineageEvent"])).endswith(".000123+00:00")
    entity = graph.value(reported, DEPLOY["profile/reportedLineageEntity"])
    assert (entity, DCTERMS.identifier, Literal("observed-id")) in graph
    assert not list(graph.triples((None, PROV.wasDerivedFrom, None)))
    assert not list(graph.triples((None, DS.builtBy, None)))
    assert not list(graph.subjects(RDF.type, PROV.Activity))
    assert (TARGET, RDF.type, DS.MetricView) not in graph


def test_declared_outside_scope_source_is_visible_without_creating_a_discovered_asset():
    report = discovery()
    definition = report["metric_views"]["example.sales.sales_view"]
    definition["view_text"] = definition["view_text"].replace("example.sales.orders", "another.sales.orders")
    graph = observation_graph(export(json.dumps(report).encode(), str(DEPLOY)))
    assert (TARGET, DEPLOY["profile/unresolvedDeclaredSource"], Literal("another.sales.orders")) in graph
    assert (URIRef(f"{DEPLOY}asset/another.sales.orders"), None, None) not in graph


@pytest.mark.parametrize("change", ("duplicate", "outside", "timestamp"))
def test_rejects_unscoped_or_ambiguous_reported_evidence(change):
    report = discovery()
    if change == "duplicate":
        report["table_edges"].extend(report["table_edges"])
    elif change == "outside":
        report["table_edges"][0]["target"] = "another.sales.orders"
    else:
        report["table_edges"][0]["last_event_us"] = "not an instant"
    with pytest.raises(ValueError):
        export(json.dumps(report).encode(), str(DEPLOY))


def test_refuses_reference_namespace():
    with pytest.raises(ValueError, match="outside the reference namespace"):
        export(json.dumps(discovery()).encode(), str(DS))


def test_preserves_column_names_and_only_mints_columns_present_in_the_inventory():
    report = discovery()
    report["columns"] = {
        "example.sales.orders": [
            dict(report["tables"]["example.sales.orders"], column_name="Account ID",
                 ordinal_position=1, data_type="STRING")
        ]
    }
    report["column_edges"] = [
        {"source": "example.sales.orders", "source_column": "account id", "target": "example.sales.sales_view",
         "target_column": "OldAccountID"},
        {"source": "example.sales.orders", "source_column": "Account ID", "target": "example.sales.sales_view",
         "target_column": "OlderAccountID"},
    ]
    graph = observation_graph(export(json.dumps(report).encode(), str(DEPLOY)))
    column, = graph.subjects(RDF.type, CSVW.Column)
    assert column == DEPLOY["asset/example.sales.orders/column/account%20id"]
    assert (column, DCTERMS.isPartOf, SOURCE) in graph
    role = DEPLOY["profile/reported-column-lineage-source"]
    relations = set(graph.subjects(DCAT.hadRole, role))
    assert len(relations) == 2
    assert {str(graph.value(relation, DEPLOY["profile/reportedTargetColumn"])) for relation in relations} == {
        "OldAccountID", "OlderAccountID",
    }
    for relation in relations:
        assert (TARGET, DCAT.qualifiedRelation, relation) in graph
        assert (relation, DCTERMS.relation, column) in graph
        assert (relation, DEPLOY["profile/sourceColumnResolved"], Literal(True)) in graph
        assert (relation, DEPLOY["profile/targetColumnResolved"], Literal(False)) in graph


def test_genie_configuration_references_inventory_and_preserves_unresolved_names():
    reports = {"scope": "selected", "spaces": [
        {"space_id": "SpaceA", "status": "observed", "data_sources": [
            {"kind": "table", "identifier": "Example.Sales.Orders"},
            {"kind": "metric_view", "identifier": "external.sales.revenue"},
        ], "snippets": {"measures": [{"sql": "private fixture query"}]}},
        {"space_id": "Denied", "status": "unreadable", "data_sources": [
            {"kind": "table", "identifier": "Example.Sales.Orders"},
        ]},
    ]}
    raw_genie = json.dumps(reports).encode()
    raw = json.dumps(discovery()).encode()
    data = export(raw, str(DEPLOY), genie_raw=raw_genie)
    assert data == export(raw, str(DEPLOY), genie_raw=raw_genie)
    graph = observation_graph(data)
    space = DEPLOY["genie-space/SpaceA"]
    denied = DEPLOY["genie-space/Denied"]
    rel, = graph.objects(space, DCAT.qualifiedRelation)
    assert (rel, DCTERMS.relation, SOURCE) in graph
    assert (rel, DCAT.hadRole, DEPLOY["profile/configured-genie-source/table"]) in graph
    assert (space, DEPLOY["profile/unresolvedGenieSource/metric_view"], Literal("external.sales.revenue")) in graph
    assert (denied, DEPLOY["profile/genieConfigurationStatus"], Literal("unreadable")) in graph
    assert (denied, DCAT.qualifiedRelation, None) not in graph
    assert (space, DCTERMS.source, DEPLOY[f"discovery/genie/{sha256(raw_genie).hexdigest()}"]) in graph
    assert b"private fixture query" not in data
    assert observation_graph(export(raw, str(DEPLOY))).identifier != graph.identifier


@pytest.mark.parametrize("status", ("interpreted", [], 4))
def test_invalid_metric_observation_cannot_mint_declared_dependencies(status):
    report = discovery()
    report["metric_views"]["example.sales.sales_view"] = {"status": status, "tables": ["example.sales.orders"]}
    with pytest.raises(ValueError, match="raw metric-view observations"):
        export(json.dumps(report).encode(), str(DEPLOY))


def test_repeated_table_lineage_is_scope_safe_and_self_lineage_stays_evidence():
    report = discovery()
    report["table_edges"].append({"source": "example.sales.orders", "target": "example.sales.orders"})
    graph = observation_graph(export(json.dumps(report).encode(), str(DEPLOY)))
    link, = graph.objects(SOURCE, DCAT.qualifiedRelation)
    assert (link, DCTERMS.relation, SOURCE) in graph
    assert (SOURCE, PROV.wasDerivedFrom, SOURCE) not in graph


def test_invalid_export_leaves_no_output_and_existing_output_cannot_be_replaced(tmp_path, monkeypatch):
    report = tmp_path / "discovery.json"
    output = tmp_path / "overlay.nq"
    monkeypatch.setattr(sys, "argv", ["export_technical_discovery.py", "--discovery", str(report),
                                    "--namespace", str(DEPLOY), "--output", str(output)])
    report.write_text('{"tables":{},"tables":{},"table_edges":[]}')
    with pytest.raises(SystemExit) as invalid:
        main()
    assert invalid.value.code == 2 and not output.exists()

    report.write_text(json.dumps(discovery()))
    main()
    original = output.read_bytes()
    assert original
    with pytest.raises(SystemExit) as exists:
        main()
    assert exists.value.code == 2 and output.read_bytes() == original
