"""Verify the shipped form payload and workbook before distributing an intake pack."""

import json
from pathlib import Path
import re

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


def test_pack_links_the_guide_to_the_generated_form(selection):
    source, index, output, _ = selection
    render_pack.render(source, index, output)

    guide = (output / render_pack.page.GUIDE).read_text(encoding="utf-8")
    form = (output / render_pack.HTML).read_text(encoding="utf-8")
    assert f'href="{render_pack.HTML}"' in guide
    assert 'href="README.md"' not in guide
    script = form.split('<script id="intake-data" type="application/json">', 1)[1].split("</script>", 1)[0]
    assert json.loads(script)["guide"] == render_pack.page.GUIDE
    render_pack.render(source, index, output, verify=True)


def test_pack_readmes_only_link_to_shipped_local_files(selection):
    source, index, output, _ = selection
    render_pack.render(source, index, output)

    for name in ("README.md", "examples/updates/README.md"):
        document = output / name
        contents = document.read_text(encoding="utf-8")
        assert "relative to the 1.0 source checkout" in contents
        assert "`ds_business_process/HOW-TO-UPDATE.md#change-the-owning-graph`" in contents
        for target in re.findall(r"\]\(([^\s)]+)\)", contents):
            path = target.split("#", 1)[0]
            if path and "://" not in path:
                local = (document.parent / Path(path)).resolve()
                assert local.is_relative_to(output) and local.exists(), (name, target)

    intake_readme = (output / "README.md").read_text(encoding="utf-8")
    examples = (output / "examples/updates/README.md").read_text(encoding="utf-8")
    assert "[offline guide](how-to-use-the-form.html)" in intake_readme
    assert "[signed process-map procedure](../../README.md#" in examples
    render_pack.render(source, index, output, verify=True)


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
    assert "<" not in block and "&" not in block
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
        book.save(path)
        render_pack.render(source, index, output, verify=True)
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


@pytest.mark.parametrize(("name", "error"), [
    (render_pack.XLSX, "Expected a regular file"),
    (render_pack.HTML, "Expected a regular file"),
    ("examples", "regular examples directory"),
    ("examples/onboarding/specialist/draft", "regular examples directory"),
])
def test_pack_verification_rejects_linked_contents(selection, name, error):
    source, index, output, _ = selection
    render_pack.render(source, index, output)
    path = output / name
    external = output.parent / f"external-{path.name}"
    path.rename(external)

    def content():
        if external.is_file():
            return external.read_bytes()
        return {item.relative_to(external): item.read_bytes() for item in external.rglob("*") if item.is_file()}

    before = content()
    try:
        path.symlink_to(external, target_is_directory=external.is_dir())
    except OSError:
        pytest.skip("This workstation does not allow symlinks.")
    with pytest.raises(ValueError, match=error):
        render_pack.render(source, index, output, verify=True)
    with pytest.raises(ValueError, match="new output directory"):
        render_pack.render(source, index, output)
    assert content() == before and path.is_symlink()


@pytest.mark.parametrize("name", [b'"../../../escaped"', b'"/escaped"', b'"UpperCase"', b'""', b'1'])
def test_build_refuses_an_example_name_that_escapes_the_pack(selection, monkeypatch, name):
    source, index, output, built = selection
    built["versions"]["kpi"] = "1.0.0"
    built["lists"]["measures"] = [{"id": "urn:measure:example", "notation": "DSBP-M-000032"}]
    verifier = render_pack.build_picklists.package_index()
    read = verifier.read_regular

    def invalid_example(path):
        raw = read(path)
        if path == render_pack.HERE / render_pack.measure_examples.SPEC:
            original = b'file = "crack-spreads-pricing"'
            assert raw.count(original) == 1
            return raw.replace(original, b"file = " + name)
        return raw

    monkeypatch.setattr(verifier, "read_regular", invalid_example)
    monkeypatch.setattr(render_pack.build_picklists, "package_index", lambda: verifier)
    before = set(output.parent.iterdir())
    with pytest.raises(ValueError, match="Invalid measure example filename"):
        render_pack.render(source, index, output)
    assert set(output.parent.iterdir()) == before



def test_pack_rejects_a_link_at_the_destination(selection):
    source, index, output, _ = selection
    actual = output.parent / "actual-intake"
    render_pack.render(source, index, actual)
    before = {path.relative_to(actual): path.read_bytes() for path in actual.rglob("*") if path.is_file()}
    try:
        output.symlink_to(actual, target_is_directory=True)
    except OSError:
        pytest.skip("This workstation does not allow symlinks.")
    for verify in (False, True):
        with pytest.raises(ValueError, match="Output would replace a protected input"):
            render_pack.render(source, index, output, verify=verify)
    assert output.is_symlink()
    assert before == {path.relative_to(actual): path.read_bytes() for path in actual.rglob("*") if path.is_file()}


def test_pack_verifies_with_a_filled_kpi_example(selection, monkeypatch):
    source, index, output, built = selection
    built["versions"]["kpi"] = "1.0.0"
    role = "https://w3id.org/ds-bp/ontology/measure-role/analysis"
    built["lists"]["measures"] = [
        {"id": "urn:measure:example", "notation": "DSBP-M-000009",
         "preferred_name": "Example market signal", "label": "Example market signal",
         "definition": "An example market signal for this pack.",
         "nature": classification.MARKET, "roles": [role], "process": "urn:process:observe",
         "informs": ["urn:process:review"]},
    ]
    built["lists"]["processes"] = [{"id": "urn:process:review", "label": "Review signal", "level": 2}]
    built["lists"]["measure-roles"] = [{"id": role, "label": "Analysis"}]
    verifier = render_pack.build_picklists.package_index()
    read = verifier.read_regular
    specification = b'''[[example]]
file = "market-signal"
measure = "DSBP-M-000009"
[example.answers]
"1.2" = "urn:process:review"
[example.role_reasons]
analysis = "The signal informs the planning review."
'''

    def with_example(path):
        return specification if path == render_pack.HERE / render_pack.measure_examples.SPEC else read(path)

    monkeypatch.setattr(verifier, "read_regular", with_example)
    monkeypatch.setattr(render_pack.build_picklists, "package_index", lambda: verifier)
    render_pack.render(source, index, output)
    render_pack.render(source, index, output, verify=True)
    filled = output / "examples" / "market-signal.xlsx"
    assert filled.is_file()
    data = json.loads(filled.with_suffix(".json").read_bytes())
    assert data["answers"]["2.1"] == "Example market signal"


@pytest.mark.parametrize("name", ["pick-lists.json", "catalogue.toml", "settings.toml"])
def test_pack_verification_refuses_stale_inputs_without_writing(selection, name):
    source, index, output, _ = selection
    render_pack.render(source, index, output)
    path = output / name
    changed = path.read_bytes() + b"\n"
    path.write_bytes(changed)
    with pytest.raises(ValueError, match=f"intake pack is stale: {name}"):
        render_pack.render(source, index, output, verify=True)
    assert path.read_bytes() == changed
