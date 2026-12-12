"""Exercise the release classification in the shared form and workbook."""

from ds_business_process.intake import classification as CLASSIFICATION
from ds_business_process.intake import catalogue, checker as check, page, rules, workbook
from ds_business_process.intake.answers import AnswersError, Intake

import pytest

BASE = "https://w3id.org/ds-bp/ontology/"
ANALYSIS = BASE + "measure-role/analysis"
BENCHMARK = BASE + "measure-role/benchmark"
PROCESS = BASE + "process/test-process"


def fixture_data():
    lists = {name: [] for name in catalogue.ONTOLOGY_LISTS}
    lists["measure-natures"] = [{"id": CLASSIFICATION.MARKET, "label": "Market"}]
    lists["measure-roles"] = [{"id": ANALYSIS, "label": "Analysis"}, {"id": BENCHMARK, "label": "Benchmark"}]
    lists["processes"] = [{"id": PROCESS, "label": "Sample process", "level": 2, "area": "", "areas": [], "parent": ""}]
    return {"release": "Intake classification test", "versions": {"kpi": "1.0.0-rc.1"}, "lists": lists}


def test_catalogue_classifies_by_nature_role_and_process():
    baseline = catalogue.load()
    cat = CLASSIFICATION.apply(baseline)
    assert baseline.kind_rules
    assert cat.kind_rules == []
    facts = {fact["id"]: fact for fact in cat.facts}
    assert len(facts) == len(cat.facts)
    assert facts["F28"]["name"] == "Market series behind it"
    assert [fact["id"] for fact in cat.facts if "`skos:notation`" in fact["property"]] == ["F10"]
    assert facts["F11"]["module"] == "intake"
    assert facts["F14"]["status"] == "required" and facts["F14"]["supplied_by"] == ["3.1"]
    assert facts["F31"]["supplied_by"] == ["3.2"]
    assert facts["F32"]["status"] == "required" and "`dsbp:additivity`" in facts["F32"]["property"]
    assert "closed shape" not in cat.by_id["3.12"]["feeds"]
    assert facts[CLASSIFICATION.DIRECTION_FACT]["supplied_by"] == [CLASSIFICATION.DIRECTION]
    assert "4.3" not in cat.by_id
    answers = {"4.1": "yes", CLASSIFICATION.MEASURE_NATURE: CLASSIFICATION.MARKET}
    assert rules.is_asked(cat, answers, cat.by_id["6.7"])
    answers[CLASSIFICATION.MEASURE_NATURE] = BASE + "measure-nature/financial"
    assert not rules.is_asked(cat, answers, cat.by_id["6.7"])
    answers["4.1"] = "no"
    taken = rules.routes(cat, fixture_data()["lists"], answers, "kpi-intake")
    assert any(route["outcome"] == "needs-specialist" for _, route, _ in taken)
    assert not rules.is_asked(cat, answers, cat.by_id[CLASSIFICATION.MEASURE_ROLES])


def test_html_and_workbook_share_the_classification_and_preserve_two_roles(tmp_path):
    cat = CLASSIFICATION.apply(catalogue.load())
    data = fixture_data()
    html = page.render(cat, data, {})
    assert "What is the measure used for?" in html
    assert "Which process does the measure count or evaluate?" in html
    assert '"kind_rules":[]' in html
    assert ANALYSIS in html and BENCHMARK in html

    answers = {
        "4.1": "yes",
        CLASSIFICATION.MEASURE_NATURE: CLASSIFICATION.MARKET,
        CLASSIFICATION.MEASURE_ROLES: [ANALYSIS, BENCHMARK],
        CLASSIFICATION.MEASURED_PROCESS: PROCESS,
    }
    intake = Intake(form="kpi-intake", catalogue_version=cat.version, answers=answers)
    path = tmp_path / "measure.xlsx"
    workbook.save(workbook.build(cat, data["lists"], intake=intake), path)
    returned = workbook.read(path, cat, data["lists"]).answers
    for key, value in answers.items():
        assert returned[key] == value


def test_sparse_role_reasons_use_workbook_row_positions(tmp_path):
    cat = CLASSIFICATION.apply(catalogue.load())
    lists = fixture_data()["lists"]
    intake = Intake(form="kpi-intake", catalogue_version=cat.version, answers={
        "4.1": "yes",
        CLASSIFICATION.MEASURE_ROLES: [ANALYSIS, "", BENCHMARK],
        CLASSIFICATION.ROLE_REASONS: ["Analysis uses observed results.", "Text in a cleared row.", "Short"],
    })
    path = tmp_path / "sparse-roles.xlsx"
    workbook.save(workbook.build(cat, lists, intake=intake), path)
    returned = workbook.read(path, cat, lists).answers
    assert returned[CLASSIFICATION.MEASURE_ROLES] == intake.answers[CLASSIFICATION.MEASURE_ROLES]
    for response in (intake.answers, returned):
        assert CLASSIFICATION.answer_errors(response, lists["processes"]) == [
            "Give a reason of at least 10 characters for role 3."
        ]
        response[CLASSIFICATION.ROLE_REASONS][2] = "The benchmark compares facilities."
        assert not CLASSIFICATION.answer_errors(response, lists["processes"])


def test_workbook_preserves_slots_when_a_row_is_deleted_or_past_the_default(tmp_path):
    cat = CLASSIFICATION.apply(catalogue.load())
    lists = fixture_data()["lists"]
    roles, reasons = CLASSIFICATION.MEASURE_ROLES, CLASSIFICATION.ROLE_REASONS
    supplied = {
        "4.1": "yes",
        roles: [ANALYSIS, "", "", "", "", BENCHMARK],
        reasons: ["Uses observed performance.", "", "", "", "", "Compares performance across sites."],
    }
    intake = Intake(form="kpi-intake", catalogue_version=cat.version, answers=supplied)
    built = workbook.build(cat, lists, intake=intake)
    sheet = built[workbook.sheet_title(cat.section("4"))]
    keys = {cell.value: cell.row for cell in sheet["G"]}
    sheet.delete_rows(keys[f"{roles}#{2}"])
    path = tmp_path / "sparse-roles.xlsx"
    workbook.save(built, path)
    returned = workbook.read(path, cat, lists).answers
    assert returned[roles] == supplied[roles]
    assert returned[reasons] == supplied[reasons]


@pytest.mark.parametrize("suffix", ["1", "01", "abc"])
def test_workbook_rejects_duplicate_or_malformed_position_keys(tmp_path, suffix):
    cat = CLASSIFICATION.apply(catalogue.load())
    lists = fixture_data()["lists"]
    built = workbook.build(cat, lists)
    sheet = built[workbook.sheet_title(cat.section("4"))]
    roles = CLASSIFICATION.MEASURE_ROLES
    second = next(cell for cell in sheet["G"] if cell.value == f"{roles}#{2}")
    second.value = f"{roles}#{suffix}"
    path = tmp_path / "bad-keys.xlsx"
    workbook.save(built, path)
    with pytest.raises(AnswersError, match="repeats answer row key|invalid answer row key"):
        workbook.read(path, cat, lists)


def test_checker_requires_a_choice_for_each_retained_paired_answer():
    cat = CLASSIFICATION.apply(catalogue.load())
    data = fixture_data()
    answers = {"4.1": "yes", "4.11": ["", ANALYSIS], "4.13": ["Reason without a role.", "Uses actual performance."]}
    intake = Intake(form="kpi-intake", catalogue_version=cat.version, answers=answers)
    result = check.check(cat, data, intake)
    assert "4.13: answer 1 has no matching choice in 4.11." in result.blocking
    intake.answers["4.13"][0] = ""
    assert not any("has no matching choice" in reason for reason in check.check(cat, data, intake).blocking)


def test_measured_process_compares_with_the_selected_step_and_other_uses():
    step = BASE + "process/test-step"
    response = {"4.1": "yes", "1.2": PROCESS, "1.3": step, CLASSIFICATION.MEASURED_PROCESS: PROCESS}
    assert not CLASSIFICATION.answer_errors(response, [])
    message = "The measured process cannot also be an explicit process the measure informs."
    assert CLASSIFICATION.answer_errors(dict(response, **{"6.2": [PROCESS]}), []) == [message]
    assert CLASSIFICATION.answer_errors(dict(response, **{"1.3": ""}), []) == [message]
    assert not CLASSIFICATION.answer_errors(dict(response, **{"1.3": "@not-in-list"}), [])
    assert CLASSIFICATION.answer_errors(dict(response, **{"1.3": "@not-in-list", "6.2": [PROCESS]}), []) == [message]


def test_check_rejects_multiple_natures_and_unknown_roles():
    cat = CLASSIFICATION.apply(catalogue.load())
    data = fixture_data()
    intake = Intake(form="kpi-intake", catalogue_version=cat.version, answers={
        "4.1": "yes",
        CLASSIFICATION.MEASURE_NATURE: [CLASSIFICATION.MARKET, BASE + "measure-nature/invalid"],
        CLASSIFICATION.MEASURE_ROLES: [ANALYSIS, BASE + "measure-role/invalid"],
    })
    report = check.check(cat, data, intake)
    assert not report.complete
    assert "4.10 takes one answer and has 2." in report.text()
    assert "measure-role/invalid" in report.text()


def test_process_selector_and_area_check_distinguish_a_subtree_from_a_selected_step():
    cat = CLASSIFICATION.apply(catalogue.load())
    lists = fixture_data()["lists"]
    root, step = lists["processes"][0], BASE + "process/step"
    root.update(area="commercial", areas=["commercial", "operations"], business_domain="commercial",
                structural_anchor=False)
    lists["processes"].append({
        "id": step, "label": "Step", "level": 4, "parent": root["id"], "area": "commercial",
        "business_domain": None, "areas": ["commercial"], "structural_anchor": False,
    })
    assert {row["id"] for row in rules.options(cat, lists, cat.by_id[CLASSIFICATION.MEASURED_PROCESS])} == {step, root["id"], "@not-in-list"}
    answers = {"1.1": "operations", "1.2": root["id"]}
    report = check.Report()
    check._derived(cat, lists, [], Intake(form="kpi-intake", answers=answers), report)
    assert not report.complete
    offered = rules.options(cat, lists, cat.by_id["1.3"], answers)
    assert step not in {row["id"] for row in offered}

    answers["1.1"] = "commercial"
    offered = rules.options(cat, lists, cat.by_id["1.3"], answers)
    assert step in {row["id"] for row in offered}
    report = check.Report()
    check._derived(cat, lists, [], Intake(form="kpi-intake", answers={**answers, "1.3": step}), report)
    assert report.complete

    lists["processes"][-1].update(area="", areas=["commercial"])
    assert step not in {row["id"] for row in rules.options(cat, lists, cat.by_id["1.3"], answers)}
    report = check.Report()
    check._derived(cat, lists, [], Intake(form="kpi-intake", answers={**answers, "1.3": step}), report)
    assert not report.complete
    assert report.blocking == ["The selected process has no effective business area for 1.1."]

    root.update(area="", areas=["operations"])
    report = check.Report()
    check._derived(cat, lists, [], Intake(form="kpi-intake", answers={"1.1": "operations", "1.2": root["id"]}), report)
    assert report.complete

    root["structural_anchor"] = True
    for key in ("1.2", "D8", "T6", CLASSIFICATION.MEASURED_PROCESS):
        assert check._invalid(cat, lists, {key: root["id"]}, cat.by_id[key])



def test_measured_process_choices_include_work_outside_the_area_that_uses_the_measure():
    cat = CLASSIFICATION.apply(catalogue.load())
    data = fixture_data()
    lists = data["lists"]
    assigned = BASE + "process/assigned"
    anchor = BASE + "process/anchor"
    lists["processes"].extend([
        {"id": assigned, "label": "Assigned process", "level": 1, "area": "operations"},
        {"id": anchor, "label": "Structural anchor", "level": 1, "structural_anchor": True},
    ])
    question = cat.by_id[CLASSIFICATION.MEASURED_PROCESS]
    replies = {"1.1": "finance", "4.1": "yes", CLASSIFICATION.MEASURED_PROCESS: PROCESS}
    offered = rules.options(cat, lists, question, replies)
    assert {option["id"] for option in offered} == {PROCESS, assigned, "@not-in-list"}
    assert not CLASSIFICATION.answer_errors(replies, lists["processes"])
    browser_question = next(q for q in page.data(cat, data, {})["questions"] if q["id"] == question["id"])
    assert browser_question["operational_process"]
    assert "narrow_by" not in browser_question

def test_reference_item_matches_system_aliases_independent_of_namespace():
    lists = fixture_data()["lists"]
    lists["systems"] = [{"id": BASE + "asset/example", "label": "Inventory", "names": ["Inventory", "Stock control"]}]
    intake = Intake(form="reference-item", answers={"R1": "Stock Control", "R2": "system"})
    report = check.Report()
    check._reference_item(lists, [], intake, report)
    assert report.blocking == ['R1: "Stock Control" is a name of a system the ontology holds already']


def test_empty_choice_columns_create_no_inverted_dropdown_ranges():
    cat = CLASSIFICATION.apply(catalogue.load())
    book = workbook.build(cat, fixture_data()["lists"])
    prefix = "=" + workbook.LISTS + "!"
    for sheet in book.worksheets:
        for choice in sheet.data_validations.dataValidation:
            formula = choice.formula1
            if formula.startswith(prefix):
                assert not formula.endswith("$1")



def test_display_suffix_cannot_hide_an_existing_measure_name():
    cat = CLASSIFICATION.apply(catalogue.load())
    lists = fixture_data()["lists"]
    lists["measures"] = [{
        "id": BASE + "measure/count", "label": "Existing measure [2] (deprecated)",
        "preferred_name": "Existing measure", "other_names": [],
    }]
    report = check.Report()
    intake = Intake(form="kpi-intake", answers={"2.1": "Existing measure"})
    check._derived(cat, lists, [], intake, report)
    assert not report.complete
    assert "already has this name" in report.text()



def test_rejects_market_kpi_missing_reasons_and_duplicate_process_links():
    cat = CLASSIFICATION.apply(catalogue.load())
    data = fixture_data()
    data["lists"]["measure-roles"].append({"id": CLASSIFICATION.TYPICAL_KPI, "label": "Typical KPI"})
    choice = data["lists"]["processes"][0]
    choice.update(area="operations", areas=["operations"])
    data["lists"]["business-areas"] = [{"id": "operations", "label": "Operations"}]
    answers = {
        "4.1": "yes",
        "1.1": "commercial",
        "6.2": [PROCESS],
        CLASSIFICATION.MEASURE_NATURE: CLASSIFICATION.MARKET,
        CLASSIFICATION.MEASURE_ROLES: [ANALYSIS, CLASSIFICATION.TYPICAL_KPI],
        CLASSIFICATION.MEASURED_PROCESS: PROCESS,
        CLASSIFICATION.NATURE_REASON: "short",
        CLASSIFICATION.ROLE_REASONS: ["Why analysis applies", ""],
    }
    report = check.check(cat, data, Intake(form="kpi-intake", answers=answers))
    assert not report.complete
    output = report.text()
    assert "A market measure cannot have the typical KPI role." in output
    assert "Give a nature reason of at least 10 characters." in output
    assert "Give a reason of at least 10 characters for role 2." in output
    assert "The measured process cannot also be an explicit process the measure informs." in output
    assert rules.is_asked(cat, answers, cat.by_id[CLASSIFICATION.DIRECTION])
    assert CLASSIFICATION.DIRECTION in output
    answers.pop("6.2")
    answers["1.2"] = PROCESS
    report = check.check(cat, data, Intake(form="kpi-intake", answers=answers))
    assert "The measured process cannot also be an explicit process the measure informs." in report.text()


def test_non_measure_request_routes_without_an_ontology_proposal():
    cat = CLASSIFICATION.apply(catalogue.load())
    report = check.check(cat, fixture_data(), Intake(form="kpi-intake", answers={"4.1": "no"}))
    assert "Ask the Architect to review this request" in report.text()
    assert "python -m kpi_store.propose" not in report.text()



def test_term_change_checks_the_ontology_name_with_a_disambiguated_label():
    data = fixture_data()
    measure = {"id": BASE + "measure/one", "label": "Count [1]", "preferred_name": "Count",
               "other_names": []}
    data["lists"]["measures"] = [measure]
    for answers, expected in (
        ({"T2": "Count"}, "is the measure's name already"),
        ({"T4": ["Count"]}, "is the measure's name, so it cannot be an other name too"),
    ):
        intake = Intake(form="term-change", answers={"T1": measure["id"], **answers})
        report = check.Report()
        check._term_change(data["lists"], intake, report)
        assert expected in report.text()
    base = catalogue.load()
    assert "m.preferred_name || m.label" in page.render(base, data, {})
    assert "m.preferred_name || m.label" not in page.render(base, fixture_data(), {})



@pytest.mark.parametrize("prefix", ["req:", "comment", "example_of", "sign:", "consult:"])
def test_workbook_refuses_duplicate_metadata_rows(tmp_path, prefix):
    cat = CLASSIFICATION.apply(catalogue.load())
    data = fixture_data()
    built = workbook.build(cat, data["lists"])
    sheet = built[workbook.SIGN_OFF if prefix in {"sign:", "consult:"} else workbook.START]
    key = next(cell.value for cell in sheet["G"] if isinstance(cell.value, str) and cell.value.startswith(prefix))
    sheet.cell(row=sheet.max_row + 1, column=workbook.KEY_COLUMN, value=key)
    path = tmp_path / "duplicate-metadata.xlsx"
    workbook.save(built, path)
    with pytest.raises(AnswersError, match="repeats answer row key"):
        workbook.read(path, cat, data["lists"])


@pytest.mark.parametrize(("key", "position", "message"), [
    ("sign:unknown", None, "invalid metadata row key"), ("", 1, "invalid answer row key"),
])
def test_workbook_refuses_malformed_metadata_or_answer_keys(tmp_path, key, position, message):
    cat = CLASSIFICATION.apply(catalogue.load())
    data = fixture_data()
    built = workbook.build(cat, data["lists"])
    sheet = built[workbook.START]
    row_key = f"{key}#{position}" if position is not None else key
    sheet.cell(row=sheet.max_row + 1, column=workbook.KEY_COLUMN, value=row_key)
    path = tmp_path / "malformed-keys.xlsx"
    workbook.save(built, path)
    with pytest.raises(AnswersError, match=message):
        workbook.read(path, cat, data["lists"])


def test_workbook_reports_a_populated_detail_key_without_a_detail_question(tmp_path):
    cat = CLASSIFICATION.apply(catalogue.load())
    data = fixture_data()
    built = workbook.build(cat, data["lists"])
    sheet = built[workbook.sheet_title(cat.section("2"))]
    row = sheet.max_row + 1
    sheet.cell(row=row, column=workbook.KEY_COLUMN, value="2.1.detail")
    sheet.cell(row=row, column=workbook.ANSWER_COLUMN, value="Unexpected detail")
    path = tmp_path / "detail-without-question.xlsx"
    workbook.save(built, path)
    intake = workbook.read(path, cat, data["lists"])
    assert intake.unknown_keys == ["2.1.detail"]
    assert "2.1.detail" not in intake.answers


@pytest.mark.parametrize("form", workbook.OTHER_FORMS)
def test_workbook_refuses_a_small_form_without_answer_row_keys(tmp_path, form):
    cat = CLASSIFICATION.apply(catalogue.load())
    data = fixture_data()
    built = workbook.build(cat, data["lists"])
    sheet = built[workbook.FORMS[form]]
    sheet.delete_cols(workbook.KEY_COLUMN)
    path = tmp_path / "missing-keys.xlsx"
    workbook.save(built, path)
    with pytest.raises(AnswersError, match="holds no answer rows"):
        workbook.read(path, cat, data["lists"], form=form)


def test_checker_and_workbook_refuse_multiple_answers_for_one_data_product():
    cat = CLASSIFICATION.apply(catalogue.load())
    data = fixture_data()
    products = ["urn:sample:a", "urn:sample:b"]
    data["lists"]["data-products"] = [{"id": i, "label": i} for i in products]
    intake = Intake(form="kpi-intake", answers={"6.6": products})
    report = check.check(cat, data, intake)
    assert "6.6 takes one answer and has 2." in report.blocking
    with pytest.raises(AnswersError, match="6.6 takes one answer and has 2"):
        workbook.build(cat, data["lists"], intake=intake)


def test_workbook_preflights_the_worksheet_row_limit(monkeypatch):
    cat = CLASSIFICATION.apply(catalogue.load())
    data = fixture_data()
    monkeypatch.setattr(workbook, "MAX_EXCEL_ROWS", 200)
    intake = Intake(form="kpi-intake", answers={CLASSIFICATION.MEASURE_ROLES: [""] * 299 + [ANALYSIS]})
    with pytest.raises(AnswersError, match="within Excel's worksheet row limit"):
        workbook.build(cat, data["lists"], intake=intake)


def test_checker_preserves_a_single_choice_after_a_blank_slot():
    cat = CLASSIFICATION.apply(catalogue.load())
    data = fixture_data()
    intake = Intake(form="kpi-intake", answers={"6.6": ["", "urn:sample:unavailable"]})
    report = check.check(cat, data, intake)
    assert any(line.startswith('6.6: "urn:sample:unavailable"') for line in report.blocking)


@pytest.mark.parametrize("given", ["old.view.name", ["one.view.name", "two.view.name"]])
def test_checker_flags_detail_on_a_skipped_question(given):
    cat = CLASSIFICATION.apply(catalogue.load())
    intake = Intake(form="kpi-intake", answers={"7.2.detail": given})
    report = check.check(cat, fixture_data(), intake)
    assert any(line.startswith("7.2.detail has an answer") for line in report.blocking)


def test_large_picklist_fails_before_openpyxl_receives_invalid_coordinates(monkeypatch):
    cat = CLASSIFICATION.apply(catalogue.load())
    choices = rules.options
    monkeypatch.setattr(workbook, "MAX_EXCEL_ROWS", 200)
    monkeypatch.setattr(rules, "options", lambda cat, lists, question, *args, **kwargs:
                        [{"id": str(n), "label": str(n)} for n in range(200)]
                        if question["id"] == "6.6" else choices(cat, lists, question, *args, **kwargs))
    with pytest.raises(AnswersError, match="6.6 has too many options"):
        workbook.build(cat, fixture_data()["lists"])


def test_small_form_reserves_the_signature_rows(monkeypatch):
    cat = CLASSIFICATION.apply(catalogue.load())
    data = fixture_data()
    form = "new-module"
    question = next(q for q in cat.questions_of(form) if q["type"] == "list")
    intake = Intake(form=form, answers={question["id"]: ["detail"] * 220})
    built = workbook.build(cat, data["lists"], others={form: intake})
    max_row = built[workbook.FORMS[form]].max_row
    monkeypatch.setattr(workbook, "MAX_EXCEL_ROWS", max_row - 1)
    with pytest.raises(AnswersError, match="cannot hold these answers within Excel's worksheet row limit"):
        workbook.build(cat, data["lists"], others={form: intake})
