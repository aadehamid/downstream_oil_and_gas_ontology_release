"""Preserve the observed evidence without promoting it to version lineage."""

from hashlib import sha256
import json
from pathlib import Path

import pytest
from rdflib import Dataset, Literal, Namespace, URIRef
from rdflib.namespace import DCAT, DCTERMS, PROV, RDF, RDFS

from export_technical_discovery import DS, export

DEPLOY = Namespace("https://example.org/deployment/")
SOURCE = DEPLOY["asset/example.sales.orders"]
TARGET = DEPLOY["asset/example.sales.sales_view"]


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
    graph = Dataset().parse(data=data, format="nquads").graph(DEPLOY["observations"])
    assert (SOURCE, RDF.type, DS.Table) in graph
    assert (TARGET, RDF.type, DS.View) in graph
    assert (TARGET, RDFS.label, Literal("Example.Sales.Sales_View")) in graph
    relations = {role: relation for relation in graph.objects(TARGET, DCAT.qualifiedRelation)
                 for role in graph.objects(relation, DCAT.hadRole)}
    assert set(relations) == {DEPLOY["profile/reported-lineage-source"], DEPLOY["profile/declared-metric-source"]}
    capture = DEPLOY[f"discovery/{sha256(raw).hexdigest()}"]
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
    graph = Dataset().parse(data=export(json.dumps(report).encode(), str(DEPLOY)), format="nquads").graph(
        DEPLOY["observations"],
    )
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
