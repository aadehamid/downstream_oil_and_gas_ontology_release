"""Check label edits against the working source tables and output guards."""

import pytest
from rdflib import Literal
from rdflib.namespace import SKOS

from ds_business_process.intake import source_patch
from ds_business_process.intake.__main__ import main as intake_main


MEASURE = "https://w3id.org/ds-bp/ontology/measure/DSBP-M-000101"


@pytest.fixture
def staged_tables(tmp_path):
    tables = source_patch.INPUTS
    inputs = tmp_path / tables
    inputs.mkdir(parents=True)
    (inputs / "measure-ids.csv").write_bytes(b"key,notation\nfirst,DSBP-M-000101\n")
    researched = tables / "measures.csv"
    adopted = tables.parent / "adopted-measures.csv"
    for path in (researched, adopted):
        (tmp_path / path).write_bytes(b"key,name,status\n")
    return tmp_path, researched, adopted


def proposal(old="Existing name", new="Updated name"):
    return {"subject": MEASURE, "changes": [{
        "predicate": str(SKOS.prefLabel), "remove": [Literal(old, lang="en").n3()],
        "add": [Literal(new, lang="en").n3()],
    }]}


@pytest.mark.parametrize("adopted", [False, True])
def test_rename_targets_one_ready_row_and_preserves_other_bytes(staged_tables, adopted):
    checkout, researched, adopted_path = staged_tables
    target = adopted_path if adopted else researched
    original = b"key,name,status\nfirst,Existing name,ready\nsecond,Existing name,ready\n"
    (checkout / target).write_bytes(original)
    relative, before, after, old, new = source_patch.rename_source(checkout, proposal())
    assert relative == target
    assert before == original
    assert after == original.replace(b"first,Existing name", b"first,Updated name")
    assert str(old) == "Existing name" and str(new) == "Updated name"
    assert (checkout / target).read_bytes() == original
    patch = source_patch.patch_file(relative, before, after)
    assert b"-first,Existing name,ready\n+first,Updated name,ready\n" in patch


def test_rename_refuses_ambiguous_or_outdated_source_rows(staged_tables):
    checkout, researched, adopted = staged_tables
    row = b"key,name,status\nfirst,A different name,ready\n"
    (checkout / researched).write_bytes(row)
    with pytest.raises(ValueError, match="differs from the value"):
        source_patch.rename_source(checkout, proposal())
    (checkout / adopted).write_bytes(row)
    with pytest.raises(ValueError, match="one ready row"):
        source_patch.rename_source(checkout, proposal())


def test_rename_refuses_a_non_label_change(staged_tables):
    checkout, _, _ = staged_tables
    document = proposal()
    document["changes"][0]["predicate"] = str(SKOS.definition)
    with pytest.raises(ValueError, match="handles one measure label change"):
        source_patch.rename_source(checkout, document)


def test_stage_requires_an_approval_and_saved_plan(tmp_path, capsys):
    with pytest.raises(SystemExit) as wrong:
        intake_main(["check", "answers.json", "--source", ".", "--index", "index.json",
                     "--pack", ".", "--stage-source-patch", str(tmp_path / "change.patch")])
    assert wrong.value.code == 2
    assert "--stage-source-patch requires --approval and a saved plan" in capsys.readouterr().err
    assert not (tmp_path / "change.patch").exists()


def test_source_staging_records_composite_edits_without_private_answers(tmp_path):
    import json

    path = tmp_path / source_patch.TERM_CHANGES
    path.parent.mkdir(parents=True)
    path.write_bytes(b"[]\n")
    document = proposal()
    document["changes"].append({"predicate": str(SKOS.altLabel), "remove": [], "add": ['"Other name"@en']})
    document["signOffStatements"] = {"architect": "Private sign-off"}
    relative, before, after = source_patch.edit_source(tmp_path, document, "a" * 64, "b" * 64, "TRAINING-1")
    assert relative == source_patch.TERM_CHANGES
    assert before == b"[]\n"
    assert json.loads(after) == [{"proposal": "a" * 64, "approval": "b" * 64, "decision": "TRAINING-1",
                                  "subject": MEASURE, "changes": document["changes"]}]
    assert path.read_bytes() == before


def test_later_rename_uses_the_existing_term_change_register(tmp_path):
    import json

    path = tmp_path / source_patch.TERM_CHANGES
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps([{"subject": MEASURE}]), encoding="utf-8")
    relative, _, after = source_patch.edit_source(tmp_path, proposal(), "a" * 64, "b" * 64, "TRAINING-1")
    assert relative == source_patch.TERM_CHANGES
    assert len(json.loads(after)) == 2


def test_stage_definition_requires_and_preserves_reviewed_public_evidence(tmp_path):
    import json

    register = tmp_path / source_patch.TERM_CHANGES
    register.parent.mkdir(parents=True)
    register.write_text("[]\n", encoding="utf-8")
    document = proposal()
    document["changes"][0]["predicate"] = str(SKOS.definition)
    with pytest.raises(ValueError, match="requires its approved public evidence"):
        source_patch.edit_source(tmp_path, document, "a" * 64, "b" * 64, "TRAINING-1")
    evidence = {"source": "https://example.com/table", "locator": "Table 2, Definition", "superseded": []}
    document["definitionEvidence"] = evidence
    relative, _, proposed = source_patch.edit_source(tmp_path, document, "a" * 64, "b" * 64, "TRAINING-1")
    assert relative == source_patch.TERM_CHANGES
    assert json.loads(proposed)[0]["definitionEvidence"] == evidence


def test_rename_for_an_intake_addition_uses_the_change_register(tmp_path):
    import json

    path = tmp_path / source_patch.TERM_CHANGES
    path.parent.mkdir(parents=True)
    path.write_bytes(b"[]\n")
    (tmp_path / source_patch.MEASURE_ADDITIONS).write_text(
        json.dumps([{"notation": MEASURE.rsplit("/", 1)[-1]}]), encoding="utf-8")
    relative, before, after = source_patch.edit_source(
        tmp_path, proposal(), "a" * 64, "b" * 64, "TRAINING-1")
    assert relative == source_patch.TERM_CHANGES
    assert before == b"[]\n"
    assert json.loads(after)[0]["subject"] == MEASURE


def map_folder(root, files):
    folder = root / source_patch.PROJECT / "migration"
    folder.mkdir(parents=True)
    for name, data in files.items():
        (folder / name).write_bytes(data)
    return folder


def test_a_commit_that_holds_the_migration_map_is_used_as_it_is(tmp_path):
    checkout = tmp_path / "source"
    restored = map_folder(checkout, {"core-approved.txt": b"commit\n", "skills-source.json": b"{}\n"})
    local = map_folder(tmp_path / "local", {"core-approved.txt": b"local\n", "kpi-approved.txt": b"local\n"})
    assert source_patch.require_migration_map(checkout, local) == ""
    assert sorted(p.name for p in restored.iterdir()) == ["core-approved.txt", "skills-source.json"]
    assert (restored / "core-approved.txt").read_bytes() == b"commit\n"


def test_a_later_commit_takes_the_local_map_and_the_patch_says_so(tmp_path):
    checkout = tmp_path / "source"
    restored = map_folder(checkout, {"skills-source.json": b"commit receipt\n"})
    local_files = {"core-approved.txt": b"local\n", "core-process-map.csv": b"baseline_iri,new_iri\n",
                   "skills-source.json": b"local receipt\n"}
    local = map_folder(tmp_path / "local", {**local_files, ".DS_Store": b"finder\n"})
    assert source_patch.require_migration_map(checkout, local) == source_patch.LOCAL_MAP
    assert source_patch.LOCAL_MAP == "Migration map: the local copy, not the selected commit\n"
    # Only the map's files are copied: the receipt stays the commit's own, and a dot file stays behind.
    assert {p.name: p.read_bytes() for p in restored.iterdir()} == {
        **local_files, "skills-source.json": b"commit receipt\n"}
    assert {p.name: p.read_bytes() for p in local.iterdir()} == {**local_files, ".DS_Store": b"finder\n"}


def test_a_patch_stops_with_the_reason_when_neither_holds_the_map(tmp_path):
    from ds_business_process.validation import migration_map

    checkout = tmp_path / "source"
    map_folder(checkout, {"skills-source.json": b"{}\n"})
    local = map_folder(tmp_path / "local", {"skills-source.json": b"{}\n"})
    with pytest.raises(ValueError, match="neither the selected commit nor this checkout holds it") as stopped:
        source_patch.require_migration_map(checkout, local)
    assert migration_map.REASON in str(stopped.value)
    assert sorted(p.name for p in (checkout / source_patch.PROJECT / "migration").iterdir()) == ["skills-source.json"]

