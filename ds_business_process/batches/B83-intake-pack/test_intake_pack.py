"""Check the offline forms against the release's intake inputs."""

from datetime import date
import json
import os
from pathlib import Path
import re
import subprocess
import sys

import pytest

from ds_business_process.intake import answers, catalogue, classification, guide, render_pack, request_validation
from ds_business_process.intake.__main__ import main as intake_main
from openpyxl import load_workbook


@pytest.mark.parametrize("name", ["render_pack", "check_answers", "build_picklists"])
def test_intake_entry_point_imports_by_path_from_elsewhere(tmp_path, name):
    script = (
        "import importlib.util, sys; "
        "spec = importlib.util.spec_from_file_location('outside.standalone_intake', sys.argv[1]); "
        "module = importlib.util.module_from_spec(spec); "
        "spec.loader.exec_module(module); "
        "assert callable(module.main)"
    )
    run = subprocess.run(
        [sys.executable, "-I", "-c", script, str(render_pack.HERE / f"{name}.py")],
        cwd=tmp_path, env={k: v for k, v in os.environ.items() if k != "PYTHONPATH"},
        capture_output=True, text=True, check=False,
    )
    assert run.returncode == 0, run.stderr


def test_intake_picklist_errors_use_utf8_in_a_legacy_console(tmp_path):
    missing = tmp_path / "Données-資料.json"
    source = tmp_path / "source"
    source.mkdir()
    run = subprocess.run(
        [sys.executable, str(render_pack.HERE / "build_picklists.py"), "--source", str(source),
         "--index", str(missing), "--out", str(tmp_path / "lists.json")],
        env=dict(os.environ, PYTHONIOENCODING="cp1252"), capture_output=True, check=False,
    )
    assert run.returncode == 1
    assert str(missing) in run.stderr.decode("utf-8")
    assert b"Traceback" not in run.stderr


def test_request_text_accepts_punctuation_and_paragraphs():
    assert request_validation.text_problem("Yield’s basis is mass \\ mass.\nRecheck the source.") is None
    assert request_validation.text_problem("Bad\x00value") == "remove the control character"


@pytest.mark.parametrize("command", ["build", "check"])
def test_group_uses_the_subcommand_name_in_help_and_parse_errors(capsys, command):
    with pytest.raises(SystemExit) as help_exit:
        intake_main([command, "--help"])
    assert help_exit.value.code == 0
    usage = f"usage: python -m ds_business_process.intake {command}"
    assert usage in capsys.readouterr().out
    with pytest.raises(SystemExit) as failure:
        intake_main([command])
    assert failure.value.code == 2
    assert usage in capsys.readouterr().err


@pytest.mark.parametrize(("file", "form", "name"), [
    ("filled.xlsx", None, "filled.kpi-intake.workbook.check.txt"),
    ("filled.process-map-request.xlsx", "process-map-request", "filled.process-map-request.workbook.check.txt"),
])
def test_workbook_report_names(file, form, name):
    from ds_business_process.intake import check_answers

    assert check_answers.report_path(Path(file), form).name == name


def test_offline_form_and_workbook_share_the_release_choices(tmp_path, monkeypatch):
    cat = classification.apply(catalogue.load(render_pack.HERE))
    source = tmp_path / "bundle"
    source.mkdir()
    index = source / "index.json"
    index.write_text("{}", encoding="utf-8")
    built = {
        "release": cat.release, "commit": "a" * 40, "versions": {"core": "1.0.0"},
        "lists": {name: [] for name in cat.ontology_lists},
    }
    built["lists"]["measure-natures"] = [{"id": classification.MARKET, "label": "Market"}]
    monkeypatch.setattr(render_pack.build_picklists, "build", lambda *args, **kwargs: built)
    output = source / "intake"
    render_pack.render(source, index, output)
    assert {p.relative_to(output).as_posix() for p in output.rglob("*") if p.is_file()} == render_pack.FILES
    for name in render_pack.EXAMPLES:
        assert answers.read_json(output / name).catalogue_version == cat.version
    for name in set(render_pack.TRAINING_FILES) - {"examples/updates/README.md"}:
        assert (output / name).read_bytes() == (render_pack.HERE / name).read_bytes()
    saved = json.loads((output / "pick-lists.json").read_bytes())
    assert saved["lists"]["measure-natures"] == built["lists"]["measure-natures"]
    html = (output / render_pack.HTML).read_text()
    assert '"catalogue_version":"dsbp-1.0"' in html
    assert classification.MARKET in html
    assert "w3id.org/mpc/ontology" not in html
    assert 'name="generator" content="ds_business_process/intake/render_pack.py"' in html
    assert "with HOW-TO-UPDATE.md" not in html
    assert "Use this form to request a vocabulary, a reference table or a new model." in html
    assert "Daily price file, documented in the deployment's file-feed register." in html
    assert "before authoring the change" in html
    respondent = (output / guide.EXPLAINER).read_text()
    architect = (output / guide.ARCHITECT).read_text()
    for obsolete in ("KGCL", "facts.csv", "an AI drafts", "`mkt:", "`vs:", "`dp:", "`orgx:", "`tg:"):
        assert obsolete not in architect
    assert "(README.md#change-the-form)" in architect
    assert "(README.md#build-a-pack-for-a-deployment)" in architect
    assert cat.explainer["block"][2]["p"] in respondent and cat.explainer["block"][2]["p"] in html
    assert "reporting cadence" in architect.lower() and "dsbp:grain" in architect
    assert "python -m kpi_store.intake build" not in architect
    assert "The first answer in this table" not in architect
    book = load_workbook(output / render_pack.XLSX)
    try:
        assert len(book.sheetnames) >= len(catalogue.FORMS) + 2
        assert book["Start"]["A7"].value == "The Architect runs the check in ds_business_process/intake/README.md."
        values = {cell.value for sheet in book.worksheets for row in sheet.iter_rows() for cell in row}
        assert "Market" in values
        assert "Daily price file, documented in the deployment's file-feed register." in values
    finally:
        book.close()
    record = answers.from_dict({"format": 1, "form": "kpi-intake", "catalogue_version": cat.version,
                               "answers": {"4.1": "yes", classification.MEASURE_NATURE: classification.MARKET}})
    assert record.answers[classification.MEASURE_NATURE] == classification.MARKET
    render_pack.render(source, index, output, verify=True)
    model = "examples/onboarding/specialist/draft/model.ttl"
    for name in (render_pack.HTML, guide.ARCHITECT, guide.EXPLAINER, *render_pack.EXAMPLES, model):
        artifact = output / name
        original = artifact.read_bytes()
        artifact.write_text("stale", encoding="utf-8")
        with pytest.raises(ValueError, match=f"intake pack is stale: {name}"):
            render_pack.render(source, index, output, verify=True)
        artifact.write_bytes(original)
    extra_directory = (output / model).parent / "extra"
    extra_directory.mkdir()
    with pytest.raises(ValueError, match="intake pack inventory differs"):
        render_pack.render(source, index, output, verify=True)


@pytest.mark.parametrize("format", ["json", "xlsx"])
@pytest.mark.parametrize("custom_settings", [False, True])
@pytest.mark.parametrize("preview", [False, True])
def test_check_command_checks_the_same_workflow_in_both_formats(tmp_path, monkeypatch, capsys, format, custom_settings,
                                                               preview):
    from ds_business_process.intake import check_answers
    from ds_business_process.intake import picklist_settings, workbook

    cat = classification.apply(catalogue.load(render_pack.HERE))
    example = render_pack.HERE / "examples" / "sample-blend-planning.process-map-request.json"
    intake = answers.read_json(example)
    parent, = intake.answers["P2"]
    built = {
        "release": cat.release,
        "commit": "a" * 40,
        "packageIndexSha256": "b" * 64,
        **({"preview": True} if preview else {}),
        "versions": {"core": "1.0.0"},
        "lists": {name: [] for name in cat.ontology_lists},
    }
    built["lists"]["processes"] = [{"id": parent, "label": "Blend and certify finished fuels", "level": 2}]
    monkeypatch.setattr(render_pack.build_picklists, "build", lambda *args, **kwargs: built)
    pack = tmp_path / "intake"
    source = tmp_path / "bundle"
    source.mkdir()
    index = source / "index.json"
    options = []
    settings = None
    if custom_settings:
        settings = tmp_path / "deployment-settings.toml"
        original = (render_pack.HERE / "settings.toml").read_text(encoding="utf-8")
        settings.write_text(original.replace('title = "Architect"', 'title = "Ontology reviewer"')
                            .replace('short = "Architect"', 'short = "Ontology reviewer"'), encoding="utf-8")
        options = ["--settings", str(settings)]
        cat = classification.apply(catalogue.load(render_pack.HERE, settings_content=settings.read_bytes()))
    if preview:
        options.append("--preview")
    build = ["build", "--source", str(source), "--index", str(index), "--out", str(pack), *options]
    intake_main(build)
    intake_main([*build, "--verify"])
    assert capsys.readouterr().out.count("Intake pack checked against") == 2
    filled = tmp_path / f"filled.{format}"
    args = [str(filled), "--source", str(source), "--index", str(index), "--pack", str(pack),
            "--form", intake.form]

    def save():
        if format == "json":
            filled.write_text(answers.dumps(intake), encoding="utf-8")
        else:
            book = workbook.build(cat, built["lists"], {}, others={intake.form: intake})
            sheet = book[catalogue.FORMS[intake.form]]
            if "architect" in intake.sign_offs:
                architect_date, = [row[workbook.SECOND_COLUMN - 1] for row in sheet.iter_rows(max_col=workbook.KEY_COLUMN)
                                   if row[workbook.KEY_COLUMN - 1].value == "sign:architect"]
                architect_date.value = date.fromisoformat(intake.sign_offs["architect"]["date"])
                assert architect_date.is_date
            workbook.save(book, filled)

    save()
    assert intake_main(["check", *args, *options, "--report"]) == 0
    output = capsys.readouterr().out
    assert "the intake is complete and signed" in output
    report_name = "filled.check.txt" if format == "json" else "filled.process-map-request.workbook.check.txt"
    report = tmp_path / report_name
    assert "the intake is complete and signed" in report.read_text(encoding="utf-8")
    assert f"Saved the report as {report_name}." in output

    receipt = tmp_path / "checked-request.json"
    assert intake_main(["check", *args, *options, "--checked-request", str(receipt)]) == 0
    saved = receipt.read_bytes()
    recorded = json.loads(saved)
    assert recorded["request"]["form"] == intake.form
    assert recorded["request"]["answers"]["P2"] == intake.answers["P2"]
    assert recorded["selection"]["packageIndexSha256"] == "b" * 64
    assert recorded["selection"]["commit"] == "a" * 40
    assert recorded["selection"]["preview"] is preview
    assert recorded["request"]["sign_offs"]["architect"]["date"] == intake.sign_offs["architect"]["date"]
    assert "Saved the checked request" in capsys.readouterr().out
    assert intake_main(["check", *args, *options, "--verify-request", str(receipt)]) == 0
    assert "Verified the checked request" in capsys.readouterr().out

    with pytest.raises(SystemExit) as duplicate:
        intake_main(["check", *args, *options, "--checked-request", str(receipt)])
    assert duplicate.value.code == 2 and receipt.read_bytes() == saved
    assert "already exists" in capsys.readouterr().err

    intake.sign_offs["architect"]["name"] = "Another reviewer"
    save()
    with pytest.raises(SystemExit) as changed:
        intake_main(["check", *args, *options, "--verify-request", str(receipt)])
    assert changed.value.code == 2
    assert "differs from the saved request" in capsys.readouterr().err
    assert receipt.read_bytes() == saved

    intake.sign_offs["architect"]["name"] = recorded["request"]["sign_offs"]["architect"]["name"]
    save()
    built["packageIndexSha256"] = "c" * 64
    alternate_pack = tmp_path / "alternate"
    intake_main([*build[:5], "--out", str(alternate_pack), *options])
    revised_args = [str(alternate_pack) if value == str(pack) else value for value in args]
    with pytest.raises(SystemExit) as revised:
        intake_main(["check", *revised_args, *options, "--verify-request", str(receipt)])
    assert revised.value.code == 2
    assert "differs from the saved request" in capsys.readouterr().err
    built["packageIndexSha256"] = "b" * 64

    for protected in (source, pack):
        protected_input = protected / filled.name
        protected_input.write_bytes(filled.read_bytes())
        with pytest.raises(SystemExit) as refused:
            intake_main(["check", str(protected_input), *args[1:], *options, "--report"])
        assert refused.value.code == 2
        assert "protected input" in capsys.readouterr().err
        assert not (protected / report_name).exists()

    if custom_settings:
        assert (pack / "settings.toml").read_bytes() == settings.read_bytes()
        assert "Ontology reviewer" in (pack / render_pack.HTML).read_text(encoding="utf-8")
        with pytest.raises(SystemExit) as omitted:
            check_answers.main(args)
        assert omitted.value.code == 2
        assert "settings.toml differs" in capsys.readouterr().err
        with pytest.raises(SystemExit) as bundled:
            check_answers.main(args + ["--settings", str(pack / "settings.toml")])
        assert bundled.value.code == 2
        assert "outside the pack" in capsys.readouterr().err
        with pytest.raises(ValueError, match="outside the pack"):
            render_pack.render(source, index, pack, verify=True, settings=pack / "settings.toml")
        with pytest.raises(ValueError, match="protected input"):
            render_pack.render(source, index, source / "intake", settings=settings)
        unsafe = source / "settings.toml"
        unsafe.write_bytes(settings.read_bytes())
        with pytest.raises(ValueError, match="outside the pack"):
            render_pack.render(source, index, pack, verify=True, settings=unsafe)
        original = settings.read_bytes()
        settings.write_bytes(original + b"\n# changed since the build\n")
        with pytest.raises(SystemExit) as changed:
            check_answers.main(args + options)
        assert changed.value.code == 2
        assert "settings.toml differs" in capsys.readouterr().err
        settings.write_bytes(original)

    intake.sign_offs.pop("architect")
    save()
    assert intake_main(["check", *args, *options, "--report"]) == 1
    missing = f"{cat.roles['architect']['short']} has not signed"
    assert missing in capsys.readouterr().out
    assert missing in report.read_text(encoding="utf-8")

    unsigned = tmp_path / "unsigned.json"
    assert intake_main(["check", *args, *options, "--checked-request", str(unsigned)]) == 1
    assert not unsigned.exists()
    assert intake_main(["check", *args, *options, "--verify-request", str(receipt)]) == 1
    assert "could not be verified" in capsys.readouterr().out
    assert receipt.read_bytes() == saved

    (pack / picklist_settings.FILE).write_text("{}", encoding="utf-8")
    with pytest.raises(SystemExit) as stale:
        check_answers.main(args + options)
    assert stale.value.code == 2
    assert "pick lists differ" in capsys.readouterr().err


def test_saved_report_cannot_write_into_the_reference_or_follow_a_link(tmp_path):
    from types import SimpleNamespace

    from ds_business_process.intake import check_answers

    source = tmp_path / "reference"
    source.mkdir()
    pack = tmp_path / "intake"
    pack.mkdir()
    args = SimpleNamespace(file=source / "answer.json", source=source, index=source / "index.json",
                           pack=pack, form=None, settings=None, deployment=None)
    with pytest.raises(ValueError, match="protected input"):
        check_answers.save_report(args, "review")
    assert not (source / "answer.check.txt").exists()

    args.file = tmp_path / "answer.json"
    target = tmp_path / "retained.txt"
    target.write_text("untouched", encoding="utf-8")
    try:
        (tmp_path / "answer.check.txt").symlink_to(target)
    except OSError:
        pytest.skip("Creating symlinks is unavailable on this test host.")
    with pytest.raises(ValueError, match="protected input"):
        check_answers.save_report(args, "review")
    assert target.read_text(encoding="utf-8") == "untouched"


@pytest.mark.parametrize("protected_field", ["index", "settings", "deployment", "directory"])
def test_report_does_not_replace_an_input_or_directory(tmp_path, protected_field):
    from types import SimpleNamespace

    from ds_business_process.intake import check_answers

    source = tmp_path / "reference"
    pack = tmp_path / "intake"
    source.mkdir()
    pack.mkdir()
    report = tmp_path / "answer.check.txt"
    args = SimpleNamespace(file=tmp_path / "answer.json", source=source, pack=pack,
                           form=None, index=source / "index.json", settings=None, deployment=None)
    if protected_field == "directory":
        report.mkdir()
        with pytest.raises(ValueError, match="regular report file"):
            check_answers.save_report(args, "review")
        assert report.is_dir()
    else:
        report.write_text("retained input", encoding="utf-8")
        setattr(args, protected_field, report)
        with pytest.raises(ValueError, match="protected input"):
            check_answers.save_report(args, "review")
        assert report.read_text(encoding="utf-8") == "retained input"


def test_retired_answers_and_malformed_deployment_names_receive_findings():
    from ds_business_process.intake import checker

    cat = classification.apply(catalogue.load(render_pack.HERE))
    data = {"lists": {name: [] for name in cat.ontology_lists}}
    request = answers.Intake(form="reference-item", answers={"R2": "table", "R1": "operations.fuels.blend"})
    report = checker.check(cat, data, request)
    assert not any(line.startswith("R1:") for line in report.blocking)
    request.answers.update({"R1": "blend", "4.5": "yes"})
    report = checker.check(cat, data, request)
    assert any(line.startswith("R1:") and "catalog.schema.table" in line for line in report.blocking)
    assert any("4.5 is not an answer field" in line for line in report.blocking)


def test_pack_build_verify_and_check_accept_a_directory_alias(tmp_path, monkeypatch):
    from ds_business_process.intake import check_answers

    real = tmp_path / "real"
    real.mkdir()
    alias = tmp_path / "alias"
    try:
        alias.symlink_to(real, target_is_directory=True)
    except OSError:
        pytest.skip("This workstation does not allow symlinks.")
    cat = classification.apply(catalogue.load(render_pack.HERE))
    artefacts = {"release": cat.release, "versions": {"core": "1.0.0"},
                 "lists": {name: [] for name in cat.ontology_lists}}
    monkeypatch.setattr(render_pack.build_picklists, "build", lambda *args, **kwargs: artefacts)
    index = tmp_path / "index.json"
    pack = alias / "intake"
    render_pack.render(tmp_path, index, pack)
    assert (real / "intake" / render_pack.HTML).is_file()
    render_pack.render(tmp_path, index, pack, verify=True)
    file = tmp_path / "answers.json"
    file.write_text(answers.dumps(answers.Intake(form="process-map-request")), encoding="utf-8")
    assert not check_answers.run(file, tmp_path, index, pack).complete


def test_operator_directory_alias_is_allowed_but_settings_links_are_refused(tmp_path):
    source, pack, operator = (tmp_path / name for name in ("source", "pack", "operator"))
    for path in (source, pack, operator):
        path.mkdir()
    content = (render_pack.HERE / "settings.toml").read_bytes()
    settings = operator / "settings.toml"
    settings.write_bytes(content)
    alias = tmp_path / "operator-alias"
    try:
        alias.symlink_to(operator, target_is_directory=True)
        file_alias = operator / "alias.toml"
        file_alias.symlink_to(settings)
        hardlink = operator / "hardlink.toml"
        (pack / "settings.toml").write_bytes(content)
        os.link(pack / "settings.toml", hardlink)
    except OSError:
        pytest.skip("This workstation does not allow filesystem links.")
    assert render_pack.read_settings(source, pack, alias / "settings.toml") == content
    with pytest.raises(ValueError, match="regular file"):
        render_pack.read_settings(source, pack, file_alias)
    with pytest.raises(ValueError, match="pack copy"):
        render_pack.read_settings(source, pack, hardlink)


def test_checker_reports_invalid_package_turtle_as_input_error(tmp_path, monkeypatch, capsys):
    from hashlib import sha256

    from ds_business_process.intake import check_answers

    path = tmp_path / "core.ttl"
    path.write_text("@prefix broken", encoding="utf-8")
    record = {"path": path.name, "sha256": sha256(path.read_bytes()).hexdigest()}

    def invalid_release(source, index, *, preview=False):
        return render_pack.build_picklists.read_graph(source, record)

    monkeypatch.setattr(render_pack.build_picklists, "build", invalid_release)
    with pytest.raises(SystemExit) as error:
        check_answers.main(["answers.json", "--source", str(tmp_path), "--index", "index.json", "--pack", str(tmp_path)])
    assert error.value.code == 2
    assert "Invalid Turtle in core.ttl" in capsys.readouterr().err


def test_measure_examples_use_selected_package_records_and_keep_roles_in_order():
    from ds_business_process.intake import measure_examples

    cat = classification.apply(catalogue.load(render_pack.HERE))
    measures = [
        {
            "notation": "DSBP-M-000032", "preferred_name": "Package crack spread",
            "definition": "Definition from the selected package",
            "nature": classification.MARKET,
            "roles": ["https://w3id.org/ds-bp/ontology/measure-role/benchmark",
                      "https://w3id.org/ds-bp/ontology/measure-role/analysis"],
            "process": "https://w3id.org/ds-bp/ontology/process/DSBP-P-000151",
            "informs": ["https://w3id.org/ds-bp/ontology/process/DSBP-P-000262",
                        "https://w3id.org/ds-bp/ontology/process/DSBP-P-000369"],
        },
        {
            "notation": "DSBP-M-000010", "preferred_name": "Package refining margin",
            "definition": "Definition from the selected package",
            "nature": "https://w3id.org/ds-bp/ontology/measure-nature/financial",
            "roles": [classification.TYPICAL_KPI],
            "process": "https://w3id.org/ds-bp/ontology/process/DSBP-P-000684",
            "informs": ["https://w3id.org/ds-bp/ontology/process/DSBP-P-000687"],
        },
    ]
    selection = {"versions": {"kpi": "1.0.0"}, "lists": {"measures": measures}}
    spec = (render_pack.HERE / measure_examples.SPEC).read_bytes()
    result = measure_examples.build(spec, cat, selection)
    crack = result["crack-spreads-pricing"]
    assert crack.kpi_name == measures[0]["preferred_name"]
    assert crack.answers["2.2"] == measures[0]["definition"]
    assert crack.answers[classification.ROLE_REASONS][0].startswith("Published series")
    assert crack.answers["6.2"] == measures[0]["informs"][1:]
    margin = result["rm-margin-per-barrel"]
    assert margin.answers[classification.MEASURED_PROCESS] == measures[1]["process"]
    assert margin.answers["1.2"] == measures[1]["informs"][0]
    selection["lists"]["roles"] = [{"id": crack.answers["6.1"][0], "hidden": True}]
    selection["lists"]["measure-roles"] = [{"id": measures[0]["roles"][0], "hidden": True}]
    visible_crack = measure_examples.build(spec, cat, selection)["crack-spreads-pricing"]
    assert "6.1" not in visible_crack.answers
    assert visible_crack.answers[classification.MEASURE_ROLES] == measures[0]["roles"][1:]
    assert visible_crack.answers[classification.ROLE_REASONS][0].startswith("Planners compare")
    measure_key = b'file = "crack-spreads-pricing"'
    with pytest.raises(ValueError, match="needs file, measure, answers and role_reasons"):
        measure_examples.build(spec.replace(measure_key, b''), cat, selection)
    with pytest.raises(ValueError, match="unknown KPI field 99.9"):
        measure_examples.build(spec.replace(b'[example.answers]', b'[example.answers]\n"99.9" = "typo"', 1), cat, selection)
    with pytest.raises(ValueError, match="needs reasons for these measure roles: benchmark"):
        measure_examples.build(spec.replace(b'benchmark = ', b'misspelled = ', 1), cat, selection)
    local = (render_pack.HERE / "settings.toml").read_bytes()
    local = local.replace(b'id = "market-price"', b'id = "market-intelligence"')
    local_cat = classification.apply(catalogue.load(render_pack.HERE, settings_content=local))
    local_examples = measure_examples.build(spec, local_cat, selection, allow_inapplicable=True)
    assert set(local_examples) == {"rm-margin-per-barrel"}
    local = local.replace(b'id = "anyone"', b'id = "employees"')
    local_cat = classification.apply(catalogue.load(render_pack.HERE, settings_content=local))
    assert measure_examples.build(spec, local_cat, selection, allow_inapplicable=True) == {}
    measures[1]["informs"] = []
    with pytest.raises(ValueError, match="does not inform the configured example process"):
        measure_examples.build(spec, cat, selection)


@pytest.mark.parametrize(("old", "new", "message"), [
    ('id = "architect"', 'missing_id = "architect"', "needs role entries"),
    ('id = "architect"', 'id = "business-analyst"', "repeats a role ID"),
    ('id = "customer"', 'missing_id = "customer"', "nonempty IDs and labels"),
    ('id = "replica"', 'id = "copied-data"', "absent from 'platform-layers'"),
])
def test_checker_rejects_malformed_operator_settings(tmp_path, capsys, old, new, message):
    from ds_business_process.intake import check_answers

    source = tmp_path / "bundle"
    source.mkdir()
    settings = tmp_path / "operator-settings.toml"
    defaults = (render_pack.HERE / "settings.toml").read_text(encoding="utf-8")
    assert defaults.count(old) == 1
    settings.write_text(defaults.replace(old, new), encoding="utf-8")
    with pytest.raises(SystemExit) as error:
        check_answers.main(["answer.json", "--source", str(source), "--index", str(source / "index.json"),
                            "--pack", str(tmp_path / "pack"), "--settings", str(settings)])
    assert error.value.code == 2
    assert message in capsys.readouterr().err


def test_new_module_checker_rejects_circular_broader_terms():
    from ds_business_process.intake import checker

    cat = classification.apply(catalogue.load(render_pack.HERE))
    data = {"lists": {name: [] for name in cat.ontology_lists}}
    example = render_pack.HERE / "examples/sample-equipment-terms.new-module.json"
    request = answers.read_json(example)
    assert checker.check(cat, data, request).complete

    request.answers["N7"][0] = "Pump"
    report = checker.check(cat, data, request)
    assert not report.complete
    assert report.blocking == [
        'N7: the chain of broader terms of "Rotating equipment" comes back to "Rotating equipment". '
        'Give the chain a term at the top'
    ]
    del request.answers["N1"]
    report = checker.check(cat, data, request)
    assert "N1" in report.text()
    assert "must start with a letter" not in report.text()
    assert any(line.startswith("N7:") for line in report.blocking)

    request.answers["N1"] = "dsbp"
    report = checker.check(cat, data, request)
    assert any("prefix the ontology keeps for itself" in line for line in report.blocking)


@pytest.mark.parametrize("given", [" no ", ["", " not-sure "]])
def test_term_change_signoff_uses_the_normalized_answer(given):
    cat = classification.apply(catalogue.load(render_pack.HERE))
    signer = next(s for s in cat.signers("term-change") if s["id"] == "ontology-owner")
    assert cat.is_needed(signer, "term-change", {"T8": given})


@pytest.mark.parametrize(("added", "removed", "message"), [
    (["informed"], [], "already informs"),
    (["measured"], [], "cannot also be an informed process"),
    (["anchor"], [], "is a structural anchor"),
    ([], ["available"], "does not inform"),
    (["available"], ["informed"], None),
])
def test_term_change_checks_existing_process_links(added, removed, message):
    from ds_business_process.intake import checker

    cat = classification.apply(catalogue.load(render_pack.HERE))
    lists = {name: [] for name in cat.ontology_lists}
    lists["processes"] = [
        {"id": name, "label": name.capitalize(), "level": 2, "structural_anchor": name == "anchor"}
        for name in ("measured", "informed", "available", "anchor")
    ]
    lists["measures"] = [{"id": "measure", "label": "Measure", "process": "measured", "informs": ["informed"]}]
    intake = answers.Intake(form="term-change",
                            answers={"T1": "measure", "T6": added, "T7": removed, "T8": "no" if removed else "yes"},
                            sign_offs={role: {"name": "Example reviewer", "date": "2026-12-07"}
                                       for role in ("data-owner", "architect", "ontology-owner")})
    report = checker.check(cat, {"lists": lists}, intake)
    if message:
        assert any(message in line for line in report.blocking), report.blocking
    else:
        assert report.complete, report.blocking


def test_boolean_format_is_rejected_as_in_the_browser():
    errors = answers.structure_problems({"format": True, "form": "kpi-intake", "answers": {}})
    assert errors == ["`format` must be 1"]


def test_signed_vocabulary_plan_matches_the_checked_input(tmp_path, monkeypatch, capsys):
    from hashlib import sha256

    from ds_business_process.intake import picklist_settings

    cat = classification.apply(catalogue.load(render_pack.HERE))
    built = {
        "release": cat.release, "commit": "a" * 40, "packageIndexSha256": "b" * 64,
        "preview": True, "versions": {"core": "1.0.0"}, "lists": {name: [] for name in cat.ontology_lists},
    }
    built["lists"]["modules"] = [{"id": "core", "label": "Core"}]
    monkeypatch.setattr(render_pack.build_picklists, "build", lambda *args, **kwargs: built)
    pack, source = tmp_path / "intake", tmp_path / "bundle"
    pack.mkdir()
    source.mkdir()
    for filename in ("catalogue.toml", "settings.toml"):
        (pack / filename).write_bytes((render_pack.HERE / filename).read_bytes())
    (pack / picklist_settings.FILE).write_bytes(picklist_settings.dumps(built).encode("utf-8"))
    answer = tmp_path / "form.json"
    example = render_pack.HERE / "examples" / "sample-equipment-terms.new-module.json"
    answer.write_bytes(example.read_bytes())
    plan, approval = tmp_path / "plan.json", tmp_path / "approval.json"
    args = ["check", str(answer), "--source", str(source), "--pack", str(pack),
            "--index", str(source / "index.json"), "--preview"]
    assert intake_main([*args, "--propose-new-vocabulary", str(plan)]) == 0
    proposal_bytes = plan.read_bytes()
    record = json.loads(proposal_bytes)
    proposal = record["proposal"]
    assert record["selection"]["packageIndexSha256"] == "b" * 64
    assert proposal["module"] == "sample-equipment-terms"
    assert proposal["moduleVersion"] == "1.0.0"
    assert proposal["route"] == "major"
    assert proposal["bundleChange"] == "minor"
    assert proposal["terms"][0]["broader"] is None
    assert proposal["terms"][1]["broader"] == "rotating-equipment"
    assert proposal["terms"][4]["aliases"] == ["exchanger", "HX"]
    signatures = {role: {"name": "Synthetic signer", "date": "2026-12-07", "words": "Approved for this test."}
                  for role in ("architect", "data-owner", "ontology-owner")}
    valid = {
        "format": 2, "outcome": "approved", "scope": "rehearsal", "decision": "TRAINING-1",
        "proposalSha256": sha256(proposal_bytes).hexdigest(), "signatures": signatures,
    }
    approval.write_text(json.dumps(valid), encoding="utf-8")
    verify = [*args, "--verify-new-vocabulary", str(plan), "--approval", str(approval)]
    assert intake_main(verify) == 0
    assert "Approval record TRAINING-1 matches" in capsys.readouterr().out

    for changes, reason in (
        ({"signatures": {k: v for k, v in signatures.items() if k != "ontology-owner"}}, "sign-off roles"),
        ({"proposalSha256": "0" * 64}, "different vocabulary plan"),
        ({"scope": "reference"}, "requires an approval record with rehearsal scope"),
    ):
        approval.write_text(json.dumps({**valid, **changes}), encoding="utf-8")
        with pytest.raises(SystemExit) as invalid:
            intake_main(verify)
        assert invalid.value.code == 2
        assert reason in capsys.readouterr().err
    approval.write_text(json.dumps(valid), encoding="utf-8")

    for option, detail in (("--deployment", "deployment.ttl"), ("--stage-source-patch", "patch.diff")):
        with pytest.raises(SystemExit) as unsupported:
            intake_main([*verify, option, str(tmp_path / detail)])
        assert unsupported.value.code == 2
        assert f"{option} is unavailable" in capsys.readouterr().err

    built["packageIndexSha256"] = "c" * 64
    (pack / picklist_settings.FILE).write_bytes(picklist_settings.dumps(built).encode("utf-8"))
    with pytest.raises(SystemExit) as wrong_index:
        intake_main(verify)
    assert wrong_index.value.code == 2
    assert "differs from the saved vocabulary proposal" in capsys.readouterr().err
    built["packageIndexSha256"] = "b" * 64
    (pack / picklist_settings.FILE).write_bytes(picklist_settings.dumps(built).encode("utf-8"))

    unsigned = json.loads(answer.read_bytes())
    del unsigned["sign_offs"]["ontology-owner"]
    answer.write_text(json.dumps(unsigned), encoding="utf-8")
    assert intake_main(verify) == 1
    assert "could not be verified because the form is incomplete" in capsys.readouterr().out
    answer.write_bytes(example.read_bytes())

    changed = json.loads(answer.read_bytes())
    changed["answers"]["N7"][1] = "Static equipment"
    answer.write_text(json.dumps(changed), encoding="utf-8")
    with pytest.raises(SystemExit) as mismatch:
        intake_main(verify)
    assert mismatch.value.code == 2
    assert "differs from the saved vocabulary proposal" in capsys.readouterr().err
    assert plan.read_bytes() == proposal_bytes

    # Build with a selected synthetic bibliography record and approving the exact evidence.
    from zipfile import ZipFile
    from rdflib import Graph, Literal, URIRef
    from rdflib.namespace import DCTERMS, RDF
    from ds_business_process.intake.build_picklists import DS

    answer.write_bytes(example.read_bytes())
    citation = URIRef("https://example.org/synthetic-vocabulary")
    graph = Graph()
    for predicate, value in (
        (RDF.type, DCTERMS.BibliographicResource),
        (DCTERMS.title, Literal("Synthetic glossary")),
        (DCTERMS.publisher, Literal("Synthetic publisher")),
        (DCTERMS.hasVersion, Literal("Rehearsal 1")),
        (DS.accessDate, Literal("2026-12-07")),
    ):
        graph.add((citation, predicate, value))
    bibliography = source / "core.ttl"
    graph.serialize(bibliography, format="turtle")
    built["inputs"] = [{"module": "core", "path": bibliography.name, "sha256": sha256(bibliography.read_bytes()).hexdigest()}]
    (pack / picklist_settings.FILE).write_bytes(picklist_settings.dumps(built).encode("utf-8"))
    evidence = tmp_path / "evidence.json"
    reviewed = {
        "format": 1,
        "definitions": {key: {"source": str(citation), "locator": f"Glossary entry for {key}"}
                        for key in ("@scheme", *(term["key"] for term in proposal["terms"]))},
    }
    evidence.write_text(json.dumps(reviewed), encoding="utf-8")
    evidence_option = ["--vocabulary-evidence", str(evidence)]
    authored = tmp_path / "authored.json"
    assert intake_main([*args, "--propose-new-vocabulary", str(authored), *evidence_option]) == 0
    authored_proposal = authored.read_bytes()
    assert json.loads(authored_proposal)["proposal"]["evidence"]["requires"] == {"core": "1.0.0"}
    valid["proposalSha256"] = sha256(authored_proposal).hexdigest()
    approval.write_text(json.dumps(valid), encoding="utf-8")

    stage = [*args, "--verify-new-vocabulary", str(authored), "--approval", str(approval), *evidence_option]
    archive = tmp_path / "vocabulary.zip"
    assert intake_main([*stage, "--stage-vocabulary-source", str(archive)]) == 0
    with ZipFile(archive) as saved:
        output = Graph().parse(data=saved.read("sample-equipment-terms.ttl"), format="turtle")
        assert len(set(output.subjects(DCTERMS.source, citation))) == 6
        assert "pump,Pump," in saved.read("expected.csv").decode()
        assert saved.read("approval.json") == approval.read_bytes()
        assert json.loads(saved.read("source-selection.json"))["scope"] == "rehearsal"
    repeat = tmp_path / "repeat.zip"
    assert intake_main([*stage, "--stage-vocabulary-source", str(repeat)]) == 0
    assert archive.read_bytes() == repeat.read_bytes()

    reviewed["definitions"]["pump"]["locator"] = "Changed locator"
    evidence.write_text(json.dumps(reviewed), encoding="utf-8")
    refused = tmp_path / "refused.zip"
    with pytest.raises(SystemExit) as changed_evidence:
        intake_main([*stage, "--stage-vocabulary-source", str(refused)])
    assert changed_evidence.value.code == 2
    assert not refused.exists()
    assert "differs from the saved vocabulary proposal" in capsys.readouterr().err


@pytest.mark.parametrize(("fields", "message"), [
    ({"N5": ["Alpha definition", "Orphan row", "Gamma definition"]}, "corresponding term in N4"),
    ({"N4": ["Heat exchanger", "Heat-exchanger"]}, "has the short key heat-exchanger"),
    ({"N4": ["++"]}, "no letter or digit"),
    ({"N7": ["Missing category"]}, "which is not a term of N4"),
])
def test_vocabulary_terms_refuse_invalid_rows(fields, message):
    from ds_business_process.intake.new_vocabulary import vocabulary_terms

    with pytest.raises(ValueError, match=message):
        vocabulary_terms({"N4": ["Alpha", "", "Gamma"], "N5": ["Alpha definition", "", "Gamma definition"], **fields})


@pytest.mark.parametrize("pattern", ["reference-table", "new-modelling"])
def test_vocabulary_build_only_accepts_the_vocabulary_pattern(pattern):
    from ds_business_process.intake import new_vocabulary

    form = answers.Intake(form="new-module", answers={"N3": pattern})
    with pytest.raises(ValueError, match="new-module form with the vocabulary pattern"):
        new_vocabulary.build(None, {}, form)


@pytest.mark.parametrize(("title", "message"), [
    ("Sample equipment terms", "already has a module with key"),
    ("...", "title with letters or digits"),
])
def test_vocabulary_build_refuses_invalid_module_keys(title, message):
    from ds_business_process.intake import new_vocabulary

    example = render_pack.HERE / "examples" / "sample-equipment-terms.new-module.json"
    form = answers.read_json(example)
    selection = {"lists": {"modules": [{"id": "sample-equipment-terms"}]}}
    form.answers["N1"] = title
    with pytest.raises(ValueError, match=message):
        new_vocabulary.build(None, selection, form)


def test_vocabulary_rejects_empty_alias_slots():
    answers = {"N4": ["Overview"], "N5": ["A summary of the subject."], "N6": ["Summary; ; Abstract"]}
    assert "give each other name" in request_validation.vocabulary_problem(answers)
    answers["N6"] = ["Summary; Abstract"]
    assert request_validation.vocabulary_problem(answers) is None
    answers["N6"] = ["  "]
    assert request_validation.vocabulary_problem(answers) is None


def test_vocabulary_archive_refuses_a_different_definition(monkeypatch):
    from io import BytesIO
    from zipfile import ZipFile

    from rdflib import Graph, Literal, URIRef
    from rdflib.namespace import SKOS

    from ds_business_process.intake import vocabulary_source

    citation = {"source": "https://example.org/synthetic-vocabulary"}
    term = {"key": "overview", "name": "Overview", "definition": "A summary\u2028of the subject.",
            "aliases": [], "broader": None}
    proposal = {
        "module": "example-vocabulary", "title": "Example vocabulary",
        "description": "Terms for this test.", "terms": [term],
        "evidence": {"definitions": {"@scheme": citation, "overview": citation}, "requires": {}},
    }
    document = {"selection": {"preview": True}, "proposal": proposal}
    archive = vocabulary_source.source_archive
    content = archive(document, b"example plan", b"example approval", "TRAINING-1")
    with ZipFile(BytesIO(content)) as zipped:
        data = Graph().parse(data=zipped.read("example-vocabulary.ttl"), format="turtle")
    assert Literal("A summary\u2028of the subject.", lang="en") in data.objects(None, SKOS.definition)

    module, scheme, graph = vocabulary_source.model(proposal)
    iri = URIRef(f"{module}/term/{term['key']}")
    graph.set((iri, SKOS.definition, Literal("An unrelated summary.", lang="en")))
    monkeypatch.setattr(vocabulary_source, "model", lambda _: (module, scheme, graph))
    with pytest.raises(ValueError, match="answers differ from the reviewed definitions"):
        archive(document, b"example plan", b"example approval", "TRAINING-1")


def seed_module_guide(checkout, modules):
    from ds_business_process.intake.module_guide import GUIDE

    path = checkout / GUIDE
    path.parent.mkdir(parents=True)
    rows = [f"| `{key}` | What does this module describe? | None |" for key in modules]
    examples = [
        f"<!-- module: {key} -->\n```turtle parse\n<urn:{key}> <urn:describes> <urn:example> .\n```"
        for key in modules
    ]
    path.write_text("\n".join(rows) + "\n\n" + "\n\n".join(examples) + "\n", encoding="utf-8", newline="\n")
    return path


def test_registration_documents_a_numeric_module_and_its_asserted_example(tmp_path):
    from rdflib import Graph, Namespace
    from rdflib.namespace import OWL, RDF

    from ds_business_process.intake.module_guide import DEPENDENCY_ROW, MODULE_BLOCK, register_guide
    from ds_business_process.validation.dsbp_checks import DSBP

    original = seed_module_guide(tmp_path, ("core",)).read_bytes()
    terms = Namespace(f"{DSBP}modules/table-2/item/")
    graph = Graph()
    described = (terms.one, RDF.type, DSBP.TransportMode)
    graph.add(described)
    graph.add((terms.one, RDF.type, OWL.NamedIndividual))
    proposal = {"module": "table-2", "class": str(DSBP.TransportMode)}
    guide = register_guide(original, proposal, "reference-table", graph, {"core"}, {"core": "1.0.0"})
    assert DEPENDENCY_ROW.findall(guide.decode()) == [("core", "None"), ("table-2", "`core`")]
    assert set(Graph().parse(data=MODULE_BLOCK.findall(guide.decode())[-1][1], format="turtle")) == {described}
    assert register_guide(original, proposal, "reference-table", graph, {"core"}, {"core": "1.0.0"}) == guide
    with pytest.raises(ValueError, match="document each selected module once"):
        register_guide(original, proposal, "reference-table", graph, {"core", "party"}, {})
    with pytest.raises(ValueError, match="no asserted statement"):
        register_guide(original, proposal, "reference-table", Graph(), {"core"}, {})


def test_registration_updates_complete_query_scopes_only():
    from ds_business_process.intake.module_registration import register_module, register_questions

    registry = b'MODULES = frozenset({\n    "core", "party",\n})\n'
    extended = register_module(registry, "example-vocabulary", {"core", "party"})
    assert extended == b'MODULES = frozenset({\n    "core", "party",\n    "example-vocabulary",\n})\n'
    with pytest.raises(ValueError, match="differs from the approved selection"):
        register_module(registry, "example-vocabulary", {"core"})

    with pytest.raises(ValueError, match="trailing comma"):
        register_module(registry.replace(b'"party",', b'"party"'), "example-vocabulary", {"core", "party"})

    raw = b'''{
  "whole": {"modules": ["core", "party"], "queries": ["q44-sources"]},
  "local": {"modules": ["core"], "queries": ["local-question"]}
}
'''
    updated = register_questions(raw, "example-vocabulary", ["example-question"], {"core", "party"}, {"party"})
    cases = json.loads(updated)
    assert cases["whole"]["modules"] == ["core", "party", "example-vocabulary"]
    assert cases["local"] == json.loads(raw)["local"]
    assert cases["example-vocabulary"] == {
        "modules": ["example-vocabulary", "party"],
        "queries": ["example-question"],
        "default_graph_shapes": ["example-vocabulary"],
    }


def test_registration_refuses_citations_outside_the_complete_graph():
    from ds_business_process.intake.module_registration import register_questions

    cases = b'{"citations": {"modules": ["core"], "queries": ["q44-sources"]}}'
    with pytest.raises(ValueError, match="citation question must use the complete package selection"):
        register_questions(cases, "new-vocabulary", ["test-question"], {"core", "party"}, {"core"})


def test_registration_preserves_citation_bytes_and_refuses_unrelated_changes(tmp_path, monkeypatch):
    from ds_business_process.intake import module_registration as registration

    reg = tmp_path / registration.REGRESSION
    query = reg / "queries" / "q44-sources.rq"
    answer = reg / "answers" / "q44-sources.csv"
    query.parent.mkdir(parents=True)
    answer.parent.mkdir()
    query.write_text("SELECT ?term WHERE { ?term ?p ?o }", encoding="utf-8")
    original = b'term,source\nsecond,old\n"first",old\n'
    answer.write_bytes(original)
    previous = [("second", "old"), ("first", "old")]
    rows = [*previous, ("new", "source")]
    monkeypatch.setattr(registration, "answer_rows", lambda *_: (["term", "source"], rows))
    _, updated = registration.citation_answers(tmp_path, None, {"new"})
    assert updated == original + b"new,source\n"
    rows.append(("foreign", "source"))
    with pytest.raises(ValueError, match="add only the staged module"):
        registration.citation_answers(tmp_path, None, {"new"})
    rows.pop()
    rows.remove(previous[0])
    with pytest.raises(ValueError, match="retain the existing answers"):
        registration.citation_answers(tmp_path, None, {"new"})


def test_registration_new_file_patch_applies_to_empty_worktree(tmp_path):
    from ds_business_process.intake.module_registration import new_file_patch

    target = Path("ontology/example/manifest.json")
    subprocess.run(["git", "init", "--quiet", str(tmp_path)], check=True)
    patch = new_file_patch(target, b'{"module": "example"}\n')
    subprocess.run(["git", "-c", "core.autocrlf=false", "-C", str(tmp_path), "apply", "--check", "-"], input=patch, check=True)
    subprocess.run(["git", "-c", "core.autocrlf=false", "-C", str(tmp_path), "apply", "-"], input=patch, check=True)
    assert (tmp_path / target).read_bytes() == b'{"module": "example"}\n'
    with pytest.raises(ValueError, match="trailing newline"):
        new_file_patch(target, b'{}')


def test_registration_requires_both_digests_for_reference_decision():
    from ds_business_process.intake.module_registration import core_process_source

    proposal, approval = "a" * 64, "b" * 64
    row = f"| DSBP-DEC-9999 | Example | Proposal SHA-256 `{proposal}` |"
    with pytest.raises(ValueError, match="Record both digests"):
        core_process_source.verify_reference_decision(
            row, rehearsal=False, decision="DSBP-DEC-9999", proposal_digest=proposal, approval_digest=approval
        )
    core_process_source.verify_reference_decision(
        row + f" Approval SHA-256 `{approval}` |", rehearsal=False, decision="DSBP-DEC-9999",
        proposal_digest=proposal, approval_digest=approval
    )


@pytest.mark.parametrize("pins", [{"missing": None}, {"party": None}, {"party": "1.1.0"}])
def test_registration_refuses_unknown_or_different_dependency_versions(pins):
    from ds_business_process.intake.module_registration import verify_dependency_versions

    selected = {"party": {"version": "1.0.0"}}
    verify_dependency_versions({"party": "1.0.0"}, selected)
    with pytest.raises(ValueError, match="dependency versions differ"):
        verify_dependency_versions(pins, selected)


def test_registration_question_includes_transitive_dependencies_once():
    from ds_business_process.intake.module_registration import dependency_closure, register_questions

    graph = {"vocabulary": {"kpi"}, "kpi": {"party", "core"}, "party": {"core"}, "core": set()}
    closure = dependency_closure("vocabulary", graph)
    assert closure == {"core", "party", "kpi"}
    cases = b'{"citations": {"modules": ["core", "party", "kpi"], "queries": ["q44-sources"]}}'
    updated = register_questions(cases, "vocabulary", ["test-question"], {"core", "party", "kpi"}, closure)
    assert json.loads(updated)["vocabulary"]["modules"] == ["core", "kpi", "party", "vocabulary"]
    graph["core"] = {"party", "vocabulary"}
    assert dependency_closure("vocabulary", graph) == closure


def test_reference_table_resolves_ordered_cells_and_enforces_ranges():
    from rdflib import Graph, Literal, Namespace
    from rdflib.namespace import OWL, RDF, RDFS, XSD

    from ds_business_process.intake import reference_choices, reference_table_plan

    ex = Namespace("https://example.org/reference/")
    graph = Graph()
    graph.add((ex.Subclass, RDFS.subClassOf, ex.Target))
    graph.add((ex.active, RDF.type, ex.Subclass))
    graph.add((ex.active, RDFS.label, Literal("Shared name", lang="en")))
    graph.add((ex.retired, RDF.type, ex.Subclass))
    graph.add((ex.retired, RDFS.label, Literal("Shared name", lang="en")))
    graph.add((ex.retired, OWL.deprecated, Literal(True)))
    graph.add((ex.outside, RDF.type, ex.Other))
    graph.add((ex.outside, RDFS.label, Literal("Wrong type", lang="en")))
    schema = reference_choices.ReferenceSchema({"party": graph}, str(ex))
    columns = [
        {"id": str(ex.target), "kind": "item", "range": str(ex.Target), "datatype": "", "domain": ""},
        {"id": str(ex.count), "kind": "typed", "range": "", "datatype": str(XSD.integer), "domain": str(ex.Target)},
    ]
    form = {"N9": [str(ex.count), str(ex.target)], "N10": ["One", "Two"], "N11": ["3 | Shared name", "4 | active"]}
    selected = reference_table_plan.selected_columns(form, columns, schema, str(ex.Subclass))
    assert selected == columns[::-1]
    items, requires = reference_table_plan.table_rows(form, selected, schema)
    assert requires == {"party"}
    assert items == [
        {"key": "one", "name": "One", "values": ["3", str(ex.active)]},
        {"key": "two", "name": "Two", "values": ["4", str(ex.active)]},
    ]
    with pytest.raises(ValueError, match="does not apply"):
        reference_table_plan.selected_columns(form, columns, schema, str(ex.Other))

    for values, error in (
        (["three | active"], "not valid"),
        (["3 | Wrong type"], "needs exactly one current item"),
        (["3 | retired"], "needs exactly one current item"),
        (["3 | active", "4 | active"], "corresponding item"),
    ):
        with pytest.raises(ValueError, match=error):
            reference_table_plan.table_rows({"N10": ["One"], "N11": values}, selected, schema)
    graph.add((ex.duplicate, RDF.type, ex.Subclass))
    graph.add((ex.duplicate, RDFS.label, Literal("Shared name", lang="en")))
    ambiguous = reference_choices.ReferenceSchema({"party": graph}, str(ex))
    with pytest.raises(ValueError, match="needs exactly one current item"):
        reference_table_plan.table_rows({"N10": ["One"], "N11": ["3 | Shared name"]}, selected, ambiguous)
    exact, _ = reference_table_plan.table_rows({"N10": ["One"], "N11": [f"3 | {ex.active}"]}, selected, ambiguous)
    assert exact[0]["values"][1] == str(ex.active)


@pytest.mark.parametrize(("invalid", "valid", "datatype"), [
    ("1_000", "+1000", "integer"),
    ("1e3", "1000.00", "decimal"),
    ("NaN", ".2", "decimal"),
    ("nan", "NaN", "double"),
    ("inf", "INF", "float"),
    ("20261207", "2026-12-07", "date"),
    ("TRUE", "true", "boolean"),
    ("2026-12-07 12:30:00", "2026-12-07T12:30:00", "dateTime"),
    ("T123000", "12:30:00", "time"),
    ("P", "P1D", "duration"),
    ("02026", "-12000Z", "gYear"),
    ("2026+14:01", "0000-14:00", "gYear"),
    ("2026-13", "2026-12+05:30", "gYearMonth"),
    ("2026-12T00:00:00Z", "-0044-03", "gYearMonth"),
    ("2026-12-07T12:30:00", "2026-12-07T12:30:00Z", "dateTimeStamp"),
    ("2026-02-29T12:30:00Z", "2000-02-29T12:30:00-03:00", "dateTimeStamp"),
    ("1900-02-29T12:30:00Z", "12000-02-29T12:30:00Z", "dateTimeStamp"),
    ("2024-02-29T24:00:00.01Z", "2024-02-29T24:00:00.00Z", "dateTimeStamp"),
    ("2024-01-01T00:00:60Z", "2024-01-01T00:00:59.99Z", "dateTimeStamp"),
])
def test_reference_table_checks_rdf_datatype_lexical_values(invalid, valid, datatype):
    from ds_business_process.intake.reference_table_plan import typed_value

    iri = "http://www.w3.org/2001/XMLSchema#" + datatype
    typed_value(valid, iri)
    with pytest.raises(ValueError, match="not valid"):
        typed_value(invalid, iri)


def test_reference_table_registration_accepts_valid_calendar_literal_after_reasoning(monkeypatch):
    from owlrl import DatatypeHandling
    from rdflib import Graph, Literal, Namespace
    from rdflib.namespace import SH, XSD
    from rdflib.term import _toPythonMapping
    from pyshacl import validate

    from ds_business_process.intake.reference_table_source import literal_for

    converter = DatatypeHandling.AltXSDToPYTHON[XSD.gYear]
    monkeypatch.setitem(_toPythonMapping, XSD.gYear, converter)
    assert Literal("2024Z", datatype=XSD.gYear, normalize=False).ill_typed is True
    column = {"kind": "typed", "datatype": str(XSD.gYear)}
    literal = literal_for(column, "2024Z")
    example = Namespace("urn:calendar-test:")
    data = Graph().add((example.item, example.edition, literal))
    shapes = Graph().add((example.shape, SH.targetNode, example.item))
    shapes.add((example.shape, SH.path, example.edition))
    shapes.add((example.shape, SH.datatype, XSD.gYear))
    assert str(literal) == "2024Z" and literal.datatype == XSD.gYear
    assert validate(data, shacl_graph=shapes)[0]
    with pytest.raises(ValueError, match="not valid"):
        literal_for(column, "2024+14:01")


def test_reference_table_registers_rows_with_checked_sources_and_types(tmp_path, monkeypatch):
    from hashlib import sha256
    from io import BytesIO
    from shutil import copytree
    from zipfile import ZipFile

    from rdflib import Graph, Literal, Namespace
    from rdflib.collection import Collection
    from rdflib.namespace import DCTERMS, OWL, RDF, SH, XSD

    from ds_business_process.intake import module_registration as registration, reference_table_source
    from ds_business_process.validation.dsbp_checks import DSBP

    example = Namespace("https://example.org/reference/")
    data = Graph()
    data.add((example.source, RDF.type, DCTERMS.BibliographicResource))
    data.add((example.source, DCTERMS.title, Literal("Example source")))
    publisher = (example.source, DCTERMS.publisher, Literal("Example publisher"))
    data.add(publisher)
    data.add((example.source, DCTERMS.hasVersion, Literal("Edition 2024")))
    data.add((example.source, DSBP.accessDate, Literal("2026-12-07")))
    data.add((example.source, OWL.deprecated, Literal(False)))
    shapes = Graph()
    shapes.add((example.shape, SH.targetClass, example.Product))
    evidence = {"items": {"one": {"source": str(example.source)}}, "requires": {"core": "1.0.0"}}
    proposal = {
        "module": "example-table", "title": "Example table", "description": "Products for this test.",
        "kind": "new-reference-table", "moduleVersion": "1.0.0",
        "class": str(example.Product), "requires": {"party": "1.0.0"}, "evidence": evidence,
        "columns": [{"id": str(example.edition), "kind": "typed", "datatype": str(XSD.gYear)}],
        "items": [{"key": "one", "name": "One", "values": ["2024Z"]}],
    }
    bundle = tmp_path / "bundle"
    bundle.mkdir()
    index = bundle / "index.json"
    index.write_bytes(b'{"preview": true}')
    commit = "a" * 40
    document = {"proposal": proposal, "selection": {
        "preview": True, "commit": commit, "packageIndexSha256": sha256(index.read_bytes()).hexdigest(),
    }}
    monkeypatch.setattr(reference_table_source, "selected_graphs", lambda *_: (data, shapes))
    records = bundle, index, document, b"example plan", b"example approval", "TRAINING-1"
    content = reference_table_source.source_archive(*records)
    assert content == reference_table_source.source_archive(*records)
    with ZipFile(BytesIO(content)) as archive:
        assert "reference-table.rq" in archive.namelist()
        assert b"One,2024Z" in archive.read("expected.csv")
        assert json.loads(archive.read("source-selection.json"))["requires"] == {"core": "1.0.0", "party": "1.0.0"}

    checkout = tmp_path / "checkout"
    registry = checkout / registration.REGISTRY
    registry.parent.mkdir(parents=True)
    registry.write_text('MODULES = frozenset({\n    "core", "party",\n})\n', encoding="utf-8")
    profile = checkout / registration.PROJECTION_PROFILE
    profile.parent.mkdir(parents=True)
    profile.write_bytes(b'{"prefixes":{"dsbp":"https://w3id.org/ds-bp/ontology/"}}\n')
    guide = seed_module_guide(checkout, ("core", "party"))
    regression = checkout / registration.REGRESSION
    (regression / "queries").mkdir(parents=True)
    (regression / "answers").mkdir()
    (regression / "cases.json").write_bytes(b'{"all": {"modules": ["core", "party"], "queries": ["q44-sources"]}}\n')
    citation = registration.CITATIONS
    (regression / "queries" / f"{citation}.rq").write_text(
        "SELECT ?term ?source WHERE { ?term <http://purl.org/dc/terms/source> ?source }", encoding="utf-8",
    )
    (regression / "answers" / f"{citation}.csv").write_bytes(b"term,source\n")
    manifest = b'{"depends_on": {}}'
    (bundle / "manifest.json").write_bytes(manifest)
    selected = {
        "commit": commit, "modules": ["core", "party"],
        "inputs": [{"module": key, "version": "1.0.0"} for key in ("core", "party")],
        "packageRecords": {key: {"manifest": {"path": "manifest.json", "sha256": sha256(manifest).hexdigest()}}
                           for key in ("core", "party")},
    }
    verifier = registration.build_picklists.package_index()
    monkeypatch.setattr(verifier, "verify_index_bytes", lambda *_args, **_kwargs: selected)
    monkeypatch.setattr(registration.source_patch, "restore_commit", lambda *_: checkout)
    monkeypatch.setattr(registration.build_picklists, "read_graph",
                        lambda _, row: data if row["module"] == "core" else Graph())
    patch = registration.build_patch(*records)
    assert patch == registration.build_patch(*records)
    applied = copytree(checkout, tmp_path / "applied")
    subprocess.run(["git", "-c", "core.autocrlf=false", "apply"], input=patch, cwd=applied, check=True, capture_output=True)
    registration.verify_registered(applied, *records)
    assert json.loads((applied / registration.PROJECTION_PROFILE).read_bytes())["prefixes"] == {
        "dsbp": str(DSBP), "dsbpExampleTable": str(DSBP["modules/example-table/"]),
    }
    applied_guide = applied / guide.relative_to(checkout)
    assert "| `example-table` |" in applied_guide.read_text(encoding="utf-8")
    assert "<!-- module: example-table -->" in applied_guide.read_text(encoding="utf-8")
    module = applied / "ds_business_process/ontology/example-table"
    rendered = module / "README.html"
    rendered.write_bytes(b"<!-- rendered guide -->")
    with pytest.raises(ValueError, match="unexpected entries: README.html"):
        registration.verify_registered(applied, *records)
    registration.verify_registered(applied, *records, rendered_guide=True)
    rendered.unlink()
    readme = module / "README.md"
    readme_bytes = readme.read_bytes()
    assert b"example-table-reference-table.rq" in readme_bytes
    assert b"disposable rehearsal under TRAINING-1" in readme_bytes
    links = re.findall(rb"\]\((\.\./\.\./regression/[^)]+)\)", readme_bytes)
    assert {Path(link.decode()).name for link in links} == {
        "example-table-reference-table.rq", "example-table-reference-table.csv",
    }
    assert all((module / link.decode()).is_file() for link in links)
    changelog_file = module / "CHANGELOG.md"
    changelog = changelog_file.read_bytes()
    assert b"## 1.0.0 source registration" in changelog and b"TRAINING-1" in changelog
    readme.write_bytes(readme_bytes + b"Local guide edits.\n")
    with pytest.raises(ValueError, match="differs from the approved registration.*README.md"):
        registration.verify_registered(applied, *records)
    registration.verify_registered(applied, *records, source_only=True)
    readme.write_bytes(readme_bytes)
    changelog_file.write_bytes(changelog + b"Later source note.\n")
    with pytest.raises(ValueError, match="differs from the approved registration.*CHANGELOG.md"):
        registration.verify_registered(applied, *records)
    registration.verify_registered(applied, *records, source_only=True)
    changelog_file.write_bytes(changelog)
    (applied / registration.REGRESSION / "cases.json").write_text("{}\n", encoding="utf-8")
    with pytest.raises(ValueError, match="differs from the approved registration.*cases.json"):
        registration.verify_registered(applied, *records)
    registration.verify_registered(applied, *records, source_only=True)
    approved_data = applied / "ds_business_process/ontology/example-table/example-table.ttl"
    approved_data.write_bytes(approved_data.read_bytes() + b"# Unreviewed file change\n")
    with pytest.raises(ValueError, match="differs from the approved registration.*example-table.ttl"):
        registration.verify_registered(applied, *records, source_only=True)
    approved_data.write_bytes(approved_data.read_bytes().removesuffix(b"# Unreviewed file change\n"))
    guide_bytes = guide.read_bytes()
    guide.unlink()
    registration.verify_registered(applied, *records, source_only=True)
    guide.write_bytes(guide_bytes)

    data.remove(publisher)
    with pytest.raises(ValueError, match="bibliography.*lacks publisher"):
        reference_table_source.source_archive(*records)
    with pytest.raises(ValueError, match="bibliography.*lacks publisher"):
        registration.registration_changes(
            checkout, bundle, selected, document, content, "TRAINING-1", pattern="reference-table",
            citation_terms={f"{DSBP}modules/example-table/item/one"},
        )
    data.add(publisher)
    for status in (Literal(True), Literal("true")):
        data.set((example.source, OWL.deprecated, status))
        with pytest.raises(ValueError, match="Choose a current bibliography record"):
            reference_table_source.source_archive(*records)
    data.set((example.source, OWL.deprecated, Literal(False)))
    source = evidence["items"].pop("one")
    with pytest.raises(ValueError, match="one approved bibliography record per table row"):
        reference_table_source.source_archive(*records)
    evidence["items"]["one"] = {}
    with pytest.raises(ValueError, match="Item one needs an approved bibliography IRI"):
        reference_table_source.source_archive(*records)
    evidence["items"]["one"] = source
    proposal["items"][0]["values"] = ["2024+15:00"]
    with pytest.raises(ValueError, match="not valid for.*gYear"):
        reference_table_source.source_archive(*records)
    proposal["items"][0]["values"] = ["2024Z"]

    shapes.add((example.shape, SH["in"], example.allowed))
    Collection(shapes, example.allowed, [example.existing])
    with pytest.raises(ValueError, match="violates the selected shapes"):
        reference_table_source.source_archive(*records)


def test_reference_module_documents_name_the_recorded_approval_and_ownership():
    from ds_business_process.intake.module_registration import module_documents

    pages = module_documents("example-registry", "1.0.0", "vocabulary", ["example-query"], "DSBP-DEC-9999")
    readme = pages["README.md"].decode("utf-8")
    assert (
        "See DSBP-DEC-9999 in the [decision register](../../registers/decision-register.md) "
        "for the approval and module ownership."
    ) in readme
    assert "disposable rehearsal" not in readme
    assert "DSBP-DEC-9999" in pages["CHANGELOG.md"].decode("utf-8")


def test_module_registration_rehearsal_requires_preview_and_a_new_output(tmp_path):
    from ds_business_process.intake.module_registration import rehearse

    arguments = (None, None, {"selection": {"preview": False}}, b"plan", b"approval", "TRAINING-1")
    work = tmp_path / "work"
    with pytest.raises(ValueError, match="marked preview"):
        rehearse(work, *arguments)
    assert not work.exists()
    work.mkdir()
    marker = work / "keep"
    marker.write_text("Keep this evidence.\n", encoding="utf-8")
    arguments[2]["selection"]["preview"] = True
    with pytest.raises(ValueError, match="new directory"):
        rehearse(work, *arguments)
    assert marker.read_text(encoding="utf-8") == "Keep this evidence.\n"


def test_module_registration_ignores_operator_git_configuration_and_logs_failure(tmp_path, monkeypatch):
    from hashlib import sha256

    from ds_business_process.intake import module_registration as registration

    work = tmp_path / "work"
    patch = b"Example approved patch.\n"
    monkeypatch.setattr(registration, "build_patch", lambda *args, **kwargs: patch)
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(tmp_path / "operator.gitconfig"))
    monkeypatch.setenv("GIT_DIR", str(tmp_path / "operator.git"))

    def refuse(command, *, cwd, stdout, env):
        assert command == ["git", "-c", "init.templateDir=", "init", "--quiet"]
        assert cwd == work / "checkout"
        assert env["GIT_CONFIG_GLOBAL"] == env["GIT_CONFIG_SYSTEM"] == os.devnull
        assert env["GIT_TERMINAL_PROMPT"] == "0" and "GIT_DIR" not in env
        raise ValueError("Test interruption.")

    monkeypatch.setattr(registration.source_patch, "command", refuse)
    document = {"selection": {"preview": True, "commit": "a" * 40, "packageIndexSha256": "b" * 64},
                "proposal": {"module": "example-module"}}
    with pytest.raises(ValueError, match="rehearsal failed. See"):
        registration.rehearse(work, None, None, document, b"plan", b"approval", "TRAINING-1")
    assert (work / "registration.patch").read_bytes() == patch
    log = (work / "rehearsal.log").read_text(encoding="utf-8")
    assert f"Patch SHA-256: {sha256(patch).hexdigest()}" in log
    assert log.endswith("Rehearsal failed. Test interruption.\n")



@pytest.mark.parametrize("changed", ["model", "module-guide", "shared-guide"])
def test_module_registration_rehearsal_catches_approved_file_drift_after_rendering(tmp_path, monkeypatch, changed):
    from contextlib import contextmanager

    from ds_business_process.intake import module_registration as registration

    work = tmp_path / "work"
    module = registration.PROJECT / "ontology" / "example-module"
    model = module / "example-module.ttl"
    shapes = module / "example-module-shapes.ttl"
    guide = module / "README.md"
    shared = registration.PROJECT / "ontology" / "MODULES.md"
    approved = {model: b"# approved model\n", shapes: b"# approved shapes\n",
                guide: b"# approved module guide\n", shared: b"# approved shared guide\n"}
    changed_path = {"model": model, "module-guide": guide, "shared-guide": shared}[changed]

    @contextmanager
    def approved_registration(*args, **kwargs):
        yield tmp_path, approved, b""

    def run(command, *, cwd, stdout, env):
        if command[:2] == ["git", "apply"] and "--check" not in command:
            (cwd / module).mkdir(parents=True)
            for path, data in approved.items():
                (cwd / path).write_bytes(data)
        elif command[0] == sys.executable and str(command[1]).endswith("build_docs_html.py"):
            (cwd / module / "README.html").write_bytes(b"<!-- rendered guide -->")
            (cwd / changed_path).write_bytes(b"# unexpected change during rendering\n")
        elif command[:2] == ["git", "add"]:
            pytest.fail("The rehearsal staged files after an approved file changed.")

    monkeypatch.setattr(registration, "registration", approved_registration)
    monkeypatch.setattr(registration, "build_patch", lambda *args, **kwargs: b"Approved patch.")
    monkeypatch.setattr(registration.source_patch, "command", run)
    document = {"selection": {"preview": True, "commit": "a" * 40, "packageIndexSha256": "b" * 64},
                "proposal": {"module": "example-module"}}
    with pytest.raises(ValueError, match="rehearsal failed. See"):
        registration.rehearse(work, None, None, document, b"plan", b"approval", "TRAINING-1")
    log = (work / "rehearsal.log").read_text(encoding="utf-8")
    assert f"The registered file differs from the approved registration: {changed_path}." in log


def test_registered_source_verification_refuses_a_registration_without_model_files(tmp_path, monkeypatch):
    from contextlib import contextmanager

    from ds_business_process.intake import module_registration

    @contextmanager
    def incomplete_registration(*args, **kwargs):
        yield tmp_path, {}, b""

    monkeypatch.setattr(module_registration, "registration", incomplete_registration)
    document = {"proposal": {"module": "example-table"}}
    with pytest.raises(ValueError, match="must include its model and shapes"):
        module_registration.verify_registered(tmp_path, None, None, document, b"", b"", "", source_only=True)


def test_reference_table_staging_refuses_another_index(tmp_path):
    from ds_business_process.intake.reference_table_source import selected_graphs

    index = tmp_path / "index.json"
    index.write_text("different selection", encoding="utf-8")
    with pytest.raises(ValueError, match="identifies a different package index"):
        selected_graphs(tmp_path, index, {"packageIndexSha256": "0" * 64})


def test_reference_table_evidence_requires_item_keys_and_selected_sources():
    from ds_business_process.intake.reference_table_source import evidence_for

    proposal = {"items": [{"key": "first"}]}
    with pytest.raises(ValueError, match="every requested key"):
        evidence_for(None, {"inputs": []}, proposal, b'{"format":1,"items":{}}')
    with pytest.raises(ValueError, match="one selected bibliography owner"):
        evidence_for(None, {"inputs": []}, proposal,
                     b'{"format":1,"items":{"first":{"source":"https://example.org/source","locator":"Item table"}}}')


def test_reference_table_refuses_a_source_column_that_differs_from_its_evidence():
    from rdflib.namespace import DCTERMS, SKOS

    from ds_business_process.intake.reference_table_source import build_table

    proposal = {
        "module": "example-table", "title": "Example table", "description": "Synthetic table.",
        "class": "https://example.org/Item",
        "evidence": {"items": {"first": {"source": "https://example.org/reviewed"}}},
        "columns": [{"id": str(DCTERMS.source), "kind": "item", "range": str(DCTERMS.BibliographicResource)}],
        "items": [{"key": "first", "name": "First", "values": ["https://example.org/other"]}],
    }
    with pytest.raises(ValueError, match="differs from its reviewed evidence"):
        build_table(proposal, SKOS.prefLabel)


@pytest.mark.parametrize("option", ["--stage-reference-table-source", "--stage-reference-table-registration"])
def test_reference_table_stage_needs_exact_approval_and_evidence(tmp_path, capsys, option):
    bundle = tmp_path / "bundle"
    args = ["check", str(tmp_path / "form.json"), "--source", str(bundle),
            "--index", str(bundle / "index.json"), "--pack", str(tmp_path / "pack")]
    with pytest.raises(SystemExit) as invalid:
        intake_main([*args, option, str(tmp_path / "output")])
    assert invalid.value.code == 2
    assert f"{option} requires --verify-reference-table, --approval and --reference-table-evidence" in capsys.readouterr().err


def test_reference_table_explains_an_unsupported_datatype():
    from ds_business_process.intake.reference_table_plan import typed_value

    with pytest.raises(ValueError, match="need a lexical validator for .*NCName"):
        typed_value("example", "http://www.w3.org/2001/XMLSchema#NCName")


@pytest.fixture
def draft_example():
    from rdflib import Graph, Literal, URIRef
    from rdflib.namespace import DCTERMS, RDF

    from ds_business_process.intake.build_picklists import DS

    namespace = f"{DS}modules/example-draft/"
    local = "https://example.org/ds-bp/draft/example-draft/"
    term, shape = namespace + "Entry", namespace + "shapes/Entry"
    source = URIRef("https://example.org/public-source")
    reference = Graph()
    reference.add((source, RDF.type, DCTERMS.BibliographicResource))
    reference.add((source, DCTERMS.title, Literal("Synthetic reference")))
    reference.add((source, DCTERMS.publisher, Literal("Example publisher")))
    reference.add((source, DCTERMS.hasVersion, Literal("Rehearsal 1")))
    reference.add((source, DS.accessDate, Literal("2026-12-07")))
    model = f"""
      @prefix owl: <http://www.w3.org/2002/07/owl#> .
      @prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
      @prefix skos: <http://www.w3.org/2004/02/skos/core#> .
      @prefix dcterms: <http://purl.org/dc/terms/> .
      <{term}> a owl:Class ; rdfs:label "Entry"@en ;
          skos:definition "An entry used in the draft rehearsal."@en ; dcterms:source <{source}> .
    """
    shapes = f"""
      @prefix sh: <http://www.w3.org/ns/shacl#> .
      <{shape}> a sh:NodeShape ; sh:targetClass <{term}> ;
          sh:property [ sh:path <http://www.w3.org/2000/01/rdf-schema#label> ; sh:minCount 1 ] .
    """
    passing = f'<{local}entry> a <{term}> ; <http://www.w3.org/2000/01/rdf-schema#label> "Entry"@en .'
    examples = {"pass": passing, "fail": [{
        "id": "missing-label", "breaks": "An entry needs a label.", "shape": shape,
        "add": "", "remove": f'<{local}entry> <http://www.w3.org/2000/01/rdf-schema#label> "Entry"@en .',
    }]}
    questions = [{"id": "Q1", "question": "Which entry is in the example?",
                  "sparql": f"SELECT ?entry WHERE {{ ?entry a <{term}> }}", "expected": [[local + "entry"]]}]
    summary = [{"term": iri, "meaning": "An example entry.", "example": "The entry in the training fixture."}
               for iri in (term, shape)]
    files = {
        "model.ttl": model, "shapes.ttl": shapes,
        "questions.json": json.dumps(questions), "examples.json": json.dumps(examples),
        "summary.json": json.dumps(summary),
    }
    return files, reference, term, shape, local, source


def test_specialist_model_can_link_to_core_skos_concepts(draft_example):
    from rdflib import URIRef
    from rdflib.namespace import RDF, SKOS

    from ds_business_process.intake.check_module_draft import model_terms, turtle

    files, reference, term, _, _, source = draft_example
    predicate = URIRef(f"{term}/coversProcess")
    model = turtle(files["model.ttl"] + f"""
      <{predicate}> a owl:ObjectProperty ;
          rdfs:label "covers process"@en ;
          skos:definition "Links an entry to a selected process."@en ;
          rdfs:domain <{term}> ;
          rdfs:range skos:Concept ;
          dcterms:source <{source}> .
    """, "model.ttl")

    with pytest.raises(ValueError, match="Invalid schema relationship"):
        model_terms(model, reference, term.removesuffix("Entry"))

    process = URIRef("https://w3id.org/ds-bp/ontology/process/DSBP-P-000128")
    reference.add((process, RDF.type, SKOS.Concept))
    _, properties = model_terms(model, reference, term.removesuffix("Entry"))
    assert properties == {predicate}


def test_tracked_specialist_onboarding_draft_against_staged_core():
    from runpy import run_path

    from rdflib import Graph, URIRef
    from rdflib.namespace import SH

    from ds_business_process.intake.check_module_draft import FILES, review_draft, turtle, validate_draft_shapes

    project = render_pack.HERE.parent
    draft = render_pack.HERE / "examples/onboarding/specialist/draft"
    stage = project / "batches/B70-core-release-shapes/stage_core.py"
    core = project / "ontology/core"
    reference = run_path(str(stage))["prepare_core"](Graph().parse(core / "core.ttl"))
    shapes = Graph().parse(core / "core-shapes.ttl")
    files = {name: (draft / name).read_bytes() for name in FILES}
    report = review_draft(files, "sample-area", reference, shapes)

    assert report["questions"] == ["Q1"]
    assert report["failingExamples"] == ["missing-process", "not-a-concept", "wrong-scheme"]

    examples = json.loads(files["examples.json"])
    positive = turtle(examples["pass"], "passing example")
    data = reference + turtle(files["model.ttl"], "draft model") + positive
    draft_shapes = turtle(files["shapes.ttl"], "draft shapes")
    expected_constraints = {
        "missing-process": SH.MinCountConstraintComponent,
        "not-a-concept": SH.ClassConstraintComponent,
        "wrong-scheme": SH.HasValueConstraintComponent,
    }
    for case in examples["fail"]:
        changed = data - turtle(case["remove"], case["id"]) + turtle(case["add"], case["id"])
        conforms, validation, _ = validate_draft_shapes(changed, draft_shapes)
        assert not conforms
        assert expected_constraints[case["id"]] in validation.objects(None, SH.sourceConstraintComponent)

    # The identifier matches the process pattern but is absent from Core.
    covers_process = URIRef("https://w3id.org/ds-bp/ontology/modules/sample-area/coversProcess")
    area = URIRef("https://example.org/ds-bp/draft/sample-area/planning-desk")
    missing_process = URIRef("https://w3id.org/ds-bp/ontology/process/DSBP-P-999999")
    assert (missing_process, None, None) not in reference
    data.set((area, covers_process, missing_process))
    conforms, validation, _ = validate_draft_shapes(data, draft_shapes)
    assert not conforms
    violations = set(validation.objects(None, SH.sourceConstraintComponent))
    assert SH.ClassConstraintComponent in violations
    assert SH.HasValueConstraintComponent in violations
    assert SH.PatternConstraintComponent not in violations


def test_module_draft_checks_answers_and_each_negative_shape(draft_example):
    from rdflib import Graph

    from ds_business_process.intake.check_module_draft import review_draft

    files, reference, term, shape, local, source = draft_example
    questions, examples = json.loads(files["questions.json"]), json.loads(files["examples.json"])
    model, shapes = files["model.ttl"], files["shapes.ttl"]
    assert review_draft(files, "example-draft", reference, Graph()) == {
        "questions": ["Q1"], "failingExamples": ["missing-label"], "summary": "pass", "reasoning": "pass",
    }
    questions[0]["expected"] = [[local + "unknown"]]
    with pytest.raises(ValueError, match="Competency answer differs"):
        review_draft({**files, "questions.json": json.dumps(questions)}, "example-draft", reference, Graph())
    original = examples["fail"]
    examples["fail"] = []
    with pytest.raises(ValueError, match="failing example for every named node shape"):
        review_draft({**files, "examples.json": json.dumps(examples)}, "example-draft", reference, Graph())
    examples["fail"] = original
    examples["pass"] = f'<{local}entry> <http://www.w3.org/2000/01/rdf-schema#label> "Unrelated"@en .'
    with pytest.raises(ValueError, match="focus node in the passing example"):
        review_draft({**files, "examples.json": json.dumps(examples)}, "example-draft", reference, Graph())
    nested = shapes.replace("sh:minCount 1", f"sh:minCount 1 ; sh:targetClass <{term}>")
    with pytest.raises(ValueError, match="Only named root shapes"):
        review_draft({**files, "shapes.ttl": nested}, "example-draft", reference, Graph())
    with pytest.raises(ValueError, match="may declare only new terms"):
        review_draft({**files, "model.ttl": model.replace(term, str(source))}, "example-draft", reference, Graph())


def test_approved_draft_files_replay_ask_select_and_failed_shape(tmp_path, monkeypatch, draft_example):
    from hashlib import sha256
    from importlib import import_module
    from shutil import copytree

    from rdflib import Graph

    from ds_business_process.intake import check_module_draft, draft_registration, module_registration

    files, reference, term, _, local, _ = draft_example
    files["model.ttl"] = files["model.ttl"].replace("used in", "used\u2028in")
    questions = json.loads(files["questions.json"])
    questions.extend([
        {"id": "Q2", "question": "Does the example contain an entry?",
         "sparql": f"ASK {{ <{local}entry> a <{term}> }}", "expected": True},
        {"id": "Q3", "question": "What are the entry's labels?",
         "sparql": f"SELECT ?label ?missing {{ ?entry a <{term}> ; "
                   "<http://www.w3.org/2000/01/rdf-schema#label> ?label }",
         "expected": [["Entry", ""]]},
    ])
    files["questions.json"] = json.dumps(questions)
    assert check_module_draft.review_draft(files, "example-draft", reference, Graph())["questions"] == ["Q1", "Q2", "Q3"]

    draft = tmp_path / "draft"
    draft.mkdir()
    for name, content in files.items():
        (draft / name).write_bytes(content.encode("utf-8"))
    proposal = {
        "module": "example-draft", "title": "Example", "description": "A synthetic draft.",
        "draftFiles": {name: sha256(content.encode()).hexdigest() for name, content in files.items()},
    }
    staged = draft_registration.registration_files(draft, proposal)
    assert staged == draft_registration.registration_files(draft, proposal)
    source_files, _, names, _ = staged
    assert names == ["example-draft-q1", "example-draft-q2", "example-draft-q3"]
    assert set(source_files) == {"example-draft.ttl", "example-draft-shapes.ttl"}

    proposal.update({"requires": {"core": "1.0.0"}, "moduleVersion": "1.0.0"})
    checkout = tmp_path / "source"
    profile = checkout / module_registration.PROJECTION_PROFILE
    profile.parent.mkdir(parents=True)
    profile.write_text('{"prefixes": {"dsbp": "https://w3id.org/ds-bp/ontology/"}}\n', encoding="utf-8")
    registry = checkout / module_registration.REGISTRY
    registry.parent.mkdir(parents=True)
    registry.write_text('MODULES = frozenset({\n    "core",\n})\n', encoding="utf-8")
    seed_module_guide(checkout, ("core",))

    def register():
        return module_registration.registration_changes(
            checkout, bundle, selected, {"proposal": proposal}, None, "TRAINING-1",
            pattern="specialist-draft", citation_terms=None, draft=draft,
        )

    bundle = tmp_path / "bundle"
    bundle.mkdir()
    content = b'{"depends_on": {}}'
    (bundle / "manifest.json").write_bytes(content)
    selected = {
        "modules": ["core"], "inputs": [{"module": "core", "version": "1.0.0"}],
        "packageRecords": {"core": {"manifest": {"path": "manifest.json", "sha256": sha256(content).hexdigest()}}},
    }
    with pytest.raises(ValueError, match="source commit with specialist draft replay"):
        runner = registry.with_name("replay_questions.py")
        runner.write_text("# Older runner\n", encoding="utf-8")
        register()
    runner.write_text("def check_draft_controls(): pass\n", encoding="utf-8")
    regression = checkout / module_registration.REGRESSION
    (regression / "queries").mkdir(parents=True)
    (regression / "answers").mkdir()
    citation = module_registration.CITATIONS
    (regression / "queries" / f"{citation}.rq").write_text(
        "SELECT ?term ?source WHERE { ?term <http://purl.org/dc/terms/source> ?source }", encoding="utf-8",
    )
    (regression / "answers" / f"{citation}.csv").write_bytes(b"term,source\n")
    cases_path = module_registration.REGRESSION / "cases.json"
    (checkout / cases_path).write_bytes(b'{"all": {"modules": ["core"], "queries": ["q44-sources"]}}\n')
    monkeypatch.setattr(module_registration.build_picklists, "read_graph", lambda *_: reference)
    selected["inputs"][0]["version"] = "1.0.1"
    with pytest.raises(ValueError, match="source dependency versions differ"):
        register()
    selected["inputs"][0]["version"] = "1.0.0"
    changes = register()
    assert json.loads(changes[module_registration.PROJECTION_PROFILE])["prefixes"] == {
        "dsbp": "https://w3id.org/ds-bp/ontology/",
        "dsbpExampleDraft": "https://w3id.org/ds-bp/ontology/modules/example-draft/",
    }
    with pytest.raises(ValueError, match="projection profile already contains"):
        module_registration.register_projection_namespace(changes[module_registration.PROJECTION_PROFILE], "example-draft")
    cases = json.loads(changes[cases_path])
    case = cases["example-draft"]
    manifest = json.loads(changes[Path("ds_business_process/ontology/example-draft/manifest.json")])
    assert manifest["requires"] == {"core": "1.0.0"}
    assert set(manifest["files"]) == set(source_files)
    assert set(manifest["questions"]) == set(names)
    index = bundle / "index.json"
    index.write_bytes(b'{"preview": true}')
    selected["commit"] = "a" * 40
    proposal["kind"] = "new-drafted-module"
    document = {"proposal": proposal, "selection": {
        "commit": selected["commit"], "preview": True,
        "packageIndexSha256": sha256(index.read_bytes()).hexdigest(),
    }}
    verifier = module_registration.build_picklists.package_index()
    monkeypatch.setattr(verifier, "verify_index_bytes", lambda *_args, **_kwargs: selected)
    monkeypatch.setattr(module_registration.source_patch, "restore_commit", lambda *_: checkout)
    inputs = bundle, index, document, b"reviewed", b"approved", "TRAINING-1"
    patch_bytes = module_registration.build_patch(*inputs, draft=draft)
    assert patch_bytes == module_registration.build_patch(*inputs, draft=draft)
    applied = copytree(checkout, tmp_path / "applied")
    subprocess.run(["git", "-c", "core.autocrlf=false", "apply"], input=patch_bytes, cwd=applied, check=True, capture_output=True)
    module_registration.verify_registered(applied, *inputs, draft=draft)

    module_path = applied / "ds_business_process/ontology/example-draft"
    extra = module_path / "unreviewed.ttl"
    extra.write_text("# Extra file", encoding="utf-8")
    with pytest.raises(ValueError, match="source directory contains unexpected entries: unreviewed.ttl"):
        module_registration.verify_registered(applied, *inputs, draft=draft)
    extra.unlink()
    installed = module_path / "example-draft.ttl"
    approved_model = installed.read_bytes()
    installed.unlink()
    with pytest.raises(ValueError, match="Expected a regular file.*example-draft.ttl"):
        module_registration.verify_registered(applied, *inputs, draft=draft)
    installed.write_bytes(approved_model)
    installed.write_bytes(installed.read_bytes() + b"# Changed\n")
    with pytest.raises(ValueError, match="differs from the approved registration.*example-draft.ttl"):
        module_registration.verify_registered(applied, *inputs, draft=draft)
    for path, content in changes.items():
        target = tmp_path / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)

    runner_dir = Path(__file__).resolve().parents[1] / "B72-release-package-inputs"
    monkeypatch.syspath_prepend(str(runner_dir))
    replay = import_module("replay_questions")
    project = tmp_path / "ds_business_process"
    monkeypatch.setattr(replay, "PROJECT", project)
    (project / "regression/queries" / f"{citation}.rq").write_bytes(
        (regression / "queries" / f"{citation}.rq").read_bytes(),
    )
    modules = {"core": reference, "example-draft": Graph().parse(data=source_files["example-draft.ttl"], format="turtle")}
    shapes = {"example-draft": Graph().parse(data=source_files["example-draft-shapes.ttl"], format="turtle")}
    assert replay.case_findings(case, modules, project / "regression", shapes=shapes) == []
    replay.validate_query_coverage(cases, project / "regression")
    with pytest.raises(ValueError, match="Missing packaged shapes"):
        replay.case_findings(case, modules, project / "regression")
    broken_case = {key: value for key, value in case.items() if key != "draft_negative_examples"}
    with pytest.raises(ValueError, match="specify the approved negative examples"):
        replay.validate_query_coverage({**cases, "example-draft": broken_case}, project / "regression")
    query = project / "regression/queries/example-draft-q2.rq"
    saved = query.read_bytes()
    query.write_text("ASK { FILTER(false) }", encoding="utf-8")
    with pytest.raises(ValueError, match="example-draft-q2.rq.*differs from the registered draft"):
        replay.case_findings(case, modules, project / "regression", shapes=shapes)
    query.write_bytes(saved)

    negative_name = case["draft_negative_examples"]
    negative = project / negative_name
    example = json.loads(negative.read_bytes())
    example[0]["add"] = example[0]["remove"]
    negative.write_text(json.dumps(example), encoding="utf-8")
    with pytest.raises(ValueError, match="differs from the registered draft"):
        replay.case_findings(case, modules, project / "regression", shapes=shapes)
    case["draft_replay_sha256"][negative_name] = sha256(negative.read_bytes()).hexdigest()
    with pytest.raises(ValueError, match="did not fail its named shape"):
        replay.case_findings(case, modules, project / "regression", shapes=shapes)

    (draft / "model.ttl").write_text(files["model.ttl"] + "# changed", encoding="utf-8")
    with pytest.raises(ValueError, match="changed after the approved check"):
        draft_registration.registration_files(draft, proposal)


@pytest.mark.parametrize("ids, error", [
    (["Q.1"], "Start each competency question ID"),
    (["Q1", "q1"], "distinct ID"),
])
def test_draft_question_ids_are_checked_before_approval(draft_example, ids, error):
    from rdflib import Graph

    from ds_business_process.intake.check_module_draft import review_draft

    files, reference, *_ = draft_example
    question, = json.loads(files["questions.json"])
    files["questions.json"] = json.dumps([dict(question, id=identifier) for identifier in ids])
    with pytest.raises(ValueError, match=error):
        review_draft(files, "example-draft", reference, Graph())


def test_draft_select_needs_a_stable_result_column_order():
    from ds_business_process.intake.check_module_draft import local_query

    with pytest.raises(ValueError, match="List the SELECT result variables"):
        local_query("SELECT * WHERE { ?subject ?predicate ?object }")


@pytest.mark.parametrize("query", [
    "SELECT ?subject FROM <https://example.org/dataset> WHERE { ?subject ?p ?o }",
    "ASK { SERVICE <https://example.org/sparql> { ?subject ?p ?o } }",
    "ASK { GRAPH <https://example.org/graph> { ?subject ?p ?o } }",
    "SELECT ?subject WHERE { { SELECT ?subject WHERE { SERVICE <https://example.org/sparql> { ?subject ?p ?o } } } }",
])
def test_module_draft_does_not_run_queries_outside_the_given_graph(query):
    from ds_business_process.intake.check_module_draft import local_query

    with pytest.raises(ValueError, match="must use the supplied graph"):
        local_query(query)


def test_draft_reasoning_allows_only_the_expected_inferred_backlink():
    from rdflib import Graph, Namespace
    from rdflib.namespace import OWL, RDF

    from ds_business_process.intake.draft_reasoning import check_reasoning

    ref = Namespace("https://example.org/existing/")
    own = Namespace("https://example.org/draft/")
    baseline = Graph()
    baseline.add((ref.thing, RDF.type, OWL.NamedIndividual))
    baseline.add((ref.forward, RDF.type, OWL.ObjectProperty))
    baseline.add((ref.reverse, RDF.type, OWL.ObjectProperty))
    baseline.add((ref.forward, OWL.inverseOf, ref.reverse))
    example = Graph()
    example.add((own.thing, ref.forward, ref.thing))
    check_reasoning(baseline, Graph(), example, (str(own),))

    example.add((ref.thing, ref.reverse, own.thing))
    with pytest.raises(ValueError, match="new statements about existing terms"):
        check_reasoning(baseline, Graph(), example, (str(own),))


def test_draft_reasoning_refuses_inconsistent_example():
    from rdflib import Graph, Namespace
    from rdflib.namespace import OWL, RDF

    from ds_business_process.intake.draft_reasoning import check_reasoning

    own = Namespace("https://example.org/draft/")
    model = Graph()
    model.add((own.First, RDF.type, OWL.Class))
    model.add((own.Second, RDF.type, OWL.Class))
    model.add((own.First, OWL.disjointWith, own.Second))
    example = Graph()
    example.add((own.thing, RDF.type, own.First))
    check_reasoning(Graph(), model, example, (str(own),))

    example.add((own.thing, RDF.type, own.Second))
    with pytest.raises(ValueError, match="contradiction with the draft"):
        check_reasoning(Graph(), model, example, (str(own),))


def test_draft_reasoning_refuses_nonlocal_entailment_without_an_asserted_edit():
    from rdflib import Graph, Namespace
    from rdflib.namespace import OWL, RDF, RDFS

    from ds_business_process.intake.draft_reasoning import check_reasoning

    ref = Namespace("https://example.org/existing/")
    own = Namespace("https://example.org/draft/")
    baseline = Graph()
    baseline.add((ref.Category, RDF.type, OWL.Class))
    baseline.add((ref.item, RDF.type, OWL.NamedIndividual))
    model = Graph()
    model.add((own.pointsTo, RDF.type, OWL.ObjectProperty))
    model.add((own.pointsTo, RDFS.range, ref.Category))
    examples = Graph()
    examples.add((own.example, own.pointsTo, ref.item))
    with pytest.raises(ValueError, match="new statements about existing terms") as failure:
        check_reasoning(baseline, model, examples, (str(own),))
    assert ref.item.n3() in str(failure.value)
    assert ref.Category.n3() in str(failure.value)


def test_module_draft_receipt_binds_exact_input_bytes_and_refuses_overwrite(tmp_path, monkeypatch, capsys):
    from hashlib import sha256

    from ds_business_process.intake import check_module_draft

    folder = tmp_path / "draft"
    bundle = tmp_path / "bundle"
    folder.mkdir()
    bundle.mkdir()
    contents = {name: name.encode() for name in check_module_draft.FILES}
    for name, value in contents.items():
        (folder / name).write_bytes(value)
    index, report = bundle / "index.json", tmp_path / "receipt.json"
    index.write_bytes(b"verified preview index")
    verifier = check_module_draft.build_picklists.package_index()

    def checked(source, content, *, allow_preview):
        assert source == bundle and content == index.read_bytes() and allow_preview
        return {"inputs": [], "packageRecords": {}, "commit": "a" * 40, "preview": True}

    monkeypatch.setattr(verifier, "verify_index_bytes", checked)
    monkeypatch.setattr(check_module_draft.build_picklists, "package_index", lambda: verifier)
    monkeypatch.setattr(check_module_draft, "review_draft", lambda files, *_: {"summary": "pass"} if files == contents else {})
    args = [str(folder), "--module", "example-draft", "--source", str(bundle), "--index", str(index), "--preview"]
    assert check_module_draft.main([*args, "--out", str(report)]) == 0
    record = json.loads(report.read_bytes())
    assert record["packageIndexSha256"] == sha256(index.read_bytes()).hexdigest()
    assert record["files"] == {name: sha256(value).hexdigest() for name, value in contents.items()}
    assert set(record["checks"]) == {"model", "shapes", "competency", "examples", "summary", "owl-rl"}
    assert set(record["toolVersions"]) == {"rdflib", "pyshacl", "owlrl", "pyparsing"}
    checker_paths = {
        "ds_business_process/intake/" + name for name in (
            "approval.py", "build_picklists.py", "check_answers.py", "check_module_draft.py",
            "draft_reasoning.py", "module_registration.py", "request_validation.py",
        )
    } | {
        "ds_business_process/validation/dsbp_checks.py",
        "ds_business_process/batches/B72-release-package-inputs/build_index.py",
        "skills/ontology-to-lpg/scripts/package_selection.py",
    }
    assert record["checker"].keys() == checker_paths
    assert record["checker"]["ds_business_process/intake/check_answers.py"] == sha256(
        Path(check_module_draft.check_answers.__file__).read_bytes()
    ).hexdigest()
    with pytest.raises(SystemExit) as conflict:
        check_module_draft.main([*args, "--out", str(report)])
    assert conflict.value.code == 2
    assert "already exists" in capsys.readouterr().err
    with pytest.raises(SystemExit) as unknown:
        check_module_draft.main([*args, "--requires", "missing", "--out", str(tmp_path / "missing.json")])
    assert unknown.value.code == 2
    assert not (tmp_path / "missing.json").exists()


def test_specialist_design_review_binds_form_check_and_independent_model_family():
    from ds_business_process.intake.draft_proposal import answer_digest, check_review

    form = {"N3": "new-modelling", "N13": "Define a class for the example."}
    report = "a" * 64
    review = {
        "format": 1, "answerSha256": answer_digest(form), "checkSha256": report,
        "drafter": {"kind": "model", "name": "Drafter", "family": "Family Alpha"},
        "reviewer": {"kind": "model", "name": "Reviewer", "family": "Family Beta"},
        "reviewedOn": "2026-12-07", "recordedIn": "Synthetic design review", "verdict": "PASS",
        "findings": [{"finding": "Provide a negative example.", "resolution": "Added the counterexample."}],
    }
    assert check_review(json.dumps(review), report, form, allow_legacy_models=True) == review
    with pytest.raises(ValueError, match="New specialist proposals"):
        check_review(json.dumps(review), report, form)

    for changes, expected in (
        ({"answerSha256": "0" * 64}, "different answers"),
        ({"checkSha256": "0" * 64}, "different mechanical check"),
        ({"reviewer": {"kind": "model", "name": "Reviewer", "family": "family alpha"}}, "different model family"),
        ({"reviewer": {"kind": "human", "name": "drafter", "family": ""}}, "distinct reviewer"),
        ({"verdict": "HOLD"}, "passing independent design review"),
        ({"findings": [{"finding": "A gate failed.", "resolution": ""}]}, "resolution of each finding"),
    ):
        with pytest.raises(ValueError, match=expected):
            check_review(json.dumps({**review, **changes}), report, form)


def specialist_model_execution():
    return {
        "provider": "by-hand", "assistant": "Synthetic assistant", "model": "", "model_version": "",
        "endpoint": "", "approved_by": "Synthetic operator", "approved_on": "2026-12-06",
        "asked_on": "2026-12-07", "skills": [{"path": "ontology/SKILL.md", "sha256": "c" * 64}],
        "prompt_sha256": "a" * 64, "output_sha256": "b" * 64,
    }


def test_specialist_model_execution_evidence_is_checked_for_both_actors():
    from ds_business_process.intake.draft_proposal import answer_digest, check_review

    form = {"N3": "new-modelling"}
    report = "d" * 64
    model = {"kind": "model", "name": "Drafter", "family": "Family A", "execution": specialist_model_execution()}
    release = {
        "format": 2, "answerSha256": answer_digest(form), "checkSha256": report,
        "drafter": model, "reviewer": {**model, "name": "Reviewer", "family": "Family B", "execution": {
            **specialist_model_execution(), "provider": "openai", "assistant": "", "model": "Synthetic model",
            "endpoint": "https://example.invalid/models", "output_sha256": "e" * 64,
        }},
        "reviewedOn": "2026-12-07", "recordedIn": "Training", "verdict": "PASS", "findings": [],
    }
    assert check_review(json.dumps(release), report, form) == release
    for actor in ("drafter", "reviewer"):
        for replacement, error in (
            ({"provider": []}, "execution evidence fields"),
            ({"provider": "unknown"}, "supported provider"),
            ({"approved_on": "2026-12-08"}, "approval and use"),
            ({"asked_on": "20261207"}, "approval and use"),
            ({"asked_on": "2026-12-08"}, "approval and use"),
            ({"output_sha256": "not-a-digest"}, "digests of the prompt and output"),
            ({"skills": model["execution"]["skills"] * 2}, "distinct relative skill paths"),
            ({"prompt": "Private prompt text"}, "execution evidence fields"),
        ):
            actor_record = release[actor]
            changed = {**actor_record, "execution": {**actor_record["execution"], **replacement}}
            with pytest.raises(ValueError, match=error):
                check_review(json.dumps({**release, actor: changed}), report, form)
    reviewer = release["reviewer"]
    user_info = "example-user:example-password"
    for changes, error in (
        ({"endpoint": f"https://{user_info}@example.invalid"}, "clean HTTPS endpoint"),
        ({"endpoint": "https://example.invalid/?token=test"}, "clean HTTPS endpoint"),
        ({"endpoint": "https://example.invalid/#token"}, "clean HTTPS endpoint"),
        ({"endpoint": "https://example.invalid/\u200b"}, "clean HTTPS endpoint"),
        ({"skills": [{"path": "../private.md", "sha256": "a" * 64}]}, "relative skill paths"),
        ({"skills": [{"path": "/private.md", "sha256": "a" * 64}]}, "relative skill paths"),
        ({"skills": [{"path": "~" + "/private.md", "sha256": "a" * 64}]}, "relative skill paths"),
        ({"skills": [{"path": path, "sha256": "a" * 64} for path in ("Guide.md", "guide.md")]}, "relative skill paths"),
        ({"approved_by": "Example\nOperator"}, "line break"),
        ({"output_sha256": model["execution"]["output_sha256"]}, "distinct outputs"),
        ({"approved_on": "2026-12-06", "asked_on": "2026-12-06"}, "after the draft"),
    ):
        changed = {**reviewer, "execution": {**reviewer["execution"], **changes}}
        with pytest.raises(ValueError, match=error):
            check_review(json.dumps({**release, "reviewer": changed}), report, form)
    for identity_field in ("model", "assistant"):
        changed = {**model, "execution": {**model["execution"], identity_field: "synthetic  ＭＯＤＥＬ"}}
        with pytest.raises(ValueError, match="distinct model executions"):
            check_review(json.dumps({**release, "drafter": changed}), report, form)
    for changed in (
        {**release, "format": 1},
        {**release, "drafter": {**model, "kind": "human", "family": ""}},
    ):
        with pytest.raises(ValueError, match="Identify each drafter and reviewer"):
            check_review(json.dumps(changed), report, form, allow_legacy_models=True)
    absent = {key: value for key, value in model.items() if key != "execution"}
    with pytest.raises(ValueError, match="Identify each drafter and reviewer"):
        check_review(json.dumps({**release, "drafter": absent}), report, form)


def test_specialist_draft_approval_requires_all_three_module_roles():
    from hashlib import sha256

    from ds_business_process.intake import approval

    proposal = b"specialist draft with exact design review"
    signatures = {role: {"name": "Test signer", "date": "2026-12-07", "words": "Approved for this rehearsal."}
                  for role in approval.NEW_MODULE_ROLES}
    record = {
        "format": 2, "scope": "rehearsal", "outcome": "approved", "decision": "TRAINING-2",
        "proposalSha256": sha256(proposal).hexdigest(), "signatures": signatures,
    }
    options = {"preview": True, "route": "major", "signoff_roles": approval.NEW_MODULE_ROLES,
               "kind": "new-drafted-module"}
    assert approval.verify(json.dumps(record), proposal, **options) == "TRAINING-2"
    record["signatures"].pop("ontology-owner")
    with pytest.raises(ValueError, match="match the plan's sign-off roles"):
        approval.verify(json.dumps(record), proposal, **options)


@pytest.mark.parametrize("destination_case", ["ordinary", "hard-link", "symbolic-links", "model-evidence", "legacy-model"])
def test_specialist_proposal_and_registration_use_the_normal_approval_command(
    tmp_path, monkeypatch, capsys, destination_case
):
    from hashlib import sha256

    from ds_business_process.intake import check_module_draft, draft_proposal, module_registration, picklist_settings

    cat = classification.apply(catalogue.load(render_pack.HERE))
    data = {
        "release": cat.release, "commit": "a" * 40, "packageIndexSha256": "b" * 64, "preview": True,
        "versions": {"core": "1.0.0"}, "lists": {name: [] for name in cat.ontology_lists},
    }
    monkeypatch.setattr(render_pack.build_picklists, "build", lambda *args, **kwargs: data)
    pack, source, draft = tmp_path / "pack", tmp_path / "bundle", tmp_path / "draft"
    for path in (pack, source, draft):
        path.mkdir()
    for filename in ("catalogue.toml", "settings.toml"):
        (pack / filename).write_bytes((render_pack.HERE / filename).read_bytes())
    (pack / picklist_settings.FILE).write_bytes(picklist_settings.dumps(data).encode("utf-8"))
    example = render_pack.HERE / "examples/onboarding/specialist/form.json"
    form = json.loads(example.read_bytes())
    answer = tmp_path / "answer.json"
    answer.write_text(json.dumps(form), encoding="utf-8")
    report = {"module": "sample-area", "commit": "a" * 40, "packageIndexSha256": "b" * 64, "requires": {"core": "1.0.0"},
              "files": {name: "c" * 64 for name in check_module_draft.FILES}}
    mechanical, review = tmp_path / "check.json", tmp_path / "review.json"
    mechanical.write_bytes(check_module_draft.report_bytes(report))
    monkeypatch.setattr(check_module_draft, "inspect_draft", lambda *args, **kwargs: report)
    review_record = {
        "format": 1, "answerSha256": draft_proposal.answer_digest(form["answers"]),
        "checkSha256": sha256(mechanical.read_bytes()).hexdigest(),
        "drafter": {"name": "Synthetic drafter", "kind": "human", "family": ""},
        "reviewer": {"name": "Synthetic reviewer", "kind": "human", "family": ""},
        "reviewedOn": "2026-12-07", "recordedIn": "Training", "verdict": "PASS", "findings": [],
    }
    if destination_case == "model-evidence":
        review_record["format"] = 2
        review_record["drafter"] = {"name": "Synthetic drafter", "kind": "model", "family": "Family A",
                                    "execution": specialist_model_execution()}
        review_record["reviewer"] = {"name": "Synthetic reviewer", "kind": "model", "family": "Family B",
                                     "execution": {**specialist_model_execution(), "assistant": "Synthetic reviewer",
                                                   "output_sha256": "e" * 64}}
    elif destination_case == "legacy-model":
        review_record["drafter"] = {"name": "Synthetic drafter", "kind": "model", "family": "Family A"}
    review.write_text(json.dumps(review_record), encoding="utf-8")
    proposal, approval, output = tmp_path / "proposal.json", tmp_path / "approval.json", tmp_path / "change.patch"
    args = ["check", str(answer), "--source", str(source), "--index", str(source / "index.json"), "--pack", str(pack),
            "--draft-folder", str(draft), "--draft-check", str(mechanical), "--draft-review", str(review), "--preview"]
    if destination_case == "legacy-model":
        with pytest.raises(SystemExit) as legacy:
            intake_main([*args, "--propose-module-draft", str(proposal)])
        assert legacy.value.code == 2 and not proposal.exists()
        assert "need a format 2 draft review" in capsys.readouterr().err
        with pytest.raises(SystemExit) as both_flags:
            intake_main([*args, "--propose-module-draft", str(proposal), "--verify-module-draft", str(proposal)])
        assert both_flags.value.code == 2 and not proposal.exists()
        assert "not allowed with argument" in capsys.readouterr().err
        build = draft_proposal.build

        def build_saved_proposal(*positional, **options):
            return build(*positional, **{**options, "verify": True})

        with monkeypatch.context() as historical:
            historical.setattr(draft_proposal, "build", build_saved_proposal)
            assert intake_main([*args, "--propose-module-draft", str(proposal)]) == 0
    else:
        assert intake_main([*args, "--propose-module-draft", str(proposal)]) == 0
    checked = json.loads(proposal.read_bytes())["proposal"]
    assert checked["kind"] == "new-drafted-module" and checked["draftFiles"] == report["files"]
    assert checked["requires"] == {"core": "1.0.0"}
    approval.write_text(json.dumps({
        "format": 2, "scope": "rehearsal", "outcome": "approved", "decision": "TRAINING-1",
        "proposalSha256": sha256(proposal.read_bytes()).hexdigest(),
        "signatures": {role: {"name": "Test signer", "date": "2026-12-07", "words": "Approved for this test."}
                       for role in checked["signOffStatements"]},
    }), encoding="utf-8")

    def patch(bundle, index, document, plan, responsible, decision, *, draft):
        assert decision == "TRAINING-1" and draft == tmp_path / "draft"
        assert document["proposal"] == checked and plan == proposal.read_bytes()
        assert responsible == approval.read_bytes()
        return b"synthetic patch\n"

    monkeypatch.setattr(module_registration, "build_patch", patch)
    verify = [*args, "--verify-module-draft", str(proposal), "--approval", str(approval)]
    assert intake_main([*verify, "--stage-module-draft-registration", str(output)]) == 0
    assert output.read_bytes() == b"synthetic patch\n"
    approval_bytes = approval.read_bytes()
    if destination_case == "model-evidence":
        for key in ("drafter", "reviewer"):
            assert checked["designReview"][key] == {
                name: value for name, value in review_record[key].items() if name != "execution"
            }
        assert checked["designReviewSha256"] == sha256(review.read_bytes()).hexdigest()
        review_record["drafter"]["execution"]["output_sha256"] = "d" * 64
        review.write_text(json.dumps(review_record), encoding="utf-8")
        refused = tmp_path / "drifted-review.patch"
        with pytest.raises(SystemExit) as changed:
            intake_main([*verify, "--stage-module-draft-registration", str(refused)])
        assert changed.value.code == 2 and not refused.exists()
        assert "differs from the saved specialist draft" in capsys.readouterr().err
        return

    def refuse_stage(path, message):
        with pytest.raises(SystemExit) as rejected:
            intake_main([*verify, "--stage-module-draft-registration", str(path)])
        assert rejected.value.code == 2
        assert message in capsys.readouterr().err

    protected_message = "Output would replace a protected input"
    refuse_stage(tmp_path / "pack" / ".." / "bundle" / "patch", protected_message)
    refuse_stage(output, "module registration patch already exists")

    if destination_case == "hard-link":
        hardlink = tmp_path / "patch-hardlink"
        try:
            os.link(approval, hardlink)
        except OSError as error:
            pytest.skip(f"This filesystem does not allow hard links: {error}")
        refuse_stage(hardlink, protected_message)
        assert hardlink.samefile(approval)
    elif destination_case == "symbolic-links":
        symlink = tmp_path / "patch-link"
        try:
            symlink.symlink_to(approval)
        except OSError as error:
            pytest.skip(f"This workstation does not allow symbolic links: {error}")
        refuse_stage(symlink, protected_message)
        assert symlink.is_symlink()

        checkout_alias = tmp_path / "bundle-link"
        checkout_alias.symlink_to(source, target_is_directory=True)
        refuse_stage(checkout_alias / "patch", protected_message)

        operator = tmp_path / "operator"
        operator.mkdir()
        alias = tmp_path / "operator-link"
        alias.symlink_to(operator, target_is_directory=True)
        assert intake_main([*verify, "--stage-module-draft-registration", str(alias / "patch")]) == 0
        assert (operator / "patch").read_bytes() == b"synthetic patch\n"
    else:
        rejected = tmp_path / "unapproved.patch"
        with pytest.raises(SystemExit) as no_approval:
            intake_main([*verify[:-2], "--stage-module-draft-registration", str(rejected)])
        assert no_approval.value.code == 2
        assert not rejected.exists()
        assert "--approval" in capsys.readouterr().err

        def refuse_patch(*args, **kwargs):
            wrong_registry = b'MODULES = frozenset({\n    "party",\n})\n'
            return module_registration.register_module(wrong_registry, checked["module"], set(checked["requires"]))

        with monkeypatch.context() as context:
            context.setattr(module_registration, "build_patch", refuse_patch)
            refuse_stage(tmp_path / "invalid.patch", "working module registry differs")
        assert not (tmp_path / "invalid.patch").exists()

    assert approval.read_bytes() == approval_bytes
    assert not (source / "patch").exists()
    assert output.read_bytes() == b"synthetic patch\n"

    changed = json.loads(approval.read_bytes())
    changed["signatures"].pop("ontology-owner")
    approval.write_text(json.dumps(changed), encoding="utf-8")
    with pytest.raises(SystemExit) as denied:
        intake_main([*verify, "--stage-module-draft-registration", str(tmp_path / "denied.patch")])
    assert denied.value.code == 2
    assert not (tmp_path / "denied.patch").exists()
