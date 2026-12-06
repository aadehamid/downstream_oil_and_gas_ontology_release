"""Check the offline forms against the release's intake inputs."""

import json

import pytest

from ds_business_process.intake import classification, render_pack
from kpi_store.intake import answers, catalogue
from openpyxl import load_workbook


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
    assert {p.name for p in output.iterdir()} == render_pack.FILES
    saved = json.loads((output / "pick-lists.json").read_bytes())
    assert saved["lists"]["measure-natures"] == built["lists"]["measure-natures"]
    html = (output / render_pack.HTML).read_text()
    assert '"catalogue_version":"dsbp-1.0"' in html
    assert classification.MARKET in html
    assert "w3id.org/mpc/ontology" not in html
    book = load_workbook(output / render_pack.XLSX)
    try:
        assert len(book.sheetnames) >= len(catalogue.FORMS) + 2
        assert "Market" in {cell.value for sheet in book.worksheets for row in sheet.iter_rows() for cell in row}
    finally:
        book.close()
    record = answers.from_dict({"format": 1, "form": "kpi-intake", "catalogue_version": cat.version,
                               "answers": {"4.1": "yes", classification.MEASURE_NATURE: classification.MARKET}})
    assert record.answers[classification.MEASURE_NATURE] == classification.MARKET
    render_pack.render(source, index, output, verify=True)
    (output / render_pack.HTML).write_text("stale", encoding="utf-8")
    with pytest.raises(ValueError, match="intake pack is stale"):
        render_pack.render(source, index, output, verify=True)


@pytest.mark.parametrize("format", ["json", "xlsx"])
def test_check_command_checks_the_same_workflow_in_both_formats(tmp_path, monkeypatch, capsys, format):
    from ds_business_process.intake import check_answers
    from kpi_store.intake import picklists, workbook

    cat = classification.apply(catalogue.load(render_pack.HERE))
    example = render_pack.HERE / "examples" / "sample-blend-planning.process-map-request.json"
    intake = answers.read_json(example)
    parent, = intake.answers["P2"]
    built = {
        "release": cat.release,
        "versions": {"core": "1.0.0"},
        "lists": {name: [] for name in cat.ontology_lists},
    }
    built["lists"]["processes"] = [{"id": parent, "label": "Blend and certify finished fuels", "level": 2}]
    monkeypatch.setattr(render_pack.build_picklists, "build", lambda *args, **kwargs: built)
    pack = tmp_path / "intake"
    index = tmp_path / "index.json"
    render_pack.render(tmp_path, index, pack)
    filled = tmp_path / f"filled.{format}"
    args = [str(filled), "--source", str(tmp_path), "--index", str(index), "--pack", str(pack),
            "--form", intake.form]

    def save():
        if format == "json":
            filled.write_text(answers.dumps(intake), encoding="utf-8")
        else:
            book = workbook.build(cat, built["lists"], {}, others={intake.form: intake})
            workbook.save(book, filled)

    save()
    assert check_answers.main(args) == 0
    assert "the intake is complete and signed" in capsys.readouterr().out

    intake.sign_offs.pop("architect")
    save()
    assert check_answers.main(args) == 1
    assert "Architect has not signed" in capsys.readouterr().out

    (pack / picklists.FILE).write_text("{}", encoding="utf-8")
    with pytest.raises(SystemExit) as stale:
        check_answers.main(args)
    assert stale.value.code == 2
    assert "pick lists differ" in capsys.readouterr().err


def test_retired_answers_and_malformed_deployment_names_receive_findings():
    from kpi_store.intake import check

    cat = classification.apply(catalogue.load(render_pack.HERE))
    data = {"lists": {name: [] for name in cat.ontology_lists}}
    request = answers.Intake(form="reference-item", answers={"R2": "table", "R1": "operations.fuels.blend"})
    report = check.check(cat, data, request)
    assert not any("R1" in line for line in report.blocking)
    request.answers.update({"R1": "blend", "4.5": "yes"})
    report = check.check(cat, data, request)
    assert any("R1" in line and "catalog.schema.table" in line for line in report.blocking)
    assert any("4.5 is not an answer field" in line for line in report.blocking)
