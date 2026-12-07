from types import SimpleNamespace

import pytest

import discover_databricks as discovery


def test_reads_only_explicit_schemas_and_keeps_observed_lineage():
    tables = [
        dict(table_catalog="Example", table_schema="Orders", table_name="Input",
             table_type="MANAGED", last_altered_us=1700000000000001),
        dict(table_catalog="example", table_schema="Metrics", table_name="Output",
             table_type="METRIC_VIEW", last_altered_us=None),
        dict(table_catalog="example", table_schema="Archive", table_name="Other",
             table_type="MANAGED", last_altered_us=None),
    ]
    columns = [
        dict(table_catalog="example", table_schema="Metrics", table_name="Output",
             column_name="Amount", ordinal_position=2, data_type="DECIMAL"),
        dict(table_catalog="example", table_schema="Metrics", table_name="Output",
             column_name="Id", ordinal_position=1, data_type="BIGINT"),
        dict(table_catalog="example", table_schema="Archive", table_name="Other",
             column_name="PrivateValue", ordinal_position=1, data_type="STRING"),
    ]
    base = dict(source_table_full_name="Example.Orders.Input", target_table_full_name="example.Metrics.Output")
    edges = [
        dict(**base, workspace_id="10", entity_type="JOB", entity_id="A1", last_event_us=1700000000000001),
        dict(**base, workspace_id="20", entity_type="JOB", entity_id="A1", last_event_us=1700000000000001),
        dict(**base, workspace_id="20", entity_type="PIPELINE", entity_id="a1", last_event_us=1700000000000002),
        dict(**(base | {"target_table_full_name": "example.Archive.Other"}),
             workspace_id="10", entity_type="JOB", entity_id="X", last_event_us=1700000000000003),
        dict(**(base | {"target_table_full_name": "EXAMPLE.ORDERS.INPUT"}),
             workspace_id="10", entity_type="JOB", entity_id="Y", last_event_us=1700000000000004),
    ]
    lineage = [
        dict(**base, source_column_name="EarlierAmount", target_column_name="Amount"),
        dict(**(base | {"source_table_full_name": "example.Archive.Other"}),
             source_column_name="Outside", target_column_name="Amount"),
    ]

    class Spark:
        calls = []

        def sql(self, statement, *, args):
            self.calls.append((statement, args))
            for relation, rows in (
                ("system.information_schema.tables", tables),
                ("system.information_schema.columns", columns),
                ("system.access.table_lineage", edges),
                ("system.access.column_lineage", lineage),
            ):
                if f"FROM {relation}" in statement:
                    return SimpleNamespace(collect=lambda: [SimpleNamespace(asDict=lambda row=row: row)
                                                            for row in rows])
            pytest.fail(f"Unexpected SQL: {statement}")

    spark = Spark()
    report = discovery.discover(spark, ["Example.Orders", "example.Metrics", "EXAMPLE.ORDERS"])
    assert report["schemas"] == ["example.metrics", "example.orders"]
    assert set(report["tables"]) == {"example.orders.input", "example.metrics.output"}
    assert report["tables"]["example.orders.input"]["table_name"] == "Input"
    assert report["tables"]["example.orders.input"]["last_altered_us"] == 1700000000000001
    assert [column["column_name"] for column in report["columns"]["example.metrics.output"]] == ["Id", "Amount"]
    edge, = report["table_edges"]
    assert (edge["source"], edge["target"], edge["last_event_us"]) == (
        "example.orders.input", "example.metrics.output", 1700000000000002)
    assert edge["entities"] == [
        {"workspace": "10", "kind": "JOB", "id": "A1"},
        {"workspace": "20", "kind": "JOB", "id": "A1"},
        {"workspace": "20", "kind": "PIPELINE", "id": "a1"},
    ]
    assert report["column_edges"] == [{
        "source": "example.orders.input", "source_column": "EarlierAmount",
        "target": "example.metrics.output", "target_column": "Amount",
    }]
    assert len(spark.calls) == 4
    for sql, parameters in spark.calls:
        assert sql.startswith("SELECT ")
        assert "example" not in sql.lower() and "archive" not in sql.lower()
        assert parameters == {"catalog_0": "example", "schema_0": "metrics",
                              "catalog_1": "example", "schema_1": "orders"}
    for sql, _ in spark.calls[2:]:
        assert "source_table_catalog" in sql and "target_table_catalog" in sql


@pytest.mark.parametrize("schemas", ([], [""], ["workspace"], ["warehouse.area.detail"]))
def test_requires_an_explicit_qualified_scope_before_queries(schemas):
    with pytest.raises(ValueError, match="catalog.schema"):
        discovery.discover(None, schemas)
