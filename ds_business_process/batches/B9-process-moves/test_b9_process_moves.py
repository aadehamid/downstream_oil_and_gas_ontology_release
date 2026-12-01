"""Tests for batch B9, written before the release files were rebuilt (validation first, DSBP-DEC-0011).

* moves.csv lists the five processes of the owner's four moves, each with its label, its parent in B8's core and
  its new parent, and is refused when a row breaks its rules. The new parent of Refined Product Demand Management is
  Claude's provisional choice, not the owner's.
* On the core this batch builds, each moved process has its new parent as its one parent, and it and every process
  below it sit one level below their parent (check V4). Each moved subtree keeps every process it had.
* Nothing else differs from B8's core: only the five parent links and the levels of the moved subtrees change.
* Each moved process's map row gains the move in neutral words after its note, and no other map row changes.
* The count of processes that cite nothing stays at 19 (22 before B7's part 13); 47 processes change and 46 join the approved list.
* Checks V2 to V4 and V6 to V8 pass (V1 is left to its pinned test), and the taxonomy gate (DSBP-DEC-0045) holds.
* The decision is recorded as the owner's, with the one choice that was Claude's.
* Part 2 (DSBP-DEC-0079): followups.csv rewrites the scope-note passages and sets the domain tags the moves left,
  and nothing else; 30 processes change, 3 of them new to the approved list, and its decision is recorded as
  delegated.
* The release files are what build_candidate.py writes, byte for byte (DSBP-DEC-0050). This batch's test takes that
  comparison over from B8's.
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
from rdflib import URIRef
from rdflib.namespace import DCTERMS, SKOS

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "validation"))
import dsbp_checks as d  # noqa: E402

_spec = importlib.util.spec_from_file_location("b9_build_candidate", HERE / "build_candidate.py")
b9 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(b9)

IGNORE = frozenset({SKOS.notation})
LEVELS = (d.CORE.taxonomyLevel, d.DSBP.taxonomyLevel)

# The owner's four moves (decision card of 2026-12-01, "All four moves"); the fourth moves two processes. The new
# parent of DSBP-P-000382 is Claude's provisional choice (delegated under DSBP-DEC-0040), which the owner can redirect.
EXPECTED = {
    "DSBP-P-000339": ("DSBP-P-000305", "DSBP-P-000229"),
    "DSBP-P-000395": ("DSBP-P-000390", "DSBP-P-000694"),
    "DSBP-P-000632": ("DSBP-P-000399", "DSBP-P-000679"),
    "DSBP-P-000378": ("DSBP-P-000377", "DSBP-P-000400"),
    "DSBP-P-000382": ("DSBP-P-000377", "DSBP-P-000229"),
}


@pytest.fixture(scope="module")
def baseline():
    return d.load(d.BASELINE_CORE)


@pytest.fixture(scope="module")
def b8():
    return b9.B8.build()


@pytest.fixture(scope="module")
def moved():
    """B8's core with the owner's moves, before part 2's follow-ups."""
    return b9.build_moves()


@pytest.fixture(scope="module")
def built():
    return b9.build()


@pytest.fixture(scope="module")
def moves():
    return b9.read_moves()


def proc(cid: str) -> URIRef:
    return URIRef(d.NEW_PROC + cid)


def copy(graph: rdflib.Graph) -> rdflib.Graph:
    g = rdflib.Graph()
    for t in graph:
        g.add(t)
    return g


def none_count(g: rdflib.Graph) -> int:
    return sum(1 for s in {s for s in g.subjects() if str(s).startswith(d.NEW_PROC)}
               if not list(g.objects(s, DCTERMS.source)))


def moved_subtrees(g: rdflib.Graph, moves) -> set[URIRef]:
    return set().union(*(b9.B8.subtree(g, proc(r["id"])) for r in moves))


# The list -----------------------------------------------------------------------------------------------------------

def test_the_list_is_the_four_moves_with_the_one_provisional_parent(moves):
    assert {r["id"]: (r["from"], r["to"]) for r in moves} == EXPECTED


def test_each_row_matches_b8s_core(b8, moves):
    b9.check_moves(b8[0], moves)


# Before and after ---------------------------------------------------------------------------------------------------

def test_each_moved_process_has_its_new_parent_only(moved, moves):
    g = moved[0]
    for r in moves:
        assert list(g.objects(proc(r["id"]), SKOS.broader)) == [proc(r["to"])], r["id"]


def test_each_moved_subtree_sits_one_level_below_its_parent(moved, moves):
    g = moved[0]
    for s in moved_subtrees(g, moves):
        parent = g.value(s, SKOS.broader)
        assert d.level(g, s) == d.level(g, parent) + 1, s


def test_the_moved_processes_levels(b8, moved):
    assert {cid: (d.level(b8[0], proc(cid)), d.level(moved[0], proc(cid))) for cid in EXPECTED} == {
        "DSBP-P-000339": (4, 3), "DSBP-P-000395": (4, 3), "DSBP-P-000632": (3, 2),
        "DSBP-P-000378": (4, 4), "DSBP-P-000382": (4, 3)}


def test_each_moved_subtree_keeps_its_processes(b8, moved, moves):
    for r in moves:
        assert b9.B8.subtree(moved[0], proc(r["id"])) == b9.B8.subtree(b8[0], proc(r["id"])), r["id"]


def test_nothing_else_changes_from_b8(b8, moved, moves):
    """Only the moved processes' parent links and the levels in the moved subtrees change; the subjects keep every
    other statement, and the core keeps the same subjects."""
    sub = moved_subtrees(moved[0], moves)
    gone, new = set(b8[0]) - set(moved[0]), set(moved[0]) - set(b8[0])
    for s, p, o in gone | new:
        assert s in sub and (p in LEVELS or (p == SKOS.broader and d.local_id(str(s)) in EXPECTED)), (s, p, o)
    assert {(s, o) for s, p, o in gone if p == SKOS.broader} == {(proc(i), proc(f)) for i, (f, _) in EXPECTED.items()}
    assert {(s, o) for s, p, o in new if p == SKOS.broader} == {(proc(i), proc(t)) for i, (_, t) in EXPECTED.items()}
    assert set(moved[0].subjects()) == set(b8[0].subjects())


def test_each_moved_processs_map_row_gains_the_move(b8, moved, moves):
    before = {r["new_iri"]: r for r in b8[1] if r["new_iri"]}
    after = {r["new_iri"]: r for r in moved[1] if r["new_iri"]}
    for r in moves:
        iri = d.NEW_PROC + r["id"]
        old = before[iri]
        assert after[iri] == dict(old, note=f"{old['note']}; moved from {r['from']} to {r['to']} (DSBP-DEC-0077)")
        assert old["status"] == "retained", r["id"]


def test_no_other_map_row_changes(b8, moved):
    moved_iris = {d.NEW_PROC + cid for cid in EXPECTED}
    assert [r for r in b8[1] if r["new_iri"] not in moved_iris] == \
        [r for r in moved[1] if r["new_iri"] not in moved_iris]
    assert len(moved[1]) == len(b8[1])


def test_the_count_that_cites_nothing_does_not_change(b8, moved):
    assert none_count(b8[0]) == 19
    assert none_count(moved[0]) == 19


def test_the_approved_list_gains_the_changed_processes_only(b8, moved):
    rows = {r["new_iri"]: r for r in moved[1] if r["new_iri"]}
    changed = {d.local_id(rows[str(s)]["baseline_iri"]) for s in {t[0] for t in set(b8[0]) ^ set(moved[0])}}
    assert moved[2] == b8[2] | changed
    # The figures the README and DSBP-DEC-0077 state: 47 processes change (46 change level, and Supply Network
    # Participation Analysis changes parent only); 46 join the list, since Terminal Operations Management (CM-1-2-7-2)
    # was on it already.
    assert len(changed) == 47
    assert len(moved[2] - b8[2]) == 46
    assert changed & b8[2] == {"CM-1-2-7-2"}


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


# The list is refused when a row breaks its rules --------------------------------------------------------------------

def write(tmp_path, rows, columns=b9.MOVE_COLUMNS):
    path = tmp_path / "moves.csv"
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=columns, lineterminator="\n", extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    return path


@pytest.mark.parametrize("field, value, message", [
    ("id", "CM-1-2-4-3", "not a neutral process ID"),
    ("to", "DSBP-P-229", "not a neutral process ID"),
    ("to", "DSBP-P-000305", "the new parent is the old one"),
    ("reason", " ", "needs its reason"),
])
def test_a_broken_move_row_is_refused(tmp_path, moves, field, value, message):
    with pytest.raises(ValueError, match=message):
        b9.read_moves(write(tmp_path, [dict(moves[0], **{field: value})]))


def test_two_rows_for_one_process_are_refused(tmp_path, moves):
    with pytest.raises(ValueError, match="two rows"):
        b9.read_moves(write(tmp_path, [moves[0], dict(moves[0], to="DSBP-P-000001")]))


def test_a_moves_file_with_other_columns_is_refused(tmp_path, moves):
    with pytest.raises(ValueError, match="the columns are"):
        b9.read_moves(write(tmp_path, moves, b9.MOVE_COLUMNS[:-1]))


@pytest.mark.parametrize("field, value, message", [
    ("label", "Compliance", "labels it"),
    ("from", "DSBP-P-000229", "gives parents"),
    ("to", "DSBP-P-000340", "is below it"),
    ("to", "DSBP-P-999999", "is not a process"),
])
def test_a_move_that_does_not_match_b8s_core_is_refused(b8, moves, field, value, message):
    g = copy(b8[0])
    with pytest.raises(ValueError, match=message):
        b9.check_moves(g, [dict(moves[0], **{field: value})])


def test_a_new_parent_inside_another_rows_moved_subtree_is_refused(b8, moves):
    """Levels are set row by row, so a new parent inside another row's moved subtree would make them depend on the
    order of the rows. DSBP-P-000340 is below Regulatory & Compliance (DSBP-P-000339), the first row."""
    g = copy(b8[0])
    with pytest.raises(ValueError, match="inside the subtree that DSBP-P-000339 moves"):
        b9.check_moves(g, [moves[0], dict(moves[4], to="DSBP-P-000340")])
    with pytest.raises(ValueError, match="inside the subtree that DSBP-P-000339 moves"):
        b9.check_moves(g, [moves[0], dict(moves[4], to="DSBP-P-000339")])


# Part 2: the follow-ups the moves left (DSBP-DEC-0079) --------------------------------------------------------------

FOLLOWED = {"DSBP-P-000229": "scopeNote", "DSBP-P-000395": "scopeNote", "DSBP-P-000427": "scopeNote",
            "DSBP-P-000378": "scopeNote", "DSBP-P-000379": "scopeNote"}
TAGS = {("DSBP-P-000632", "businessDomain", "marketing", "finance"),
        ("DSBP-P-000632", "responsibleDomain", "Commercial & Marketing", "Finance"),
        ("DSBP-P-000378", "businessDomain", "commercial", "marketing")}


@pytest.fixture(scope="module")
def followups():
    return b9.read_followups()


def test_the_followups_are_the_listed_rows(followups):
    assert {(f["id"], f["field"]) for f in followups if f["change"] == "text"} == set(FOLLOWED.items())
    assert len([f for f in followups if f["change"] == "text"]) == 7
    assert {(f["id"], f["field"], f["old"], f["new"]) for f in followups if f["change"] == "tag"} == TAGS


def test_each_text_followup_is_applied(moved, built, followups):
    for f in followups:
        if f["change"] != "text":
            continue
        pred, s = b9.TEXT_FIELDS[f["field"]], proc(f["id"])
        assert sum(str(o).count(f["old"]) for o in moved[0].objects(s, pred)) == 1, f["id"]
        assert sum(str(o).count(f["old"]) for o in built[0].objects(s, pred)) == 0, f["id"]
        assert sum(str(o).count(f["new"]) for o in built[0].objects(s, pred)) == 1, f["id"]


def test_only_the_followups_change_from_the_moves(moved, built):
    """Part 2 changes scope notes, the two domain tags and change notes, nothing else; 30 processes change."""
    gone, new = set(moved[0]) - set(built[0]), set(built[0]) - set(moved[0])
    allowed = {SKOS.scopeNote, d.CORE.businessDomain, d.CORE.responsibleDomain}
    assert {p for _, p, _ in gone} <= allowed
    assert {p for _, p, _ in new} <= allowed | {SKOS.changeNote}
    assert {p: sum(1 for _, q, _ in gone if q == p) for p in allowed} == {
        SKOS.scopeNote: 6, d.CORE.businessDomain: 27, d.CORE.responsibleDomain: 23}
    changed = {s for s, _, _ in gone | new}
    assert len(changed) == 30
    assert {s for s, p, _ in new if p == SKOS.changeNote} == changed
    assert set(built[0].subjects()) == set(moved[0].subjects())
    assert built[1] == moved[1]


def test_the_moved_subtrees_tags(built):
    g = built[0]
    domain = lambda s: str(g.value(s, d.CORE.businessDomain)).rsplit("/", 1)[-1]
    oa = b9.B8.subtree(g, proc("DSBP-P-000632")) - {proc("DSBP-P-000632")}
    assert sorted(domain(s) for s in oa).count("finance") == 23
    assert {domain(s) for s in oa} == {"finance", "cross-functional"}
    assert {str(g.value(s, d.CORE.responsibleDomain)) for s in oa} == {"Finance", "Cross-functional"}
    assert {domain(s) for s in b9.B8.subtree(g, proc("DSBP-P-000378"))} == {"marketing"}
    # Terminal Operations Management keeps its tag: the domain list has no value for Midstream & Logistics, and the
    # core's other processes there carry none or keep their 1.2 tag, as Terminal Loading's narrower processes do (a
    # judgement call; the tag's own definition, planning and scheduling and supply and trading, no longer fits it).
    assert {domain(s) for s in b9.B8.subtree(g, proc("DSBP-P-000395"))} == {"commercial"}


def test_the_followups_join_the_approved_list(moved, built):
    rows = {r["new_iri"]: r for r in built[1] if r["new_iri"]}
    changed = {d.local_id(rows[str(s)]["baseline_iri"]) for s in {t[0] for t in set(moved[0]) ^ set(built[0])}}
    assert built[2] == moved[2] | changed
    # 30 processes change; 3 of them, the processes below Supply Network Participation Analysis, are new to the list.
    assert len(changed) == 30
    assert sorted(built[2] - moved[2]) == ["CM-1-2-6-1-1", "CM-1-2-6-1-2", "CM-1-2-6-1-3"]


def test_the_count_that_cites_nothing_stays_after_the_followups(built):
    assert none_count(built[0]) == 19


def write_followups(tmp_path, rows):
    path = tmp_path / "followups.csv"
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=b9.FOLLOWUP_COLUMNS, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    return path


@pytest.mark.parametrize("field, value, message", [
    ("id", "CM-1-2-6-1", "not a neutral process ID"),
    ("change", "move", "unknown change"),
    ("field", "prefLabel", "unknown change"),
    ("new", "", "a different new value"),
    ("reason", " ", "needs its reason"),
])
def test_a_broken_followup_row_is_refused(tmp_path, followups, field, value, message):
    with pytest.raises(ValueError, match=message):
        b9.read_followups(write_followups(tmp_path, [dict(followups[0], **{field: value})]))


def test_two_followup_rows_for_one_value_are_refused(tmp_path, followups):
    with pytest.raises(ValueError, match="two rows"):
        b9.read_followups(write_followups(tmp_path, [followups[0], dict(followups[0], new="Other words.")]))


@pytest.mark.parametrize("row, message", [
    ({"label": "Trading"}, "labels it"),
    ({"old": "words no note holds"}, "occurs 0 times"),
    ({"id": "DSBP-P-999999"}, "not a process"),
])
def test_a_text_followup_that_does_not_match_the_core_is_refused(moved, followups, row, message):
    g = copy(moved[0])
    with pytest.raises(ValueError, match=message):
        b9.apply_followups(g, [dict(r) for r in moved[1]], [dict(followups[0], **row)])


@pytest.mark.parametrize("row, message", [
    ({"new": "midstream"}, "not a concept of the business domain list"),
    ({"old": "refining"}, "no process at or below it"),
])
def test_a_tag_followup_that_does_not_match_the_core_is_refused(moved, followups, row, message):
    tag = next(f for f in followups if f["change"] == "tag" and f["field"] == "businessDomain")
    g = copy(moved[0])
    with pytest.raises(ValueError, match=message):
        b9.apply_followups(g, [dict(r) for r in moved[1]], [dict(tag, **row)])


# The decision -------------------------------------------------------------------------------------------------------

def test_the_decision_is_recorded_as_the_owners():
    """The moves are the owner's; the provisional parent and the notes' wording are delegated, and are recorded as
    decided only once the independent review agrees (DSBP-DEC-0055)."""
    register = (HERE.parents[1] / "registers" / "decision-register.md").read_text(encoding="utf-8")
    row = next(line for line in register.splitlines() if line.startswith(f"| {b9.DECISION} |"))
    decision = row.split(" | ")[2]
    endings = (" Proposed (delegated under DSBP-DEC-0040), pending the independent review.",
               " Decided (delegated under DSBP-DEC-0040).")
    assert decision.endswith(endings), "the decision cell's status sentence"
    if decision.endswith(endings[1]):
        assert "Independent reviewer (Claude Fable 5.2" in row, "a decided row quotes the independent review"
    assert "decided by the owner" in decision
    assert "provisional" in decision
    assert 'chose "All four moves"' in row
    assert "decision card in the project thread, 2026-12-01" in row


def test_part_2s_decision_is_recorded_as_delegated():
    register = (HERE.parents[1] / "registers" / "decision-register.md").read_text(encoding="utf-8")
    row = next(line for line in register.splitlines() if line.startswith(f"| {b9.FOLLOWUP_DECISION} |"))
    decision = row.split(" | ")[2]
    endings = (" Proposed (delegated under DSBP-DEC-0040), pending the independent review.",
               " Decided (delegated under DSBP-DEC-0040).")
    assert decision.endswith(endings), "the decision cell's status sentence"
    if decision.endswith(endings[1]):
        assert "Independent reviewer (Claude Fable 5.2" in row, "a decided row quotes the independent review"
    assert "followups.csv" in decision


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
