"""Check the supported KGCL syntax and its reversible text handling."""

import pytest

from ds_business_process.intake import kgcl
from ds_business_process.intake.__main__ import main


STATEMENTS = (
    "create exact synonym 'Today’s reading' for measure:daily",
    "remove synonym 'Earlier reading' for measure:daily",
    "change definition of measure:daily to 'The daily sample.'",
    "rename measure:daily from 'Old label' to 'New label'",
    "create edge measure:daily dsbp:informsProcess process:planning",
    "delete edge measure:daily dsbp:informsProcess process:review",
    "create node measure:daily 'Daily sample'",
    "add definition 'The daily sample.' to measure:daily",
)


def test_supported_statements_round_trip():
    changes = kgcl.read_lines("\n\n".join(STATEMENTS))
    assert [change.kind for change in changes] == list(kgcl.KINDS)
    assert changes[0].text == "Today's reading"
    assert kgcl.write_lines(changes) == "\n".join(STATEMENTS) + "\n"


def test_supported_statements_match_the_official_kgcl_renderer():
    parser = pytest.importorskip("kgcl_schema.grammar.parser")
    renderer = pytest.importorskip("kgcl_schema.grammar.render_operations")
    for line in STATEMENTS:
        written = kgcl.write_line(kgcl.read_line(line))
        assert renderer.render(parser.parse_statement(written)) == line


@pytest.mark.parametrize("value", ["", " padded", "padded ", "existing curly apostrophe ’", "new\nline", "a\\b"])
def test_unrepresentable_text_is_refused(value):
    with pytest.raises(ValueError):
        kgcl.write_line(kgcl.Change("create synonym", "measure:daily", text=value))


def test_cli_rejects_unknown_statement_before_writing_any_output(tmp_path, capsys):
    changes = tmp_path / "changes.kgcl"
    expected = "\n".join(STATEMENTS) + "\n"
    changes.write_text(expected, encoding="utf-8")
    assert main(["normalize-kgcl", str(changes)]) == 0
    assert capsys.readouterr().out == expected
    changes.write_text(expected + "obsolete measure:daily\n", encoding="utf-8")
    with pytest.raises(SystemExit) as refused:
        main(["normalize-kgcl", str(changes)])
    assert refused.value.code == 2
    result = capsys.readouterr()
    assert not result.out and "not a change this release applies" in result.err
