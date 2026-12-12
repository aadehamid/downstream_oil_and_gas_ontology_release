"""Run the synthetic composite fixture with an explicitly supplied read-only login."""

import os
from pathlib import Path

import pytest

from build_index import read_operator_file
from check_composite_schema import capture
from check_neo4j_projection import login_values
from confirm_composite_roles import propose, read_schemas, verify
from render_composite_question import render
from run_composite_question import ask


def test_four_questions_on_the_disposable_composite():
    login_file = os.environ.get("DSBP_COMPOSITE_TEST_LOGIN")
    if not login_file:
        pytest.skip("Set DSBP_COMPOSITE_TEST_LOGIN for the disposable Enterprise composite fixture.")
    login = login_values(read_operator_file(Path(login_file)))
    if login["NEO4J_DATABASE"] != "dsbp-fixture":
        pytest.fail("The Enterprise fixture login must name the dsbp-fixture composite.")
    report = capture(login, "reference", "governance")
    schemas = read_schemas(report)
    mapping = propose(schemas, "fixture")
    # Both routes are recorded in the fixture. The Archive route holds the reporting inventory.
    mapping["bindings"]["system_to_table"] = [
        [["DataSystem", "CONTAINS", "Schema"], ["Schema", "CONTAINS", "Table"]],
        [["DataSystem", "CONTAINS", "Archive"], ["Archive", "CONTAINS", "Table"]],
    ]
    verify(mapping, schemas, "fixture")
    aliases = {role: graph["alias"] for role, graph in report["constituents"].items()}

    def answer(question, **params):
        query = render(question, mapping, params, aliases)
        return ask(login, report, query, aliases)

    columns, rows = answer("q1")
    assert columns == ["system", "in_kpi_store", "tables", "replica", "silver", "gold", "by_link"]
    assert {row["system"]: (row["tables"], row["by_link"]) for row in rows} == {
        "ALPHA": (3, 1), "BETA": (2, 0), "REPORTING": (1, 0), "GAMMA": (2, 0),
    }
    _, rows = answer("q4", system="ALPHA")
    assert {(row["graph"], row["kind"]) for row in rows} >= {
        ("governance", "derived table"), ("kpi store", "kpi"), ("kpi store", "data product"),
    }
    assert any(row["name"] == "RPT.PriceSummary" for row in rows)
    _, rows = answer("q6", kpi="example-price", sample=2)
    assert {row["system_code"] for row in rows} == {"alpha", "beta"}
    assert all(row["quality"][0]["result"] == "pass" for row in rows)
    assert next(row for row in rows if row["system_code"] == "alpha")["governance_table_sample"] == [
        "ALPHA.Currency", "ALPHA.PriceAssessment",
    ]
    _, rows = answer("q7", terms=["sox", "confidential"])
    assert {row["system_code"]: row["reasons"] for row in rows} == {
        "alpha": ["policy Confidential pricing data on table ALPHA.PriceAssessment",
                  "policy SOX financial reporting on the system"],
        "beta": ["class Confidential on table BETA.PriceMaster"],
    }
