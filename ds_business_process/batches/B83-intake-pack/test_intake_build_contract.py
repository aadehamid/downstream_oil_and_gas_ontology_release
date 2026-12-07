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
    built["lists"]["measure-natures"] = [{"id": classification.MARKET, "label": "Market"}]
    built["lists"]["roles"] = [{"id": "urn:role:reviewer", "label": "Reviewer", "group": "Role register"}]
    monkeypatch.setattr(render_pack.build_picklists, "build", lambda *args, **kwargs: built)
    source = tmp_path / "package"
    source.mkdir()
    index = source / "package-index.json"
    index.write_text("{}", encoding="utf-8")
    return source, index, tmp_path / "intake", built


@pytest.mark.parametrize(("field", "value"), [
    ("allowBlank", False),
    ("showErrorMessage", True),
    ("formula1", '"unexpected list"'),
    ("formula2", '"unexpected"'),
])
def test_pack_verifier_rejects_changed_dropdown_behavior(selection, field, value):
    source, index, output, _ = selection
    render_pack.render(source, index, output)
    render_pack.render(source, index, output, verify=True)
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


@pytest.mark.parametrize("failure", [OSError, KeyboardInterrupt])
def test_failed_pack_build_leaves_no_partial_output(selection, monkeypatch, failure):
    source, index, output, _ = selection
    before = set(source.parent.iterdir())

    def fail_save(book, path):
        path.write_bytes(b"incomplete workbook")
        raise failure("The workbook write stopped.")

    with monkeypatch.context() as failed:
        failed.setattr(workbook, "save", fail_save)
        with pytest.raises(failure, match="workbook write stopped"):
            render_pack.render(source, index, output)
    assert not output.exists()
    assert set(source.parent.iterdir()) == before

    render_pack.render(source, index, output)
    render_pack.render(source, index, output, verify=True)


@pytest.mark.parametrize("name", [
    "Analysis </script><script>fixture()</script> & review",
    "Analysis </SCRIPT><script>fixture()</script> & review",
    "Analysis <!--<script>fixture() & review",
])
def test_offline_form_keeps_choice_text_inside_its_json_block(selection, name):
    source, index, output, built = selection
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


def test_verify_rejects_an_edited_workbook_cell(selection):
    source, index, output, _ = selection
    render_pack.render(source, index, output)
    path = output / render_pack.XLSX
    book = load_workbook(path)
    try:
        book["Start"]["A7"] = "Changed operating instructions"
        book.save(path)
    finally:
        book.close()
    before = path.read_bytes()
    with pytest.raises(ValueError, match="intake workbook differs"):
        render_pack.render(source, index, output, verify=True)
    assert path.read_bytes() == before


def test_build_refuses_an_existing_pack_before_staging(selection, monkeypatch):
    source, index, output, _ = selection
    render_pack.render(source, index, output)
    before = {path.relative_to(output): path.read_bytes() for path in output.rglob("*") if path.is_file()}

    def unexpected_save(*args):
        pytest.fail("The build tried to write over an existing pack.")

    monkeypatch.setattr(workbook, "save", unexpected_save)
    with pytest.raises(ValueError, match="new output directory"):
        render_pack.render(source, index, output)
    assert before == {path.relative_to(output): path.read_bytes() for path in output.rglob("*") if path.is_file()}


@pytest.mark.parametrize("name", [render_pack.XLSX, "examples"])
def test_pack_verification_rejects_linked_contents(selection, name):
    source, index, output, _ = selection
    render_pack.render(source, index, output)
    path = output / name
    external = output.parent / f"external-{name}"
    path.rename(external)
    before = ({item.name: item.read_bytes() for item in external.iterdir()}
              if external.is_dir() else external.read_bytes())
    try:
        path.symlink_to(external, target_is_directory=external.is_dir())
    except OSError:
        pytest.skip("This workstation does not allow symlinks.")
    with pytest.raises(ValueError, match="regular file|inventory differs"):
        render_pack.render(source, index, output, verify=True)
    with pytest.raises(ValueError, match="new output directory"):
        render_pack.render(source, index, output)
    after = ({item.name: item.read_bytes() for item in external.iterdir()}
             if external.is_dir() else external.read_bytes())
    assert after == before and path.is_symlink()


def test_build_refuses_an_example_name_that_escapes_the_pack(selection, monkeypatch):
    source, index, output, built = selection
    built["versions"]["kpi"] = "1.0.0"
    built["lists"]["measures"] = [{"id": "urn:measure:example", "notation": "DSBP-M-000032"}]
    verifier = render_pack.build_picklists.package_index()
    read = verifier.read_regular

    def invalid_example(path):
        raw = read(path)
        if path == render_pack.HERE / render_pack.measure_examples.SPEC:
            return raw.replace(b'file = "crack-spreads-pricing"', b'file = "../../escaped"', 1)
        return raw

    monkeypatch.setattr(verifier, "read_regular", invalid_example)
    monkeypatch.setattr(render_pack.build_picklists, "package_index", lambda: verifier)
    before = set(output.parent.iterdir())
    with pytest.raises(ValueError, match="Invalid measure example filename"):
        render_pack.render(source, index, output)
    assert set(output.parent.iterdir()) == before
