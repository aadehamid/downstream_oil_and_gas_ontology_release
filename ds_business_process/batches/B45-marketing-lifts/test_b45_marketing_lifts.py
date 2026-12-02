"""Tests for batch B45 (C9), Marketing's template steps lifted into their parents and two merges, written before the
release files were rebuilt (validation first, DSBP-DEC-0011).

* `lifts.csv` is pinned: 63 processes leave the core, by trim T18 (20), T19 (15), T20 (9) and T21 (19), 61 lifted and
  2 merged. `held.csv` lists the 2 merges the fidelity rule stops and the 4 moves the owner decides one by one, and
  none of them is built: each is still in the core with its children.
* The script refuses a held process, a lift whose survivor is not its parent (or its parent's merge survivor), a
  survivor that is removed or not in the core, a removed process whose child stays, an unknown change and a process
  named twice, each with a tamper test.
* The fidelity rule (integrator's brief of 2026-12-02, points 1 to 4): each removed process's whole paragraph, the
  items the fidelity table names for it, its sources, and a merged process's inputs and label are on its survivor, and
  the build refuses a broken copy. Round 1 of the review added: no APQC element is copied, one primary output per
  process, the merges' rewritten clauses, the wider term list and the figures of the survivors table. Each removed process's migration-map row is excluded and its note names its
  survivor's IRI. The README's fidelity table matches `fidelity.csv`.
* Nothing else changes: the core is B28's less the removed processes, plus the survivors' new scope notes, change
  notes, sources, the merges' widened definitions, outputs, inputs, labels and rewritten clauses; the term, source and fact maps and the removals
  list are B28's; the approved list is B28's plus each removed process's old code and each survivor's ID.
* Check V5 stays at 3; checks V2 (with the term, source and fact maps) to V4 and V6 to V7 pass; the taxonomy gate holds
  with B28's `taxonomy-known.csv`.
* The README, the decision row and BUILD-STATUS state the figures, each computed from the data.
* The release files and `fidelity.csv` are what build_candidate.py writes, byte for byte (DSBP-DEC-0050). This
  batch's test takes the comparison of the release files over from B28's.
"""
from __future__ import annotations

import csv
import importlib.util
import re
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

_spec = importlib.util.spec_from_file_location("b45_build_candidate", HERE / "build_candidate.py")
b45 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(b45)

P = "https://w3id.org/ds-bp/ontology/process/DSBP-P-"
IGNORE = frozenset({SKOS.notation})
V5 = 3
REMOVED, LIFTED, MERGED = 63, 61, 2
PER_TRIM = {"T18": 20, "T19": 15, "T20": 9, "T21": 19}
MERGES = {"000493": "000497", "000512": "000501"}
HELD = {"000406": "merge held by the fidelity rule", "000667": "merge held by the fidelity rule",
        "000663": "move: the owner's call", "000664": "move: the owner's call", "000665": "move: the owner's call",
        "000505": "move: the owner's call"}
KNOWN = HERE.parent / "B28-code-list-notations" / "taxonomy-known.csv"
TAXONOMY = HERE.parents[2] / "skills" / "ontology" / "scripts" / "check_taxonomy.py"


@pytest.fixture(scope="module")
def baseline():
    return d.load(d.BASELINE_CORE)


@pytest.fixture(scope="module")
def prev():
    return b45.PREV.build()


@pytest.fixture(scope="module")
def built():
    return b45.build()


def lifts() -> list[dict]:
    return b45.read_csv("lifts.csv")


def copy(g: rdflib.Graph) -> rdflib.Graph:
    out = rdflib.Graph()
    out += g
    return out


# The plan -------------------------------------------------------------------------------------------------------------

def test_lifts_csv_is_pinned():
    rows = lifts()
    assert len(rows) == REMOVED
    assert sum(r["change"] == "lift" for r in rows) == LIFTED
    assert {r["process"][len(P):]: r["survivor"][len(P):] for r in rows if r["change"] == "merge"} == MERGES
    got: dict[str, int] = {}
    for r in rows:
        got[r["trim"]] = got.get(r["trim"], 0) + 1
    assert got == PER_TRIM


def test_held_csv_is_pinned_and_none_of_it_is_built(built):
    held = b45.read_csv("held.csv")
    assert {r["process"][len(P):]: r["kind"] for r in held} == HELD
    assert all(r["reason"].strip() for r in held)
    g = built[0]
    for ident in HELD:
        x = URIRef(P + ident)
        assert x in d.processes(g)
    for ident in ("000406", "000667", "000505"):
        assert len(set(g.subjects(SKOS.broader, URIRef(P + ident)))) == (6 if ident == "000505" else 0)


def tampered(prev, edit, name="lifts.csv"):
    """Run plan() on B28's core with lifts.csv or held.csv edited in memory."""
    original = b45.read_csv

    def fake(n):
        rows = original(n)
        return edit(rows) if n == name else rows
    b45.read_csv = fake
    try:
        return b45.plan(copy(prev[0]))
    finally:
        b45.read_csv = original


def test_the_plan_passes_untouched(prev):
    assert len(tampered(prev, lambda rows: rows)) == REMOVED


@pytest.mark.parametrize("edit, message", [
    (lambda rows: rows + [{"process": P + "000663", "change": "lift", "survivor": P + "000660", "trim": "T20"}],
     "is held"),
    (lambda rows: [dict(r, survivor=P + "000421") if r["process"] == P + "000402" else r for r in rows],
     "must be its parent"),
    (lambda rows: [dict(r, survivor=P + "000402") if r["process"] == P + "000403" else r for r in rows],
     "not a kept process"),
    (lambda rows: [dict(r, survivor=P + "999999") if r["process"] == P + "000403" else r for r in rows],
     "not a kept process"),
    (lambda rows: [r for r in rows if r["process"] != P + "000494"], "that stays"),
    (lambda rows: [dict(r, change="move") if r["process"] == P + "000403" else r for r in rows], "unknown change"),
    (lambda rows: rows + [rows[0]], "twice"),
    (lambda rows: rows + [{"process": P + "999998", "change": "lift", "survivor": P + "000401", "trim": "T18"}],
     "not a process in the core"),
])
def test_a_broken_plan_is_refused(prev, edit, message):
    with pytest.raises(ValueError, match=message):
        tampered(prev, edit)


def test_a_process_another_names_is_refused(prev):
    g = copy(prev[0])
    g.add((URIRef(P + "000426"), d.DSBP.governedBy, URIRef(P + "000404")))
    original = b45.read_csv
    try:
        with pytest.raises(ValueError, match="names DSBP-P-000404"):
            b45.plan(g)
    finally:
        b45.read_csv = original


# The fidelity rule ----------------------------------------------------------------------------------------------------

def test_every_removed_process_lands_in_its_survivor(prev, built):
    assert b45.fidelity_losses(prev[0], built[0], lifts(), built[7]) == []


@pytest.mark.parametrize("ident", ["000404", "000499", "000512", "000670"])
def test_a_broken_copy_fails_the_fidelity_check(prev, built, ident):
    """Drop one sentence of the removed process's words from its survivor: the check fails."""
    after = copy(built[0])
    row = next(r for r in lifts() if r["process"] == P + ident)
    s = URIRef(row["survivor"])
    note = next(o for o in after.objects(s, SKOS.scopeNote) if str(o).startswith("Steps and merged work"))
    definition = str(prev[0].value(URIRef(P + ident), SKOS.definition))
    assert definition in str(note)
    after.remove((s, SKOS.scopeNote, note))
    after.add((s, SKOS.scopeNote, Literal(str(note).replace(definition, "(gone)"), lang="en")))
    assert any(ident in f for f in b45.fidelity_losses(prev[0], after, lifts(), built[7]))


def test_a_dropped_source_fails_the_fidelity_check(prev, built):
    """A source a removed process cites and its survivor did not: drop it from the survivor, and the check fails."""
    r, src = next((r, src) for r in lifts() for src in prev[0].objects(URIRef(r["process"]), DCTERMS.source)
                  if (URIRef(r["survivor"]), DCTERMS.source, src) not in prev[0])
    after = copy(built[0])
    after.remove((URIRef(r["survivor"]), DCTERMS.source, src))
    assert any(str(src) in f for f in b45.fidelity_losses(prev[0], after, lifts(), built[7]))


def test_no_apqc_element_of_a_removed_process_is_copied(prev, built):
    """Round 1, finding 3: 1.2's review called several of these elements false matches, so the survivor does not take
    them on; the migration map names each with its mapping decision. Copying one fails the check."""
    refs = {(URIRef(r["survivor"]), e) for r in lifts() for e in prev[0].objects(URIRef(r["process"]),
                                                                                 DCTERMS.references)}
    new = {(s, e) for s, e in refs if (s, DCTERMS.references, e) not in prev[0]}
    assert len(new) > 50
    assert all((s, DCTERMS.references, e) not in built[0] for s, e in new)
    after = copy(built[0])
    s, e = sorted(new)[0]
    after.add((s, DCTERMS.references, e))
    assert any("was copied" in f for f in b45.fidelity_losses(prev[0], after, lifts(), built[7]))
    old = {r["new_iri"]: r["baseline_iri"] for r in prev[1] if r["new_iri"]}
    notes = {r["baseline_iri"]: r["note"] for r in built[1]}
    for r in lifts():
        for e in prev[0].objects(URIRef(r["process"]), DCTERMS.references):
            assert d.local_id(str(e)) in notes[old[r["process"]]].split("APQC element")[1]


def test_the_source_map_says_which_elements_no_process_references_now(prev, built):
    """Round 2, finding 1: an APQC element only removed processes referenced has no referencing process after the
    batch, and its source-map row says so; every other row is B28's."""
    before, after = prev[0], built[0]
    changed = 0
    for old, new in zip(prev[4], built[4]):
        iri = URIRef(old["new_iri"]) if old["new_iri"] else None
        lost = (iri is not None and (None, DCTERMS.references, iri) in before
                and (None, DCTERMS.references, iri) not in after)
        if lost and b45.REFERENCED in old["note"]:
            assert new["note"] == old["note"].replace(b45.REFERENCED, b45.NO_LONGER)
            changed += 1
        else:
            assert new == old
        assert not (iri is not None and (None, DCTERMS.references, iri) not in after and b45.REFERENCED in new["note"])
    assert changed > 0


def test_a_map_row_says_when_the_survivor_already_references_an_element(prev, built):
    old = {r["new_iri"]: r["baseline_iri"] for r in prev[1] if r["new_iri"]}
    notes = {r["baseline_iri"]: r["note"] for r in built[1]}
    seen = 0
    for r in lifts():
        s = URIRef(r["survivor"])
        for e in prev[0].objects(URIRef(r["process"]), DCTERMS.references):
            note = notes[old[r["process"]]]
            if (s, DCTERMS.references, e) in prev[0]:
                assert f"already references" in note and d.local_id(str(e)) in note.split("already references")[1]
                seen += 1
            else:
                assert d.local_id(str(e)) in note.split("does not take on")[1].split(";")[0]
    assert seen > 0


def test_a_missing_merged_input_or_label_fails_the_fidelity_check(prev, built):
    after = copy(built[0])
    s = URIRef(P + "000501")
    v = next(prev[0].objects(URIRef(P + "000512"), d.DSBP.keyInputFlow))
    after.remove((s, d.DSBP.keyInputFlow, v))
    after.remove((s, SKOS.altLabel, Literal("Lifecycle Management", lang="en")))
    fails = b45.fidelity_losses(prev[0], after, lifts(), built[7])
    assert any("the input" in f for f in fails) and any("alternative label" in f for f in fails)


def test_each_process_has_at_most_one_primary_output(prev, built):
    """Round 1, finding 5: the baseline's shapes allow one primary output. A merge's survivor names both outcomes in
    one value, and the merged process's own output stays in its paragraph."""
    g = built[0]
    assert all(len(set(g.objects(x, d.DSBP.primaryOutputFlow))) <= 1 for x in d.processes(g))
    for merged, survivor in MERGES.items():
        out = str(g.value(URIRef(P + survivor), d.DSBP.primaryOutputFlow))
        for x in (merged, survivor):
            first = str(prev[0].value(URIRef(P + x), d.DSBP.primaryOutputFlow))
            assert first[1:].lower() in out.lower()
    after = copy(g)
    after.add((URIRef(P + "000501"), d.DSBP.primaryOutputFlow, Literal("a second output", lang="en")))
    assert any("more than one primary output" in f for f in b45.fidelity_losses(prev[0], after, lifts(), built[7]))


@pytest.mark.parametrize("ident, cut", [("000498", "Excludes "), ("000673", "Purpose: "),
                                        ("000670", "Operating mode: "), ("000495", "Out of scope:")])
def test_a_cut_boundary_purpose_or_mode_fails_the_fidelity_check(prev, built, ident, cut):
    """Round 1, findings 1 and 2: each step's "Excludes" sentence, out-of-scope line, purpose and mode stay whole; cut
    the marker from the step's paragraph, and the check fails."""
    after = copy(built[0])
    s = URIRef(next(r["survivor"] for r in lifts() if r["process"] == P + ident))
    note = next(o for o in after.objects(s, SKOS.scopeNote) if str(o).startswith("Steps and merged work"))
    label = str(prev[0].value(URIRef(P + ident), SKOS.prefLabel))
    line = next(x for x in str(note).split("\n") if x.startswith(label + ":"))
    assert cut in line
    after.remove((s, SKOS.scopeNote, note))
    after.add((s, SKOS.scopeNote, Literal(str(note).replace(line, line.replace(cut, "", 1)), lang="en")))
    assert any(ident in f for f in b45.fidelity_losses(prev[0], after, lifts(), built[7]))


@pytest.mark.parametrize("ident, items", [
    ("000434", ["PMPA", "franchise"]),
    ("000503", ["registration", "fuels", "additives", "lubricants", "blend components", "Regulatory"]),
    ("000518", ["refining", "blending", "lubricants", "packaging"]),
    ("000673", ["labor", "works-council", "Privacy"]),
    ("000495", ["legitimate sources only"]),
])
def test_the_fidelity_table_names_the_regulatory_commodity_and_actor_terms(built, ident, items):
    """Round 1, finding 7: the table names laws, registration, commodities, operations and control functions."""
    row = next(t for t in built[7] if t["process"] == P + ident)
    have = [i.lower() for i in row["distinctive_items"].split("; ")]
    assert all(i.lower() in have for i in items), (items, have)


@pytest.mark.parametrize("ident, old, new", [(r["process"][len(P):], r["old"], r["value"])
                                             for r in b45.read_csv("survivors.csv") if r["field"] == "scopeNote-replace"])
def test_the_merges_rewrite_the_survivors_clauses_that_exclude_the_merged_work(prev, built, ident, old, new):
    """Round 1, finding 4: each clause of a survivor's own note that excluded or pointed at the merged process is
    replaced; the replacement is there and the old clause is not."""
    def notes(g):
        return " ".join(str(o) for o in g.objects(URIRef(P + ident), SKOS.scopeNote))
    assert notes(prev[0]).count(old) == 1
    assert old not in notes(built[0]) and new in notes(built[0])


def test_a_replacement_whose_clause_is_missing_is_refused(prev, monkeypatch):
    original = b45.read_csv

    def fake(n):
        rows = original(n)
        if n == "survivors.csv":
            rows = [dict(r, old=r["old"] + " (not there)") if r["field"] == "scopeNote-replace" else r for r in rows]
        return rows
    monkeypatch.setattr(b45, "read_csv", fake)
    with pytest.raises(ValueError, match="exactly once"):
        b45.apply(copy(prev[0]), b45.plan(copy(prev[0])))


def test_the_merges_state_where_their_merged_exclusions_stop(built):
    for survivor, merged in (("000497", "Visioning And Implementation Planning"), ("000501", "Lifecycle Management")):
        notes = " ".join(str(o) for o in built[0].objects(URIRef(P + survivor), SKOS.scopeNote))
        assert f"Since {merged} (" in notes and "no longer apply" in notes


def test_the_build_refuses_a_loss(prev, monkeypatch):
    real = b45.carried
    monkeypatch.setattr(b45, "carried", lambda g, x, change: real(g, x, change).split(":")[0] + ": (cut)")
    with pytest.raises(ValueError, match="the fidelity rule fails"):
        b45.build()


def test_the_fidelity_table_names_items_for_every_removed_process(built):
    table = built[7]
    assert [t["process"] for t in table] == [r["process"] for r in lifts()]
    assert all(t["distinctive_items"] and t["lands_in"].startswith("skos:scopeNote") for t in table)
    assert all(t["lands_in"].endswith("skos:definition") == (t["change"] == "merge") for t in table)


def test_the_merged_survivors_definitions_name_the_merged_work(built):
    g = built[0]
    d497 = str(g.value(URIRef(P + "000497"), SKOS.definition))
    d501 = str(g.value(URIRef(P + "000501"), SKOS.definition))
    for phrase in ("innovation vision and implementation plans", "market needs and signals", "R&D effort",
                   "ideation from evidenced needs", "regulatory dimensions"):
        assert phrase in d497
    for phrase in ("lifecycle and portfolio", "technology needs", "valuing and assessing portfolio elements",
                   "stage, stop, accelerate, extend, reposition, and retirement recommendations",
                   "regulatory and quality gates"):
        assert phrase in d501


def test_each_removed_process_has_an_excluded_map_row_naming_its_survivor(built):
    rows = {r["baseline_iri"]: r for r in built[1]}
    prev_rows = {r["new_iri"]: r for r in b45.PREV.build()[1] if r["new_iri"]}
    for r in lifts():
        old = prev_rows[r["process"]]["baseline_iri"]
        m = rows[old]
        assert m["status"] == "excluded" and m["new_iri"] == ""
        verb = "lifted into the scope note of" if r["change"] == "lift" else "merged into"
        assert f"was {r['process'][len(P) - 7:]}; {verb} {r['survivor']}, which carries its definition and work " \
               f"(trim {r['trim']}, DSBP-DEC-0120)" in m["note"]
    for survivor in {r["survivor"] for r in lifts()}:
        m = next(x for x in built[1] if x["new_iri"] == survivor)
        assert "DSBP-DEC-0120" in m["note"]
        assert m["status"] == ("modified" if survivor[len(P):] in MERGES.values() else "retained")


def test_the_readme_fidelity_table_matches_fidelity_csv(built):
    text = (HERE / "README.md").read_text(encoding="utf-8")
    for t in built[7]:
        line = (f"| {t['process'][len(P) - 7:]} {t['label']} | {t['trim']} {t['change']} | {t['distinctive_items']} | "
                f"{t['survivor'][len(P) - 7:]} {t['survivor_label']}: {t['lands_in']} |")
        assert line in text, t["process"]


# Nothing else changes -------------------------------------------------------------------------------------------------

def test_nothing_else_changes(prev, built):
    before, after = prev[0], built[0]
    removed = {URIRef(r["process"]) for r in lifts()}
    survivors = {URIRef(r["survivor"]) for r in lifts()} | {URIRef(r["process"]) for r in b45.read_csv("survivors.csv")}
    gone = set(before) - set(after)
    added = set(after) - set(before)
    merged_survivors = {URIRef(P + x) for x in MERGES.values()}
    assert all(s in removed or o in removed or (s in merged_survivors and p in (
        SKOS.definition, SKOS.scopeNote, d.DSBP.primaryOutputFlow)) for s, p, o in gone)
    assert {s for s, _, _ in added} == survivors
    assert {p for _, p, _ in added} <= {SKOS.scopeNote, SKOS.changeNote, SKOS.definition, DCTERMS.source,
                                         SKOS.altLabel, d.DSBP.keyInputFlow, d.DSBP.primaryOutputFlow,
                                         SKOS.editorialNote, DCTERMS.provenance}
    assert {p for s, p, _ in added if s not in merged_survivors} <= {SKOS.scopeNote, SKOS.changeNote, DCTERMS.source,
                                                                     SKOS.editorialNote, DCTERMS.provenance}
    assert {s for s, p, _ in gone if p == SKOS.definition and s not in removed} == merged_survivors
    for i in (3, 5, 6):
        assert built[i] == prev[i], i
    assert [{k: v for k, v in r.items() if k != "note"} for r in built[4]] == \
        [{k: v for k, v in r.items() if k != "note"} for r in prev[4]]
    old = {r["new_iri"]: r["baseline_iri"] for r in prev[1] if r["new_iri"]}
    assert built[2] == prev[2] | {d.local_id(old[r["process"]]) for r in lifts()} | {d.local_id(str(s)) for s in
                                                                                       survivors}


CARRIED_FIELDS = (SKOS.definition, SKOS.scopeNote, d.DSBP.keyInputFlow, d.DSBP.primaryOutputFlow, d.DSBP.primaryPurpose)


@pytest.mark.parametrize("phrase", ["KPI Store", "KPI workstream", "40 CFR Part 79", "competition-law", "privacy",
                                    "EIA", "batch 21", "Legal", "consent", "stage-gate"])
def test_word_for_word_carrying_cuts_no_phrase(prev, built, phrase):
    """Lifted and merged words move, they are not cut: across the processes' definitions, scope notes, flows and
    purposes, a phrase occurs at least as often after the batch as before."""
    def count(g):
        return sum(str(o).count(phrase) for p in CARRIED_FIELDS for s, o in g.subject_objects(p)
                   if str(s).startswith(P))
    assert count(prev[0]) > 0
    assert count(built[0]) >= count(prev[0])


def test_the_core_still_says_kpi_store_79_times_outside_its_description(built):
    """B18's record of the "KPI Store" literals counts 79 occurrences outside the description; the release core keeps
    them all, on the parents where steps were lifted (note of 2026-12-02 in B18's record)."""
    ontology = URIRef("https://w3id.org/mpc/ontology/modules/core")
    assert sum(str(o).count("KPI Store") for s, _, o in built[0] if isinstance(o, Literal) and s != ontology) == 79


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


def test_the_core_fails_check_taxonomy_only_where_b28s_list_says(built, tmp_path):
    path = tmp_path / "candidate.ttl"
    built[0].serialize(path, format="turtle")
    out = subprocess.run([sys.executable, str(TAXONOMY), f"--code-property={DCTERMS.identifier}", str(path)],
                         capture_output=True, text=True)
    fails = [line[len("FAIL "):] for line in out.stdout.splitlines() if line.startswith("FAIL ")]
    with KNOWN.open(encoding="utf-8") as fh:
        known = list(csv.DictReader(fh))
    assert all(sum(bool(re.fullmatch(r["pattern"], f)) for r in known) == 1 for f in fails)
    assert len(fails) == sum(int(r["count"]) for r in known)


# The record: every figure computed from the data ----------------------------------------------------------------------

NUM = r"(?<![\d,])(\d[\d,]*)(?![\d,])"


def figures(pattern: str, text: str) -> list[int]:
    found = re.findall(pattern.replace("N", NUM), text)
    return [int(x.replace(",", "")) for m in found for x in (m if isinstance(m, tuple) else (m,))]


def flat(path: Path) -> str:
    return " ".join(path.read_text(encoding="utf-8").split())


def row(ident: str) -> str:
    register = (HERE.parents[1] / "registers" / "decision-register.md").read_text(encoding="utf-8")
    return next(line for line in register.splitlines() if line.startswith(f"| {ident} |"))


@pytest.fixture(scope="module")
def counts(prev, built):
    removed_old = {r["baseline_iri"].rsplit("/", 1)[1] for r in built[1]
                   if r["status"] == "excluded" and "DSBP-DEC-0120" in r["note"]}
    held_facts = [r for r in built[5] if r["note"].startswith("held")
                  and any(end in removed_old for end in r["baseline_iri"].rsplit("/", 1)[1].split("--")[::2])]
    survivors = {r["survivor"] for r in lifts()}
    return {"removed": len(removed_old), "before": len(d.processes(prev[0])), "after": len(d.processes(built[0])),
            "survivors": len(survivors), "held_facts": len(held_facts), "held": len(b45.read_csv("held.csv"))}


def test_the_figures_hold_together(counts):
    c = counts
    assert c["removed"] == REMOVED == sum(PER_TRIM.values()) == LIFTED + MERGED
    assert c["before"] - c["after"] == REMOVED
    assert c["held"] == len(HELD)


def test_the_readme_states_the_figures(counts):
    text, c = flat(HERE / "README.md"), counts
    assert figures(r"N processes leave the core: N lifted and N merged", text) == [c["removed"], LIFTED, MERGED]
    assert figures(r"from N processes to N", text) == [c["before"], c["after"]]
    assert figures(r"T18: N; T19: N; T20: N; T21: N", text) == list(PER_TRIM.values())
    assert figures(r"into N survivors", text) == [c["survivors"]]
    assert figures(r"N facts? that waits? for evidence ha(?:s|ve) an end", text) == [c["held_facts"]]


def test_the_readme_states_the_per_survivor_and_held_figures(prev, built):
    """Round 1, finding 8: the survivors table's counts, the held merges' step counts and V5's figure."""
    text = (HERE / "README.md").read_text(encoding="utf-8")
    per: dict[str, int] = {}
    for r in lifts():
        per[r["survivor"]] = per.get(r["survivor"], 0) + 1
    for s, n in per.items():
        label = str(prev[0].value(URIRef(s), SKOS.prefLabel))
        trims = {r["trim"] for r in lifts() if r["survivor"] == s}
        assert f"| {s[len(P) - 7:]} {label} | {n} | {', '.join(sorted(trims))} |" in text
    assert len(re.findall(r"^\| DSBP-P-\d{6} [^|]+ \| \d+ \| T\d+ \|$", text, re.M)) == len(per)
    for ident in ("000406", "000667"):
        steps = sum(1 for r in lifts() if r["survivor"] == P + ident)
        label = str(prev[0].value(URIRef(P + ident), SKOS.prefLabel))
        section = text[text.index(f"**Merge of {label}"):]
        assert figures(r"Its N steps are lifted", section.split("\n")[0]) == [steps]
    assert figures(r"V5 stays at N", " ".join(text.split())) == [V5]
    assert figures(r"links N measures to Analyze Market Data \(DSBP-P-000404\) and N to Analyze Competitor Data",
                   " ".join(text.split())) == [6, 1]  # the KPI file as it stood at 02:22 UTC on 2026-12-02, outside the repository


def test_the_decision_row_states_the_figures(counts):
    text, c = row("DSBP-DEC-0120"), counts
    assert "batches/B45-marketing-lifts/" in text
    assert figures(r"N processes leave the core: N lifted and N merged", text) == [c["removed"], LIFTED, MERGED]
    assert figures(r"from N processes to N", text) == [c["before"], c["after"]]
    assert "Merges and lifts; moves one by one" in text
    assert figures(r"V5 stays at N", text) == [V5]
    assert re.search(r"Proposed \(delegated under DSBP-DEC-0040\), pending the independent review|Decided "
                     r"\(delegated under DSBP-DEC-0040\)", text)


def test_build_status_records_the_batch(counts):
    text = flat(HERE.parents[1] / "BUILD-STATUS.md")
    assert "B45" in text and "DSBP-DEC-0120" in text
    assert figures(r"B45 \(C9, DSBP-DEC-0120\)[^.]*?N processes leave the core", text) == [counts["removed"]]
    assert figures(r"B45 \(C9, DSBP-DEC-0120\)[^|]*?N Marketing template steps lifted[^|]*? and N merged", text) == \
        [LIFTED, MERGED]


# The applied batch: the release files are what build_candidate.py writes, byte for byte (DSBP-DEC-0050) -----------

RELEASE = HERE.parents[1]
RELEASE_FILES = {"--out": RELEASE / "ontology" / "core" / "core.ttl",
                 "--map-out": RELEASE / "migration" / "core-process-map.csv",
                 "--approved-out": RELEASE / "migration" / "core-approved.txt",
                 "--term-map-out": RELEASE / "migration" / "core-term-map.csv",
                 "--source-map-out": RELEASE / "migration" / "core-source-map.csv",
                 "--fact-map-out": RELEASE / "migration" / "core-fact-map.csv",
                 "--removals-out": RELEASE / "migration" / "core-removals.txt",
                 "--fidelity-out": HERE / "fidelity.csv"}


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


def test_the_release_maps_pass_v2(baseline):
    core = d.load(RELEASE_FILES["--out"])
    rows = d.read_map(RELEASE_FILES["--map-out"])
    assert d.nothing_lost(baseline, rows, core) == []
    assert d.terms_moved(baseline, d.read_map(RELEASE_FILES["--term-map-out"]), core) == []
    assert d.sources_moved(baseline, d.read_map(RELEASE_FILES["--source-map-out"]), core) == []
    assert d.facts_dispositioned(baseline, d.read_map(RELEASE_FILES["--fact-map-out"]), core, rows) == []


def test_the_release_core_holds_no_excluded_or_re_pointed_source_under_the_new_namespace():
    """Taken over from B28's test (DSBP-DEC-0092)."""
    core = d.load(RELEASE_FILES["--out"])
    rows = [r for r in d.read_map(RELEASE_FILES["--source-map-out"]) if r["status"] != "retained"]
    assert rows
    held = {str(x) for t in core for x in t if isinstance(x, URIRef)}
    assert not {d.moved_source_iri(r["baseline_iri"]) for r in rows} & held


def test_the_core_is_still_written_with_the_dsbp_prefix():
    text = RELEASE_FILES["--out"].read_text(encoding="utf-8")
    assert f"@prefix dsbp: <{d.DSBP}> ." in text.splitlines()
    assert not re.search(r"^@prefix ns\d+:", text, re.MULTILINE)


def test_no_term_b26_dropped_is_named_in_the_release_core():
    """Taken over from B28's test (DSBP-DEC-0097)."""
    text = RELEASE_FILES["--out"].read_text(encoding="utf-8")
    assert not re.search(r"\b(ScopedSequence|evidenceRow|sourceRow|ScopeUnits)\b", text)


def test_check_sh_runs_this_test():
    """check.sh runs the batches' tests from batch_suite.py's list (DSBP-DEC-0103)."""
    text = (HERE.parents[2] / "scripts" / "check.sh").read_text(encoding="utf-8")
    assert "ds_business_process/batches/batch_suite.py tests" in text
    out = subprocess.run([sys.executable, str(HERE.parent / "batch_suite.py"), "tests"], capture_output=True, check=True)
    assert "ds_business_process/batches/B45-marketing-lifts/test_b45_marketing_lifts.py" in out.stdout.decode().split()
