"""Tests for batch B42, the logistics operations additions of the balance sweep with trims T12, T13 and T27, written
before the release files were rebuilt (validation first, DSBP-DEC-0011).

* The 7 new processes take their IDs from the range reserved for this batch, DSBP-P-000795 to DSBP-P-000809, in the
  file's order, with their labels, parents, levels, definitions, scope notes and sources. A new process outside the
  range, a parent that is not a process and a level the parents do not give are refused.
* Each new process meets the evidence rule: a tier-1 regulator or standards body, or 3 or more independent companies,
  each quoted from a page that was opened; a company's words come from its own filings.
* Manage Fleet (Own/Third Party) moves under Truck Transportation Services, its texts unchanged (the owner's card HC-8).
* The three inventory-policy processes become one (T12): the two merged away leave the core, each map row excluded
  with a note naming the process that stays, and every distinctive item of `fidelity.csv` is in that process's text
  (the owner's fidelity rule). A merge of a process with a child or with a statement pointing at it is refused. The
  table check fails on a copy with one item's words taken out.
* Manage Inventory Re-brands becomes Re-designate Inventory (T13), its old label kept as a prior preferred label.
* Nothing else changes: the processes the batch touches are those its files name.
* Check V5 stays at 3; checks V2 to V4 and V6 to V8 pass; the taxonomy gate holds with B28's `taxonomy-known.csv`.
* The README, the decision row and BUILD-STATUS state the changes and figures, each computed from the data, and the
  README holds the fidelity table.
* The release files are what build_candidate.py writes, byte for byte (DSBP-DEC-0050). This batch's test takes that
  comparison over from B28's.
"""
from __future__ import annotations

import csv
from hashlib import sha256
import importlib.util
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import rdflib
from rdflib import Literal, URIRef
from rdflib.namespace import DCTERMS, RDF, SKOS

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "validation"))
import dsbp_checks as d  # noqa: E402

_spec = importlib.util.spec_from_file_location("b42_build_candidate", HERE / "build_candidate.py")
b42 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(b42)

IGNORE = frozenset({SKOS.notation})
V5 = 3
FAILS = 4  # check_taxonomy.py's known failures on B28's core, which this batch leaves as they are
NEW = {  # key: (ID, label, parent, level)
    "OM-RAIL": ("DSBP-P-000795", "Rail Transportation Services", "DSBP-P-000682", 2),
    "OM-RAIL-FLEET": ("DSBP-P-000796", "Manage Railcar Fleet", "DSBP-P-000795", 3),
    "OM-RAIL-LOAD": ("DSBP-P-000797", "Load and Unload Rail Tank Cars", "DSBP-P-000795", 3),
    "OM-TRUCK": ("DSBP-P-000798", "Truck Transportation Services", "DSBP-P-000682", 2),
    "OM-DOCK": ("DSBP-P-000799", "Transfer Cargo at Marine Docks", "DSBP-P-000694", 3),
    "OM-TANK": ("DSBP-P-000800", "Operate and Maintain Storage Tanks", "DSBP-P-000700", 3),
    "OM-RACK": ("DSBP-P-000801", "Load Products at the Loading Rack", "DSBP-P-000395", 4),
}
MOVED, TRUCK = "DSBP-P-000397", "DSBP-P-000798"
SURVIVOR, MERGED = "DSBP-P-000110", ("DSBP-P-000115", "DSBP-P-000116")
RENAMED = {"DSBP-P-000110": ("Develop Crude/Feedstock Inventory Policy", "Develop Inventory Policy"),
           "DSBP-P-000121": ("Manage Inventory Re-brands", "Re-designate Inventory")}
NS = {"skos": str(SKOS), "dsbp": str(d.DSBP), "dcterms": str(DCTERMS)}


def proc(ident: str) -> URIRef:
    return URIRef(d.NEW_PROC + ident)


def read(name: str) -> list[dict]:
    with (HERE / name).open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


@pytest.fixture(scope="module")
def baseline():
    return d.load(d.BASELINE_CORE)


@pytest.fixture(scope="module")
def before():
    return b42.PREV.build()


@pytest.fixture(scope="module")
def built():
    return b42.build()


def copy(g: rdflib.Graph) -> rdflib.Graph:
    out = rdflib.Graph()
    for t in g:
        out.add(t)
    return out


# The new processes ---------------------------------------------------------------------------------------------------

def test_the_new_processes_take_the_reserved_ids_in_file_order(before, built):
    new = sorted(d.local_id(str(s)) for s in d.processes(built[0]) - d.processes(before[0]))
    assert new == sorted(v[0] for v in NEW.values())
    assert all(795 <= int(i[-6:]) <= 809 for i in new)
    expected = [r for r in read("expected-changes.csv") if r["change"] == "new"]
    assert [r["key"] for r in expected] == list(NEW)


@pytest.mark.parametrize("key", list(NEW))
def test_each_new_process_has_its_label_parent_level_texts_and_note(built, key):
    g = built[0]
    ident, label, parent, level = NEW[key]
    s = proc(ident)
    row = next(r for r in read("expected-changes.csv") if r["key"] == key)
    text = next(r for r in read("new-texts.csv") if r["key"] == key)
    assert g.value(s, SKOS.prefLabel) == Literal(label, lang="en") and row["new_label"] == label
    assert list(g.objects(s, SKOS.broader)) == [proc(parent)]
    assert d.level(g, s) == level
    assert list(g.objects(s, SKOS.definition)) == [Literal(row["draft_definition"], lang="en")]
    assert list(g.objects(s, SKOS.scopeNote)) == [Literal(text["scope_note"], lang="en")]
    assert list(g.objects(s, SKOS.notation)) == [Literal(ident)]
    assert list(g.objects(s, SKOS.changeNote)) == [Literal(b42.ADDED, lang="en")]
    assert set(g.objects(s, SKOS.inScheme)) == set(g.objects(proc(parent), SKOS.inScheme)) != set()
    cited = {str(o) for o in g.objects(s, DCTERMS.source)}
    assert len(cited) == len(b42.keys(text["sources"]))


def test_a_new_process_beyond_the_reserved_range_is_refused(monkeypatch):
    monkeypatch.setattr(b42, "ID_RANGE", range(795, 800))
    with pytest.raises(ValueError, match="the reserved range holds 5"):
        b42.Batch()


def test_a_level_the_parents_do_not_give_is_refused(tmp_path):
    folder = tmp_path / "b"
    shutil.copytree(HERE, folder, ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache"))
    path = folder / "expected-changes.csv"
    path.write_text(path.read_text(encoding="utf-8").replace("OM-RACK,,new,Load Products at the Loading Rack,"
                                                             "DSBP-P-000395,4,", "OM-RACK,,new,Load Products at the "
                                                             "Loading Rack,DSBP-P-000395,3,"), encoding="utf-8")
    with pytest.raises(ValueError, match="DSBP-P-000801 is at level 4, not 3"):
        b42.build(folder)


def test_a_parent_that_is_not_a_process_is_refused(tmp_path):
    folder = tmp_path / "b"
    shutil.copytree(HERE, folder, ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache"))
    path = folder / "expected-changes.csv"
    path.write_text(path.read_text(encoding="utf-8").replace("Truck Transportation Services,DSBP-P-000682",
                                                             "Truck Transportation Services,DSBP-P-000999"),
                    encoding="utf-8")
    with pytest.raises(ValueError, match="parent DSBP-P-000999 is not a process"):
        b42.build(folder)


# The evidence --------------------------------------------------------------------------------------------------------

def sources_by_key() -> dict[str, dict]:
    out = {}
    for f in sorted(HERE.parent.glob("B*/sources.csv")):
        with f.open(encoding="utf-8", newline="") as fh:
            for r in csv.DictReader(fh):
                out.setdefault(r["key"], r)
    return out


def test_every_evidence_row_quotes_an_opened_page_of_a_listed_source():
    srcs = sources_by_key()
    rows = read("evidence.csv")
    assert len({r["evidence_id"] for r in rows}) == len(rows)
    for r in rows:
        assert r["passage"].strip() and r["read_via"].strip(), r["evidence_id"]
        assert r["source"] in srcs, r["evidence_id"]
        assert "matched word for word" in r["read_via"], r["evidence_id"]
        if r["company"]:
            # A company's words count only from its own site or filings (the owner's card HC-7).
            assert srcs[r["source"]]["url"].startswith("https://www.sec.gov/Archives/edgar/data/"), r["evidence_id"]


@pytest.mark.parametrize("key", list(NEW))
def test_each_new_process_meets_the_evidence_rule(key):
    srcs = sources_by_key()
    ev = {r["evidence_id"]: r for r in read("evidence.csv")}
    row = next(r for r in read("expected-changes.csv") if r["key"] == key)
    ids = b42.keys(row["evidence"])
    # A row names the processes it supports; a parent's evidence may also be its children's.
    assert all(i in ev and any(x == key or x.startswith(key + "-") for x in b42.keys(ev[i]["process"]))
               for i in ids), key
    tier1 = [i for i in ids if not ev[i]["company"] and srcs[ev[i]["source"]]["tier"] == "1"]
    companies = {ev[i]["company"] for i in ids if ev[i]["company"]}
    assert tier1 or len(companies) >= 3, key
    cited = set(b42.keys(next(r for r in read("new-texts.csv") if r["key"] == key)["sources"]))
    assert {ev[i]["source"] for i in ids} <= cited, key


def test_the_new_sources_are_tier_1_with_their_versions_and_access_dates(built):
    g = built[0]
    for r in read("sources.csv"):
        iri = URIRef(r["url"])
        assert r["tier"] == "1" and r["access_date"] == "2026-12-02", r["key"]
        assert g.value(iri, DCTERMS.title) == Literal(r["title"], lang="en")
        assert g.value(iri, DCTERMS.hasVersion) == Literal(r["version"], lang="en")
        assert str(g.value(iri, d.DSBP.accessDate)) == r["access_date"]
        assert list(g.subjects(DCTERMS.source, iri)), r["key"]


def test_no_iso_text_is_quoted():
    for r in read("evidence.csv") + read("sources.csv"):
        assert "iso.org" not in str(r).lower()


# The move (HC-8) -----------------------------------------------------------------------------------------------------

def test_manage_fleet_moves_under_truck_transport_with_its_texts_unchanged(before, built):
    old, new = before[0], built[0]
    s = proc(MOVED)
    assert list(new.objects(s, SKOS.broader)) == [proc(TRUCK)]
    assert d.level(old, s) == 4 and d.level(new, s) == 3
    keep = {(p, o) for p, o in old.predicate_objects(s) if p not in (SKOS.broader, d.DSBP.taxonomyLevel)}
    now = {(p, o) for p, o in new.predicate_objects(s) if p not in (SKOS.broader, d.DSBP.taxonomyLevel)}
    assert now - keep == {(SKOS.changeNote, Literal(b42.REVISED, lang="en"))}
    assert keep <= now
    row = next(r for r in built[1] if r["new_iri"] == str(s))
    assert row["status"] == "modified"
    assert row["note"].endswith("; moved from DSBP-P-000395 to DSBP-P-000798 (DSBP-DEC-0117)")


def test_the_only_changes_to_existing_processes_are_the_approved_ones():
    rows = [r for r in read("expected-changes.csv") if r["change"] != "new"]
    got = {k: {r["baseline_id"] for r in rows if r["change"] == k} for k in ("move", "merge", "rename")}
    assert got == b42.APPROVED == {"move": {MOVED}, "merge": set(MERGED), "rename": set(RENAMED)}


def test_the_only_existing_process_whose_parent_changes_is_manage_fleet(before, built):
    old, new = before[0], built[0]
    moved = {s for s in d.processes(old) & d.processes(new)
             if set(old.objects(s, SKOS.broader)) != set(new.objects(s, SKOS.broader))}
    assert moved == {proc(MOVED)}


def test_a_move_no_card_approves_is_refused(tmp_path):
    folder = tmp_path / "b"
    shutil.copytree(HERE, folder, ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache"))
    path = folder / "expected-changes.csv"
    path.write_text(path.read_text(encoding="utf-8") + ",DSBP-P-000398,move,,OM-TRUCK,3,DSBP-DEC-0117,none,\n",
                    encoding="utf-8")
    with pytest.raises(ValueError, match="DSBP-P-000398: a move no card approves"):
        b42.Batch(folder)


def test_an_edit_whose_passage_occurs_twice_in_its_value_is_refused(before):
    e = {"id": "DSBP-P-000121", "label": "Manage Inventory Re-brands", "predicate": "skos:scopeNote",
         "old": "routine re-branding", "new": "routine re-designation"}
    with pytest.raises(ValueError, match="occurs 2 times"):
        b42.apply_edit(copy(before[0]), e, b42.Batch())


# The merge (T12) and the fidelity table ------------------------------------------------------------------------------

def fidelity_misses(g: rdflib.Graph, rows: list[dict], before_rows: list[dict]) -> list[str]:
    """Each row of fidelity.csv whose words are not in the survivor's field, and each merged process whose map row
    does not name its survivor."""
    misses = []
    table = read("fidelity.csv")
    for r in table:
        pre, local = r["field"].split(":")
        values = [str(o) for o in g.objects(proc(r["survivor_id"]), URIRef(NS[pre] + local))]
        if not any(r["words"] in v for v in values):
            misses.append(f"{r['removed_id']} {r['item']}: not in {r['survivor_id']}'s {r['field']}")
    by_old = {r["baseline_iri"]: r for r in rows}
    old_of = {r["new_iri"]: r["baseline_iri"] for r in before_rows if r["new_iri"]}
    for ident in {r["removed_id"] for r in table if r["change"].startswith("merged into")}:
        row = by_old[old_of[str(proc(ident))]]
        survivor = next(r["survivor_id"] for r in table if r["removed_id"] == ident)
        if row["new_iri"] or row["status"] != "excluded" or f"merged into {survivor} " not in row["note"]:
            misses.append(f"{ident}: its map row does not point to {survivor}")
    return misses


def test_every_fidelity_item_lives_in_the_survivor(before, built):
    assert fidelity_misses(built[0], built[1], before[1]) == []


def test_the_table_covers_both_merged_processes_the_rename_and_the_move():
    table = read("fidelity.csv")
    assert {r["removed_id"] for r in table} >= set(MERGED) | {"DSBP-P-000121", "DSBP-P-000395"}
    for ident in MERGED:
        kinds = {r["kind"] for r in table if r["removed_id"] == ident}
        assert "dimension value" in kinds, ident


def test_the_fidelity_check_fails_on_a_copy_with_one_item_lost(before, built):
    g = copy(built[0])
    s = proc(SURVIVOR)
    note = next(o for o in g.objects(s, SKOS.scopeNote) if "working-level ranges" in str(o))
    g.remove((s, SKOS.scopeNote, note))
    g.add((s, SKOS.scopeNote, Literal(str(note).replace("working-level ranges", "levels"), lang="en")))
    assert any("working-level ranges" in m for m in fidelity_misses(g, built[1], before[1]))


def test_the_fidelity_check_fails_on_a_map_row_that_lost_its_survivor(before, built):
    rows = [dict(r) for r in built[1]]
    for r in rows:
        if "merged into DSBP-P-000110 " in r["note"]:
            r["note"] = "DSBP-DEC-0117: merged"
            break
    assert any("does not point to" in m for m in fidelity_misses(built[0], rows, before[1]))


def test_the_merged_processes_leave_the_core(before, built):
    g = built[0]
    for ident in MERGED:
        assert (proc(ident), None, None) not in g and (None, None, proc(ident)) not in g
        assert proc(ident) in d.processes(before[0])
    assert len(d.processes(g)) == len(d.processes(before[0])) + len(NEW) - len(MERGED)


def test_a_merge_of_a_process_with_a_child_is_refused(before):
    g, rows = copy(before[0]), [dict(r) for r in before[1]]
    g.add((proc("DSBP-P-000800"), SKOS.broader, proc(MERGED[0])))
    r = next(x for x in read("expected-changes.csv") if x["baseline_id"] == MERGED[0])
    with pytest.raises(ValueError, match="has children"):
        b42.merge(g, rows, r, b42.Batch())


def test_a_merge_of_a_process_something_points_at_is_refused(before):
    g, rows = copy(before[0]), [dict(r) for r in before[1]]
    g.add((proc("DSBP-P-000109"), SKOS.related, proc(MERGED[1])))
    r = next(x for x in read("expected-changes.csv") if x["baseline_id"] == MERGED[1])
    with pytest.raises(ValueError, match="is the object of 1 statements"):
        b42.merge(g, rows, r, b42.Batch())


# The renames (T12's survivor, T13) and the edits ---------------------------------------------------------------------

@pytest.mark.parametrize("ident", sorted(RENAMED))
def test_the_renamed_processes_keep_their_old_labels(before, built, ident):
    old, new = RENAMED[ident]
    s = proc(ident)
    assert before[0].value(s, SKOS.prefLabel) == Literal(old, lang="en")
    assert built[0].value(s, SKOS.prefLabel) == Literal(new, lang="en")
    assert Literal(old, lang="en") in set(built[0].objects(s, d.DSBP.priorPreferredLabel))
    row = next(r for r in built[1] if r["new_iri"] == str(s))
    assert row["status"] in ("relabeled", "modified")


def test_no_text_keeps_the_merged_or_renamed_labels_except_as_alternative_or_prior_labels(built):
    g = built[0]
    gone = ["Develop Crude/Feedstock Inventory Policy", "Develop Intermediates Inventory Policy", "Develop Finished Product Inventory Policy",
            "Manage Inventory Re-brands", "CM-1-1-3-7-2", "CM-1-1-3-7-3", "CM-1-1-3-7-1/-2/-3"]
    for s, p, o in g:
        if isinstance(o, Literal) and p not in (SKOS.altLabel, d.DSBP.priorPreferredLabel):
            assert not [x for x in gone if x in str(o)], (s, p)


def test_an_edit_whose_passage_is_not_there_is_refused(before):
    g = copy(before[0])
    e = {"id": "DSBP-P-000694", "label": "Terminal Services", "predicate": "skos:scopeNote",
         "old": "a passage that is not there", "new": "x"}
    with pytest.raises(ValueError, match="0 values hold"):
        b42.apply_edit(g, e, b42.Batch())


def test_an_edit_on_the_wrong_label_is_refused(before):
    e = {"id": "DSBP-P-000694", "label": "Terminal Operations", "predicate": "skos:scopeNote", "old": "", "new": "x"}
    with pytest.raises(ValueError, match="not 'Terminal Operations'"):
        b42.apply_edit(copy(before[0]), e, b42.Batch())


def test_the_new_texts_carry_no_working_codes(built):
    """Batch, trim, card and question codes stay in the change notes and the batch's records (DSBP-DEC-0085)."""
    for s, p, o in built[0]:
        if isinstance(o, Literal) and p != SKOS.changeNote:
            assert not re.search(r"\bB42\b|\bT(12|13|27)\b|\bHC-\d|\bQ-OM-\d|\bOM-[A-Z]", str(o)), (s, p)


def test_new_logistics_boundaries_point_to_the_approved_trading_survivors(built):
    graph = built[0]
    expected = {
        "DSBP-P-000795": {"DSBP-P-000297", "DSBP-P-000310"},
        "DSBP-P-000796": {"DSBP-P-000310"},
        "DSBP-P-000798": {"DSBP-P-000297", "DSBP-P-000310"},
        "DSBP-P-000799": {"DSBP-P-000297"},
    }
    retired_labels = ("Perform Railcar Actualization", "Perform Truck Actualization",
                      "Perform Vessel & Barge Actualization", "Settle Rail", "Settle Trucks")
    for notation, targets in expected.items():
        scope = str(graph.value(b42.node(notation), SKOS.scopeNote, any=False))
        assert targets <= set(re.findall(r"DSBP-P-\d{6}", scope))
        assert not any(old in scope for old in retired_labels)
        assert {b42.node(target) for target in targets} <= d.processes(graph)


# Nothing else changes ------------------------------------------------------------------------------------------------

def test_only_the_named_processes_and_the_new_sources_change(before, built):
    named = {proc(v[0]) for v in NEW.values()} | {proc(r["id"]) for r in read("edits.csv")}
    named |= {proc(r["baseline_id"]) for r in read("expected-changes.csv") if r["baseline_id"]}
    named |= {URIRef(r["url"]) for r in read("sources.csv")}
    diff = set(before[0]) ^ set(built[0])
    assert {s for s, _, _ in diff} == named
    for i in range(3, 7):
        assert built[i] == before[i], i
    assert built[2] > before[2]


def test_the_built_core_passes_the_release_checks(baseline, built):
    g, rows, approved, term_rows, source_rows, fact_rows, removals, _ = built
    assert d.nothing_lost(baseline, rows, g) == []
    assert d.terms_moved(baseline, term_rows, g) == []
    assert d.sources_moved(baseline, source_rows, g) == []
    assert d.facts_dispositioned(baseline, fact_rows, g, rows) == []
    assert d.only_approved_changed(baseline, g, rows, approved, IGNORE) == []
    assert d.structure(g) == []
    assert d.evidence(baseline, g, rows) == []
    assert d.relationships_kept(baseline, g, rows, set(removals)) == []
    assert len(d.company_neutral(g)) == V5


def test_v3_fails_when_the_batch_s_approvals_are_left_out(baseline, before, built):
    g, rows, approved = built[0], built[1], before[2]
    assert d.only_approved_changed(baseline, g, rows, approved, IGNORE) != []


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


# The taxonomy gate ---------------------------------------------------------------------------------------------------

TAXONOMY = HERE.parents[2] / "skills" / "ontology" / "scripts" / "check_taxonomy.py"
KNOWN = HERE.parent / "B28-code-list-notations" / "taxonomy-known.csv"


def taxonomy_failures(g: rdflib.Graph, tmp_path: Path) -> list[str]:
    path = tmp_path / "candidate.ttl"
    g.serialize(path, format="turtle")
    out = subprocess.run([sys.executable, str(TAXONOMY), f"--code-property={DCTERMS.identifier}", str(path)],
                         capture_output=True, text=True)
    return [line[len("FAIL "):] for line in out.stdout.splitlines() if line.startswith("FAIL ")]


def test_the_core_fails_check_taxonomy_only_where_b28s_list_says(built, tmp_path):
    fails = taxonomy_failures(built[0], tmp_path)
    with KNOWN.open(encoding="utf-8") as fh:
        known = list(csv.DictReader(fh))
    unlisted = [f for f in fails if sum(bool(re.fullmatch(r["pattern"], f)) for r in known) != 1]
    assert unlisted == []
    assert len(fails) == FAILS == sum(int(r["count"]) for r in known)


# The record: every figure computed from the data ---------------------------------------------------------------------

NUM = r"(?<![\d,])(\d[\d,]*)(?![\d,])"
DSBP_ROOT = HERE.parents[1]


def figures(pattern: str, text: str) -> list[int]:
    found = re.findall(pattern.replace("N", NUM), text)
    return [int(x.replace(",", "")) for m in found for x in (m if isinstance(m, tuple) else (m,))]


def flat(path: Path) -> str:
    return " ".join(path.read_text(encoding="utf-8").split())


def row(ident: str) -> str:
    register = (DSBP_ROOT / "registers" / "decision-register.md").read_text(encoding="utf-8")
    return next(line for line in register.splitlines() if line.startswith(f"| {ident} |"))


@pytest.fixture(scope="module")
def counts(before, built):
    edits = read("edits.csv")
    return {"new": len(NEW), "merged": len(MERGED), "renamed": len(RENAMED), "edits": len(edits),
            "edited": len({r["id"] for r in edits}), "sources": len(read("sources.csv")),
            "evidence": len(read("evidence.csv")), "fidelity": len(read("fidelity.csv")),
            "processes": len(d.processes(built[0])), "before": len(d.processes(before[0])),
            "companies": len({r["company"] for r in read("evidence.csv") if r["company"]})}


def test_the_figures_hold_together(counts):
    c = counts
    assert c["processes"] == c["before"] + c["new"] - c["merged"]
    assert c["new"] == 7 and c["merged"] == 2 and c["sources"] == 14


def test_the_readme_states_the_changes_and_holds_the_fidelity_table(counts):
    text, c = flat(HERE / "README.md"), counts
    assert figures(r"adds N processes", text) == [c["new"]]
    assert figures(r"merges N inventory-policy processes into the third", text) == [c["merged"]]
    assert figures(r"N rows of `edits.csv` on N processes", text) == [c["edits"], c["edited"]]
    assert figures(r"N new source records", text) == [c["sources"]]
    assert figures(r"N quotations in `evidence.csv`, from N refiners' annual reports", text) == [
        c["evidence"], c["companies"]]
    assert figures(r"The core goes from N processes to N", text) == [c["before"], c["processes"]]
    assert figures(r"V5 stays at N", text) == [V5]
    assert "DSBP-P-000795 to DSBP-P-000809" in text
    for key, (ident, label, _, _) in NEW.items():
        assert f"| {ident} | {label} |" in text, key
    raw = (HERE / "README.md").read_text(encoding="utf-8")
    assert "| Removed or moved process | Distinctive item | Where it now lives (field: words) |" in raw
    for r in read("fidelity.csv"):
        assert f"| {r['removed_id']} {r['removed_label']} | {r['item']} | {r['survivor_id']} {r['field']}: " \
               f"\"{r['words']}\" |" in raw, r["item"]


def test_the_decision_row_holds_the_changes_and_the_owner_s_cards(counts):
    text, c = row(b42.DECISION), counts
    cells = text.split(" | ")
    assert cells[2].endswith(" Proposed (delegated under DSBP-DEC-0040), pending the independent review.") or \
        cells[2].endswith(" Decided (delegated under DSBP-DEC-0040).")
    assert figures(r"adds N processes", cells[2]) == [c["new"]]
    assert figures(r"merges N inventory-policy processes into the third", cells[2]) == [c["merged"]]
    assert figures(r"N new source records", cells[2]) == [c["sources"]]
    assert "DSBP-P-000795 to DSBP-P-000801" in cells[2]
    owner = cells[3]
    assert owner.startswith('Owner, on the decision card of 2026-12-02 02:19 UTC in the project thread: chose "Add '
                            'the 29 ready ones now" to the question "Add the missing processes across trading, '
                            'finance, HR, IT, logistics and retail?"')
    assert 'chose "Merges and lifts; moves one by one"' in owner
    assert 'chose "Move it under truck transport"' in owner
    assert owner.endswith("Applying it: delegated under DSBP-DEC-0040.") or \
        ("Applying it: delegated under DSBP-DEC-0040. Independent reviewer (Claude Fable 5.2):" in owner
         and owner.endswith("only the status of this decision changed, here, in B42's README and in BUILD-STATUS."))
    assert not re.search(r"\d held", text)


def test_build_status_records_the_batch(counts):
    status = flat(DSBP_ROOT / "BUILD-STATUS.md")
    assert "B42 applied on top (DSBP-DEC-0117, " in status
    assert figures(r"B42 applied on top \(DSBP-DEC-0117, [a-z]+\): N logistics operations processes added", status) \
        == [counts["new"]]


def test_the_skill_gap_is_logged():
    with (DSBP_ROOT / "registers" / "skill-gaps.csv").open(encoding="utf-8", newline="") as fh:
        rows = [r for r in csv.DictReader(fh) if "B42" in r["what_we_did_instead"]]
    assert len(rows) == 1 and rows[0]["status"] == "open"


# The applied batch: the release files are what build_candidate.py writes, byte for byte (DSBP-DEC-0050), taken over
# from B39's test -----------------------------------------------------------------------------------------------------

RELEASE = HERE.parents[1]
RELEASE_FILES = {"--out": RELEASE / "ontology" / "core" / "core.ttl",
                 "--map-out": RELEASE / "migration" / "core-process-map.csv",
                 "--approved-out": RELEASE / "migration" / "core-approved.txt",
                 "--term-map-out": RELEASE / "migration" / "core-term-map.csv",
                 "--source-map-out": RELEASE / "migration" / "core-source-map.csv",
                 "--fact-map-out": RELEASE / "migration" / "core-fact-map.csv",
                 "--removals-out": RELEASE / "migration" / "core-removals.txt"}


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


@pytest.mark.parametrize("flag", ["--map-out", "--term-map-out", "--source-map-out", "--fact-map-out"])
def test_the_release_maps_have_their_columns_and_unix_line_ends(flag):
    data = RELEASE_FILES[flag].read_bytes()
    assert data.splitlines()[0] == b"baseline_iri,new_iri,status,note"
    assert b"\r" not in data


def test_the_release_approved_list_is_the_batch_list(built):
    assert d.read_approved(RELEASE_FILES["--approved-out"]) == built[2]


def test_the_release_removals_are_the_batch_list(built):
    assert d.read_removals(RELEASE_FILES["--removals-out"]) == set(built[6])


def test_the_release_maps_pass_v2(baseline):
    core = d.load(RELEASE_FILES["--out"])
    rows = d.read_map(RELEASE_FILES["--map-out"])
    assert d.nothing_lost(baseline, rows, core) == []
    assert d.terms_moved(baseline, d.read_map(RELEASE_FILES["--term-map-out"]), core) == []
    assert d.sources_moved(baseline, d.read_map(RELEASE_FILES["--source-map-out"]), core) == []
    assert d.facts_dispositioned(baseline, d.read_map(RELEASE_FILES["--fact-map-out"]), core, rows) == []


def test_the_core_is_still_written_with_the_dsbp_prefix():
    text = RELEASE_FILES["--out"].read_text(encoding="utf-8")
    assert f"@prefix dsbp: <{d.DSBP}> ." in text.splitlines()
    assert not re.search(r"^@prefix ns\d+:", text, re.MULTILINE)


def test_b39s_test_keeps_its_snapshot_after_the_comparison_moves():
    text = (HERE.parent / "B39-trading-additions/test_b39_trading_additions.py").read_text(encoding="utf-8")
    assert "def test_the_historical_core_snapshot_is_reproduced" in text
    assert "RELEASE_FILES =" not in text


def test_transport_uses_the_canonical_marine_source(built):
    import importlib.util

    module_path = HERE / "build_transport.py"
    spec = importlib.util.spec_from_file_location("b42_transport", module_path)
    transport = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(transport)
    graph = built[0]
    artifacts = transport.build(graph)
    mode = rdflib.Graph().parse(data=artifacts["transport-mode.ttl"], format="turtle")
    assert list(mode.subjects(DCTERMS.source, transport.RULE))
    assert not d._public(graph, transport.RULE)
    assert not list(mode.predicate_objects(transport.RULE))
    for owner, source in transport.SHARED.items():
        owner_graph = d.load(DSBP_ROOT / "ontology" / owner / f"{owner}.ttl")
        assert not d._public(owner_graph, source)
        assert (None, DCTERMS.source, source) in mode
        assert not list(mode.predicate_objects(source))
    # Apply the candidate profile's optional placement constraint to the historical B42 output.
    shapes_name = "transport-mode-shapes.ttl"
    historical_shapes = artifacts[shapes_name]
    replaced_line = "        shp:PlacedProcess-prefLabel ;"
    assert historical_shapes.count(replaced_line) == 1
    artifacts[shapes_name] = historical_shapes.replace(
        replaced_line, "        shp:PlacedProcess-prefLabel,\n        shp:PlacedProcess-transportMode ;"
    ) + "shp:PlacedProcess-transportMode sh:minCount 0 ;\n    sh:path dsbp:transportMode .\n\n"
    historical_digest = sha256(historical_shapes.encode("utf-8")).hexdigest()
    current_digest = sha256(artifacts[shapes_name].encode("utf-8")).hexdigest()
    old_pin = f'"{shapes_name}": "{historical_digest}"'
    new_pin = f'"{shapes_name}": "{current_digest}"'
    assert artifacts["manifest.json"].count(old_pin) == 1
    artifacts["manifest.json"] = artifacts["manifest.json"].replace(old_pin, new_pin)

    for name, text in artifacts.items():
        assert (DSBP_ROOT / "ontology/transport-mode" / name).read_bytes() == text.encode("utf-8")


def test_check_sh_runs_this_test():
    """check.sh runs the batches' tests from batch_suite.py's list (DSBP-DEC-0103)."""
    text = (HERE.parents[2] / "scripts" / "check.sh").read_text(encoding="utf-8")
    assert "ds_business_process/batches/batch_suite.py tests" in text
    out = subprocess.run([sys.executable, str(HERE.parent / "batch_suite.py"), "tests"], capture_output=True, check=True)
    assert "ds_business_process/batches/B42-logistics-operations/test_b42_logistics_operations.py" in \
        out.stdout.decode().split()
