"""Tests for batch B11, the predecessor's working traces, written before the release files were rebuilt (validation
first, DSBP-DEC-0011).

* passages.csv lists 80 passages: every change-proposal code of the predecessor in 51 processes' texts, one script
  name in an editorial note, and the predecessor's working file names in 25 module properties' citations. It is
  refused when a row breaks its rules.
* On the core this batch builds, each passage is replaced once; no change-proposal code or working file name of the
  slice is left in the core; every decision date the old passages gave is still in the new text.
* Check V5 falls by 76, from 1,127 to 1,051: 75 literals pass, one of which failed twice (a code and a file name).
  Five scope notes lose their code but still fail, on a company passage that waits for a public source. The failures
  left are the ones this batch leaves on purpose, and no literal of the core keeps a trace of the slice.
* No IRI changes, no process is added or removed, and no migration-map row changes: each changed process's map row
  already carries its 1.2 IRI, where the removed code stays readable in 1.2's own text, so no map note is needed.
* Nothing else differs from B10's core: 52 processes and 25 properties change; 36 of the processes and the 25
  properties join the approved list, which held the other 16 already; 556 processes, 19 citing nothing, as before.
* Checks V2 to V4 and V6 to V8 pass (V1 is left to its pinned test), and the taxonomy gate (DSBP-DEC-0045) holds.
* The release files are what build_candidate.py writes, byte for byte (DSBP-DEC-0050). This batch's test takes that
  comparison over from B10's.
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

_spec = importlib.util.spec_from_file_location("b11_build_candidate", HERE / "build_candidate.py")
b11 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(b11)

IGNORE = frozenset({SKOS.notation})
V5_BEFORE, V5_AFTER = 1127, 1051
PROPERTIES = {"apqcMappingDecision", "assuredBy", "cadence", "conceptKind", "constrainedBy", "dependsOnOutputOf",
              "enabledBy", "governanceStatus", "governedBy", "holdReason", "holdStatus", "informedBy", "keyInputFlow",
              "lifecycleStatus", "operatingMode", "plannedChildNote", "planningLevel", "precedes", "primaryOutputFlow",
              "primaryPurpose", "priorPreferredLabel", "requires", "responsibleDomain", "taxonomyLevel", "triggeredBy"}
PROCESSES = {f"DSBP-P-{n:06d}" for n in [213, 296, 347, 348, 349, 359, 360, 473, 484, 603, 636, 656, 657, 688,
                                          402, 403, 404, 405, 407, 408, 409, 410, 412, 413, 414, 415,
                                          417, 418, 419, 420, 422, 423, 424, 425, *range(690, 708)]}
# The slice's traces: a change-proposal code of the form MPC-Pnn, and the four working file names.
SLICE_TRACE = re.compile(r"MPC-P\d|step4-decisions\.md|verb-predicate-mapping-v2\.md|ledger-v2\.md|"
                         r"step3c-workbook-validate\.py|MPC-P03-transfer-coverage-gaps\.md")
DATE = re.compile(r"20\d\d-\d\d-\d\d")
# The processes whose only change is a scope note that loses its code but still fails V5 on a company passage, so none
# of their failures goes. DSBP-P-000347's scope note is the same, but its provenance's failure goes.
STILL_FAIL = {"DSBP-P-000359", "DSBP-P-000360", "DSBP-P-000473", "DSBP-P-000657"}


def none_count(g: rdflib.Graph) -> int:
    return sum(1 for s in d.processes(g) if not any(g.objects(s, DCTERMS.source)))


@pytest.fixture(scope="module")
def baseline():
    return d.load(d.BASELINE_CORE)


@pytest.fixture(scope="module")
def b10():
    return b11.B10.build()


@pytest.fixture(scope="module")
def built():
    return b11.build()


@pytest.fixture(scope="module")
def passages():
    return b11.read_passages()


def test_the_list_is_the_slice(passages):
    assert len(passages) == 80
    assert {r["id"] for r in passages} == PROCESSES | PROPERTIES
    assert len(PROCESSES) == 52 and len(PROPERTIES) == 25


def test_each_passage_is_replaced_once(built, passages):
    g = built[0]
    for r in passages:
        s = b11.subject(g, r["id"])
        text = " ".join(str(o) for o in g.objects(s, b11.FIELDS[r["field"]]))
        assert r["old"] not in text, (r["id"], r["field"])
        assert text.count(r["new"]) >= 1, (r["id"], r["field"])


def test_each_new_passage_keeps_the_old_ones_dates_and_carries_no_trace(passages):
    for r in passages:
        assert DATE.findall(r["old"]) == DATE.findall(r["new"]), r["id"]
        assert not SLICE_TRACE.search(r["new"]), r["id"]
        assert not d.TRACE_FILE.search(r["new"]) and not d.TRACE_CODE.search(r["new"]), r["id"]
        assert not [t for t, rx, _ in d.read_terms() if rx.search(r["new"])], r["id"]


def test_no_trace_of_the_slice_is_left_on_the_changed_subjects(built):
    g = built[0]
    for local in PROCESSES | PROPERTIES:
        s = b11.subject(g, local)
        texts = [str(o) for o in g.objects(s, None) if isinstance(o, Literal)]
        assert not [t for t in texts if SLICE_TRACE.search(t)], local


def test_v5_falls_by_the_stated_count(b10, built):
    before, after = d.company_neutral(b10[0]), d.company_neutral(built[0])
    assert len(before) == V5_BEFORE
    assert len(after) == V5_AFTER
    assert set(after) < set(before), "B11 adds no V5 failure"
    gone = set(before) - set(after)
    assert len(gone) == 76
    named = {f.split(" ")[1] for f in gone}
    assert named == PROCESSES - STILL_FAIL | PROPERTIES
    assert len(named) == 73
    notes = STILL_FAIL | {"DSBP-P-000347"}
    still = [f for f in after if f.split(" ")[1] in notes and f.endswith(" contains 'MPC'")]
    assert sorted(still) == [f"V5: {cid} skos:scopeNote contains 'MPC'" for cid in sorted(notes)]


def test_the_v5_failures_left_on_literals_are_the_ones_left_on_purpose(built):
    """What stays needs new sources or rewording (company practice, a 10-K cited in a note, PTC codes, the core's
    title), or is the namespace, which is the owner's (DSBP-DEC-0040)."""
    left = [f for f in d.company_neutral(built[0]) if not f.startswith("V5: the IRI ")]
    assert len(left) == 32


def test_no_literal_of_the_core_keeps_a_trace_of_the_slice(built):
    """V5's messages name the company term, not the code, so this reads the literals themselves. No subject keeps a
    code or file name of the slice on purpose."""
    g = built[0]
    kept = sorted({d.local_id(str(s)) for s, _, o in g if isinstance(o, Literal) and SLICE_TRACE.search(str(o))})
    assert kept == []


def test_the_iris_do_not_change(b10, built):
    assert d.processes(b10[0]) == d.processes(built[0])
    assert len(d.processes(built[0])) == 556
    subjects = lambda g: {s for s in g.subjects() if isinstance(s, URIRef)}  # noqa: E731
    assert subjects(b10[0]) == subjects(built[0])


def test_no_map_row_changes(b10, built):
    """Each changed process's map row already carries its 1.2 IRI, and 1.2's own text keeps the removed code, so the
    trace back stays without a map note."""
    assert b10[1] == built[1]
    by_new = {r["new_iri"]: r for r in built[1] if r["new_iri"]}
    for cid in PROCESSES:
        assert by_new[d.NEW_PROC + cid]["baseline_iri"], cid


def test_only_the_passages_and_change_notes_change_from_b10(b10, built):
    g0, g1 = b10[0], built[0]
    diff = set(g0) ^ set(g1)
    assert {d.local_id(str(t[0])) for t in diff} == PROCESSES | PROPERTIES
    assert {t[1] for t in diff} <= set(b11.FIELDS.values()) | {SKOS.changeNote}
    for cid in PROCESSES:
        note = Literal(f"Revised by batch B11 under {b11.DECISION}.", lang="en")
        assert note in set(g1.objects(URIRef(d.NEW_PROC + cid), SKOS.changeNote)), cid
    for local in PROPERTIES:
        assert not any(g1.objects(b11.subject(g1, local), SKOS.changeNote)), local


def test_the_counts(b10, built):
    rows = {r["new_iri"]: r for r in built[1] if r["new_iri"]}
    procs = {d.local_id(rows[d.NEW_PROC + c]["baseline_iri"]) for c in PROCESSES}
    assert built[2] == b10[2] | procs | PROPERTIES
    assert not PROPERTIES & b10[2]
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
    row = next(line for line in register.splitlines() if line.startswith(f"| {b11.DECISION} |"))
    decision = row.split(" | ")[2]
    endings = (" Proposed (delegated under DSBP-DEC-0040), pending the independent review.",
               " Decided (delegated under DSBP-DEC-0040).")
    assert decision.endswith(endings), "the decision cell's status sentence"
    if decision.endswith(endings[1]):
        assert "Independent reviewer (" in row, "a decided row quotes the independent review"
    assert "passages.csv" in decision


# The list is refused when a row breaks its rules ------------------------------------------------------------------

def write(tmp_path, rows):
    path = tmp_path / "passages.csv"
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=b11.COLUMNS, lineterminator="\n", extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    return path


@pytest.mark.parametrize("field, value, message", [
    ("id", "CM-1-2-3", "not a neutral process ID or a property name"),
    ("field", "prefLabel", "unknown field"),
    ("new", "", "old and a different new"),
    ("new", "same", "old and a different new"),
    ("reason", " ", "needs its reason"),
])
def test_a_broken_row_is_refused(tmp_path, passages, field, value, message):
    row = dict(passages[0], **{field: value})
    if value == "same":
        row["new"] = row["old"]
    with pytest.raises(ValueError, match=message):
        b11.read_passages(write(tmp_path, [row]))


def test_a_row_whose_new_passage_keeps_a_trace_is_refused(tmp_path, passages):
    row = next(r for r in passages if r["id"] == "cadence")
    with pytest.raises(ValueError, match="still carries"):
        b11.read_passages(write(tmp_path, [dict(row, new="step4-decisions.md, question 6,")]))


def test_a_row_that_drops_a_date_is_refused(tmp_path, passages):
    row = next(r for r in passages if r["id"] == "DSBP-P-000296")
    with pytest.raises(ValueError, match="dates"):
        b11.read_passages(write(tmp_path, [dict(row, new=", by the decision.")]))


def test_two_rows_for_one_passage_are_refused(tmp_path, passages):
    with pytest.raises(ValueError, match="two rows change"):
        b11.read_passages(write(tmp_path, [passages[0], passages[0]]))


def test_a_file_with_other_columns_is_refused(tmp_path, passages):
    path = tmp_path / "passages.csv"
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["id", "field", "old", "new"], lineterminator="\n", extrasaction="ignore")
        w.writeheader()
        w.writerows(passages)
    with pytest.raises(ValueError, match="the columns are"):
        b11.read_passages(path)


@pytest.mark.parametrize("change, message", [
    ({"id": "DSBP-P-999999"}, "not a process or property"),
    ({"id": "noSuchProperty"}, "not a process or property"),
    ({"old": "not in the text"}, "occurs 0 times"),
])
def test_a_row_that_does_not_match_b10s_core_is_refused(b10, passages, change, message):
    g, rows, _ = b10
    g = rdflib.Graph() + g
    rows = [dict(r) for r in rows]
    bad = [dict(next(r for r in passages if r["id"] == "DSBP-P-000296"), **change)]
    with pytest.raises(ValueError, match=message):
        b11.apply(g, rows, bad)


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
