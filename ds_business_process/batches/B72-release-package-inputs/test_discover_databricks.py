import json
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
    assert "metric_views" not in report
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


def test_metric_definitions_preserve_yaml_and_report_a_failed_read():
    class Spark:
        def __init__(self):
            self.described = []

        def sql(self, sql, args):
            if sql.startswith("DESCRIBE "):
                assert sql == "DESCRIBE TABLE EXTENDED IDENTIFIER(:view_name) AS JSON"
                assert set(args) == {"view_name"}
                name = args["view_name"]
                self.described.append(name)
                if name == "`Example`.`Sales`.`Denied`":
                    raise PermissionError("private details")
                assert name == "`Example`.`Sales`.`Revenue``View`"
                return SimpleNamespace(collect=lambda: [{"json": json.dumps({
                    "catalog_name": "example", "namespace": ["sales"], "table_name": "REVENUE`VIEW",
                    "type": "METRIC_VIEW", "view_text": "source: example.sales.orders\n",
                    "columns": [{"name": "Region"}, {"name": "Revenue", "is_measure": True}],
                    "table_properties": {"metric_view.from.name": "example.sales.orders", "extra": "private"},
                    "owner": "private",
                })}])
            if "information_schema.tables" in sql:
                return SimpleNamespace(collect=lambda: [
                    dict(table_catalog="Example", table_schema=schema, table_name=name, table_type=kind)
                    for schema, name, kind in (
                        ("Sales", "Denied", "METRIC_VIEW"), ("Sales", "Revenue`View", "METRIC_VIEW"),
                        ("Sales", "Orders", "MANAGED"), ("Archive", "Other", "METRIC_VIEW"),
                    )
                ])
            return SimpleNamespace(collect=list)

    spark = Spark()
    report = discovery.discover(spark, ["example.sales"], include_metric_definitions=True)
    assert spark.described == ["`Example`.`Sales`.`Denied`", "`Example`.`Sales`.`Revenue``View`"]
    assert report["metric_views"] == {
        "example.sales.denied": {"status": "unreadable", "error_type": "PermissionError"},
        "example.sales.revenue`view": {
            "status": "observed", "view_text": "source: example.sales.orders\n",
            "measure_columns": ["Revenue"], "source_name": "example.sales.orders",
        },
    }


@pytest.mark.parametrize(("changes", "status"), [
    ({"table_name": "another"}, "identity_mismatch"),
    ({"type": "VIEW"}, "type_mismatch"),
    ({"view_text": " "}, "missing_definition"),
    ({"columns": [{"is_measure": True}]}, "invalid_description"),
    ({"table_properties": {"metric_view.from.name": 7}}, "invalid_description"),
])
def test_metric_definition_never_attaches_invalid_observations(changes, status):
    document = {
        "catalog_name": "example", "schema_name": "sales", "table_name": "revenue",
        "type": "METRIC_VIEW", "view_text": "source: example.sales.orders",
    }
    spark = SimpleNamespace(sql=lambda *args, **kwargs: SimpleNamespace(
        collect=lambda: [{"json": json.dumps(document | changes)}],
    ))
    table = {"table_catalog": "example", "table_schema": "sales", "table_name": "revenue"}
    assert discovery.metric_definition(spark, table) == {"status": status}


def test_builder_latest_records_keep_workspace_kind_case_and_deletions():
    def sql(statement, args):
        assert "PARTITION BY workspace_id" in statement
        assert "ORDER BY change_time DESC NULLS LAST" in statement
        assert "delete_time IS NULL" not in statement
        identities = json.loads(args["identities"])
        if "system.lakeflow.pipelines" in statement:
            assert identities == [{"workspace": "10", "id": "SameId"}]
            raise PermissionError("private details")
        assert identities == [
            {"workspace": "10", "id": "Absent"}, {"workspace": "10", "id": "SameId"},
            {"workspace": "10", "id": "sameid"}, {"workspace": "20", "id": "SameId"},
        ]
        rows = [
            ("10", "SameId", "Retired", 1700000000000001, 1700000000000001),
            ("20", "SameId", "Current", 1700000000000002, None),
            ("10", "sameid", "Tied A", 1700000000000003, None),
            ("10", "sameid", "Tied B", 1700000000000003, None),
            ("99", "SameId", "Outside", 1700000000000004, None),
        ]
        fields = ("workspace_id", "entity_id", "name", "changed_us", "deleted_us")
        return SimpleNamespace(collect=lambda: [dict(zip(fields, row, strict=True)) for row in rows])

    entities = [
        {"kind": kind, "workspace": workspace, "id": identifier}
        for kind, workspace, identifier in (
            ("JOB", "20", "SameId"), ("JOB", "", "Unknown"), ("JOB", "10", "Absent"),
            ("JOB", "10", "SameId"), ("JOB", "10", "sameid"),
            ("PIPELINE", "10", "SameId"), ("NOTEBOOK", "10", "Outside"),
        )
    ]
    report = discovery.describe_builders(SimpleNamespace(sql=sql), [{"entities": entities}] * 2)
    assert [(row["kind"], row["workspace"], row["id"], row["status"]) for row in report] == [
        ("JOB", "", "Unknown", "missing_workspace"),
        ("JOB", "10", "Absent", "not_observed"),
        ("JOB", "10", "SameId", "deleted"),
        ("JOB", "10", "sameid", "conflicting_latest_records"),
        ("JOB", "20", "SameId", "observed"),
        ("PIPELINE", "10", "SameId", "unreadable"),
    ]
    assert report[2]["deleted_us"] == 1700000000000001
    assert report[4]["name"] == "Current"
    assert report[5]["error_type"] == "PermissionError"
