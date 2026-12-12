import json
from types import SimpleNamespace

import pytest

from discover_genie import read_genie_spaces


def test_selected_spaces_report_sql_evidence_without_reading_unselected_spaces():
    def get_space(identifier, *, include_serialized_space):
        assert include_serialized_space
        calls.append(identifier)
        if identifier == "Denied":
            raise PermissionError("private deployment details")
        document = {
            "version": 2,
            "data_sources": {
                "tables": [{"identifier": "example.sales.Orders"}],
                "metric_views": [{"identifier": "example.sales.Revenue"}],
                "mcp_connections": [{"name": "unneeded private metadata"}],
            },
            "instructions": {
                "sql_snippets": {
                    "filters": [{"id": "F", "display_name": ["Open ", "orders"],
                                 "sql": ["status = ", "'OPEN'"]}],
                    "expressions": [{"id": "E", "display_name": ["Order amount"], "sql": ["amount"]}],
                    "measures": [{"id": "X", "display_name": ["Net ", "revenue"],
                                  "sql": ["SUM(", "amount)"]}],
                },
                "example_question_sqls": [{"question": ["Revenue?"], "sql": ["SELECT ", "amount"]}],
            },
        }
        return SimpleNamespace(space_id=identifier, title="Revenue", serialized_space=json.dumps(document))

    calls = []
    client = SimpleNamespace(get_space=get_space)
    result = read_genie_spaces(client, space_ids=["Space", "Denied", "Space"])
    assert calls == ["Denied", "Space"]
    assert result == {
        "scope": "selected",
        "spaces": [
            {"space_id": "Denied", "status": "unreadable", "error_type": "PermissionError"},
            {"space_id": "Space", "status": "observed", "title": "Revenue", "version": 2,
             "data_sources": [
                 {"kind": "table", "identifier": "example.sales.Orders"},
                 {"kind": "metric_view", "identifier": "example.sales.Revenue"},
             ],
             "snippets": {
                 "filters": [{"id": "F", "title": "Open orders", "sql": "status = 'OPEN'"}],
                 "expressions": [{"id": "E", "title": "Order amount", "sql": "amount"}],
                 "measures": [{"id": "X", "title": "Net revenue", "sql": "SUM(amount)"}],
             },
             "examples": [{"id": None, "question": "Revenue?", "sql": "SELECT amount"}]},
        ],
    }


def test_explicit_workspace_inventory_reads_every_page_and_reports_missing_definitions():
    def list_spaces(page_token=None):
        tokens.append(page_token)
        identifiers = ["B", "a"] if not page_token else ["B", "A"]
        return SimpleNamespace(spaces=[SimpleNamespace(space_id=i) for i in identifiers],
                               next_page_token="next" if not page_token else None)

    def get_space(identifier, *, include_serialized_space):
        assert include_serialized_space
        return SimpleNamespace(space_id=identifier, title="", serialized_space=None)

    tokens = []
    result = read_genie_spaces(SimpleNamespace(list_spaces=list_spaces, get_space=get_space), all_visible=True)
    assert tokens == [None, "next"]
    assert result == {"scope": "all_visible", "spaces": [
        {"space_id": identity, "status": "missing_definition"} for identity in ("A", "B", "a")
    ]}


@pytest.mark.parametrize(("space_id", "serialized", "status"), [
    ("mismatch", "{}", "identity_mismatch"),
    ("chosen", '{"version": 3}', "unsupported_version"),
    ("chosen", '{"version": 2, "instructions": {"example_question_sqls": [{"sql": [4]}]}}', "invalid_definition"),
    ("chosen", "not JSON", "invalid_definition"),
])
def test_invalid_or_mismatched_responses_never_become_evidence(space_id, serialized, status):
    space = SimpleNamespace(space_id=space_id, title="", serialized_space=serialized)
    client = SimpleNamespace(get_space=lambda *args, **kwargs: space)
    assert read_genie_spaces(client, space_ids=["chosen"])["spaces"] == [
        {"space_id": "chosen", "status": status}
    ]


def test_neither_ambiguous_scope_nor_looping_pagination_can_trigger_metadata_reads():
    with pytest.raises(ValueError, match="explicit"):
        read_genie_spaces(None)
    with pytest.raises(ValueError, match="explicit"):
        read_genie_spaces(None, space_ids=["x"], all_visible=True)
    client = SimpleNamespace(list_spaces=lambda **kwargs: SimpleNamespace(spaces=[], next_page_token="repeat"))
    with pytest.raises(ValueError, match="repeated"):
        read_genie_spaces(client, all_visible=True)
