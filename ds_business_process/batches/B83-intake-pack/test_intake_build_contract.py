"""Verify the shipped form payload and workbook before distributing an intake pack."""

import json

import pytest
from openpyxl import load_workbook

from ds_business_process.intake import catalogue, classification, render_pack, workbook


@pytest.fixture
def selection(tmp_path, monkeypatch):
    cat = classification.apply(catalogue.load())
    built = {
        "release": cat.release, "commit": "a" * 40,
        "versions": {"core": "1.0.0"},
        "lists": {name: [] for name in cat.ontology_lists},
    }
    monkeypatch.setattr(render_pack.build_picklists, "build", lambda *args, **kwargs: built)
    source = tmp_path / "package"
    source.mkdir()
    index = source / "package-index.json"
    index.write_text("{}", encoding="utf-8")
    return source, index, tmp_path / "intake", built


@pytest.mark.parametrize(("field", "value"), [
    ("allowBlank", False),
    ("showErrorMessage", True),
    ("formula2", '"unexpected"'),
])
def test_pack_verifier_rejects_changed_dropdown_behavior(selection, field, value):
    source, index, output, _ = selection
    render_pack.render(source, index, output)
    path = output / render_pack.XLSX
    book = load_workbook(path)
    try:
        rule = next(rule for sheet in book.worksheets for rule in sheet.data_validations.dataValidation)
        assert getattr(rule, field) != value
        setattr(rule, field, value)
        book.save(path)
    finally:
        book.close()
    altered = path.read_bytes()
    with pytest.raises(ValueError, match="intake workbook differs"):
        render_pack.render(source, index, output, verify=True)
    assert path.read_bytes() == altered


def test_failed_pack_build_leaves_no_partial_output(selection, monkeypatch):
    source, index, output, _ = selection
    before = set(source.parent.iterdir())

    def fail_save(book, path):
        path.write_bytes(b"incomplete workbook")
        raise OSError("The destination is full.")

    with monkeypatch.context() as failed:
        failed.setattr(workbook, "save", fail_save)
        with pytest.raises(OSError, match="destination is full"):
            render_pack.render(source, index, output)
    assert not output.exists()
    assert set(source.parent.iterdir()) == before

    render_pack.render(source, index, output)
    render_pack.render(source, index, output, verify=True)


def test_offline_form_keeps_choice_text_inside_its_json_block(selection):
    source, index, output, built = selection
    name = 'Analysis </script><script>fixture()</script> & review'
    built["lists"]["measure-natures"] = [{"id": classification.MARKET, "label": name}]
    render_pack.render(source, index, output)
    raw = (output / render_pack.HTML).read_bytes()
    assert b"\r" not in raw
    html = raw.decode("utf-8")
    assert name not in html
    block = html.split('type="application/json">', 1)[1].split("</script>", 1)[0]
    form = json.loads(block)
    assert form["lists"]["measure-natures"][0]["label"] == name
    assert form["built_from"] == built["versions"]
    assert len(form["forms"]) == 6
