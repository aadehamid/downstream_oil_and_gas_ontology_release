"""Tests for batch B10, the label review, written before the release files were rebuilt (validation first,
DSBP-DEC-0011).

* labels.csv lists the nine processes whose labels B7's definition review left to the label review, each with its
  label in B9's core and its new label, and is refused when a row breaks its rules.
* On the core this batch builds, each of the nine has its new label, keeps its old label as its prior preferred
  label, and keeps its IRI; its map row is marked relabeled, with the decision in its note.
* notes.csv replaces the three scope-note passages that named a relabeled process by its old label, and nothing else.
* Nothing else differs from B9's core: 11 processes change and join the approved list; 556 processes, 19 citing
  nothing, as before.
* Checks V2 to V4 and V6 to V8 pass (V1 is left to its pinned test), and the taxonomy gate (DSBP-DEC-0045) holds.
* The release files are what build_candidate.py writes, byte for byte (DSBP-DEC-0050). This batch's test takes that
  comparison over from B9's.
"""
from __future__ import annotations

import csv
import importlib.util
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import rdflib
from rdflib import Literal, URIRef
from rdflib.namespace import DCTERMS, SKOS

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "validation"))
import dsbp_checks as d  # noqa: E402

_spec = importlib.util.spec_from_file_location("b10_build_candidate", HERE / "build_candidate.py")
b10 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(b10)

IGNORE = frozenset({SKOS.notation})

EXPECTED = {
    "DSBP-P-000693": ("Measure Pipeline Throughput and Bill Transportation", "Bill Pipeline Transportation Services"),
    "DSBP-P-000696": ("Account for Terminal Throughput and Bill Services", "Bill Terminal Services"),
    "DSBP-P-000699": ("Manage Marine Service Agreements and Billing", "Manage Marine Transportation Agreements"),
    "DSBP-P-000692": ("Schedule and Operate Pipeline Movements", "Schedule Pipeline Shipments"),
    "DSBP-P-000703": ("Define Turnaround Scope and Business Impacts", "Plan Turnaround Scope"),
    "DSBP-P-000705": ("Monitor Execution and Manage Commercial Impacts", "Monitor Turnaround Execution"),
    "DSBP-P-000295": ("Actualizations", "Record Actual Quantities on Trades"),
    "DSBP-P-000698": ("Manage Marine Fleet Availability", "Manage Marine Fleet"),
    "DSBP-P-000706": ("Coordinate Restart and Return-to-Service Assumptions", "Estimate Return-to-Service Dates"),
}
NOTE_PROCESSES = {"DSBP-P-000698", "DSBP-P-000707", "DSBP-P-000305"}


def proc(local: str) -> URIRef:
    return URIRef(d.NEW_PROC + local)


def none_count(g: rdflib.Graph) -> int:
    return sum(1 for s in d.processes(g) if not any(g.objects(s, DCTERMS.source)))


@pytest.fixture(scope="module")
def baseline():
    return d.load(d.BASELINE_CORE)


@pytest.fixture(scope="module")
def b9():
    return b10.B9.build()


@pytest.fixture(scope="module")
def built():
    return b10.build()


@pytest.fixture(scope="module")
def labels():
    return b10.read_labels()


@pytest.fixture(scope="module")
def notes():
    return b10.read_notes()


def test_the_list_is_the_nine_labels(labels):
    assert {r["id"]: (r["label"], r["new_label"]) for r in labels} == EXPECTED


def test_each_relabeled_process_has_its_new_label_and_keeps_its_old_one(built):
    g = built[0]
    for cid, (old, new) in EXPECTED.items():
        s = proc(cid)
        assert [str(o) for o in g.objects(s, SKOS.prefLabel)] == [new], cid
        assert Literal(old, lang="en") in set(g.objects(s, d.CORE.priorPreferredLabel)), cid


def test_the_iris_do_not_change(b9, built):
    assert d.processes(b9[0]) == d.processes(built[0])
    assert len(d.processes(built[0])) == 556


def test_each_relabeled_processs_map_row_is_marked(b9, built):
    before = {r["new_iri"]: r for r in b9[1] if r["new_iri"]}
    after = {r["new_iri"]: r for r in built[1] if r["new_iri"]}
    for cid in EXPECTED:
        b, a = before[d.NEW_PROC + cid], after[d.NEW_PROC + cid]
        assert a["baseline_iri"] == b["baseline_iri"] and a["new_iri"] == b["new_iri"]
        assert b["status"] == "retained", cid
        assert a["status"] == "relabeled", cid
        assert a["note"] == (f"{b['note']}; relabeled (DSBP-DEC-0081)" if b["note"] else "relabeled (DSBP-DEC-0081)")


def test_no_other_map_row_changes(b9, built):
    iris = {d.NEW_PROC + cid for cid in EXPECTED}
    assert [r for r in b9[1] if r["new_iri"] not in iris] == [r for r in built[1] if r["new_iri"] not in iris]
    assert len(built[1]) == len(b9[1])


def test_each_note_passage_is_replaced(built, notes):
    g = built[0]
    for r in notes:
        text = " ".join(str(o) for o in g.objects(proc(r["id"]), b10.NOTE_FIELDS[r["field"]]))
        assert r["old"] not in text and text.count(r["new"]) == 1, r["id"]


def test_no_text_still_names_a_relabeled_process_by_its_old_label(built):
    """Old labels long enough to be unambiguous; Actualizations is still the 1.2 name its narrower process's 1.2
    texts use, which the batch that rewrites 1.2's notes takes up."""
    g = built[0]
    texts = [str(o) for _, p, o in g if isinstance(o, Literal) and p != d.CORE.priorPreferredLabel]
    for cid, (old, _) in EXPECTED.items():
        if cid != "DSBP-P-000295":
            assert not [t for t in texts if old in t], old


def test_only_the_labels_and_notes_change_from_b9(b9, built):
    diff = set(b9[0]) ^ set(built[0])
    subjects = {t[0] for t in diff}
    assert subjects == {proc(c) for c in set(EXPECTED) | NOTE_PROCESSES}
    allowed = {SKOS.prefLabel, d.CORE.priorPreferredLabel, SKOS.changeNote, SKOS.scopeNote}
    assert {t[1] for t in diff} <= allowed


def test_the_counts(b9, built):
    rows = {r["new_iri"]: r for r in built[1] if r["new_iri"]}
    changed = {d.local_id(rows[str(s)]["baseline_iri"]) for s in {t[0] for t in set(b9[0]) ^ set(built[0])}}
    # The figures the README and DSBP-DEC-0081 state: 9 relabeled and 3 with a note passage, 11 in all, since Manage
    # Marine Fleet is both; every one of the 11 joins the approved list, since none was on it.
    assert len(changed) == 11
    assert built[2] == b9[2] | changed
    assert len(built[2] - b9[2]) == 11
    assert none_count(built[0]) == 19


def test_the_built_core_passes_the_release_checks(baseline, built):
    g, rows, approved = built
    assert d.nothing_lost(baseline, rows, g) == []
    assert d.only_approved_changed(baseline, g, rows, approved, IGNORE) == []
    assert d.structure(g) == []
    assert d.evidence(baseline, g, rows) == []
    assert d.relationships_kept(baseline, g, rows) == []


def java_works() -> bool:
    if shutil.which("java") is None:
        return False
    try:
        return subprocess.run(["java", "-version"], capture_output=True, timeout=60).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def test_the_built_core_passes_v8(built):
    pytest.importorskip("owlready2")
    if not java_works():
        pytest.skip("HermiT needs Java")
    assert d.logic(built[0]) == []


def test_this_batchs_files_name_no_company_system():
    """The owner's rule: no company system name anywhere in the release, the migration map included."""
    terms = [(t, rx) for t, rx, kind in d.read_terms() if kind == "system"]
    for path in sorted(HERE.iterdir()):
        if path.is_file() and path.suffix in {".md", ".csv", ".py"}:
            text = path.read_text(encoding="utf-8")
            assert [t for t, rx in terms if rx.search(text)] == [], path.name


def test_the_decision_is_recorded_as_delegated():
    register = (HERE.parents[1] / "registers" / "decision-register.md").read_text(encoding="utf-8")
    row = next(line for line in register.splitlines() if line.startswith(f"| {b10.DECISION} |"))
    decision = row.split(" | ")[2]
    endings = (" Proposed (delegated under DSBP-DEC-0040), pending the independent review.",
               " Decided (delegated under DSBP-DEC-0040).")
    assert decision.endswith(endings), "the decision cell's status sentence"
    if decision.endswith(endings[1]):
        assert "Independent reviewer (Claude Fable 5.2" in row, "a decided row quotes the independent review"
    assert "labels.csv" in decision


# The lists are refused when a row breaks their rules ----------------------------------------------------------------

def write(tmp_path, name, rows, columns):
    path = tmp_path / name
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=columns, lineterminator="\n", extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    return path


@pytest.mark.parametrize("field, value, message", [
    ("id", "CM-1-2-3", "not a neutral process ID"),
    ("new_label", "Actualizations", "differs from the old one"),
    ("new_label", " ", "differs from the old one"),
    ("reason", " ", "needs its reason"),
])
def test_a_broken_label_row_is_refused(tmp_path, labels, field, value, message):
    rows = [dict(r) for r in labels if r["id"] == "DSBP-P-000295"]
    rows[0][field] = value
    with pytest.raises(ValueError, match=message):
        b10.read_labels(write(tmp_path, "labels.csv", rows, b10.LABEL_COLUMNS))


def test_two_rows_for_one_process_are_refused(tmp_path, labels):
    rows = [labels[0], dict(labels[0], new_label="Something Else")]
    with pytest.raises(ValueError, match="two rows relabel"):
        b10.read_labels(write(tmp_path, "labels.csv", rows, b10.LABEL_COLUMNS))


def test_two_rows_with_one_new_label_are_refused(tmp_path, labels):
    rows = [labels[0], dict(labels[1], new_label=labels[0]["new_label"])]
    with pytest.raises(ValueError, match="same new label"):
        b10.read_labels(write(tmp_path, "labels.csv", rows, b10.LABEL_COLUMNS))


def test_a_labels_file_with_other_columns_is_refused(tmp_path, labels):
    with pytest.raises(ValueError, match="the columns are"):
        b10.read_labels(write(tmp_path, "labels.csv", labels, ["id", "label", "new_label"]))


@pytest.mark.parametrize("field, value, message", [
    ("id", "DSBP-P-29", "not a neutral process ID"),
    ("field", "prefLabel", "unknown field"),
    ("new", "", "old and a different new"),
    ("reason", "", "needs its reason"),
])
def test_a_broken_note_row_is_refused(tmp_path, notes, field, value, message):
    rows = [dict(notes[0], **{field: value})]
    with pytest.raises(ValueError, match=message):
        b10.read_notes(write(tmp_path, "notes.csv", rows, b10.NOTE_COLUMNS))


@pytest.mark.parametrize("change, message", [
    ({"label": "Wrong Label"}, "labels it"),
    ({"id": "DSBP-P-999999"}, "not a process"),
    ({"new_label": "Perform Actualizations"}, "another process"),
])
def test_a_label_row_that_does_not_match_b9s_core_is_refused(b9, labels, change, message):
    g, rows, _ = b9
    g = rdflib.Graph() + g
    rows = [dict(r) for r in rows]
    bad = [dict(next(r for r in labels if r["id"] == "DSBP-P-000295"), **change)]
    with pytest.raises(ValueError, match=message):
        b10.apply(g, rows, bad, [])


def test_a_note_passage_not_found_once_is_refused(b9, notes):
    g, rows, _ = b9
    g = rdflib.Graph() + g
    rows = [dict(r) for r in rows]
    bad = [dict(notes[2], old="not in the note")]
    with pytest.raises(ValueError, match="occurs 0 times"):
        b10.apply(g, rows, [], bad)


# The taxonomy gate (DSBP-DEC-0045), with B7's list of known failures ------------------------------------------------

TAXONOMY = HERE.parents[2] / "skills" / "ontology" / "scripts" / "check_taxonomy.py"
KNOWN = HERE.parent / "B7-sources" / "taxonomy-known.csv"
CODE_PROPERTIES = (str(d.CORE.evidenceRow), str(d.CORE.sourceRow), str(DCTERMS.identifier))


def taxonomy_failures(graph: rdflib.Graph, tmp_path) -> list[str]:
    path = tmp_path / "candidate.ttl"
    graph.serialize(path, format="turtle")
    out = subprocess.run([sys.executable, str(TAXONOMY), *(f"--code-property={c}" for c in CODE_PROPERTIES), str(path)],
                         capture_output=True, text=True)
    fails = [line[len("FAIL "):] for line in out.stdout.splitlines() if line.startswith("FAIL ")]
    assert out.returncode == (1 if fails else 0), out.stderr
    return fails


def test_the_core_fails_check_taxonomy_only_where_listed(built, tmp_path):
    with KNOWN.open(encoding="utf-8") as fh:
        known = list(csv.DictReader(fh))
    got = {row["id"]: 0 for row in known}
    unlisted = []
    for failure in taxonomy_failures(built[0], tmp_path):
        hits = [row["id"] for row in known if re.fullmatch(row["pattern"], failure)]
        if len(hits) == 1:
            got[hits[0]] += 1
        else:
            unlisted.append(failure)
    assert unlisted == []
    assert got == {row["id"]: int(row["count"]) for row in known}


# The applied batch: the release files are what build_candidate.py writes, byte for byte (DSBP-DEC-0050) -----------

RELEASE = HERE.parents[1]
RELEASE_FILES = {"--out": RELEASE / "ontology" / "core" / "core.ttl",
                 "--map-out": RELEASE / "migration" / "core-process-map.csv",
                 "--approved-out": RELEASE / "migration" / "core-approved.txt"}


@pytest.fixture(scope="module")
def fresh_build(tmp_path_factory):
    out = tmp_path_factory.mktemp("fresh")
    paths = {flag: out / path.name for flag, path in RELEASE_FILES.items()}
    subprocess.run([sys.executable, str(HERE / "build_candidate.py"),
                    *[x for flag, path in paths.items() for x in (flag, str(path))]], check=True, cwd=HERE)
    return paths


@pytest.mark.parametrize("flag", sorted(RELEASE_FILES))
def test_the_release_file_is_what_the_script_writes(fresh_build, flag):
    assert RELEASE_FILES[flag].read_bytes() == fresh_build[flag].read_bytes()


def test_the_release_map_has_its_columns_and_unix_line_ends():
    data = RELEASE_FILES["--map-out"].read_bytes()
    assert data.splitlines()[0] == b"baseline_iri,new_iri,status,note"
    assert b"\r" not in data


def test_the_release_approved_list_is_the_batch_list(built):
    assert d.read_approved(RELEASE_FILES["--approved-out"]) == built[2]


def test_b3s_approved_list_is_gone():
    assert not (RELEASE / "migration" / "core-b3-approved.txt").exists()
