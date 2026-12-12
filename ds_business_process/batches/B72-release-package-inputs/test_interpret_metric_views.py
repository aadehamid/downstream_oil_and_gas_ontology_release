from pathlib import Path

import pytest

import interpret_metric_views as parser


FIXTURES = Path(__file__).with_name("metric-view-fixtures")
TABLE = {"table_catalog": "Example", "table_schema": "Views", "table_name": "Revenue_View"}


def observation(text):
    return {"status": "observed", "view_text": text, "measure_columns": ["Revenue"],
            "source_name": "example.sales.orders"}


def interpret(fixture):
    return parser.interpret_definition(TABLE, observation((FIXTURES / fixture).read_text()))


def test_table_source_reports_both_described_and_definition_metadata():
    view = interpret("table-source.yaml")
    assert view.name == "Example.Views.Revenue_View"
    assert view.tables == ["example.sales.orders"] and not view.source_is_sql
    assert view.measure_columns == ["Revenue"] and view.source_name == "example.sales.orders"
    assert view.measures[0] == {
        "name": "Revenue", "expr": "SUM(amount)", "measure_refs": [], "display_name": "Total revenue",
        "synonyms": ["net sales", "revenue"], "format": {"type": "number"},
    }
    assert view.reads_column("ITEM") and view.reads_column("amount")
    assert not view.reads_column("mount")


def test_join_sources_and_legacy_dimensions_preserve_authored_filter():
    view = interpret("join-filter.yaml")
    assert view.tables == ["example.catalogue.families", "example.sales.orders", "example.views.inventory"]
    assert view.filter == "source.Is_active = 'Y'"
    assert view.reads_column("IS_ACTIVE")
    assert not view.reads_column("Y")
    assert [field["name"] for field in view.dimensions] == ["Product"]


def test_qualified_measure_references_and_literals():
    view = interpret("measure-refs.yaml")
    assert view.tables == ["example.sales.summary"]
    measures = {measure["name"]: measure["measure_refs"] for measure in view.measures}
    assert measures == {"High": [], "Low": [], "Range": ["source.High", "`Low`"], "Label": []}
    assert not view.reads_column("ignored")


def test_sql_source_resolves_nested_ctes_and_creation_catalog():
    view = interpret("sql-source.yaml")
    assert view.source_is_sql
    assert view.tables == ["example.catalogue.products", "example.finance.invoices", "example.sales.orders"]
    source = ("SELECT * FROM orders o JOIN "
              "(WITH orders AS (SELECT * FROM other.sales.current_orders) SELECT * FROM ORDERS) q USING (id)")
    assert parser.tables_in_sql(source, "example", "sales") == [
        "example.sales.orders", "other.sales.current_orders",
    ]
    assert parser.columns_in_sql("a.amount > 8 AND trim(Label) = 'x'") == [("", "label"), ("a", "amount")]


@pytest.mark.parametrize("text", [
    "version: 1.1\nsource: [unclosed",
    "version: 1.1\nmeasures: []",
    "version: 3\nsource: example.sales.orders",
    "version: 1.1\nsource: SELECT FROM WHERE (",
    "version: 1.1\nsource: a.b.c; select * from a.b.d",
    "version: 1.1\nsource: SELECT * FROM IDENTIFIER(table_name)",
    "version: 1.1\nsource: example.sales.orders\njoins: &a [{source: x, joins: *a}]",
    "version: 1.1\nsource: example.sales.orders\nmeasures: [orphan]",
])
def test_one_malformed_view_leaves_other_observations_available(text):
    good = (FIXTURES / "table-source.yaml").read_text()
    report = {
        "tables": {"valid": TABLE, "bad": TABLE},
        "metric_views": {"valid": observation(good), "bad": observation(text), "denied": {"status": "unreadable"}},
    }
    result = parser.interpret_discovery(report)
    assert result["bad"]["status"] == "uninterpretable_definition"
    assert result["valid"]["status"] == "interpreted"
    assert result["denied"] == {"status": "unreadable"}
    assert report["metric_views"]["bad"]["view_text"] == text
