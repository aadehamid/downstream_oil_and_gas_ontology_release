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
