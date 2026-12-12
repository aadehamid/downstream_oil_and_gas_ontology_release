"""Keep the current question, fact and operator choice contracts covered."""

from collections import Counter
from copy import deepcopy

import pytest

from ds_business_process.intake import catalogue, classification, picklist_settings, rules


def test_rendered_catalogue_preserves_question_ids_and_classification_fact_routes():
    cat = classification.apply(catalogue.load())
    assert cat.version == "dsbp-1.0"
    assert Counter(q["section"] for q in cat.questions) == {
        "1": 6, "2": 5, "3": 13, "4": 8, "5": 4, "6": 9, "7": 10,
        "D": 10, "P": 8, "T": 11, "R": 10, "N": 13,
    }
    assert len(cat.by_id) == len(cat.questions)
    for field in ("T9", "T10", "T11"):
        evidence = cat.by_id[field]
        assert evidence["required"] == ("optional" if field == "T11" else "required")
        assert not rules.is_asked(cat, {}, evidence)
        assert rules.is_asked(cat, {"T3": "A revised measure definition."}, evidence)
    replica_source = cat.by_id["R10"]
    assert replica_source["source"] == "replica-source-tables"
    assert replica_source["required"] == "required"
    assert not rules.is_asked(cat, {"R2": "system"}, replica_source)
    assert rules.is_asked(cat, {"R2": "table"}, replica_source)
    assert len({cat.form_of(q) for q in cat.questions}) == 6
    assert not {"4.2", "4.3", "4.4", "4.5", "4.6", "4.7"} & set(cat.by_id)
    assert cat.by_id["4.1"]["source"] == "choices:yes-no"
    assert cat.by_id["4.13"]["per"] == "4.11"

    required = {fact["id"]: fact for fact in cat.facts if fact["status"] == "required"}
    assert {key: required[key]["supplied_by"] for key in ("F5", "F6", "F7", "F8")} == {
        "F5": ["4.10"], "F6": ["4.11"], "F7": ["4.8", "4.13"], "F8": ["4.12"],
    }
    derived = {key for key, fact in required.items() if fact.get("derived")}
    assert derived == {"F4", "F10"}
    authoring = {key for key, fact in required.items() if not fact["supplied_by"] and key not in derived}
    assert authoring == {"F32"}
    assert "calculation, grain and population" in required["F32"]["note"]
    assert set(derived | authoring).isdisjoint(qid for q in cat.questions for qid in q["fact"])
    assert not cat.by_id["3.3"]["fact"]
    assert "report or deployment" in cat.by_id["3.3"]["feeds"]


@pytest.mark.parametrize(("question", "changes", "error"), [
    ("2.2", {"id": "2.1"}, "the id is used twice"),
    ("2.2", {"asked_of": ["unlisted-role"]}, "which is no role in settings.toml"),
    ("4.1", {"source": "settings:unlisted-choice"}, "which does not exist"),
    ("3.9", {"default": "unlisted-status"}, "none of its options"),
    ("3.12", {"ask_when": [{"question": "3.13", "answered": True}]}, "depends on itself through"),
    ("4.13", {"per": "unlisted-question"}, "which does not exist"),
])
def test_catalogue_refuses_invalid_question_contracts(question, changes, error):
    cat = classification.apply(catalogue.load())
    cat.by_id[question].update(changes)
    with pytest.raises(catalogue.CatalogueError, match=error):
        catalogue.validate(cat)


@pytest.mark.parametrize("added", [
    "1",
    '"not a list"',
    "[{ id = [], label = \"Analyst\" }]",
    '[{ id = "analyst", label = "Analyst" }, { id = "analyst", label = "Reviewer" }]',
])
def test_invalid_pick_list_additions_have_a_catalogue_error(added):
    settings = (catalogue.PACK / "settings.toml").read_bytes()
    settings += f"\n[pick_list.roles]\nadd = {added}\n".encode()
    with pytest.raises(catalogue.CatalogueError, match="each added entry needs an id and a label"):
        catalogue.load(settings_content=settings)


def test_local_choices_preserve_workbook_values_when_entries_change():
    cat = classification.apply(catalogue.load())
    role = {"id": "urn:role:analyst", "label": "Analyst"}
    retired = {"id": "urn:role:reviewer", "label": "Reviewer"}
    lists = {name: [] for name in catalogue.SETTINGS_LISTS}
    lists["roles"] = [role, retired]
    question = {"type": "choice", "source": "roles"}
    settings = {"roles": {
        "hide": ["Reviewer"],
        "labels": {"Analyst": "Performance analyst"},
        "add": [{"id": "previous-local", "label": "Analyst"}, {"id": "local", "label": "Local author"}],
    }}
    built = picklist_settings.apply_settings({"lists": deepcopy(lists)}, settings)["lists"]
    assert {choice["id"] for choice in rules.options(cat, built, question)} == {role["id"], "new:local"}
    values = rules.resolver(cat, built, question)
    assert values["Analyst"] == values["Performance analyst"] == (role["id"], False)
    assert values["new:previous-local"] == (role["id"], True)
    assert values["Reviewer"] == (retired["id"], False)
