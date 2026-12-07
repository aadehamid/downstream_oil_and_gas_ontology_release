"""Check the model lifecycle write boundary and content identity."""

from types import SimpleNamespace

import pytest

import neo4j_model_lifecycle as model
import rehearse_neo4j_models as rehearsal


@pytest.fixture
def selection():
    return {"source_commit": "reference", "model_dataset_sha256": "model",
            "nodes": [{"labels": ["LogicalModel", "Model"], "props": {"uri": "example"}}],
            "edges": []}


def observed(selection, *, inbound=False):
    return {"empty": False, "marker": model.marker(selection),
            "content_sha256": model.marker(selection)["content_sha256"],
            "node_count": 1, "edge_count": 0, "inbound": inbound}


def test_fingerprint_ignores_label_and_row_order_but_sees_duplicate_rows(selection):
    node, = selection["nodes"]
    reversed_labels = {**node, "labels": list(reversed(node["labels"]))}
    assert model.fingerprint([node], []) == model.fingerprint([reversed_labels], [])
    assert model.fingerprint([node], []) != model.fingerprint([node, node], [])


@pytest.mark.parametrize("action", ["load", "replace", "reset"])
def test_inbound_edge_prevents_every_write(monkeypatch, selection, action):
    observed_state = observed(selection, inbound=True)
    monkeypatch.setattr(model, "observe", lambda tx, *, overlay: observed_state)
    monkeypatch.setattr(model, "confirm_reference", lambda *args: None)
    # The unimplemented tx object makes any unexpected query a test failure.
    mode = {"previous": selection} if action == "replace" else {}
    with pytest.raises(ValueError, match="requires"):
        model.operate(object(), action, selection, database_id="db", reference_hash="expected",
                      observe_reference=None, **mode)


def test_wrong_reference_hash_fails_before_observing_model_content(selection):
    calls = []

    def run(query):
        calls.append(query)
        return SimpleNamespace(single=lambda strict: {"id": "expected"})
    tx = SimpleNamespace(run=run)
    with pytest.raises(ValueError, match="reference projection differs"):
        model.operate(tx, "load", selection, database_id="expected", reference_hash="expected",
                      observe_reference=lambda tx: ("different", 1, 0, 0))
    assert len(calls) == 1


def test_partial_model_pair_refused_without_reading_any_plan(monkeypatch):
    monkeypatch.setattr(rehearsal, "plan", lambda *args, **kw: pytest.fail("Model file read"))
    with pytest.raises(ValueError, match="both model datasets"):
        rehearsal.selected_plans(None, None, (None, "first-digest", None, None), preview=True)


@pytest.fixture
def technical():
    return {
        "source_commit": "reference",
        "preview": False,
        "technical_dataset_sha256": "technical",
        "reference_sha256": "verified-rdf",
        "loadable_sha256": "verified-neo4j",
        "graph": "https://example.org/facility/observations/capture",
        "nodes": [{"labels": ["Tech", "TechTable"], "props": {"uri": "table"}}],
        "edges": [],
    }


@pytest.mark.parametrize("changed", [
    {"graph": "https://example.org/other/observations/capture"},
    {"reference_sha256": "other RDF"},
    {"loadable_sha256": "other projection"},
    {"source_commit": "other commit"},
    {"preview": True},
])
def test_technical_replacement_checks_reference_and_deployment_before_access(technical, changed):
    with pytest.raises(ValueError, match="same deployment namespace and reference package"):
        model.operate(object(), "replace", technical, database_id="expected", reference_hash="expected",
                      observe_reference=None, previous={**technical, **changed}, overlay=model.TECHNICAL)


@pytest.mark.parametrize("expected_companion", [False, True])
def test_technical_write_refuses_unexpected_model_companion(monkeypatch, selection, technical,
                                                           expected_companion):
    def observe(tx, *, overlay=model.MODEL):
        assert overlay is model.MODEL
        return observed(selection, inbound=expected_companion)

    monkeypatch.setattr(model, "observe", observe)
    monkeypatch.setattr(model, "confirm_reference", lambda *args: None)
    with pytest.raises(ValueError, match="fixed Logical Model differs"):
        model.operate(object(), "load", technical, database_id="db", reference_hash="expected",
                      observe_reference=None, overlay=model.TECHNICAL,
                      model_companion=selection if expected_companion else None)


def test_technical_marker_binds_both_reference_proofs_and_capture(technical):
    props = model.marker(technical, overlay=model.TECHNICAL)
    assert set(props) == {
        "source_commit", "technical_dataset_sha256", "reference_sha256", "loadable_sha256", "graph", "content_sha256",
    }
    for key in props.keys() - {"content_sha256"}:
        assert props[key] == technical[key]


@pytest.mark.parametrize("graph", ["https://example.org/unrelated", "/observations/capture",
                                  "https://example.org/facility/observations/"])
def test_technical_operation_rejects_malformed_capture_scope(technical, graph):
    with pytest.raises(ValueError, match="capture-scoped Technical Graph IRI"):
        model.operate(object(), "load", {**technical, "graph": graph}, database_id="db", reference_hash="expected",
                      observe_reference=None, overlay=model.TECHNICAL)


@pytest.mark.parametrize("choices", [
    (None, "", None, None),
    ("start", "same", "end", "same"),
    ("start", "first", "end", None),
])
def test_technical_selection_rejects_invalid_pair_before_reading(choices):
    with pytest.raises(ValueError, match="two different reviewed Technical Graph datasets"):
        rehearsal.selected_technical_plans(None, None, None, None, None, choices, preview=False)


@pytest.mark.parametrize("ontology", [None, 1, "true"])
def test_operation_rejects_unspecified_or_nonboolean_endpoint_scope(technical, ontology):
    improper = {**technical, "edges": [{"s": "source", "t": "TO", "o": "target", "p": {}, "ontology": ontology}]}
    with pytest.raises(ValueError, match="whether it ends at a reference node"):
        model.operate(object(), "load", improper, database_id="db", reference_hash="digest",
                      observe_reference=None, overlay=model.TECHNICAL)


def test_fingerprint_detects_each_kind_of_row_change(selection):
    node, = selection["nodes"]
    edge = {"s": "model", "t": "IMPLEMENTS", "o": "reference", "ontology": True, "p": {"predicate": "implements"}}
    expected = model.fingerprint([node], [edge])
    changes = [
        model.fingerprint([dict(node, labels=["LogicalModel", "Table"])], [edge]),
        model.fingerprint([dict(node, props={"uri": "example", "name": "new"})], [edge]),
        model.fingerprint([node], [dict(edge, t="DESCRIBES")]),
        model.fingerprint([node], [dict(edge, ontology=False)]),
        model.fingerprint([node], [dict(edge, p={"predicate": "other"})]),
        model.fingerprint([node], [dict(edge, o="other-target")]),
        model.fingerprint([node], []),
    ]
    assert len(set(changes)) == len(changes) and expected not in changes
