from hashlib import sha256
import json
import subprocess
import sys

import pytest

import compare_deployment as compare
import review_deployment_comparison as review


def table(name, kind="MANAGED"):
    catalog, schema, object_name = name.split(".")
    return dict(table_catalog=catalog, table_schema=schema, table_name=object_name, table_type=kind)


def columns(table_name, *pairs):
    return [{**table(table_name), "column_name": name, "data_type": kind} for name, kind in pairs]


def declaration(name, *pairs, kind=None):
    model = {"name": name, "columns": [{"name": key, "data_type": value} for key, value in pairs]}
    return model if kind is None else model | {"type": kind}


def edge(source, target):
    return {"source": source, "target": target}


def documents():
    orders, items, summary = "example.sales.orders", "example.sales.items", "example.views.summary"
    denied, orphan, data, foreign = (
        "example.views.denied", "example.views.orphan", "example.sales.data", "example.unscoped.outside",
    )
    expected = {
        "tables": [
            declaration(orders, ("Amount", "decimal"), ("Missing", "string"), kind="MANAGED"),
            declaration(items), declaration(summary, kind="METRIC_VIEW"), declaration(denied, ("ID", "long")),
            declaration(orphan), declaration(data), declaration(foreign),
        ],
        "managed_schemas": ["example.views", "example.unscoped"],
        "table_edges": [edge(orders, summary), edge(items, summary), edge(orders, denied), edge(items, denied),
                        edge(orders, orphan), edge(foreign, orphan)],
    }
    observed = {
        "schemas": ["example.sales", "example.views"],
        "tables": {
            orders: table("Example.sales.Orders"), items: table(items, "VIEW"),
            summary: table(summary, "METRIC_VIEW"), denied: table(denied, "METRIC_VIEW"),
            orphan: table(orphan), "example.views.unmodeled": table("example.views.Unmodeled"),
            "example.sales.noise": table("example.sales.noise"),
        },
        "columns": {orders: columns("Example.sales.Orders", ("amount", "DOUBLE"))},
        "table_edges": [edge(orders, summary), edge(orders, denied), edge(items, orphan)],
        "metric_views": {
            summary: {"status": "observed", "view_text": "version: 1.1\nsource: example.sales.orders\n",
                      "measure_columns": [], "source_name": orders},
            denied: {"status": "unreadable"},
        },
    }
    return expected, observed


def test_comparison_distinguishes_scope_observed_types_lineage_and_definition_failures():
    expected, observed = documents()
    report = compare.comparison(expected, observed)
    rows = report["rows"]
    must_appear = [
        {"kind": "schema", "schema": "example.unscoped", "status": "out_of_scope"},
        {"kind": "table", "table": "example.unscoped.outside", "status": "out_of_scope"},
        {"kind": "table", "table": "example.sales.data", "status": "not_observed"},
        {"kind": "table", "table": "example.views.Unmodeled", "status": "unmodeled"},
        {"kind": "table", "table": "example.sales.orders", "observed": "Example.sales.Orders",
         "status": "case_difference"},
        {"kind": "column_type", "table": "example.sales.orders", "column": "Amount", "expected": "decimal",
         "observed": "DOUBLE", "status": "type_difference"},
        {"kind": "column", "table": "example.sales.orders", "column": "Missing", "status": "not_observed"},
        {"kind": "columns", "table": "example.views.denied", "status": "evidence_unavailable"},
        {"kind": "metric_view_definition", "table": "example.views.denied", "status": "evidence_unavailable",
         "observation_status": "unreadable"},
        {"kind": "table_edge", **edge("example.sales.orders", "example.views.summary"), "status": "verified",
         "evidence": ["metric_view_definition", "table_lineage"]},
        {"kind": "table_edge", **edge("example.sales.items", "example.views.summary"), "status": "not_observed"},
        {"kind": "table_edge", **edge("example.unscoped.outside", "example.views.orphan"),
         "status": "evidence_unavailable"},
    ]
    for row in must_appear:
        assert row in rows
    assert all(row.get("table") != "example.sales.noise" for row in rows)


def test_definition_difference_remains_visible_when_lineage_supports_the_edge():
    expected, observed = documents()
    relation = edge("example.sales.items", "example.views.summary")
    observed["table_edges"].append(relation)

    report = compare.comparison(expected, observed)

    assert {"kind": "table_edge", **relation, "status": "verified",
            "evidence": ["table_lineage"]} in report["rows"]
    finding = {
        "kind": "metric_view_source", **relation, "status": "review_required",
        "evidence": ["table_lineage"], "definition_sources": ["example.sales.orders"],
    }
    report.update(expectedSha256=sha256(json.dumps(expected).encode()).hexdigest(),
                  observedSha256=sha256(json.dumps(observed).encode()).hexdigest())
    comparison_bytes = json.dumps(report).encode()
    recorded = review.record_decisions(comparison_bytes, review.export_decisions(comparison_bytes).encode())
    assert finding in [row["finding"] for row in recorded["rows"]]
    assert not any(
        row["kind"] == "metric_view_source" and row["target"] == "example.views.denied"
        for row in report["rows"]
    )


def test_table_rename_uses_the_complete_source_set_and_preserves_ambiguity():
    expected, observed = documents()
    orders, items = "example.sales.orders", "example.sales.items"
    old = "example.views.daily_report"
    first, second, partial, wrong_type = (
        "example.views.by_day", "example.views.report_copy",
        "example.views.dailyreport", "example.views.revenue",
    )
    expected["tables"].append(declaration(old, kind="VIEW"))
    expected["table_edges"].extend([edge(orders, old), edge(items, old)])
    observed["tables"].update({name: table(name, "VIEW") for name in (first, second)})
    observed["tables"][partial] = table(partial, None)
    observed["tables"][wrong_type] = table(wrong_type, "METRIC_VIEW")
    observed["table_edges"].extend(edge(source, target)
                                  for target in (first, second, wrong_type) for source in (orders, items))
    observed["table_edges"].append(edge(orders, partial))
    rows = compare.comparison(expected, observed)["rows"]
    assert {"kind": "table", "table": old, "status": "not_observed"} in rows
    assert [row for row in rows if row["kind"] == "table_rename_candidate"] == [{
        "kind": "table_rename_candidate", "table": old, "status": "review_required",
        "candidates": [
            {"name": first, "evidence": ["matching_declared_table_lineage"]},
            {"name": partial, "evidence": ["names_differ_only_in_punctuation"]},
            {"name": second, "evidence": ["matching_declared_table_lineage"]},
        ],
    }]


@pytest.mark.parametrize("managed", [True, False])
def test_table_rename_by_punctuation_stays_inside_managed_schemas(managed):
    expected, observed = documents()
    old = "example.views.revenue_daily"
    renamed = "example.views.RevenueDaily"
    expected["tables"].append(declaration(old))
    if not managed:
        expected["managed_schemas"].remove("example.views")
    observed["tables"][renamed.lower()] = table(renamed)
    cross_schema = "example.sales.revenuedaily"
    observed["tables"][cross_schema] = table(cross_schema)
    rows = compare.comparison(expected, observed)["rows"]
    candidate_rows = [row for row in rows if row["kind"] == "table_rename_candidate"]
    assert candidate_rows == ([{
        "kind": "table_rename_candidate", "table": old, "status": "review_required",
        "candidates": [{"name": renamed, "evidence": ["names_differ_only_in_punctuation"]}],
    }] if managed else [])


def test_comparison_refuses_forged_lineage_or_inventory_identity():
    expected, observed = documents()
    observed["table_edges"].append(edge("example.unscoped.outside", "example.views.summary"))
    with pytest.raises(ValueError, match="inventoried tables"):
        compare.comparison(expected, observed)
    expected, observed = documents()
    observed["columns"]["example.sales.orders"] = columns("example.sales.items", ("Amount", "DECIMAL"))
    with pytest.raises(ValueError, match="column identity"):
        compare.comparison(expected, observed)


def test_cli_binds_metadata_inputs_to_the_comparison_output(tmp_path):
    expected, observed = documents()
    old = "example.views.daily_report"
    new = "example.views.dailyreport"
    source = "example.sales.orders"
    expected["tables"].append(declaration(old))
    expected["table_edges"].append(edge(source, old))
    observed["tables"][new] = table(new)
    observed["table_edges"].append(edge(source, new))
    declaration_path, observation_path = tmp_path / "expected.json", tmp_path / "observed.json"
    declaration_path.write_text(json.dumps(expected))
    observation_path.write_text(json.dumps(observed))
    command = [sys.executable, compare.__file__, "--expected", str(declaration_path), "--observed", str(observation_path)]
    result = subprocess.run(command, capture_output=True, text=True, check=True)
    report = json.loads(result.stdout)
    assert report["observedSha256"] == sha256(observation_path.read_bytes()).hexdigest()
    assert report["expectedSha256"] == sha256(declaration_path.read_bytes()).hexdigest()
    assert report["rows"] == compare.comparison(expected, observed)["rows"]
    comparison_bytes = result.stdout.encode()
    decisions = review.export_decisions(comparison_bytes).encode()
    saved = review.record_decisions(comparison_bytes, decisions)
    unresolved = set(saved["unresolvedRequiredRows"])
    by_kind = {row["finding"]["kind"]: row for row in saved["rows"] if row["finding"].get("table") == old}
    assert by_kind["table"]["id"] in unresolved
    assert by_kind["table_rename_candidate"]["finding"]["candidates"] == [
        {"name": new, "evidence": ["matching_declared_table_lineage", "names_differ_only_in_punctuation"]},
    ]
    assert by_kind["table_rename_candidate"]["id"] not in unresolved


def test_live_collector_shape_becomes_definition_only_evidence():
    from types import SimpleNamespace

    from discover_databricks import discover

    names = ["example.sales.orders", "example.views.revenue"]

    def sql(statement, args):
        if statement.startswith("DESCRIBE"):
            assert args == {"view_name": "`example`.`views`.`revenue`"}
            rows = [{"json": json.dumps({
                "catalog_name": "example", "schema_name": "views", "table_name": "revenue",
                "type": "METRIC_VIEW", "view_text": "version: 1.1\nsource: example.sales.orders\n",
            })}]
        elif "information_schema.tables" in statement:
            rows = [table(names[0]), table(names[1], "METRIC_VIEW")]
        else:
            rows = []
        return SimpleNamespace(collect=lambda: rows)

    observed = discover(SimpleNamespace(sql=sql), ["example.sales", "example.views"], include_metric_definitions=True)
    report = compare.comparison({"tables": [declaration(name) for name in names], "table_edges": [edge(*names)]},
                                observed)
    edges = [row for row in report["rows"] if row["kind"] == "table_edge"]
    assert edges == [{"kind": "table_edge", **edge(*names), "status": "verified",
                      "evidence": ["metric_view_definition"]}]


def test_rename_candidates_require_a_current_name_with_the_same_historical_lineage():
    expected, observed = documents()
    source, target = "example.sales.items", "example.sales.orders"
    observed["columns"][target] += columns("example.sales.orders", ("New", "STRING"), ("Noise", "STRING"))
    observed["column_edges"] = [
        {**edge(source, target), "source_column": "Input", "target_column": name}
        for name in ("Missing", "New", "Noise", "amount")
    ]
    observed["column_edges"].append({**edge(source, target), "source_column": "Another", "target_column": "Noise"})
    rows = compare.comparison(expected, observed)["rows"]
    suggestions = [row for row in rows if row["kind"] == "column_rename_candidate"]
    assert suggestions == [{
        "kind": "column_rename_candidate", "table": target, "expected": "Missing", "candidates": ["New"],
        "status": "review_required", "evidence": "matching_historical_column_lineage",
    }]


def test_freshness_uses_the_latest_observed_event_and_exact_time_zone_conversion():
    expected, observed = documents()
    expected["maximum_lineage_age_seconds"] = 60
    as_of = compare.utc_microseconds("2025-01-01T02:00:00.000001+02:00")
    assert as_of == compare.utc_microseconds("2025-01-01T00:00:00.000001Z")
    observed["table_edges"][0]["last_event_us"] = as_of - 60_000_000 - 1
    observed["table_edges"][1]["last_event_us"] = as_of + 1
    report = compare.comparison(expected, observed, as_of_us=as_of)
    assert report["asOfUs"] == as_of
    rows = {row["table"]: row for row in report["rows"] if row["kind"] == "lineage_freshness"}
    assert rows["example.views.summary"]["status"] == "older_than_limit"
    assert rows["example.views.summary"]["age_us"] == 60_000_001
    assert rows["example.views.denied"]["status"] == "inconsistent_timestamp"
    assert rows["example.views.orphan"]["status"] == "evidence_unavailable"
    observed["table_edges"].append({**edge("example.sales.items", "example.views.summary"),
                                    "last_event_us": as_of - 60_000_000})
    rows = compare.comparison(expected, observed, as_of_us=as_of)["rows"]
    assert any(row["kind"] == "lineage_freshness" and row["table"] == "example.views.summary"
               and row["status"] == "verified" for row in rows)
    with pytest.raises(ValueError, match="requires the UTC"):
        compare.comparison(expected, observed)
    with pytest.raises(ValueError, match="time zone"):
        compare.utc_microseconds("2025-01-01T00:00:00")
