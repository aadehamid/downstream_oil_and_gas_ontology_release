"""Verify trace coverage and avoid equating historical preferred labels with current aliases."""

from collections import Counter
import csv
from hashlib import sha256
from pathlib import Path
import runpy
import subprocess
import sys

import pytest
from rdflib import Graph, Literal, URIRef
from rdflib.namespace import OWL, RDF, SKOS

from ds_business_process.validation.dsbp_checks import read_terms

HERE = Path(__file__).resolve().parent
BUILD = runpy.run_path(str(HERE / "build_trace.py"))
TOOLS = BUILD["FILES_MAP"]
REPO, BASELINE = BUILD["REPO"], BUILD["BASELINE"]
ORIGINAL_DIR = BUILD["ORIGINAL_DIR"]
LEDGER = BUILD["PROJECT"] / "migration/historical-label-trace-files.csv"


def test_every_table_row_has_a_verified_role():
    with (HERE / "label-trace.csv").open(newline="", encoding="utf-8") as stream:
        reader = csv.DictReader(stream)
        assert reader.fieldnames == list(BUILD["TRACE_FIELDS"])
        rows = list(reader)
    latest = (row for row in rows if row["predecessor_path"].endswith("label-dispositions-v1.2.csv"))
    assert Counter(row["label_role"] for row in latest) == {"alias": 75, "prior": 25, "alias-on-merge-survivor": 4}
    assert len(rows) == 298
    assert len({(row["predecessor_path"], row["data_row"]) for row in rows}) == len(rows)
    assert (HERE / "label-trace.csv").read_bytes() == BUILD["build"]().encode("utf-8")


def test_the_five_archives_match_exact_git_receipts_and_ledger():
    BUILD["verify_archive"]()
    with (HERE / "history.csv").open(newline="", encoding="utf-8") as stream:
        receipts = list(csv.DictReader(stream))
    modes = {path: mode for path, mode in TOOLS["baseline_modes"](REPO).items() if path.startswith(ORIGINAL_DIR)}
    assert len(receipts) == len(modes) == 5
    assert {item["predecessor_path"] for item in receipts} == set(modes)
    for item in receipts:
        path = item["predecessor_path"]
        assert modes[path].decode("ascii") == item["git_mode"]
        assert sha256(TOOLS["committed_blob"](REPO, BASELINE, path)).hexdigest() == item["sha256"]
    ledger = TOOLS["collect"]([LEDGER])
    resolved, missing, findings = TOOLS["audit"](ledger, set(modes), REPO)
    assert not missing and not findings
    assert resolved == ledger and len(resolved) == 5
    successor = (HERE / "README.md").relative_to(REPO).as_posix()
    for row in resolved:
        assert (row["target_path"], row["disposition"], row["kind"]) == (successor, "superseded", "excluded")
        assert row["basis"] == "DSBP-DEC-0262 (file exclusion awaits owner approval)"
        assert not any(row[field] for field in TOOLS["COLUMNS"][-4:])
    combined = "".join(path.read_text(encoding="utf-8") for path in (
        HERE / "README.md", HERE / "history.csv", HERE / "label-trace.csv", LEDGER, *sorted(HERE.glob("*.py")),
    ))
    assert not any(pattern.search(combined) for _, pattern, _ in read_terms()), "Company term in label trace"


def test_trace_keeps_prior_labels_distinct_and_refuses_ambiguous_matches():
    current = BUILD["DS"]["process/DSBP-P-999999"]
    scheme = BUILD["DS"]["modules/core"]
    previous = BUILD["OLD_PROCESSES"] + "example"
    mapping = {previous: {"new_iri": str(current), "status": "relabeled"}}
    rows = [{"concept_slug": "example", "historical_label": "Example previous label"}]
    graph = Graph()
    graph.add((scheme, RDF.type, OWL.Ontology))
    graph.add((scheme, RDF.type, SKOS.ConceptScheme))
    graph.add((current, RDF.type, SKOS.Concept))
    graph.add((current, SKOS.inScheme, scheme))
    graph.add((current, SKOS.notation, Literal("DSBP-P-999999")))
    graph.add((current, BUILD["DS"].taxonomyLevel, Literal(2)))
    graph.add((current, SKOS.prefLabel, Literal("Example current label", lang="en")))
    label = Literal("Example previous label", lang="en")
    graph.add((current, BUILD["DS"].priorPreferredLabel, label))
    runner = BUILD["trace_rows"]
    assert list(runner("example.csv", rows, mapping, graph, {}))[0][-1] == "prior"
    graph.add((current, SKOS.altLabel, label))
    with pytest.raises(ValueError, match="Expected one verified label role"):
        list(runner("example.csv", rows, mapping, graph, {}))


@pytest.mark.parametrize("defect", ["source identity returns", "old predicate", "survivor alias missing",
                                    "excluded target assigned", "survivor is root", "preferred label missing",
                                    "structural anchor", "extra label", "deprecated survivor"])
def test_trace_refuses_a_broken_merge(defect):
    project = BUILD["PROJECT"]
    graph = Graph().parse(project / "ontology/core/core.ttl")
    merged = BUILD["read_merges"]()
    name = "label-dispositions-v1.2.csv"
    rows = BUILD["label_rows"](name)
    row = next(value for value in rows if BUILD["OLD_PROCESSES"] + value["concept_slug"] in merged)
    previous = BUILD["OLD_PROCESSES"] + row["concept_slug"]
    survivor = merged[previous]
    mapping = {previous: {"new_iri": "", "status": "excluded", "note": "Approved merge"}}
    runner = BUILD["trace_rows"]
    assert list(runner(name, [row], mapping, graph, merged))[0][-2:] == (survivor, "alias-on-merge-survivor")
    if defect == "source identity returns":
        graph.add((URIRef(previous), RDF.type, SKOS.Concept))
    elif defect == "old predicate":
        graph.add((URIRef(survivor), URIRef(previous), Literal("Unexpected old predicate")))
    elif defect == "survivor is root":
        graph.set((URIRef(survivor), BUILD["DS"].taxonomyLevel, Literal(0)))
    elif defect == "preferred label missing":
        graph.remove((URIRef(survivor), SKOS.prefLabel, None))
    elif defect == "structural anchor":
        graph.add((URIRef(survivor), BUILD["DS"].conceptKind, BUILD["DS"]["concept-kind/structural-anchor"]))
    elif defect == "extra label":
        graph.add((URIRef(survivor), SKOS.prefLabel, Literal("Another label", lang="fr")))
    elif defect == "deprecated survivor":
        graph.add((URIRef(survivor), OWL.deprecated, Literal(True)))
    elif defect == "survivor alias missing":
        label = Literal(row["historical_label"], lang="en")
        graph.remove((URIRef(survivor), SKOS.altLabel, label))
        graph.add((URIRef(survivor), SKOS.altLabel, Literal(str(label), lang="fr")))
    else:
        mapping[previous]["new_iri"] = survivor
    with pytest.raises(ValueError, match="Inconsistent excluded process|Unexpected predecessor IRI|Expected one verified label role|Expected a non-root process|Unexpected current deprecation state"):
        list(runner(name, [row], mapping, graph, merged))


def test_archive_verifier_refuses_a_bad_receipt(tmp_path, monkeypatch):
    history = (HERE / "history.csv").read_text(encoding="utf-8")
    (tmp_path / "history.csv").write_text(history.replace("100644", "100755", 1), encoding="utf-8")
    verify = BUILD["verify_archive"]
    monkeypatch.setitem(verify.__globals__, "HERE", tmp_path)
    with pytest.raises(ValueError, match="receipts differ"):
        verify()


def test_archive_rows_require_the_owner_exclusion_list():
    rows = TOOLS["collect"]([LEDGER])
    with pytest.raises(ValueError, match="owner's approved exclusion list"):
        TOOLS["verify_owner_exclusions"](rows, REPO, BASELINE, set())


def test_owner_gate_rejects_a_partial_committed_exclusion_list(monkeypatch):
    verify = TOOLS["verify_owner_exclusions"]
    rows = TOOLS["collect"]([LEDGER])
    signed_path = TOOLS["APPROVED_EXCLUSIONS"]
    partial = TOOLS["map_text"](rows[:-1]).encode("utf-8")
    monkeypatch.setitem(verify.__globals__, "committed_blob", lambda repo, commit, path: partial)
    with pytest.raises(ValueError, match="approved exclusion list differs"):
        verify(rows, REPO, BASELINE, {signed_path})


def test_archive_verifier_refuses_an_unapproved_ledger_change(tmp_path, monkeypatch):
    text = LEDGER.read_text(encoding="utf-8")
    altered = tmp_path / LEDGER.name
    altered.write_text(text.replace("file exclusion awaits owner approval", "owner approved", 1), encoding="utf-8")
    verify = BUILD["verify_archive"]
    monkeypatch.setitem(verify.__globals__, "LEDGER", altered)
    with pytest.raises(ValueError, match="ledger differs"):
        verify()


@pytest.mark.parametrize(("replacement", "message"), [
    (lambda data: data.replace("key,baseline_id,change", "key,change,baseline_id", 1), "columns"),
    (lambda data: data + "short,merge\n", "Malformed"),
    (lambda data: data.replace(",DSBP-P-000310,,", ", ,,", 1), "approved destination"),
    (lambda data: data.replace(",CM-1-2-4-1-13,", ", CM-1-2-4-1-13,", 1), "approved destination"),
    (lambda data: data.replace(",DSBP-DEC-0114 ", ",not DSBP-DEC-0114 ", 1), "approved destination"),
    (lambda data: data.replace(",merge,", ", merged,", 1), "Unrecognized"),
    (lambda data: data.splitlines(keepends=True)[0], "merge roster"),
])
def test_merge_approval_table_rejects_bad_input(tmp_path, monkeypatch, replacement, message):
    run = BUILD["read_merges"]
    path = tmp_path / "expected-changes.csv"
    text = BUILD["MERGE_APPROVALS"].read_text(encoding="utf-8")
    path.write_text(replacement(text), encoding="utf-8")
    monkeypatch.setitem(run.__globals__, "MERGE_APPROVALS", path)
    with pytest.raises(ValueError, match=message):
        run()


def test_archive_verifier_rejects_a_duplicate_in_a_second_shard(tmp_path, monkeypatch):
    ledger = tmp_path / LEDGER.name
    ledger.write_bytes(LEDGER.read_bytes())
    (tmp_path / "duplicate-files.csv").write_bytes(LEDGER.read_bytes())
    verify = BUILD["verify_archive"]
    monkeypatch.setitem(verify.__globals__, "LEDGER", ledger)
    with pytest.raises(ValueError, match="only in its own ledger"):
        verify()


def test_verify_rejects_an_altered_trace(tmp_path, monkeypatch, capsys):
    main = BUILD["main"]
    monkeypatch.setattr(sys, "argv", ["build_trace.py", "--verify"])
    for helper in ("verify_archive", "verify_protected_text"):
        monkeypatch.setitem(main.__globals__, helper, lambda: None)
    monkeypatch.setitem(main.__globals__, "HERE", tmp_path)
    (tmp_path / "label-trace.csv").write_bytes((HERE / "label-trace.csv").read_bytes() + b"\n")
    with pytest.raises(SystemExit) as error:
        main()
    assert error.value.code == 1
    result = capsys.readouterr()
    assert "trace differs from the current Core" in result.err
    assert not result.out


@pytest.mark.parametrize("defect", ["nonlabel predecessor in Core", "nonlabel survivor absent"])
def test_full_merge_roster_validates_processes_outside_the_label_tables(defect):
    graph = Graph().parse(BUILD["PROJECT"] / "ontology/core/core.ttl")
    with (BUILD["PROJECT"] / "migration/core-process-map.csv").open(encoding="utf-8", newline="") as stream:
        mapping = {row["baseline_iri"]: row for row in csv.DictReader(stream)}
    labelled = {BUILD["OLD_PROCESSES"] + row["concept_slug"]
               for name in BUILD["LABEL_FILES"] for row in BUILD["label_rows"](name)}
    merges = BUILD["read_merges"]()
    predecessor = next(uri for uri in merges if uri not in labelled)
    survivor = URIRef(merges[predecessor])
    if defect == "nonlabel predecessor in Core":
        graph.add((survivor, URIRef(predecessor), Literal("Synthetic predicate")))
        reason = "Unexpected predecessor IRI"
    else:
        graph.remove((survivor, SKOS.notation, None))
        reason = "needs non-empty text"
    with pytest.raises(ValueError, match=reason):
        BUILD["verify_merges"](graph, mapping, merges)


def test_build_rejects_duplicate_current_process_identity(tmp_path, monkeypatch):
    build = BUILD["build"]
    migration = tmp_path / "migration"
    migration.mkdir()
    with (BUILD["PROJECT"] / "migration/core-process-map.csv").open(encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream)
        fields = reader.fieldnames
        rows = list(reader)
    first, second = [row for row in rows if row["new_iri"]][:2]
    second["new_iri"] = first["new_iri"]
    with (migration / "core-process-map.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fields)
        writer.writeheader()
        writer.writerows(rows)
    monkeypatch.setitem(build.__globals__, "PROJECT", tmp_path)
    with pytest.raises(ValueError, match="repeats a current identity"):
        build()


@pytest.mark.parametrize("stage", ["commit", "archive", "protected text", "build"])
def test_verify_stops_when_a_validation_stage_fails(stage, monkeypatch, capsys):
    main = BUILD["main"]
    globals_ = main.__globals__
    monkeypatch.setattr(sys, "argv", ["build_trace.py", "--verify"])

    def reject(*args):
        if stage == "commit":
            raise subprocess.CalledProcessError(128, ["git"])
        raise ValueError(f"Synthetic {stage} failure")

    monkeypatch.setitem(globals_["FILES_MAP"], "verify_commit", reject if stage == "commit" else lambda *args: None)
    for key, step in (("verify_archive", "archive"), ("verify_protected_text", "protected text"), ("build", "build")):
        monkeypatch.setitem(globals_, key, reject if stage == step else lambda: "")
    with pytest.raises(SystemExit) as error:
        main()
    assert error.value.code == 1
    result = capsys.readouterr()
    assert ("Could not read the protected predecessor" if stage == "commit"
            else f"Synthetic {stage} failure") in result.err
    assert not result.out


def test_verify_cli_checks_the_actual_trace():
    result = subprocess.run(
        [sys.executable, str(HERE / "build_trace.py"), "--verify"], capture_output=True, text=True, check=True
    )
    assert "ledger and trace agree" in result.stdout
    assert not result.stderr


@pytest.mark.parametrize(("field", "artifact"), [
    ("historical_label", "README.md"), ("rationale", "history.csv"),
    ("reviewer_rationale", "label-trace.csv"), ("rename_note", "historical-label-trace-files.csv"),
    ("archived_report", "build_trace.py"),
])
def test_verifier_refuses_protected_text_without_echoing_it(tmp_path, monkeypatch, field, artifact):
    verify = BUILD["verify_protected_text"]
    if field == "historical_label":
        original = "A short synthetic former label"
        excerpt = "A short, synthetic former label"
    else:
        original = "The full synthetic fixture includes thirteen distinctive words which may appear and then continues"
        excerpt = "synthetic fixture includes thirteen distinctive words, which may appear and"
    monkeypatch.setitem(verify.__globals__, "label_rows", lambda name: [] if field == "archived_report" else [
        {field: original},
    ])
    monkeypatch.setitem(verify.__globals__, "original", lambda name: (
        original.encode("utf-8") if field == "archived_report" else b""
    ))
    monkeypatch.setitem(verify.__globals__, "HERE", tmp_path)
    monkeypatch.setitem(verify.__globals__, "LEDGER", tmp_path / LEDGER.name)
    for name in ("README.md", "history.csv", "label-trace.csv", LEDGER.name, "build_trace.py"):
        (tmp_path / name).write_text("", encoding="utf-8")
    verify()
    (tmp_path / artifact).write_text(excerpt.upper(), encoding="utf-8")
    with pytest.raises(ValueError, match="Protected historical label or rationale") as error:
        verify()
    assert artifact in str(error.value)
    assert excerpt.casefold() not in str(error.value).casefold()
