"""Check saved answer compatibility, duplicate detection and report writes."""

from argparse import Namespace
from dataclasses import replace
import json
from pathlib import Path

import pytest

from ds_business_process.intake import (
    answers, catalogue, check_answers, checker, classification, picklist_settings, workbook,
)


@pytest.fixture
def form_inputs():
    cat = classification.apply(catalogue.load())
    return cat, {"release": cat.release, "lists": {name: [] for name in cat.ontology_lists}}


@pytest.mark.parametrize("invalid_form", [[], {}, True, None, "unlisted-form"])
def test_unrecognized_json_form_has_an_input_error(tmp_path, invalid_form):
    file = tmp_path / "filled.json"
    file.write_text(json.dumps({"format": 1, "form": invalid_form, "answers": {}}), encoding="utf-8")
    with pytest.raises(answers.AnswersError, match="form.*must be"):
        answers.read_json(file)


@pytest.mark.parametrize("format", ["json", "xlsx"])
def test_older_answers_resolve_a_role_added_to_the_ontology(tmp_path, form_inputs, format):
    cat, data = form_inputs
    setting = {"roles": {"add": [{"id": "local-reviewer", "label": "Local reviewer"}]}}
    before = picklist_settings.apply_settings(
        {"lists": {name: [] for name in cat.ontology_lists}}, setting
    )["lists"]
    saved = answers.Intake(catalogue_version=cat.version, answers={"6.1": ["new:local-reviewer"]})
    file = tmp_path / f"filled.{format}"
    if format == "json":
        file.write_text(answers.dumps(saved), encoding="utf-8")
    else:
        workbook.save(workbook.build(cat, before, intake=saved), file)
    original = file.read_bytes()

    role = {"id": "urn:role:reviewer", "label": "Local reviewer", "group": "Role register"}
    data["lists"]["roles"].append(role)
    picklist_settings.apply_settings(data, setting)
    loaded = answers.read(file, cat, data["lists"])
    report = checker.check(cat, data, loaded)
    assert '"Local reviewer" is now in the ontology' in report.text()
    assert not any("6.1:" in line for line in report.blocking)
    assert file.read_bytes() == original

    data["lists"]["roles"] = [dict(id=role["id"], label=role["label"], group=role["group"])]
    report = checker.check(cat, data, loaded)
    assert any("6.1:" in line and "is not in the list of roles" in line for line in report.blocking)


def test_a_shipped_measure_example_waives_a_duplicate_only_when_unchanged(form_inputs):
    cat, data = form_inputs
    measure = {
        "id": "urn:measure:throughput", "label": "Example throughput", "notation": "DSBP-M-000999",
        "definition": "A throughput for this example.",
    }
    data["lists"]["measures"].append(measure)
    original = answers.Intake(
        example_of=measure["notation"], answers={"2.1": measure["label"], "2.2": measure["definition"]}
    )
    report = checker.check(cat, data, original)
    assert "the match is expected" in report.text()
    assert not any("already has this name" in line for line in report.blocking)
    changed = replace(original, answers=dict(original.answers, **{"2.2": "An edited definition."}))
    report = checker.check(cat, data, changed)
    assert any("already has this name" in line for line in report.blocking)
    changed = replace(original, answers=dict(original.answers, **{"2.1": "Edited throughput"}))
    report = checker.check(cat, data, changed)
    assert any("already has this definition" in line for line in report.blocking)


def test_saved_workbook_without_a_status_stays_incomplete(tmp_path, form_inputs):
    cat, data = form_inputs
    file = tmp_path / "filled.xlsx"
    workbook.save(workbook.build(cat, data["lists"], intake=answers.Intake(answers={"2.1": "Example"})), file)
    loaded = answers.read(file, cat, data["lists"])
    assert "3.9" not in loaded.answers
    assert "3.9 is missing" in checker.check(cat, data, loaded).blocking


def test_report_write_failure_preserves_the_previous_report(tmp_path, monkeypatch):
    workspace = tmp_path / "queue"
    workspace.mkdir()
    source = tmp_path / "source"
    source.mkdir()
    pack = tmp_path / "pack"
    pack.mkdir()
    file = workspace / "filled.json"
    file.write_text("{}", encoding="utf-8")
    report = check_answers.report_path(file, None)
    report.write_text("Previous report\n", encoding="utf-8")
    args = Namespace(file=file, form=None, index=source / "preview-index.json", settings=None,
                     deployment=None, source=source, pack=pack)

    def refused_replace(self, target):
        assert target == report
        raise OSError("The report is in use.")

    monkeypatch.setattr(Path, "replace", refused_replace)
    with pytest.raises(OSError, match="in use"):
        check_answers.save_report(args, "Replacement report\n")
    assert report.read_text(encoding="utf-8") == "Previous report\n"
    assert set(workspace.iterdir()) == {file, report}
