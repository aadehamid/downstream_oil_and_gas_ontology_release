"""Tests for batch B13, part 1 of the rewrite of 1.2's editorial notes, written before the release files were rebuilt
(validation first, DSBP-DEC-0011).

* passages.csv lists 4 passages on 4 processes: the earlier change that two scheme roots' notes name by its number, the
  abbreviation for a parked tree change on DSBP-P-000596, and the end of Develop Strategic Business Plan's provenance,
  which waited on a decision the owner has taken. holds.csv lists the one hold the batch lifts, Develop Strategic
  Business Plan's implementation hold. Each list is refused when a row breaks its rules.
* On the core this batch builds, each passage is replaced; no literal of the core names a change by a number sign and
  digits, so the stand-alone check's exception for the core is gone; DSBP-P-000144 carries no hold status and no hold
  reason, and no process carries the implementation hold; the hold-status code list itself stays.
* Check V5 does not change: 1,031 before and after.
* No IRI changes, no process is added or removed, and no migration-map row changes.
* Nothing else differs from B12's core: 4 processes change; 3 of them join the approved list, which held DSBP-P-000144
  already; 556 processes, 19 citing nothing, as before. Each changed literal is the old one with only its passage
  replaced; the hold reason removed is kept word for word in the provenance, which cites the decision that settled it;
  and the README's "Still open" counts are what this batch's core holds.
* Checks V2 to V4 and V6 to V8 pass (V1 is left to its pinned test), and the taxonomy gate (DSBP-DEC-0045) holds.
* The release files are what build_candidate.py writes, byte for byte (DSBP-DEC-0050). This batch's test takes that
  comparison over from B12's.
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
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE.parents[1] / "validation"))
import dsbp_checks as d  # noqa: E402

_spec = importlib.util.spec_from_file_location("b13_build_candidate", HERE / "build_candidate.py")
b13 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(b13)
_spec = importlib.util.spec_from_file_location("check_standalone", ROOT / "scripts" / "check_standalone.py")
cs = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(cs)

IGNORE = frozenset({SKOS.notation})
V5 = 1031
PROCESSES = {f"DSBP-P-{n:06d}" for n in [144, 596, 676, 677]}
ALREADY_APPROVED = {"DSBP-P-000144"}
HELD = URIRef(d.NEW_PROC + "DSBP-P-000144")
NUMBER_SIGN = "\x23"  # the number sign, written by its code so this file names no reference number
DATE = re.compile(r"20\d\d-\d\d-\d\d")
CORE_FILE = HERE.parents[1] / "ontology" / "core" / "core.ttl"


def none_count(g: rdflib.Graph) -> int:
    return sum(1 for s in d.processes(g) if not any(g.objects(s, DCTERMS.source)))


@pytest.fixture(scope="module")
def baseline():
    return d.load(d.BASELINE_CORE)


@pytest.fixture(scope="module")
def b12():
    return b13.B12.build()


@pytest.fixture(scope="module")
def built():
    return b13.build()


def passages_rows():
    return b13.read_passages()


@pytest.fixture(scope="module")
def passages():
    return passages_rows()


@pytest.fixture(scope="module")
def holds():
    return b13.read_holds()


def test_the_lists_are_the_slice(passages, holds):
    assert len(passages) == 4
    assert {r["id"] for r in passages} == PROCESSES
    assert sum(int(r["count"]) for r in passages) == 4
    assert [(r["id"], r["hold_status"], r["settled_by"]) for r in holds] == [
        ("DSBP-P-000144", "implementation-hold", "DSBP-DEC-0026")]


def test_the_number_sign_is_read_from_its_entity(passages):
    olds = [r["old"] for r in passages if NUMBER_SIGN + "31" in r["old"]]
    assert len(olds) == 2
    assert NUMBER_SIGN not in (HERE / "passages.csv").read_text(encoding="utf-8")


def test_each_passage_is_replaced(built, passages):
    g = built[0]
    for r in passages:
        s = URIRef(d.NEW_PROC + r["id"])
        text = " ".join(str(o) for o in g.objects(s, b13.FIELDS[r["field"]]))
        assert text.count(r["new"]) == int(r["count"]), (r["id"], r["field"])
        # A new passage may keep the old one and add to it, as DSBP-P-000144's does.
        assert r["old"] not in text.replace(r["new"], ""), (r["id"], r["field"])


def test_each_new_passage_keeps_the_old_ones_dates_and_carries_no_trace(passages):
    for r in passages:
        assert DATE.findall(r["old"]) == DATE.findall(r["new"]), r["id"]
        assert not cs._number_sign(r["new"]), r["id"]
        assert not re.search(r"\bPTC\b", r["new"]), r["id"]
        assert not d.TRACE_FILE.search(r["new"]) and not d.TRACE_CODE.search(r["new"]), r["id"]
        assert not [t for t, rx, _ in d.read_terms() if rx.search(r["new"])], r["id"]


def test_no_literal_names_a_change_by_its_number(built):
    g = built[0]
    found = sorted({d.local_id(str(s)) for s, _, o in g if isinstance(o, Literal) and cs._number_sign(str(o))})
    assert found == []
    assert not re.search(r"\bPTC\b", " ".join(str(o) for o in built[0].objects() if isinstance(o, Literal)))


def test_the_stand_alone_exception_for_the_core_is_gone():
    assert [p for p, _, _ in cs.read_exceptions() if p.startswith("ds_business_process/")] == []
    with CORE_FILE.open(encoding="utf-8") as fh:
        assert [n for n, line in enumerate(fh, 1) if cs._number_sign(line)] == []


def test_the_hold_is_lifted(b12, built):
    assert (HELD, d.CORE.holdStatus, None) in b12[0]
    assert (HELD, d.CORE.holdStatus, None) not in built[0]
    assert (HELD, d.CORE.holdReason, None) not in built[0]
    assert [s for s in d.processes(built[0]) if (s, d.CORE.holdStatus, None) in built[0]] == []
    hold = URIRef(b13.HOLD_STATUS + "implementation-hold")
    assert (hold, None, None) in built[0], "the code list keeps the value"


def test_v5_does_not_change(b12, built):
    before, after = d.company_neutral(b12[0]), d.company_neutral(built[0])
    assert sorted(before) == sorted(after)
    assert len(after) == V5


def test_the_iris_do_not_change(b12, built):
    assert d.processes(b12[0]) == d.processes(built[0])
    assert len(d.processes(built[0])) == 556
    subjects = lambda g: {s for s in g.subjects() if isinstance(s, URIRef)}  # noqa: E731
    assert subjects(b12[0]) == subjects(built[0])


def test_no_map_row_changes(b12, built):
    assert b12[1] == built[1]


def test_only_the_passages_the_hold_and_change_notes_change_from_b12(b12, built):
    g0, g1 = b12[0], built[0]
    diff = set(g0) ^ set(g1)
    assert {d.local_id(str(t[0])) for t in diff} == PROCESSES
    assert {t[1] for t in diff} <= set(b13.FIELDS.values()) | {SKOS.changeNote, d.CORE.holdStatus}
    assert {t for t in set(g0) - set(g1) if t[1] in (d.CORE.holdStatus, d.CORE.holdReason)} == set(
        g0.triples((HELD, d.CORE.holdStatus, None))) | set(g0.triples((HELD, d.CORE.holdReason, None)))
    for cid in PROCESSES:
        note = Literal(f"Revised by batch B13 under {b13.DECISION}.", lang="en")
        assert note in set(g1.objects(URIRef(d.NEW_PROC + cid), SKOS.changeNote)), cid


def test_each_changed_literal_is_the_old_one_with_only_its_passage_replaced(b12, built):
    g0, g1 = b12[0], built[0]
    for r in passages_rows():
        s, field = URIRef(d.NEW_PROC + r["id"]), b13.FIELDS[r["field"]]
        olds = [str(o) for o in g0.objects(s, field) if r["old"] in str(o)]
        assert len(olds) == 1, (r["id"], r["field"])
        expected = olds[0].replace(r["old"], r["new"])
        before = {str(o) for o in g0.objects(s, field)}
        after = {str(o) for o in g1.objects(s, field)}
        assert after == (before - {olds[0]}) | {expected}, (r["id"], r["field"])


def test_the_removed_hold_reason_is_kept_in_the_provenance(b12, built):
    reasons = [str(o) for o in b12[0].objects(HELD, d.CORE.holdReason)]
    assert reasons
    provenance = " ".join(str(o) for o in built[0].objects(HELD, DCTERMS.provenance))
    for reason in reasons:
        assert reason in provenance


def test_the_hold_is_settled_by_the_decision_the_provenance_cites(holds, built):
    register = (HERE.parents[1] / "registers" / "decision-register.md").read_text(encoding="utf-8")
    provenance = " ".join(str(o) for o in built[0].objects(HELD, DCTERMS.provenance))
    for r in holds:
        assert r["settled_by"] == "DSBP-DEC-0026"
        assert f"| {r['settled_by']} |" in register
        assert f"The owner's decision {r['settled_by']} settled it" in provenance


STILL_OPEN = {  # the README's "Still open" counts: (pattern, case-insensitive) -> (marks, concepts)
    (r"\bbatch \d+", True): (1091, 482),
    (r"\bb\d+\b", False): (239, 113),
    (r"\bStep \d+[a-z]?\b", False): (123, 121),
    (r"\bOption [A-Z0-9]\b", False): (29, 25),
}


def test_the_still_open_counts(built):
    readme = (HERE / "README.md").read_text(encoding="utf-8")
    for (pattern, nocase), (marks, concepts) in STILL_OPEN.items():
        rx = re.compile(pattern, re.I if nocase else 0)
        n, subjects = 0, set()
        for s, _, o in built[0]:
            if isinstance(o, Literal):
                found = rx.findall(str(o))
                if found:
                    n += len(found)
                    subjects.add(s)
        assert (n, len(subjects)) == (marks, concepts), pattern
        assert f"{marks:,}" in readme and f"on {concepts:,}" in readme, pattern


def test_the_counts(b12, built):
    rows = {r["new_iri"]: r for r in built[1] if r["new_iri"]}
    local = lambda cids: {d.local_id(rows[d.NEW_PROC + c]["baseline_iri"]) for c in cids}  # noqa: E731
    assert built[2] == b12[2] | local(PROCESSES)
    assert local(PROCESSES) & b12[2] == local(ALREADY_APPROVED)
    assert len(built[2] - b12[2]) == 3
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
    row = next(line for line in register.splitlines() if line.startswith(f"| {b13.DECISION} |"))
    decision = row.split(" | ")[2]
    endings = (" Proposed (delegated under DSBP-DEC-0040), pending the independent review.",
               " Decided (delegated under DSBP-DEC-0040).")
    assert decision.endswith(endings), "the decision cell's status sentence"
    if decision.endswith(endings[1]):
        assert "Independent reviewer (" in row, "a decided row quotes the independent review"
    assert "passages.csv" in decision and "holds.csv" in decision


# The lists are refused when a row breaks their rules --------------------------------------------------------------

def write(tmp_path, rows, columns, name="passages.csv"):
    path = tmp_path / name
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=columns, lineterminator="\n", extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    return path


def raw(passages):
    """The rows as the file holds them, with the number sign as its entity."""
    with b13.PASSAGES.open(newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


@pytest.mark.parametrize("field, value, message", [
    ("id", "CM-1-2-3", "not a neutral process ID"),
    ("field", "prefLabel", "unknown field"),
    ("new", "", "old and a different new"),
    ("new", "same", "old and a different new"),
    ("count", "0", "whole number of 1 or more"),
    ("reason", " ", "needs its reason"),
])
def test_a_broken_passage_is_refused(tmp_path, passages, field, value, message):
    row = dict(raw(passages)[2], **{field: value})
    if value == "same":
        row["new"] = row["old"]
    with pytest.raises(ValueError, match=message):
        b13.read_passages(write(tmp_path, [row], b13.COLUMNS))


@pytest.mark.parametrize("new", ["(logged, no PTC)", "the post-&num;31 gate", "in step3c-workbook.xlsx"])
def test_a_passage_that_keeps_a_trace_is_refused(tmp_path, passages, new):
    row = dict(raw(passages)[3], new=new)
    with pytest.raises(ValueError, match="still carries"):
        b13.read_passages(write(tmp_path, [row], b13.COLUMNS))


def test_a_passage_that_adds_a_date_is_refused(tmp_path, passages):
    row = dict(raw(passages)[3])
    row["new"] += " (2026-12-01)"
    with pytest.raises(ValueError, match="dates"):
        b13.read_passages(write(tmp_path, [row], b13.COLUMNS))


def test_two_rows_for_one_passage_are_refused(tmp_path, passages):
    with pytest.raises(ValueError, match="two rows change"):
        b13.read_passages(write(tmp_path, [raw(passages)[0]] * 2, b13.COLUMNS))


@pytest.mark.parametrize("change, message", [
    ({"id": "CM-1-1-4-6-1"}, "not a neutral process ID"),
    ({"hold_status": "no-hold"}, "not a hold"),
    ({"settled_by": "the owner"}, "a decision ID"),
    ({"reason": ""}, "needs its reason"),
])
def test_a_broken_hold_is_refused(tmp_path, holds, change, message):
    with pytest.raises(ValueError, match=message):
        b13.read_holds(write(tmp_path, [dict(holds[0], **change)], b13.HOLD_COLUMNS, "holds.csv"))


@pytest.mark.parametrize("change, message", [
    ({"id": "DSBP-P-999999"}, "not a process"),
    ({"old": "not in the text"}, "occurs 0 times"),
    ({"count": "2"}, "occurs 1 times"),
])
def test_a_passage_that_does_not_match_b12s_core_is_refused(b12, passages, change, message):
    g, rows, _ = b12
    g = rdflib.Graph() + g
    bad = [dict(passages[2], **change)]
    with pytest.raises(ValueError, match=message):
        b13.apply(g, [dict(r) for r in rows], bad, [])


@pytest.mark.parametrize("change, message", [
    ({"id": "DSBP-P-000596"}, "does not carry"),
    ({"hold_status": "decision-hold"}, "does not carry"),
])
def test_a_hold_that_does_not_match_b12s_core_is_refused(b12, holds, change, message):
    g, rows, _ = b12
    g = rdflib.Graph() + g
    with pytest.raises(ValueError, match=message):
        b13.apply(g, [dict(r) for r in rows], [], [dict(holds[0], **change)])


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
