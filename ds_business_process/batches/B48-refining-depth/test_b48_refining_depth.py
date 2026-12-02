"""Tests for batch B48, the refining depth the owner approved on 2026-12-02 (DSBP-DEC-0128).

* The 6 processes get the IDs of the batch's block that their rows name, their labels, parents, levels, schemes,
  notations, change notes, definitions and scope notes, and cite exactly the sources their evidence rows name. The new
  source records carry what check V6 asks; the sources the core held are unchanged.
* The hydrocarbon accounting processes sit under Perform Production Accounting and the inspection processes under
  Manage Equipment Reliability and Maintenance, which already name that work: nothing is moved, merged or reworded.
* Each definition says no more than its passages: the term check covers every definition, a term it marks not backed
  is in no definition, and the clauses the drafts held without a passage (a mass balance, apparent and physical
  losses at refineries, yield statements, finding, investigating and reducing losses, thickness locations and corrosion
  rates) are not there. Every backed term rests on a tier 1 row or three companies, with no exception.
* No ISO text and no company term of the register is in a literal the batch adds.
* Each boundary is written on both sides, and each existing process gains one scope note and one change note only.
* Bad input is refused, each case with a tamper test.
* Nothing else changes: the core is the one below's (B47's since the integration of 2026-12-02) with the triples
  above, and the maps and the removals list are the one below's.
* Checks V2 to V4 and V6 to V8 pass, V5 stays at 3, and the taxonomy gate holds with B28's list.
* The measure links name only measures of the KPI module's list and only processes of this batch.
* The README, the decision row, BUILD-STATUS and B47's dated notes state the figures, each computed from the data.
* The release files are what build_candidate.py writes, byte for byte (DSBP-DEC-0050). This batch's test takes that
  comparison over from B47's, since its integration of 2026-12-02; it was built taking it over from B37's.
"""
from __future__ import annotations

import copy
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
from rdflib.namespace import DCTERMS, RDF, SKOS

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "validation"))
import dsbp_checks as d  # noqa: E402

_spec = importlib.util.spec_from_file_location("b48_build_candidate", HERE / "build_candidate.py")
b48 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(b48)

IGNORE = frozenset({SKOS.notation})
V5 = 3
IDS = {"H-BAL": 840, "H-YIELD": 841, "H-LOSS": 842, "I-RBI": 843, "I-INSP": 844, "I-DMR": 845}
PARENTS = {"H-BAL": "DSBP-P-000217", "H-YIELD": "DSBP-P-000217", "H-LOSS": "DSBP-P-000217",
           "I-RBI": "DSBP-P-000739", "I-INSP": "DSBP-P-000739", "I-DMR": "DSBP-P-000739"}
APPENDED = ("DSBP-P-000217", "DSBP-P-000118", "DSBP-P-000117", "DSBP-P-000114", "DSBP-P-000739", "DSBP-P-000723",
            "DSBP-P-000718")
TAXONOMY_FAILS = 4  # B28's taxonomy-known.csv: TX-3's 2 and TX-4's 2
ADDED = "Added by batch B48 under DSBP-DEC-0128."
EXTENDED = "Scope note extended by batch B48 under DSBP-DEC-0128."


def proc(ident: str) -> URIRef:
    return URIRef(d.NEW_PROC + ident)


def nid(key: str) -> str:
    return f"DSBP-P-{IDS[key]:06d}"


def rows_of(name: str) -> list[dict]:
    with (HERE / name).open(newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


@pytest.fixture(scope="module")
def baseline():
    return d.load(d.BASELINE_CORE)


@pytest.fixture(scope="module")
def below():
    return b48.BELOW.build()


@pytest.fixture(scope="module")
def built():
    return b48.build()


def fresh(below) -> rdflib.Graph:
    g = rdflib.Graph()
    for t in below[0]:
        g.add(t)
    return g


def inputs():
    return b48.read_expected(), b48.read_evidence(), b48.read_sources(), b48.read_scope_notes()


# The new processes ----------------------------------------------------------------------------------------------------

def test_the_ids_are_the_block_s_and_free_in_the_core_below(below, built):
    assert {r["key"]: r["neutral_id"] for r in b48.read_expected()} == {k: nid(k) for k in IDS}
    assert all(n in b48.BLOCK for n in IDS.values())
    assert [r["id"] for r in built[7]] == [nid(k) for k in IDS]
    assert all((proc(nid(k)), None, None) not in below[0] for k in IDS)


def test_each_new_process_has_what_the_files_give(built):
    g = built[0]
    expected = {r["key"]: r for r in b48.read_expected()}
    notes = {r["target"]: r for r in b48.read_scope_notes() if r["mode"] == "new"}
    for key, r in expected.items():
        s, parent = proc(nid(key)), proc(PARENTS[key])
        assert r["new_parent"] == PARENTS[key]
        assert (s, RDF.type, SKOS.Concept) in g
        assert list(g.objects(s, SKOS.prefLabel)) == [Literal(r["new_label"], lang="en")]
        assert list(g.objects(s, SKOS.definition)) == [Literal(r["draft_definition"], lang="en")]
        assert list(g.objects(s, SKOS.scopeNote)) == [Literal(notes[key]["scope_note"], lang="en")]
        assert list(g.objects(s, SKOS.notation)) == [Literal(nid(key))]
        assert list(g.objects(s, SKOS.broader)) == [parent]
        assert d.level(g, s) == int(r["expected_level"]) == d.level(g, parent) + 1
        assert list(g.objects(s, SKOS.inScheme)) == [g.value(parent, SKOS.inScheme)]
        assert list(g.objects(s, SKOS.changeNote)) == [Literal(ADDED, lang="en")]


def test_the_parents_already_name_the_work_their_children_detail(below):
    g = below[0]
    accounting = str(g.value(proc("DSBP-P-000217"), SKOS.definition))
    for term in ("material balance", "yields", "loss"):
        assert term in accounting, term
    assert "the inspection of process equipment" in str(g.value(proc("DSBP-P-000739"), SKOS.definition))


def test_each_cites_exactly_the_sources_its_evidence_rows_name(built):
    g = built[0]
    sources = {r["key"]: r["url"] for r in rows_of("sources.csv")} | b48.EXISTING
    by_key: dict[str, set] = {}
    for e in rows_of("evidence.csv"):
        by_key.setdefault(e["process_key"], set()).add(URIRef(sources[e["source_key"]]))
    for key in IDS:
        assert set(g.objects(proc(nid(key)), DCTERMS.source)) == by_key[key], key


def test_every_evidence_row_is_listed_by_its_key_and_every_listed_id_is_a_row():
    evidence = {r["evidence_id"]: r for r in rows_of("evidence.csv")}
    listed = set()
    for r in b48.read_expected():
        for eid in b48.evidence_ids(r):
            assert evidence[eid]["process_key"] == r["key"]
            listed.add(eid)
    assert listed == set(evidence)


def test_the_new_source_records_are_complete_and_the_held_ones_unchanged(below, built):
    g = built[0]
    for r in rows_of("sources.csv"):
        iri = URIRef(r["url"])
        assert (iri, RDF.type, DCTERMS.BibliographicResource) in g
        assert d._public(g, iri) == [], r["key"]
        assert (iri, None, None) not in below[0]
    for iri in map(URIRef, b48.EXISTING.values()):
        assert set(g.predicate_objects(iri)) == set(below[0].predicate_objects(iri))


def test_each_evidence_row_says_how_its_page_was_read_without_naming_a_tool():
    read_via = {r["read_via"] for r in rows_of("evidence.csv")}
    assert read_via == {"a saved copy of the live page, fetched on the access date",
                        "the live page, opened on the access date; quoted in pieces of up to 125 characters, joined in "
                        "order"}


def test_every_evidence_row_is_tier_1_or_a_named_company_and_every_company_row_is_one_of_three_or_supports():
    rows = rows_of("evidence.csv")
    for r in rows:
        assert (r["tier"] == "1") == (r["company"] == ""), r["evidence_id"]
    # A company row only supports a term that a tier 1 row also backs: no term rests on fewer than three companies.
    tier1 = {r["evidence_id"] for r in rows if r["tier"] == "1"}
    for r in rows_of("term-check.csv"):
        if r["verdict"].startswith("backed"):
            ev = set(filter(None, r["evidence"].split(";")))
            companies = {c for e in ev for c in next(x for x in rows if x["evidence_id"] == e)["company"].split("; ")
                         if c}
            assert ev & tier1 or len(companies) >= 3, r


# Each definition says no more than its passages -----------------------------------------------------------------------

def test_the_term_check_covers_every_definition_and_drops_what_is_not_backed(built):
    check = rows_of("term-check.csv")
    assert {r["key"] for r in check} == set(IDS)
    evidence = {r["evidence_id"] for r in rows_of("evidence.csv")}
    g = built[0]
    for r in check:
        assert set(filter(None, r["evidence"].split(";"))) <= evidence, r
        assert r["verdict"].startswith(("backed", "not backed")), r
        if not r["verdict"].startswith("not backed"):
            assert r["evidence"], r
            definition = str(g.value(proc(nid(r["key"])), SKOS.definition))
            assert r["term"].casefold() in definition.casefold(), r
    for r in (x for x in check if x["verdict"].startswith("not backed")):
        definition = str(g.value(proc(nid(r["key"])), SKOS.definition))
        assert r["term"].split(" (")[0] not in definition, r


def test_the_drafts_unbacked_clauses_are_not_in_the_definitions(built):
    text = " ".join(str(built[0].value(proc(nid(k)), SKOS.definition)) for k in IDS).casefold()
    for term in ("mass balance", "apparent", "physical loss", "thickness", "corrosion rate", "remaining life",
                 "unaccounted", "yield statement", "investigat", "reduc"):
        assert term not in text, term


def test_the_california_and_csb_clauses_rest_on_their_passages():
    evidence = {r["evidence_id"]: r["passage"] for r in rows_of("evidence.csv")}
    assert "complete a DMR for each existing and new process for which a damage mechanism exists" in \
        evidence["E-5189.1(k)(1)"]
    assert "Corrosion" in evidence["E-5189.1(k)(9)"] and "Cracking" in evidence["E-5189.1(k)(9)"] \
        and "Embrittlement" in evidence["E-5189.1(k)(9)"]
    assert "as part of the Process Hazard Analysis cycle" in evidence["E-CSB-rec"]
    assert "DMR reports that are applicable to the process units" in evidence["E-5189.1(e)(3)(C)"]
    assert "available to the team performing a PHA" in evidence["E-5189.1(k)(6)"]
    assert evidence["E-API580-reassess"] == "j) reassessment and updating;"
    # The review feeds the analysis (5189.1(e)(3)(C) and (k)(6)); no note says it is part of the analysis's cycle.
    notes = " ".join(r["scope_note"] for r in b48.read_scope_notes())
    assert "part of the process hazard analysis cycle" not in notes.casefold()
    assert "Its reports are an input to Perform Process Hazard Analysis" in notes
    assert "the analysis addresses its reports, as California's refinery rule requires" in notes
    assert "API 510" in evidence["E-NEP-510"] and "API 570" in evidence["E-NEP-570"]


def test_no_iso_text_or_company_term_is_added(below, built):
    added = set(built[0]) - set(below[0])
    literals = " ".join(str(o) for _, _, o in added if isinstance(o, Literal))
    files = " ".join(p.read_text(encoding="utf-8") for p in HERE.glob("*.csv"))
    assert "iso.org" not in literals and "iso.org" not in files
    with (HERE.parents[1] / "registers" / "company-terms.csv").open(encoding="utf-8") as fh:
        terms = list(csv.DictReader(fh))
    with (HERE.parents[1] / "registers" / "company-terms-allowed.csv").open(encoding="utf-8") as fh:
        allowed = [r["phrase"] for r in csv.DictReader(fh)]
    text = literals + " " + files
    for phrase in allowed:
        text = text.replace(phrase, " ")
    for t in terms:
        flags = 0 if t["case_sensitive"] == "yes" else re.IGNORECASE
        assert not re.search(rf"\b{re.escape(t['term'])}\b", text, flags), t["term"]


# The boundaries --------------------------------------------------------------------------------------------------------

def test_each_boundary_is_written_on_both_sides():
    marks: dict[str, set] = {}
    for r in b48.read_scope_notes():
        for b in (x.strip() for x in r["boundaries"].split(";") if x.strip()):
            marks.setdefault(b, set()).add(r["target"])
    assert marks == {
        "1": {"H-BAL", "H-YIELD", "H-LOSS", "DSBP-P-000217"},
        "2": {"H-LOSS", "DSBP-P-000217", "DSBP-P-000118", "DSBP-P-000117", "DSBP-P-000114"},
        "3": {"I-RBI", "I-INSP", "DSBP-P-000739"},
        "4": {"I-RBI", "I-INSP", "I-DMR", "DSBP-P-000723"},
        "5": {"I-DMR", "DSBP-P-000718"},
    }


def test_the_appended_processes_gain_a_scope_note_and_a_change_note_only(below, built):
    before, after = below[0], built[0]
    notes = {r["target"]: r for r in b48.read_scope_notes() if r["mode"] == "append"}
    assert set(notes) == set(APPENDED)
    for ident in APPENDED:
        s = proc(ident)
        assert set(before.triples((s, None, None))) <= set(after.triples((s, None, None)))
        added = set(after.triples((s, None, None))) - set(before.triples((s, None, None)))
        assert added == {(s, SKOS.scopeNote, Literal(notes[ident]["scope_note"], lang="en")),
                         (s, SKOS.changeNote, Literal(EXTENDED, lang="en"))}, ident


def test_every_process_a_new_note_names_is_in_the_core(built):
    g = built[0]
    labels = {str(g.value(s, SKOS.prefLabel)) for s in d.processes(g)}
    named = ["Perform Production Accounting", "Measure Inventory", "Perform Inventory Reconciliation",
             "Reconcile Refinery Material Balance", "Account for Refinery Yields", "Control Refinery Hydrocarbon Losses",
             "Maintain Mechanical Integrity", "Review Damage Mechanisms", "Inspect and Test Process Equipment",
             "Plan Risk-Based Inspection", "Refinery Asset Reliability and Turnaround Coordination",
             "Manage Equipment Reliability and Maintenance", "Manage Site Assets (Tank, Rack, Etc.)",
             "Perform Process Hazard Analysis"]
    notes = " ".join(r["scope_note"] for r in b48.read_scope_notes())
    for label in named:
        assert label in labels and label in notes, label


# The measure links ----------------------------------------------------------------------------------------------------

def test_the_measure_links_name_this_batch_s_processes_only():
    rows = rows_of("measure-links.csv")
    assert rows
    for r in rows:
        assert r["process_notation"] in {nid(k) for k in IDS}, r
        assert r["primary"] in {"yes", "no"}, r
        assert r["link_reason"].strip(), r
    keys = [(r["measure_key"], r["process_notation"]) for r in rows]
    assert len(keys) == len(set(keys))


# Refusals -------------------------------------------------------------------------------------------------------------

def tamper(below, **changes):
    parts = dict(zip(("expected", "evidence", "sources", "notes"), map(copy.deepcopy, inputs())))
    for name, fn in changes.items():
        fn(parts[name])
    g = fresh(below)
    return b48.apply(g, below[1], parts["expected"], parts["evidence"], parts["sources"], parts["notes"])


def write_rows(path: Path, rows: list[dict]) -> Path:
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    return path


def test_the_untampered_inputs_apply(below):
    approved, table = tamper(below)
    assert len(table) == len(IDS)


def test_an_id_outside_the_block_is_refused(tmp_path):
    rows = rows_of("expected-changes.csv")
    rows[0]["neutral_id"] = "DSBP-P-000860"
    with pytest.raises(ValueError, match="is not an ID of the block"):
        b48.read_expected(write_rows(tmp_path / "expected-changes.csv", rows))


def test_a_repeated_id_is_refused(tmp_path):
    rows = rows_of("expected-changes.csv")
    rows[1]["neutral_id"] = rows[0]["neutral_id"]
    with pytest.raises(ValueError, match="two rows share a neutral ID"):
        b48.read_expected(write_rows(tmp_path / "expected-changes.csv", rows))


def test_an_id_the_core_holds_is_refused(below):
    g = fresh(below)
    g.add((proc("DSBP-P-000840"), SKOS.prefLabel, Literal("Squatter", lang="en")))
    g.add((proc("DSBP-P-000840"), RDF.type, SKOS.Concept))
    g.add((proc("DSBP-P-000840"), SKOS.inScheme, g.value(proc("DSBP-P-000217"), SKOS.inScheme)))
    held = {d.local_id(str(s)) for s in d.processes(g)}
    if "DSBP-P-000840" not in held:
        pytest.skip("the checks' process test needs more than a label; the map case below covers the rule")
    with pytest.raises(ValueError, match="already held"):
        b48.apply(g, below[1], *inputs())


def test_an_id_the_migration_map_holds_is_refused(below):
    rows = copy.deepcopy(below[1]) + [{"baseline_iri": "", "new_iri": d.NEW_PROC + "DSBP-P-000841", "status": "",
                                     "note": ""}]
    with pytest.raises(ValueError, match="DSBP-P-000841: already held"):
        b48.apply(fresh(below), rows, *inputs())


def test_a_parent_that_is_not_a_process_is_refused(below):
    with pytest.raises(ValueError, match="neither a process"):
        tamper(below, expected=lambda rows: rows[0].update(new_parent="DSBP-P-999999"))


def test_a_wrong_level_is_refused(below):
    with pytest.raises(ValueError, match="level 4 under a level-4 parent"):
        tamper(below, expected=lambda rows: rows[0].update(expected_level="4"))


def test_a_label_another_process_holds_is_refused(below):
    with pytest.raises(ValueError, match="already a process's label"):
        tamper(below, expected=lambda rows: rows[0].update(new_label="Measure Inventory"))


def test_an_evidence_id_of_another_key_is_refused(below):
    with pytest.raises(ValueError, match="is not an evidence row of H-BAL"):
        tamper(below, expected=lambda rows: rows[0].update(evidence="E-EIA-yield"))


def test_an_evidence_row_its_process_does_not_list_is_refused(below):
    def drop(rows):
        rows[0]["evidence"] = ";".join(b48.evidence_ids(rows[0])[1:])
    with pytest.raises(ValueError, match="an evidence row of H-BAL that its row does not name"):
        tamper(below, expected=drop)


def test_a_source_in_no_list_is_refused(below):
    with pytest.raises(ValueError, match="neither a key of sources.csv"):
        tamper(below, evidence=lambda ev: ev["E-EIA-gain"].update(source_key="no-such-source"))


def test_a_new_source_the_core_already_holds_is_refused(below):
    url = "https://www.eia.gov/tools/glossary/index.php?id=P"
    with pytest.raises(ValueError, match="already in the core below"):
        tamper(below, sources=lambda src: src["eia-glossary-refinery-yield"].update(url=url))


def test_an_existing_process_under_a_wrong_label_is_refused(below):
    def wrong(notes):
        next(n for n in notes if n["target"] == "DSBP-P-000217")["label"] = "Production Accounting"
    with pytest.raises(ValueError, match="not a process of the core below labelled"):
        tamper(below, notes=wrong)


def test_a_new_process_with_no_scope_note_is_refused(below):
    def drop(notes):
        notes[:] = [n for n in notes if n["target"] != "I-DMR"]
    with pytest.raises(ValueError, match="I-DMR: a new process with no scope note"):
        tamper(below, notes=drop)


def test_an_evidence_row_with_no_passage_is_refused(tmp_path):
    rows = rows_of("evidence.csv")
    rows[0]["passage"] = ""
    with pytest.raises(ValueError, match="an evidence row needs its passage"):
        b48.read_evidence(write_rows(tmp_path / "evidence.csv", rows))


def test_an_unknown_scope_note_mode_is_refused(tmp_path):
    rows = rows_of("scope-notes.csv")
    rows[0]["mode"] = "replace"
    with pytest.raises(ValueError, match="unknown mode"):
        b48.read_scope_notes(write_rows(tmp_path / "scope-notes.csv", rows))


# Nothing else changes, and the checks pass ----------------------------------------------------------------------------

@pytest.fixture(scope="module")
def counts(below, built):
    before, after = set(below[0]), set(built[0])
    added, removed = after - before, before - after
    new_procs = {proc(nid(k)) for k in IDS}
    new_sources = {URIRef(r["url"]) for r in rows_of("sources.csv")}
    existing = {t[0] for t in added | removed} - new_procs - new_sources
    return {"new": len(IDS), "removed": len(removed), "added": len(added),
            "on_procs": sum(1 for t in added if t[0] in new_procs),
            "on_sources": sum(1 for t in added if t[0] in new_sources),
            "on_existing": sum(1 for t in added if t[0] not in new_procs | new_sources),
            "existing": len(existing), "sources": len(new_sources),
            "processes_before": len(d.processes(below[0])), "processes": len(d.processes(built[0])),
            "evidence": len(rows_of("evidence.csv")), "cited_existing": len(b48.EXISTING),
            "first": min(IDS.values()), "last": max(IDS.values()),
            "links": len(rows_of("measure-links.csv")),
            "live": sum(1 for r in rows_of("evidence.csv") if r["read_via"].startswith("the live page")),
            "companies": len({r["company"] for r in rows_of("evidence.csv") if r["company"]}),
            "hydrocarbon": sum(1 for k in IDS if k.startswith("H-")),
            "inspection": sum(1 for k in IDS if k.startswith("I-"))}


def test_nothing_else_changes(below, built, counts):
    assert counts["removed"] == 0
    assert counts["added"] == counts["on_procs"] + counts["on_sources"] + counts["on_existing"]
    assert counts["existing"] == len(APPENDED)
    for i in (1, 3, 4, 5, 6):
        assert built[i] == below[i], i
    assert below[2] <= built[2]
    assert built[2] - below[2] == {nid(k) for k in IDS} | {r["url"] for r in rows_of("sources.csv")}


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


TAXONOMY = HERE.parents[2] / "skills" / "ontology" / "scripts" / "check_taxonomy.py"
KNOWN = HERE.parent / "B28-code-list-notations" / "taxonomy-known.csv"


def test_the_core_fails_check_taxonomy_only_where_b28s_list_says(built, tmp_path):
    path = tmp_path / "candidate.ttl"
    built[0].serialize(path, format="turtle")
    out = subprocess.run([sys.executable, str(TAXONOMY), f"--code-property={DCTERMS.identifier}", str(path)],
                         capture_output=True, text=True)
    fails = [line[len("FAIL "):] for line in out.stdout.splitlines() if line.startswith("FAIL ")]
    with KNOWN.open(encoding="utf-8") as fh:
        known = list(csv.DictReader(fh))
    got = {r["id"]: 0 for r in known}
    for failure in fails:
        hits = [r["id"] for r in known if re.fullmatch(r["pattern"], failure)]
        assert len(hits) == 1, failure
        got[hits[0]] += 1
    assert got == {r["id"]: int(r["count"]) for r in known}
    assert len(fails) == TAXONOMY_FAILS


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


def test_the_readme_states_the_figures(built, counts):
    text, c = flat(HERE / "README.md"), counts
    assert figures(r"The core gains N processes", text) == [c["new"]]
    for r in built[7]:
        assert (f"| {r['key']} | {r['id']} | {r['label']} | {r['parent']} | {r['level']} |") in text, r["key"]
    assert figures(r"The core holds N processes, up from N", text) == [c["processes"], c["processes_before"]]
    assert figures(r"The core gains N triples and loses N: N on the N new processes, N on the N new source records "
                   r"and N on the N existing processes", text) == [
        c["added"], c["removed"], c["on_procs"], c["new"], c["on_sources"], c["sources"], c["on_existing"],
        c["existing"]]
    assert figures(r"`sources.csv` lists the N sources new to the core", text) == [c["sources"]]
    assert figures(r"the N sources the core already held", text) == [c["cited_existing"]]
    assert figures(r"N rows in all", text) == [c["evidence"]]
    assert figures(r"gains the N new IDs and the N new source records", text) == [c["new"], c["sources"]]
    assert figures(r"V5 stays at N", text) == [V5, V5]  # the result and the tests
    assert figures(r"N failures, TX-3's", text) == [TAXONOMY_FAILS]
    assert figures(r"or, for N rows", text) == [c["live"]]
    assert figures(r"lists N links from measures", text) == [c["links"]]
    assert figures(r"the sentence each of N existing processes gains", text) == [c["existing"]]


def test_the_decision_row_holds_the_figures(counts):
    text, c = row(b48.DECISION), counts
    cells = text.split(" | ")
    assert cells[2].endswith(" Proposed, pending the independent review.") or cells[2].endswith(" Decided.")
    assert figures(r"grows from N processes to N and gains N triples; N leave it", text) == [
        c["processes_before"], c["processes"], c["added"], c["removed"]]
    assert figures(r"The core gains N source records", text) == [c["sources"]]
    assert figures(r"V5 stays at N", text) == [V5]
    assert figures(r"adds N processes", text) == [c["new"]]
    assert figures(r"N sources it held", text) == [c["cited_existing"]]
    assert figures(r"N links", text) == [c["links"]]
    assert figures(r"the N new IDs and the N new source records", text) == [c["new"], c["sources"]]
    assert figures(r"N refiners' filings", text) == [c["companies"]]
    assert f"DSBP-P-{c['first']:06d} to DSBP-P-{c['last']:06d}" in text
    assert '"All as recommended"' in text
    assert "its test takes the byte comparison over from B47's" in text
    assert not re.search(r"\d held", text)


INTEGRATION_CHECKED = ("After 025c42a, only these changed: the record of this review; B46's T-6 test, "
                       'rewritten to run the build into a scratch folder instead of reading commit '
                       'subjects; the owner\'s choice "Hold both links for now", recorded in row '
                       "DSBP-DEC-0127 and B47's README; the wording fixes in B48's README, in B46's "
                       'evidence.csv and in row DSBP-DEC-0128 ("the owner\'s approval"); and '
                       "BUILD-STATUS's sentence on the two links on hold.")
RECORD_CHECKED = ("After 2de1c6f, only the record of this review, B46's T-6 test (now checking the "
                  "build's exact output paths and that no tracked file of the core, the migration "
                  'folder or another module changes), the sentence above that names what changed '
                  "after 025c42a, and the frozen list changed: new hashes, four more read entries (the core's "
                  "approved list, removals list, source map and term map), and a wider list of the files whose "
                  "change makes T-6 rerun (the migration folder, the core and the other modules' files).")
FIX_CHECKED = ("After 3eb16b1, only the record of this review, in these four rows and in B48's test of them, "
               "and the frozen hashes changed.")


@pytest.mark.parametrize("ident", ["DSBP-DEC-0126", "DSBP-DEC-0127", "DSBP-DEC-0128", "DSBP-DEC-0130"])
def test_the_four_rows_record_the_quick_checks_of_the_integration(ident):
    """The rows of B46, B47, B48 and B50 quote the quick check of the integrated chain at 025c42a and name what changed
    after it, then quote the quick check of 2de1c6f and end by naming what changed after that."""
    owner = row(ident).removesuffix(" |").split(" | ")[3]
    assert "reviews/rev5/quick-integration.md" in owner
    assert ('"I agree with DSBP-DEC-0126, DSBP-DEC-0127, DSBP-DEC-0128 and DSBP-DEC-0130 as integrated at 025c42a: '
            'the core gains exactly the triples the two reviewed core batches added') in owner
    assert INTEGRATION_CHECKED + " The quick check of 025c42a..2de1c6f (Codex GPT 6.1 Sol, 2026-12-02, " in owner
    assert "reviews/rev5/quick2-codex.md" in owner
    assert ('"I agree with DSBP-DEC-0126, DSBP-DEC-0127, DSBP-DEC-0128 and DSBP-DEC-0130 as recorded at 2de1c6f: '
            "I checked the supplied patch's four approval quotations") in owner
    assert RECORD_CHECKED + " The quick check of 2de1c6f..69ec544 (Codex GPT 6.1 Sol, 2026-12-02, " in owner
    assert "reviews/rev5/quick4-codex.md" in owner
    assert ('"I agree with DSBP-DEC-0126, DSBP-DEC-0127, DSBP-DEC-0128 and DSBP-DEC-0130 as recorded at 3eb16b1: '
            'the supplied fix resolves the remaining Minor finding within the stated review scope."') in owner
    assert owner.endswith(FIX_CHECKED)


def test_build_status_records_the_batch(counts):
    status = flat(HERE.parents[1] / "BUILD-STATUS.md")
    assert "B48 applied on top (DSBP-DEC-0128, " in status
    assert figures(r"so the core holds N processes \(`batches/B48-refining-depth/`\)", status) == [
        counts["processes"]]
    assert figures(r"N hydrocarbon accounting processes", status) == [counts["hydrocarbon"]]
    assert figures(r"N inspection processes", status) == [counts["inspection"]]
    assert figures(r"each on tier 1 sources with N new source records", status) == [counts["sources"]]
    assert figures(r"the N refining depth processes", status) == [counts["new"]]
    assert f"DSBP-P-{counts['first']:06d} to DSBP-P-{counts['last']:06d}" in status


def test_b47s_records_hand_the_release_files_over():
    readme = flat(HERE.parent / "B47-handoff-chain" / "README.md")
    assert "(Note of 2026-12-02: batch B48's test takes the release files over, DSBP-DEC-0128;" in readme
    assert "(Note of 2026-12-02: batch B48's test compares the release files now, DSBP-DEC-0128.)" in readme
    test = (HERE.parent / "B47-handoff-chain" / "test_b47_handoff_chain.py").read_text(encoding="utf-8")
    assert not re.search(r"^RELEASE_FILES = ", test, re.MULTILINE)


def test_no_file_of_the_batch_holds_a_number_sign_before_digits():
    for path in HERE.iterdir():
        if path.suffix in {".csv", ".md"}:
            assert not re.search(r"#\d", path.read_text(encoding="utf-8")), path.name


# The applied batch: the release files are what build_candidate.py writes, byte for byte (DSBP-DEC-0050) -----------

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
    assert d.terms_moved(baseline, d.read_map(RELEASE_FILES["--term-map-out"]), core) == []
    assert d.sources_moved(baseline, d.read_map(RELEASE_FILES["--source-map-out"]), core) == []
    assert d.facts_dispositioned(baseline, d.read_map(RELEASE_FILES["--fact-map-out"]), core, rows) == []


def test_the_release_core_holds_no_excluded_or_re_pointed_source_under_the_new_namespace():
    """Taken over from B47's test, which took it through B40's, B43's, B41's and B37's (DSBP-DEC-0092)."""
    core = d.load(RELEASE_FILES["--out"])
    rows = [r for r in d.read_map(RELEASE_FILES["--source-map-out"]) if r["status"] != "retained"]
    assert rows
    found = {str(x) for t in core for x in t if isinstance(x, URIRef)}
    assert not {d.moved_source_iri(r["baseline_iri"]) for r in rows} & found


def test_the_core_is_still_written_with_the_dsbp_prefix():
    text = RELEASE_FILES["--out"].read_text(encoding="utf-8")
    assert f"@prefix dsbp: <{d.DSBP}> ." in text.splitlines()
    assert not re.search(r"^@prefix ns\d+:", text, re.MULTILINE)


def test_no_term_b26_dropped_is_named_in_the_release_core():
    """Taken over from B47's test, which took it through B40's, B43's, B41's and B37's (DSBP-DEC-0097)."""
    text = RELEASE_FILES["--out"].read_text(encoding="utf-8")
    assert not re.search(r"\b(ScopedSequence|evidenceRow|sourceRow|ScopeUnits)\b", text)


def test_check_sh_runs_this_test():
    """check.sh runs the batches' tests from batch_suite.py's list (DSBP-DEC-0103)."""
    text = (HERE.parents[2] / "scripts" / "check.sh").read_text(encoding="utf-8")
    assert "ds_business_process/batches/batch_suite.py tests" in text
    out = subprocess.run([sys.executable, str(HERE.parent / "batch_suite.py"), "tests"], capture_output=True, check=True)
    assert "ds_business_process/batches/B48-refining-depth/test_b48_refining_depth.py" in out.stdout.decode().split()
