"""Check the practice statements and compare the neutral historical-rename case offline."""

import pytest
from sqlglot import exp, parse_one
import yaml

from compare_deployment import comparison
from plan_workspace_rehearsal import rehearsal_plan
from test_compare_deployment import columns, edge, table


@pytest.fixture
def plan():
    return rehearsal_plan("practice_source", "practice_output", "example000001")


@pytest.mark.parametrize(("source", "output", "token"), [
    ("unsafe; DROP", "practice_output", "example000001"),
    ("practice_source", "practice_source", "example000001"),
    ("practice_source", "practice_output", "short"),
    ("practice_source", "practice_output", "too_long-dash"),
])
def test_rejects_an_ambiguous_or_unsafe_scope(source, output, token):
    with pytest.raises(ValueError):
        rehearsal_plan(source, output, token)


def test_statements_stay_in_the_two_planned_schemas(plan):
    expected = plan["expected"]
    scopes = set(expected["managed_schemas"])
    names = {item["name"] for item in expected["tables"]}
    permitted = scopes | names
    for statement in plan["setup"][:-1] + plan["rename"] + plan["cleanup"]:
        parsed = parse_one(statement, dialect="databricks")
        for node in parsed.find_all(exp.Table):
            name = ".".join(part.name for part in node.parts)
            assert name in permitted
    assert all((item.startswith("DROP TABLE ") or item.startswith("DROP VIEW ") or item.endswith(" RESTRICT"))
               and "CASCADE" not in item for item in plan["cleanup"])
    assert all(statement.startswith("CREATE SCHEMA ") and "IF NOT EXISTS" not in statement
               for statement in plan["setup"][:2])
    metric_view = plan["setup"][-1]
    definition = yaml.safe_load(metric_view.split("$$")[1])
    assert definition["source"].replace("`", "") == expected["tables"][1]["name"]
    assert definition["measures"] == [{"name": "total_amount", "expr": "SUM(amount)"}]


def test_the_fixture_exercises_an_evidence_based_column_rename(plan):
    source, target, view = (row["name"] for row in plan["expected"]["tables"])
    before = parse_one(plan["setup"][4], dialect="databricks")
    after = parse_one(plan["rename"][0], dialect="databricks")
    old_expression, = before.find_all(exp.Alias)
    new_expression, = after.find_all(exp.Alias)
    old_sources = {column.name for column in old_expression.find_all(exp.Column)}
    new_sources = {column.name for column in new_expression.find_all(exp.Column)}
    assert old_sources == new_sources == {"amount", "previous_amount"}
    assert old_expression.alias != new_expression.alias
    observed = {
        "schemas": plan["expected"]["managed_schemas"],
        "tables": {source: table(source), target: table(target), view: table(view, "METRIC_VIEW")},
        "columns": {target: columns(target, (new_expression.alias, "DECIMAL"))},
        "table_edges": [edge(source, target), edge(target, view)],
        "metric_views": {
            view: {"status": "observed", "view_text": plan["setup"][-1].split("$$")[1],
                   "measure_columns": [], "source_name": target},
        },
        "column_edges": [
            {**edge(source, target), "source_column": column, "target_column": expression.alias}
            for expression in (old_expression, new_expression) for column in old_sources
        ],
    }
    report = comparison(plan["expected"], observed)
    view_edge, = [row for row in report["rows"] if row["kind"] == "table_edge" and row["target"] == view]
    assert view_edge["status"] == "verified"
    assert "metric_view_definition" in view_edge["evidence"]
    candidate, = [row for row in report["rows"] if row["kind"] == "column_rename_candidate"]
    assert candidate["expected"] == old_expression.alias
    assert candidate["candidates"] == [new_expression.alias]
    assert candidate["evidence"] == "matching_historical_column_lineage"

    observed["column_edges"].pop()
    rows = comparison(plan["expected"], observed)["rows"]
    assert not any(row["kind"] == "column_rename_candidate" for row in rows)
