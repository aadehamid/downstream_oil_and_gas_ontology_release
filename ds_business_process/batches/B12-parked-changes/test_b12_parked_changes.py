"""Tests for batch B12, the predecessor's parked-tree-change codes, written before the release files were rebuilt
(validation first, DSBP-DEC-0011).

* passages.csv lists 41 passages on 13 processes: every parked-tree-change code of the predecessor (PTC-001,
  PTC-001-B, PTC-002) in the core's texts, and the working file names the same passages give. It is refused when a
  row breaks its rules.
* On the core this batch builds, each passage is replaced, every one of its stated occurrences; no code or working
  file name of the slice is left in the core; every date the old passages gave is still in the new text.
* Check V5 falls by 20, from 1,051 to 1,031: every failure on a trace of the slice goes, and 12 literal failures are
  left, the ones this batch leaves on purpose.
* No IRI changes, no process is added or removed, and no migration-map row changes: each changed process's map row
  already carries its 1.2 IRI, where the removed code stays readable in 1.2's own text, so no map note is needed.
* Nothing else differs from B11's core: 13 processes change; 9 of them join the approved list, which held the other 4
  already; 556 processes, 19 citing nothing, as before.
* Checks V2 to V4 and V6 to V8 pass (V1 is left to its pinned test), and the taxonomy gate (DSBP-DEC-0045) holds.
* The release files are what build_candidate.py writes, byte for byte (DSBP-DEC-0050). This batch's test takes that
  comparison over from B11's.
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

_spec = importlib.util.spec_from_file_location("b12_build_candidate", HERE / "build_candidate.py")
b12 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(b12)

IGNORE = frozenset({SKOS.notation})
V5_BEFORE, V5_AFTER = 1051, 1031
PROCESSES = {f"DSBP-P-{n:06d}" for n in [4, 144, 145, 146, 149, 360, 363, 364, 366, 367, 368, 369, 687]}
ALREADY_APPROVED = {"DSBP-P-000144", "DSBP-P-000146", "DSBP-P-000149", "DSBP-P-000360"}
# The slice's traces: a parked-tree-change code, and the three working file names its passages give.
SLICE_TRACE = re.compile(r"PTC-\d|step3c-parked-tree-changes\.md|downstream_process_map\.json|ptc-001-tree-proposal\.md")
DATE = re.compile(r"20\d\d-\d\d-\d\d")


def none_count(g: rdflib.Graph) -> int:
    return sum(1 for s in d.processes(g) if not any(g.objects(s, DCTERMS.source)))


@pytest.fixture(scope="module")
def baseline():
    return d.load(d.BASELINE_CORE)


@pytest.fixture(scope="module")
def b11():
    return b12.B11.build()


@pytest.fixture(scope="module")
def built():
    return b12.build()


@pytest.fixture(scope="module")
def passages():
    return b12.read_passages()


def test_the_list_is_the_slice(passages):
    assert len(passages) == 41
    assert {r["id"] for r in passages} == PROCESSES
    assert sum(int(r["count"]) for r in passages) == 47


def test_each_passage_is_replaced(built, passages):
    g = built[0]
    for r in passages:
        s = URIRef(d.NEW_PROC + r["id"])
        text = " ".join(str(o) for o in g.objects(s, b12.FIELDS[r["field"]]))
        assert r["old"] not in text, (r["id"], r["field"])
        assert text.count(r["new"]) >= int(r["count"]), (r["id"], r["field"])


def test_each_new_passage_keeps_the_old_ones_dates_and_carries_no_trace(passages):
    for r in passages:
        assert DATE.findall(r["old"]) == DATE.findall(r["new"]), r["id"]
        assert not SLICE_TRACE.search(r["new"]), r["id"]
        assert not d.TRACE_FILE.search(r["new"]) and not d.TRACE_CODE.search(r["new"]), r["id"]
        assert not [t for t, rx, _ in d.read_terms() if rx.search(r["new"])], r["id"]


def test_no_literal_of_the_core_keeps_a_trace_of_the_slice(built):
    """V5 reports one trace per literal, so a file name behind a code shows only once the code is gone; this reads the
    literals themselves."""
    g = built[0]
    kept = sorted({d.local_id(str(s)) for s, _, o in g if isinstance(o, Literal) and SLICE_TRACE.search(str(o))})
    assert kept == []


def test_v5_falls_by_the_stated_count(b11, built):
    before, after = d.company_neutral(b11[0]), d.company_neutral(built[0])
    assert len(before) == V5_BEFORE
    assert len(after) == V5_AFTER
    assert set(after) < set(before), "B12 adds no V5 failure"
    gone = set(before) - set(after)
    assert len(gone) == 20
    assert all("carries the working trace 'PTC-" in f for f in gone)
    assert {f.split(" ")[1] for f in gone} == PROCESSES
    assert not [f for f in after if "carries the working trace" in f]


def test_the_v5_failures_left_on_literals_are_the_ones_left_on_purpose(built):
    """What stays needs new sources or rewording (company practice or a 10-K cited in a scope note, the core's title
    and description, the reference-model assumption), or is the namespace, which is the owner's (DSBP-DEC-0040)."""
    left = [f for f in d.company_neutral(built[0]) if not f.startswith("V5: the IRI ")]
    assert len(left) == 12
    assert {f.split(" ")[1] for f in left} == {"DSBP-P-000114", "DSBP-P-000347", "DSBP-P-000359", "DSBP-P-000360",
                                               "DSBP-P-000365", "DSBP-P-000473", "DSBP-P-000657", "core",
                                               "reference-model-assumption"}


def test_the_iris_do_not_change(b11, built):
    assert d.processes(b11[0]) == d.processes(built[0])
    assert len(d.processes(built[0])) == 556
    subjects = lambda g: {s for s in g.subjects() if isinstance(s, URIRef)}  # noqa: E731
    assert subjects(b11[0]) == subjects(built[0])


def test_no_map_row_changes(b11, built):
    assert b11[1] == built[1]
    by_new = {r["new_iri"]: r for r in built[1] if r["new_iri"]}
    for cid in PROCESSES:
        assert by_new[d.NEW_PROC + cid]["baseline_iri"], cid


def test_only_the_passages_and_change_notes_change_from_b11(b11, built):
    g0, g1 = b11[0], built[0]
    diff = set(g0) ^ set(g1)
    assert {d.local_id(str(t[0])) for t in diff} == PROCESSES
    assert {t[1] for t in diff} <= set(b12.FIELDS.values()) | {SKOS.changeNote}
    for cid in PROCESSES:
        note = Literal(f"Revised by batch B12 under {b12.DECISION}.", lang="en")
        assert note in set(g1.objects(URIRef(d.NEW_PROC + cid), SKOS.changeNote)), cid


def test_the_counts(b11, built):
    rows = {r["new_iri"]: r for r in built[1] if r["new_iri"]}
    local = lambda cids: {d.local_id(rows[d.NEW_PROC + c]["baseline_iri"]) for c in cids}  # noqa: E731
    assert built[2] == b11[2] | local(PROCESSES)
    assert local(PROCESSES) & b11[2] == local(ALREADY_APPROVED)
    assert len(built[2] - b11[2]) == 9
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
    row = next(line for line in register.splitlines() if line.startswith(f"| {b12.DECISION} |"))
    decision = row.split(" | ")[2]
    endings = (" Proposed (delegated under DSBP-DEC-0040), pending the independent review.",
               " Decided (delegated under DSBP-DEC-0040).")
    assert decision.endswith(endings), "the decision cell's status sentence"
    if decision.endswith(endings[1]):
        assert "Independent reviewer (" in row, "a decided row quotes the independent review"
    assert "passages.csv" in decision


# The list is refused when a row breaks its rules ------------------------------------------------------------------

def write(tmp_path, rows, columns=None):
    path = tmp_path / "passages.csv"
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=columns or b12.COLUMNS, lineterminator="\n", extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    return path


@pytest.mark.parametrize("field, value, message", [
    ("id", "CM-1-2-3", "not a neutral process ID"),
    ("id", "cadence", "not a neutral process ID"),
    ("field", "prefLabel", "unknown field"),
    ("new", "", "old and a different new"),
    ("new", "same", "old and a different new"),
    ("count", "0", "whole number of 1 or more"),
    ("count", "two", "whole number of 1 or more"),
    ("reason", " ", "needs its reason"),
])
def test_a_broken_row_is_refused(tmp_path, passages, field, value, message):
    row = dict(passages[0], **{field: value})
    if value == "same":
        row["new"] = row["old"]
    with pytest.raises(ValueError, match=message):
        b12.read_passages(write(tmp_path, [row]))


@pytest.mark.parametrize("new", ["(CM-1-1-4, PTC-002)", "verified against downstream_process_map.json,"])
def test_a_row_whose_new_passage_keeps_a_trace_is_refused(tmp_path, passages, new):
    with pytest.raises(ValueError, match="still carries"):
        b12.read_passages(write(tmp_path, [dict(passages[0], new=new)]))


def test_a_row_that_drops_a_date_is_refused(tmp_path, passages):
    row = next(r for r in passages if "2026-09-18" in r["old"])
    with pytest.raises(ValueError, match="dates"):
        b12.read_passages(write(tmp_path, [dict(row, new=row["new"].replace("2026-09-18", "that day"))]))


def test_two_rows_for_one_passage_are_refused(tmp_path, passages):
    with pytest.raises(ValueError, match="two rows change"):
        b12.read_passages(write(tmp_path, [passages[0], passages[0]]))


def test_a_file_with_other_columns_is_refused(tmp_path, passages):
    with pytest.raises(ValueError, match="the columns are"):
        b12.read_passages(write(tmp_path, passages, ["id", "field", "old", "new", "reason"]))


@pytest.mark.parametrize("change, message", [
    ({"id": "DSBP-P-999999"}, "not a process"),
    ({"old": "not in the text"}, "occurs 0 times"),
    ({"count": "1"}, "occurs 3 times"),
])
def test_a_row_that_does_not_match_b11s_core_is_refused(b11, passages, change, message):
    g, rows, _ = b11
    g = rdflib.Graph() + g
    bad = [dict(next(r for r in passages if r["id"] == "DSBP-P-000364"), **change)]
    with pytest.raises(ValueError, match=message):
        b12.apply(g, [dict(r) for r in rows], bad)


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
