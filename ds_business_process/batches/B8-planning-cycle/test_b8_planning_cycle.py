"""Tests for batch B8, written before the change (validation first, DSBP-DEC-0011).

* steps.csv lists every process under Planning, Scheduling & Optimization in B7's core once, with its 1.2 IRI, parent
  and count of sources; a moved step cites nothing and no staying process sits under one.
* On the core this batch builds, each moved step is gone, with every statement that points to it and the record of
  each Step 4 fact that has it at one end; nothing else differs from B7's core. Its map row carries its 1.2 IRI, no
  new IRI, status excluded and the neutral note only, and no other map row changes.
* No company system name is left in the core or in this batch's files, and check V5 falls.
* The count of processes that cite nothing falls from B7's 179 (180 until B7's part 7 sourced Finance) by the number of
  moved steps.
* Checks V2 to V4 and V6 to V8 pass (V1 is left to its pinned test), and the taxonomy gate (DSBP-DEC-0045) holds.
* The lists are refused when a row breaks their rules.
* The proposed stages are staying processes of the planning cycle, and each waits until its wording has a source.
* The release files are what build_candidate.py writes, byte for byte (DSBP-DEC-0050). This batch's test takes that
  comparison over from B7's.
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

_spec = importlib.util.spec_from_file_location("b8_build_candidate", HERE / "build_candidate.py")
b8 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(b8)

IGNORE = frozenset({SKOS.notation})
MOVES, STAYS = 153, 52


@pytest.fixture(scope="module")
def baseline():
    return d.load(d.BASELINE_CORE)


@pytest.fixture(scope="module")
def b7():
    return b8.B7.build()


@pytest.fixture(scope="module")
def built():
    return b8.build()


@pytest.fixture(scope="module")
def steps():
    return b8.read_steps()


def proc(cid: str) -> URIRef:
    return URIRef(d.NEW_PROC + cid)


def moved(steps) -> set[URIRef]:
    return {proc(r["id"]) for r in steps if r["class"] == "moves"}


def copy(graph: rdflib.Graph) -> rdflib.Graph:
    g = rdflib.Graph()
    for t in graph:
        g.add(t)
    return g


def none_count(g: rdflib.Graph) -> int:
    return sum(1 for s in {s for s in g.subjects() if str(s).startswith(d.NEW_PROC)}
               if not list(g.objects(s, DCTERMS.source)))


# The classification -------------------------------------------------------------------------------------------------

def test_steps_list_the_planning_cycle_once(b7, steps):
    b8.check_steps(b7[0], b7[1], steps, b8.read_map_rows())
    assert sum(r["class"] == "moves" for r in steps) == MOVES
    assert sum(r["class"] == "stays" for r in steps) == STAYS


def test_every_unsourced_step_moves_but_the_stages(steps):
    stages = {r["id"] for r in read_stages()}
    for r in steps:
        if r["cites"] == "0" and r["class"] == "stays":
            assert r["id"] in stages or r["reason"] == "generic process", r["id"]


# Before and after ---------------------------------------------------------------------------------------------------

def test_each_moved_step_is_gone(built, steps):
    g = built[0]
    for m in moved(steps):
        assert (m, None, None) not in g and (None, None, m) not in g, m


def test_each_moved_step_has_its_neutral_map_row(built, steps):
    rows = {r["baseline_iri"]: r for r in built[1]}
    for r in steps:
        if r["class"] == "moves":
            assert rows[r["baseline_iri"]] == {"baseline_iri": r["baseline_iri"], "new_iri": "",
                                               "status": "excluded", "note": b8.NOTE}, r["id"]


def test_no_other_map_row_changes(b7, built, steps):
    moved_iris = {r["baseline_iri"] for r in steps if r["class"] == "moves"}
    before = [r for r in b7[1] if r["baseline_iri"] not in moved_iris]
    after = [r for r in built[1] if r["baseline_iri"] not in moved_iris]
    assert before == after
    assert len(built[1]) == len(b7[1])


def test_nothing_else_changes_from_b7(b7, built, steps):
    """Only the moved steps' statements, statements that point to them, and the records of Step 4 facts with a moved
    step at one end leave; nothing is added."""
    m = moved(steps)
    facts = {f for x in m for p in (d.CORE.factSubject, d.CORE.factObject) for f in b7[0].subjects(p, x)}
    assert set(built[0]) <= set(b7[0])
    for s, p, o in set(b7[0]) - set(built[0]):
        assert s in m | facts or o in m | facts, (s, p, o)


def test_a_staying_process_differs_only_by_links_to_moved_steps(b7, built, steps):
    m = moved(steps)
    for r in steps:
        if r["class"] == "stays":
            s = proc(r["id"])
            diff = set(b7[0].triples((s, None, None))) ^ set(built[0].triples((s, None, None)))
            assert all(o in m for _, _, o in diff), r["id"]


def test_the_count_that_cites_nothing_falls_by_the_moved_steps(b7, built):
    assert none_count(b7[0]) == 179
    assert none_count(built[0]) == 179 - MOVES


def test_no_company_system_name_is_left_in_the_core(built):
    systems = {t for t, _, kind in d.read_terms() if kind == "system"}
    hits = [f for f in d.company_neutral(built[0]) if any(f"{t!r}" in f for t in systems)]
    assert hits == []


def test_v5_falls(b7, built):
    assert len(d.company_neutral(built[0])) < len(d.company_neutral(b7[0]))


def test_this_batchs_files_name_no_company_system():
    """The owner's rule: no company system name anywhere in the release, the migration map included."""
    terms = [(t, rx) for t, rx, kind in d.read_terms() if kind == "system"]
    for path in sorted(HERE.iterdir()):
        if path.is_file() and path.suffix in {".md", ".csv", ".py"}:
            text = path.read_text(encoding="utf-8")
            assert [t for t, rx in terms if rx.search(text)] == [], path.name


# Tool names the moved steps carried that the terms register leaves out, since it lists company-built systems only:
# two commercial products and the generic class of scheduling tools (DSBP-DEC-0006 allows a commercial product as a
# labelled example). None of them stands in the core, the map or this batch's text files, so their return is seen.
# The planning screen and database are in the register, so the register tests above guard them.
OTHER_TOOLS = re.compile(r"Profisee|(?<![A-Za-z])PIMS(?![A-Za-z])|(?<![A-Za-z])APS(?![A-Za-z])")


def test_no_other_tool_name_of_the_moved_steps_is_left(built):
    g, rows, _ = built
    assert [o for _, _, o in g if OTHER_TOOLS.search(str(o))] == []
    assert [r for r in rows if OTHER_TOOLS.search(r["note"])] == []
    for path in sorted(HERE.iterdir()):
        if path.is_file() and path.suffix in {".md", ".csv"}:
            assert OTHER_TOOLS.search(path.read_text(encoding="utf-8")) is None, path.name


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


# The lists are refused when a row breaks their rules ----------------------------------------------------------------

def write(tmp_path, name, rows, columns):
    path = tmp_path / name
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=columns, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    return path


@pytest.mark.parametrize("field, value, message", [
    ("class", "leaves", "unknown class"),
    ("reason", "a reason of no kind", "is not a reason"),
    ("reason", "generic stage", "is not a reason"),
    ("id", "CM-1-1-2-1", "not a neutral process ID"),
])
def test_a_broken_step_row_is_refused(tmp_path, steps, field, value, message):
    row = dict(next(r for r in steps if r["class"] == "moves"), **{field: value})
    with pytest.raises(ValueError, match=message):
        b8.read_steps(write(tmp_path, "steps.csv", [row], b8.STEP_COLUMNS))


def test_two_step_rows_for_one_process_are_refused(tmp_path, steps):
    with pytest.raises(ValueError, match="two rows"):
        b8.read_steps(write(tmp_path, "steps.csv", [steps[0], steps[0]], b8.STEP_COLUMNS))


def test_a_steps_file_with_other_columns_is_refused(tmp_path, steps):
    rows = [{k: v for k, v in r.items() if k != "reason"} for r in steps[:1]]
    with pytest.raises(ValueError, match="the columns are"):
        b8.read_steps(write(tmp_path, "steps.csv", rows, b8.STEP_COLUMNS[:-1]))


@pytest.mark.parametrize("field, value", [
    ("new_iri", d.NEW_PROC + "DSBP-P-000011"),
    ("status", "retained"),
    ("note", "Update a planning model with new products"),
    ("note", ""),
])
def test_a_map_row_that_is_more_than_iris_and_the_note_is_refused(tmp_path, field, value):
    row = dict(b8.read_map_rows()[0], **{field: value})
    with pytest.raises(ValueError, match="a moved step's row"):
        b8.read_map_rows(write(tmp_path, "map-rows.csv", [row], b8.MAP_COLUMNS))


def test_a_map_row_for_no_1_2_process_or_twice_is_refused(tmp_path):
    first = b8.read_map_rows()[0]
    with pytest.raises(ValueError, match="not a 1.2 process IRI"):
        b8.read_map_rows(write(tmp_path, "map-rows.csv", [dict(first, baseline_iri=d.NEW_PROC + "DSBP-P-000011")],
                               b8.MAP_COLUMNS))
    with pytest.raises(ValueError, match="two map rows"):
        b8.read_map_rows(write(tmp_path, "map-rows.csv", [first, first], b8.MAP_COLUMNS))


def first_move(steps):
    return next(i for i, r in enumerate(steps) if r["class"] == "moves")


def test_a_classification_that_does_not_match_b7s_core_is_refused(b7, steps):
    g, rows = b7[0], b7[1]
    maps = b8.read_map_rows()
    i = first_move(steps)
    cases = [
        (steps[:i] + steps[i + 1:], maps, "leaves out"),
        (steps + [dict(steps[i], id="DSBP-P-000213")], maps, "which are not under"),
        ([dict(r, parent="DSBP-P-000002") if j == i else r for j, r in enumerate(steps)], maps, "gives parent"),
        ([dict(r, cites="2") if j == i else r for j, r in enumerate(steps)], maps, "gives parent"),
        ([dict(r, baseline_iri=d.OLD_PROC + "CM-9") if j == i else r for j, r in enumerate(steps)], maps, "1.2 IRI"),
        (steps, maps[1:], "map-rows.csv leaves out"),
    ]
    for case_steps, case_maps, message in cases:
        with pytest.raises(ValueError, match=message):
            b8.check_steps(g, rows, case_steps, case_maps)


def test_moving_a_sourced_process_is_refused(b7, steps):
    sourced = next(r for r in steps if r["cites"] != "0")
    case = [dict(r, **{"class": "moves", "reason": "a meeting or its preparation"}) if r is sourced else r
            for r in steps]
    maps = b8.read_map_rows() + [{"baseline_iri": sourced["baseline_iri"], "new_iri": "", "status": "excluded",
                                  "note": b8.NOTE}]
    with pytest.raises(ValueError, match="only unsourced steps move"):
        b8.check_steps(b7[0], b7[1], case, maps)


def test_a_process_that_stays_under_a_moved_one_is_refused(b7, steps):
    parents = {r["parent"] for r in steps}
    parent = next(r for r in steps if r["class"] == "moves" and r["id"] in parents)
    child = next(r for r in steps if r["parent"] == parent["id"])
    case = [dict(r, **{"class": "stays", "reason": "generic process"}) if r is child else r for r in steps]
    maps = [m for m in b8.read_map_rows() if m["baseline_iri"] != child["baseline_iri"]]
    with pytest.raises(ValueError, match="stays but its parent"):
        b8.check_steps(b7[0], b7[1], case, maps)


def test_a_fact_with_a_moved_step_at_one_end_leaves_whole(b7, steps):
    g = copy(b7[0])
    rows = [dict(r) for r in b7[1]]
    m = moved(steps)
    facts = {f for x in m for p in (d.CORE.factSubject, d.CORE.factObject) for f in g.subjects(p, x)}
    assert facts, "the planning cycle has a Step 4 fact with a moved step at one end"
    approved = b8.apply(g, rows, steps, b8.read_map_rows())
    for f in facts:
        assert (f, None, None) not in g and str(f) in approved


# The proposed stages ------------------------------------------------------------------------------------------------

def read_stages() -> list[dict]:
    with (HERE / "stages.csv").open(newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def test_each_stage_is_a_staying_process_and_waits_for_its_source(built, steps):
    cls = {r["id"]: r for r in steps}
    for st in read_stages():
        assert cls[st["id"]]["class"] == "stays", st["id"]
        assert cls[st["id"]]["reason"] == "generic stage", st["id"]
        assert str(built[0].value(proc(st["id"]), SKOS.prefLabel)) == st["label"], st["id"]
        assert st["status"] == "waiting" and st["why_waiting"].strip(), st["id"]
        # A waiting stage keeps B7's definition: its proposed wording is not applied until a source backs it.
        assert str(built[0].value(proc(st["id"]), SKOS.definition)) != st["proposed_definition"], st["id"]
    assert {r["id"] for r in steps if r["reason"] == "generic stage"} == {st["id"] for st in read_stages()}


def test_the_decision_is_recorded_as_decided():
    register = (HERE.parents[1] / "registers" / "decision-register.md").read_text(encoding="utf-8")
    row = next(line for line in register.splitlines() if line.startswith(f"| {b8.DECISION} |"))
    decision = row.split(" | ")[2]
    assert decision.endswith(" Decided (delegated under DSBP-DEC-0040)."), "the decision cell's status sentence"
    assert "Proposed" not in decision
    assert "decision card in the project thread, 2026-11-29" in row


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


# Part 2 (DSBP-DEC-0070): the stages' sources sought again; no row is added -----------------------------------------

PART2 = "DSBP-DEC-0070"


def part2_keys() -> list[str]:
    text = (HERE / "evidence.md").read_text(encoding="utf-8").split(f"## Part 2 ({PART2})", 1)[1]
    return re.findall(r"^\| [^|]+ \| `([a-z0-9-]+)` \|", text, flags=re.M)


def test_part2s_10ks_are_sources_of_the_core_whose_work_was_read(built):
    keys = part2_keys()
    assert len(keys) == 8
    known = {**b8.B7.B5.read_sources(), **b8.B7.read_sources()}
    for key in keys:
        iri = URIRef(known[key]["url"])
        assert (iri, None, None) in built[0], key
        assert built[0].value(iri, d.DSBP.accessDate) is not None, key


def test_part2_leaves_every_stage_waiting_with_its_reason(b7, built):
    for st in read_stages():
        assert f"Part 2 ({PART2})" in st["why_waiting"], st["id"]
        s = proc(st["id"])
        assert set(built[0].triples((s, SKOS.definition, None))) == set(b7[0].triples((s, SKOS.definition, None)))
        assert list(built[0].objects(s, DCTERMS.source)) == list(b7[0].objects(s, DCTERMS.source)) == [], st["id"]


def test_part2s_decision_is_recorded_as_decided():
    register = (HERE.parents[1] / "registers" / "decision-register.md").read_text(encoding="utf-8")
    row = next(line for line in register.splitlines() if line.startswith(f"| {PART2} |"))
    decision = row.split(" | ")[2]
    assert decision.endswith(" Decided (delegated under DSBP-DEC-0040)."), "the decision cell's status sentence"
    assert "Proposed" not in decision and "pending" not in decision
