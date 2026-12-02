"""Tests for batch B37, the 7 operations, legal and maintenance processes the owner approved (DSBP-DEC-0112).

* The 7 processes get the reserved IDs DSBP-P-000733 to DSBP-P-000739 in the file's order, their labels, parents,
  levels, schemes, notations, change notes, definitions and scope notes, and cite exactly the sources their evidence
  rows name. The new source records carry what check V6 asks; the sources the core held are unchanged.
* The stand-in's rulings of decision pack 5 are written: Pipeline Transportation Services and Refinery Asset
  Reliability and Turnaround Coordination are widened in the stand-in's words, Terminal Services gains the sampling
  and testing sentence, and Manage Pipeline Integrity's note writes its side of the pipelines boundary.
* ISO 14224 is cited by link and title only: its evidence row quotes nothing, no term rests on it, and no iso.org text
  is in the batch's files or the core.
* Refinery Asset Reliability and Turnaround Coordination's three texts of 1.2 that left maintenance execution out keep
  their words and gain one dated sentence each, which records the owner's approval as the assignment they wait for.
* The reworded clauses say no more than their passages: no renewable fuels in the blending definition, the timing only
  on the measurements of gasoline and diesel batches, and paragraph (f)'s verbs in the pipeline integrity definition.
* Each boundary is written on both sides, and each existing process changes only as the files say.
* Bad input is refused, each case with a tamper test.
* Nothing else changes: the core is B36's with the triples above, and the maps and the removals list are B36's.
* Checks V2 to V4 and V6 to V8 pass, V5 stays at 3, and the taxonomy gate holds with B28's list.
* The README, the decision row, BUILD-STATUS and B36's dated notes state the figures, each computed from the data.
* The release files are what build_candidate.py writes, byte for byte (DSBP-DEC-0050). This batch's test takes that
  comparison over from B36's.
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

_spec = importlib.util.spec_from_file_location("b37_build_candidate", HERE / "build_candidate.py")
b37 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(b37)

IGNORE = frozenset({SKOS.notation})
V5 = 3
IDS = {"C2-UNITS": 733, "C2-BLEND": 734, "C2-PIPEINT": 735, "C2-PIPEOPS": 736, "C2-PIPECR": 737, "C2-LEGAL": 738,
       "C2-MAINT": 739}
PARENTS = {"C2-UNITS": "DSBP-P-000684", "C2-BLEND": "DSBP-P-000684", "C2-PIPEINT": "DSBP-P-000690",
           "C2-PIPEOPS": "DSBP-P-000690", "C2-PIPECR": "DSBP-P-000736", "C2-LEGAL": "DSBP-P-000681",
           "C2-MAINT": "DSBP-P-000688"}
APPENDED = ("DSBP-P-000694", "DSBP-P-000215", "DSBP-P-000221", "DSBP-P-000225", "DSBP-P-000111", "DSBP-P-000723",
            "DSBP-P-000731")
WIDENED = ("DSBP-P-000688", "DSBP-P-000690")
TAXONOMY_FAILS = 4  # B28's taxonomy-known.csv: TX-3's 2 and TX-4's 2
ISO_WORDS = ("comprehensive basis for the collection", "corrective and preventive maintenance",
             "reliability and availability performance", "maintenance supportability")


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
def b36():
    return b37.B36.build()


@pytest.fixture(scope="module")
def built():
    return b37.build()


def fresh(b36) -> rdflib.Graph:
    g = rdflib.Graph()
    for t in b36[0]:
        g.add(t)
    return g


def inputs():
    return (b37.read_expected(), b37.read_evidence(), b37.read_sources(), b37.read_scope_notes(),
            b37.read_definitions())


# The new processes ----------------------------------------------------------------------------------------------------

def test_the_ids_are_the_reserved_ones_in_the_file_s_order(b36, built):
    assert [r["key"] for r in b37.read_expected()] == list(IDS)
    assert b37.B36.next_number(b36[0], b36[1]) == min(IDS.values()) == b37.RESERVED[0]
    assert max(IDS.values()) == b37.RESERVED[-1]
    assert [r["id"] for r in built[7]] == [nid(k) for k in IDS]
    assert all(proc(nid(k)) not in set(b36[0].subjects()) for k in IDS)


def test_each_new_process_has_what_the_files_give(built):
    g = built[0]
    expected = {r["key"]: r for r in b37.read_expected()}
    notes = {r["target"]: r for r in b37.read_scope_notes() if r["mode"] == "new"}
    for key, r in expected.items():
        s, parent = proc(nid(key)), proc(PARENTS[key])
        assert (s, RDF.type, SKOS.Concept) in g
        assert list(g.objects(s, SKOS.prefLabel)) == [Literal(r["new_label"], lang="en")]
        assert list(g.objects(s, SKOS.definition)) == [Literal(r["draft_definition"], lang="en")]
        assert list(g.objects(s, SKOS.scopeNote)) == [Literal(notes[key]["scope_note"], lang="en")]
        assert list(g.objects(s, SKOS.notation)) == [Literal(nid(key))]
        assert list(g.objects(s, SKOS.broader)) == [parent]
        assert d.level(g, s) == int(r["expected_level"]) == d.level(g, parent) + 1
        assert list(g.objects(s, SKOS.inScheme)) == [g.value(parent, SKOS.inScheme)]
        assert list(g.objects(s, SKOS.changeNote)) == [Literal("Added by batch B37 under DSBP-DEC-0112.", lang="en")]


def test_each_cites_exactly_the_sources_its_evidence_rows_name(built):
    g = built[0]
    sources = {r["key"]: r["url"] for r in rows_of("sources.csv")} | b37.EXISTING
    by_key: dict[str, set] = {}
    for e in rows_of("evidence.csv"):
        by_key.setdefault(e["process_key"], set()).add(URIRef(sources[e["source_key"]]))
    for key in IDS:
        assert set(g.objects(proc(nid(key)), DCTERMS.source)) == by_key[key], key


def test_every_listed_evidence_id_is_a_row_of_its_key():
    evidence = {r["evidence_id"]: r for r in rows_of("evidence.csv")}
    for r in b37.read_expected():
        for eid in b37.evidence_ids(r):
            assert evidence[eid]["process_key"] == r["key"]


def test_the_new_source_records_are_complete_and_the_held_ones_unchanged(b36, built):
    g = built[0]
    for r in rows_of("sources.csv"):
        iri = URIRef(r["url"])
        assert (iri, RDF.type, DCTERMS.BibliographicResource) in g
        assert d._public(g, iri) == [], r["key"]
        assert (iri, None, None) not in b36[0]
    for iri in map(URIRef, b37.EXISTING.values()):
        assert set(g.predicate_objects(iri)) == set(b36[0].predicate_objects(iri))


def test_each_evidence_row_says_how_its_page_was_read_without_naming_a_tool():
    read_via = {r["read_via"] for r in rows_of("evidence.csv")}
    assert read_via == {"the live page, opened on the access date",
                        "the KPI thread's evidence, row WJ6, checked against the saved page text",
                        "the KPI thread's saved text of the page behind its rows WJ5 and WJ6",
                        'link and title only: the owner chose "Link only, no quotes" for ISO\'s catalogue pages on '
                        '2026-12-02, so no iso.org text is quoted'}


# The stand-in's rulings (decision pack 5) ------------------------------------------------------------------------------

PIPELINES = ("Provide pipeline transportation of crude oil and refined products under transportation agreements and "
             "tariffs, and operate and maintain the pipeline systems that carry them.")
PIPELINE_NOTE = ("Covers the carrier's side: agreements and tariffs, shipment scheduling, billing, and the operation, "
                 "maintenance and integrity of the pipelines. ")
REFINERY = ("The Refining capability that coordinates refinery availability, asset-condition and integrity inputs, "
            "maintenance and turnaround windows, production-plan impacts, readiness, and recovery interfaces, and that "
            "inspects and maintains process equipment, so refinery performance objectives can be planned and managed "
            "against approved maintenance, integrity, and turnaround commitments.")
REFINERY_NOTE = ("Coordinates the commercial and planning side of planned maintenance and turnarounds across the "
                 "refining system: what goes down and when, how supply, inventory and the plan cover it, how the "
                 "restart is assumed, and what it cost against plan. Inspecting and maintaining the equipment, "
                 "including the work done during turnarounds, is carried out under Manage Equipment Reliability and "
                 "Maintenance, added with the owner's approval of 2026-12-02, which is the separate approval that the "
                 "decision of 2026-10-18 required. The process safety integrity program for covered process equipment "
                 "is set by Maintain Mechanical Integrity.")
TERMINAL = ("Blending at a terminal includes the sampling and testing of the blended fuel that fuel quality rules "
            "require of the blender, such as EPA's fuel quality rules in the United States.")


def test_pipeline_transportation_services_is_widened_in_the_stand_in_s_words(b36, built):
    g, s = built[0], proc("DSBP-P-000690")
    assert list(g.objects(s, SKOS.definition)) == [Literal(PIPELINES, lang="en")]
    (note,) = g.objects(s, SKOS.scopeNote)
    (old,) = b36[0].objects(s, SKOS.scopeNote)
    assert str(note) == PIPELINE_NOTE + str(old)
    assert str(g.value(s, SKOS.prefLabel)) == "Pipeline Transportation Services"
    new = set(g.objects(s, DCTERMS.source)) - set(b36[0].objects(s, DCTERMS.source))
    assert new == {URIRef("https://www.ecfr.gov/current/title-49/section-195.401"),
                   URIRef("https://www.ecfr.gov/current/title-49/section-195.402")}


def test_refinery_asset_reliability_is_widened_and_its_label_stays(b36, built):
    g, s = built[0], proc("DSBP-P-000688")
    assert list(g.objects(s, SKOS.definition)) == [Literal(REFINERY, lang="en")]
    assert g.value(s, SKOS.prefLabel) == b36[0].value(s, SKOS.prefLabel)
    notes = {str(n) for n in g.objects(s, SKOS.scopeNote)}
    before = {str(n) for n in b36[0].objects(s, SKOS.scopeNote)}
    assert REFINERY_NOTE in notes
    # The condition note and B36's sentence, which said this process does no maintenance work, leave; the note of
    # 1.2 that "Does not own ... unless separately assigned" stays.
    amended = {a["old"] for a in b37.read_amendments() if a["property"] == "skos:scopeNote"}
    assert before - notes == {r["replaces"] for r in b37.read_scope_notes() if r["target"] == "DSBP-P-000688"} | amended
    assert not any("unless separately approved" in n or "does not do the maintenance work" in n for n in notes)
    assert len(notes) == len(before) - 1


def test_terminal_services_gains_the_sampling_and_testing_sentence_only(b36, built):
    s = proc("DSBP-P-000694")
    added = {str(n) for n in built[0].objects(s, SKOS.scopeNote)} - {str(n) for n in b36[0].objects(s, SKOS.scopeNote)}
    assert added == {TERMINAL}
    assert "certif" not in TERMINAL


def test_refinery_asset_reliability_s_texts_of_1_2_record_the_assignment(b36, built):
    g, s = built[0], proc("DSBP-P-000688")
    amendments = b37.read_amendments()
    assert {a["property"] for a in amendments} == {"skos:scopeNote", "skos:editorialNote", "dsbp:primaryPurpose"}
    assert {a["target"] for a in amendments} == {"DSBP-P-000688"}
    for a in amendments:
        prop = b37.AMENDABLE[a["property"]]
        assert (s, prop, Literal(a["old"], lang="en")) in b36[0]
        assert (s, prop, Literal(a["new"], lang="en")) in g
        added = a["new"][len(a["old"]):]
        assert a["new"].startswith(a["old"]) and "Since 2026-12-02" in added, a["property"]
        assert "owner's approval" in added and "Manage Equipment Reliability and Maintenance" in added
        assert added.count(". ") <= 1, a["property"]  # one dated sentence
    scope = next(a for a in amendments if a["property"] == "skos:scopeNote")
    assert "unless separately assigned" in scope["old"] and "separate assignment" in scope["new"]
    source = next(a for a in amendments if a["property"] == "skos:editorialNote")
    assert "PSM policy ownership stays excluded" in source["new"]
    assert g.value(s, SKOS.prefLabel) == b36[0].value(s, SKOS.prefLabel)


def test_the_blending_definition_says_no_more_than_its_passages(built):
    definition = str(built[0].value(proc(nid("C2-BLEND")), SKOS.definition))
    assert "renewable" not in definition
    assert definition.endswith("; EPA's rules require certain measurements of gasoline and diesel batches to be made "
                               "before a batch leaves the refinery.")
    assert "each gasoline" not in definition
    assert definition.count("leaves the refinery") == 1
    # 40 CFR 1090.1310(a) tests "as needed to certify fuel"; no quoted tier 1 passage names jet fuel, sulfur or
    # certificates of analysis (the PR verdict of 2026-12-02).
    assert "sample and test the fuel as needed to certify" in definition
    note = str(built[0].value(proc(nid("C2-BLEND")), SKOS.scopeNote))
    for words in ("each batch", "jet fuel", "sulfur", "certificates of analysis"):
        assert words not in definition and words not in note, words
    row = next(r for r in rows_of("evidence.csv") if r["evidence_id"] == "E-1090.1310")
    assert row["passage"].endswith(" ...") and "closing ellipsis" in row["claim"]


def test_the_pipeline_integrity_definition_uses_paragraph_f_s_verbs(built):
    definition = str(built[0].value(proc(nid("C2-PIPEINT")), SKOS.definition))
    assert "set criteria for remedial actions" in definition
    assert "identify preventive and mitigative measures" in definition
    for words in ("repair", "threats", "take preventive", "together with"):
        assert words not in definition
    assert ("an analysis that integrates all available information about the integrity of the entire pipeline and "
            "the consequences of a failure") in definition
    passage = next(r for r in rows_of("evidence.csv") if r["evidence_id"] == "E-195.452(f)")["passage"]
    assert "Criteria for remedial actions" in passage and "Identification of preventive and mitigative measures" in passage


def test_pipeline_accident_reports_are_filed_by_regulatory_reporting(built):
    g = built[0]
    note = str(g.value(proc(nid("C2-PIPEINT")), SKOS.scopeNote))
    assert ("Pipeline accident reports, such as those 49 CFR 195.50 and 195.54 require in the United States, are filed "
            "by Regulatory Reporting, with their content from this process") in note
    assert "pipeline accident reports" in " ".join(map(str, g.objects(proc("DSBP-P-000715"), SKOS.scopeNote)))
    spills = " ".join(map(str, g.objects(proc("DSBP-P-000731"), SKOS.scopeNote)))
    assert "Manage Pipeline Integrity" in spills


# ISO 14224: link and title only -------------------------------------------------------------------------------------

def test_iso_14224_is_cited_by_link_and_title_only(built):
    rows = [r for r in rows_of("evidence.csv") if r["source_key"] in b37.LINK_ONLY]
    assert [r["evidence_id"] for r in rows] == ["ISO-14224"]
    assert all(not r["passage"] for r in rows)
    assert URIRef("https://www.iso.org/standard/64076.html") in set(built[0].objects(proc(nid("C2-MAINT")),
                                                                                       DCTERMS.source))
    texts = [(HERE / n).read_text(encoding="utf-8") for n in ("evidence.csv", "README.md", "scope-notes.csv",
                                                               "term-check.csv", "expected-changes.csv")]
    texts.append(" ".join(str(o) for o in built[0].objects() if isinstance(o, Literal)))
    for text in texts:
        assert not any(w in text for w in ISO_WORDS)
    for r in rows_of("term-check.csv"):
        if r["evidence"].strip() == "ISO-14224":
            assert r["verdict"].startswith("not backed")


def test_the_maintenance_definition_is_worded_from_the_regulator_and_the_10ks(built):
    definition = str(built[0].value(proc(nid("C2-MAINT")), SKOS.definition))
    assert "planned and unplanned maintenance" in definition
    for term in ("preventive", "corrective", "failure", "down time", "availability"):
        assert term not in definition
    # 29 CFR 1910.119 names process equipment; the regulator's guidelines name maintenance, not inspection.
    assert "the inspection of process equipment" in definition and "refinery equipment" not in definition
    assert "refinery equipment" not in str(built[0].value(proc("DSBP-P-000688"), SKOS.definition))


def test_catalytic_reforming_rests_on_40_cfr_98_250_alone():
    (row,) = [r for r in rows_of("term-check.csv") if r["term"] == "catalytic reforming"]
    assert row["evidence"] == "E-98.250(c)"
    nsps = next(r for r in rows_of("evidence.csv") if r["evidence_id"] == "E-60.100a(a)")
    assert "reforming" not in nsps["term"] and "reforming" not in nsps["passage"]


def test_the_term_check_covers_every_definition_and_drops_what_is_not_backed(built):
    check = rows_of("term-check.csv")
    assert {r["key"] for r in check} == set(IDS) | set(WIDENED)
    evidence = {r["evidence_id"] for r in rows_of("evidence.csv")}
    for r in check:
        assert r["verdict"] == "backed" or r["verdict"].startswith("not backed: "), r
        assert set(filter(None, r["evidence"].split(";"))) <= evidence, r
        if r["verdict"] == "backed":
            assert r["evidence"]
    g = built[0]
    for key, ident in [(k, nid(k)) for k in IDS] + [(w, w) for w in WIDENED]:
        definition = str(g.value(proc(ident), SKOS.definition))
        for r in (x for x in check if x["key"] == key and x["verdict"].startswith("not backed")):
            for term in (t.strip() for t in r["term"].split(";")):
                if " " in term:
                    assert term.split(" (")[0] not in definition, (key, term)


# The boundaries --------------------------------------------------------------------------------------------------------

def test_each_boundary_is_written_on_both_sides():
    marks: dict[str, set] = {}
    for r in b37.read_scope_notes():
        for b in (x.strip() for x in r["boundaries"].split(";") if x.strip()):
            marks.setdefault(b, set()).add(r["target"])
    assert sorted(marks) == ["10", "4", "6", "7", "8", "9", "Q4", "Q6", "Q8"]
    assert marks["4"] == {"C2-MAINT", "DSBP-P-000688", "DSBP-P-000723"}
    assert marks["6"] == {"C2-PIPEINT", "DSBP-P-000731"}
    assert marks["7"] == {"C2-UNITS", "C2-BLEND", "DSBP-P-000215", "DSBP-P-000221", "DSBP-P-000225"}
    assert marks["8"] == {"C2-BLEND", "DSBP-P-000694"}
    assert marks["9"] == {"C2-BLEND", "DSBP-P-000111"}
    assert marks["10"] == {"C2-LEGAL"}  # the dispute processes already hand legal proceedings to Legal
    assert marks["Q4"] == {"DSBP-P-000694"}
    assert marks["Q6"] == {"C2-PIPEINT", "C2-PIPEOPS", "DSBP-P-000690"}
    assert marks["Q8"] == {"C2-MAINT", "DSBP-P-000688"}


def test_the_appended_processes_gain_a_scope_note_and_a_change_note_only(b36, built):
    before, after = b36[0], built[0]
    notes = {r["target"]: r for r in b37.read_scope_notes() if r["mode"] == "append"}
    assert set(notes) == set(APPENDED)
    for ident in APPENDED:
        s = proc(ident)
        assert set(before.triples((s, None, None))) <= set(after.triples((s, None, None)))
        added = set(after.triples((s, None, None))) - set(before.triples((s, None, None)))
        assert added == {(s, SKOS.scopeNote, Literal(notes[ident]["scope_note"], lang="en")),
                         (s, SKOS.changeNote, Literal("Scope note extended by batch B37 under DSBP-DEC-0112.",
                                                      lang="en"))}, ident


def test_the_widened_processes_change_only_as_the_files_say(b36, built):
    before, after = b36[0], built[0]
    for ident in WIDENED:
        s = proc(ident)
        added = set(after.triples((s, None, None))) - set(before.triples((s, None, None)))
        removed = set(before.triples((s, None, None))) - set(after.triples((s, None, None)))
        amended = {b37.AMENDABLE[a["property"]] for a in b37.read_amendments() if a["target"] == ident}
        assert {p for _, p, _ in removed} <= {SKOS.definition, SKOS.scopeNote} | amended, ident
        assert {p for _, p, _ in added} == {SKOS.definition, SKOS.scopeNote, SKOS.changeNote, DCTERMS.source} | amended, \
            ident
        assert (s, SKOS.changeNote, Literal("Definition and scope note revised by batch B37 under DSBP-DEC-0112.",
                                            lang="en")) in added


def test_every_process_a_new_note_names_is_in_the_core(built):
    g = built[0]
    labels = {str(g.value(s, SKOS.prefLabel)) for s in d.processes(g)}
    named = ["Develop Process Operating Procedures", "Create Production Scheduling and Sequencing Plan",
             "Update Refinery Execution Instructions", "Refinery Production Planning and Scheduling",
             "Manage RINs Reporting", "Manage Environmental Credits and Clean-Fuel Incentives", "Regulatory Reporting",
             "Manage Lot/Batch Inventory", "Lubricants & Specialties", "Terminal Services", "Midstream & Logistics",
             "Prevent and Respond to Spills and Releases", "Maintain Mechanical Integrity",
             "Schedule Pipeline Shipments", "Pipeline Transportation Services", "Legal & External Affairs",
             "Refinery Asset Reliability and Turnaround Coordination", "Manage Site Assets (Tank, Rack, Etc.)",
             "Energy & Utility Management"]
    notes = " ".join(r["scope_note"] for r in b37.read_scope_notes())
    for label in named:
        assert label in labels and label in notes, label


# Refusals -------------------------------------------------------------------------------------------------------------

def tamper(b36, **changes):
    parts = dict(zip(("expected", "evidence", "sources", "notes", "definitions"), map(copy.deepcopy, inputs())))
    for name, fn in changes.items():
        fn(parts[name])
    g = fresh(b36)
    return b37.apply(g, b36[1], parts["expected"], parts["evidence"], parts["sources"], parts["notes"],
                     parts["definitions"])


def test_the_untampered_inputs_apply(b36):
    approved, table = tamper(b36)
    assert len(table) == len(IDS)


def test_an_id_outside_the_reserved_range_is_refused(b36):
    with pytest.raises(ValueError, match="not inside the reserved range"):
        tamper(b36, expected=lambda rows: rows.append(dict(rows[-1], key="C2-EXTRA", new_label="Extra")))


def test_a_parent_that_is_not_a_process_is_refused(b36):
    with pytest.raises(ValueError, match="neither a process"):
        tamper(b36, expected=lambda rows: rows[0].update(new_parent="DSBP-P-999999"))


def test_a_wrong_level_is_refused(b36):
    with pytest.raises(ValueError, match="level 3 under a level-1 parent"):
        tamper(b36, expected=lambda rows: rows[0].update(expected_level="3"))


def test_a_label_another_process_holds_is_refused(b36):
    with pytest.raises(ValueError, match="already a process's label"):
        tamper(b36, expected=lambda rows: rows[0].update(new_label="Regulatory Reporting"))


def test_an_evidence_id_of_another_key_is_refused(b36):
    with pytest.raises(ValueError, match="is not an evidence row of C2-UNITS"):
        tamper(b36, expected=lambda rows: rows[0].update(evidence="EIA-blend"))


def test_a_source_in_no_list_is_refused(b36):
    with pytest.raises(ValueError, match="neither a key of sources.csv"):
        tamper(b36, evidence=lambda ev: ev["EIA-refining"].update(source_key="no-such-source"))


def test_a_new_source_the_core_already_holds_is_refused(b36):
    url = "https://www.ecfr.gov/current/title-40/section-98.250"
    with pytest.raises(ValueError, match="already in B36's core"):
        tamper(b36, sources=lambda src: src["ecfr-40-1090-1"].update(url=url))


def test_an_existing_process_under_a_wrong_label_is_refused(b36):
    def wrong(notes):
        next(n for n in notes if n["target"] == "DSBP-P-000694")["label"] = "Terminals"
    with pytest.raises(ValueError, match="not a process of B36's core labelled"):
        tamper(b36, notes=wrong)


def test_a_replaced_note_the_core_does_not_hold_is_refused(b36):
    def wrong(notes):
        next(n for n in notes if n["mode"] == "replace")["replaces"] = "No such note."
    with pytest.raises(ValueError, match="no scope note of B36's core reads as the note this row replaces"):
        tamper(b36, notes=wrong)


def test_an_old_definition_the_core_does_not_hold_is_refused(b36):
    with pytest.raises(ValueError, match="is not the old definition the file gives"):
        tamper(b36, definitions=lambda rows: rows[0].update(old_definition="Something else."))


def test_a_new_process_with_no_scope_note_is_refused(b36):
    def drop(notes):
        notes[:] = [n for n in notes if n["target"] != "C2-LEGAL"]
    with pytest.raises(ValueError, match="C2-LEGAL: a new process with no scope note"):
        tamper(b36, notes=drop)


def test_an_amendment_that_does_not_keep_the_old_text_is_refused(tmp_path):
    rows = rows_of("amendments.csv")
    rows[0]["new"] = "Something else."
    with pytest.raises(ValueError, match="keeps the old text whole"):
        b37.read_amendments(write_rows(tmp_path / "amendments.csv", rows))


def test_an_amended_text_the_core_does_not_hold_is_refused(b36):
    rows = b37.read_amendments()
    rows[0] = dict(rows[0], old="Not the note.", new="Not the note. Since 2026-12-02, more.")
    g = fresh(b36)
    with pytest.raises(ValueError, match="reads as the old text this row gives"):
        b37.apply(g, b36[1], *inputs(), amendments=rows)


def write_rows(path: Path, rows: list[dict]) -> Path:
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    return path


def test_an_evidence_row_with_no_passage_is_refused_unless_link_only(tmp_path):
    rows = rows_of("evidence.csv")
    next(r for r in rows if r["evidence_id"] == "EIA-refining")["passage"] = ""
    with pytest.raises(ValueError, match="EIA-refining: an evidence row needs its passage"):
        b37.read_evidence(write_rows(tmp_path / "evidence.csv", rows))


def test_a_widened_definition_with_no_evidence_is_refused(tmp_path):
    rows = rows_of("definitions.csv")
    rows[0]["evidence"] = ""
    with pytest.raises(ValueError, match="needs its text and its evidence"):
        b37.read_definitions(write_rows(tmp_path / "definitions.csv", rows))


# Nothing else changes, and the checks pass ----------------------------------------------------------------------------

@pytest.fixture(scope="module")
def counts(b36, built):
    before, after = set(b36[0]), set(built[0])
    added, removed = after - before, before - after
    new_procs = {proc(nid(k)) for k in IDS}
    new_sources = {URIRef(r["url"]) for r in rows_of("sources.csv")}
    existing = {t[0] for t in added | removed} - new_procs - new_sources
    return {"new": len(IDS), "removed": len(removed), "added": len(added),
            "on_procs": sum(1 for t in added if t[0] in new_procs),
            "on_sources": sum(1 for t in added if t[0] in new_sources),
            "on_existing": sum(1 for t in added if t[0] not in new_procs | new_sources),
            "existing": len(existing), "sources": len(new_sources),
            "processes_before": len(d.processes(b36[0])), "processes": len(d.processes(built[0])),
            "evidence": len(rows_of("evidence.csv")), "cited_existing": len(b37.EXISTING),
            "first": min(IDS.values()), "last": max(IDS.values())}


def test_nothing_else_changes(b36, built, counts):
    assert counts["removed"] == len(WIDENED) + sum(1 for r in b37.read_scope_notes()
                                                   if r["mode"] in {"replace", "remove"}) + len(b37.read_amendments())
    assert counts["added"] == counts["on_procs"] + counts["on_sources"] + counts["on_existing"]
    assert counts["existing"] == len(APPENDED) + len(WIDENED)
    for i in (1, 3, 4, 5, 6):
        assert built[i] == b36[i], i
    assert b36[2] <= built[2]
    assert built[2] - b36[2] == {nid(k) for k in IDS} | {r["url"] for r in rows_of("sources.csv")}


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


def test_the_decision_row_holds_the_figures(counts):
    text, c = row(b37.DECISION), counts
    cells = text.split(" | ")
    assert cells[2].endswith(" Proposed, pending the independent review.") or cells[2].endswith(" Decided.")
    assert figures(r"grows from N processes to N and gains N triples; N leave it", text) == [
        c["processes_before"], c["processes"], c["added"], c["removed"]]
    assert figures(r"The core gains N source records", text) == [c["sources"]]
    assert figures(r"V5 stays at N", text) == [V5]
    assert f"DSBP-P-{c['first']:06d} to DSBP-P-{c['last']:06d}" in text
    assert re.search(r"decided by stand-in under DSBP-DEC-0104 \(decision pack 5, C2-S-4 to C2-S-8 and Part 4\)", text)
    assert '"Add all 23, in two batches"' in text and '"Add it with the 23"' in text
    assert '"Link only, no quotes"' in text
    assert "its test takes the byte comparison over from B36's" in text
    assert not re.search(r"\d held", text)
    register = (HERE.parents[1] / "registers" / "decision-register.md").read_text(encoding="utf-8")
    ids = re.findall(r"^\| (DSBP-DEC-\d{4}) \|", register, re.MULTILINE)
    assert ids == sorted(ids) and ids[-1] == b37.DECISION


def test_build_status_records_the_batch(counts):
    status = flat(HERE.parents[1] / "BUILD-STATUS.md")
    assert "B37 applied on top (DSBP-DEC-0112, " in status
    assert "B37 (the 7 C2 processes) applied" in status
    assert figures(r"so the core holds N processes \(`batches/B37-core-c2-processes/`\)", status) == [
        counts["processes"]]
    assert f"DSBP-P-{counts['first']:06d} to DSBP-P-{counts['last']:06d}" in status


def test_b36s_readme_notes_the_handover():
    b36 = flat(HERE.parent / "B36-ehs-processes" / "README.md")
    assert "(Note of 2026-12-02: batch B37's test takes the release files over, DSBP-DEC-0112;" in b36
    assert "(Note of 2026-12-02: batch B37's test compares the release files now, DSBP-DEC-0112.)" in b36
    assert "(Note of 2026-12-02: batch B37, DSBP-DEC-0112, writes it," in b36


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
    """Taken over from B36's test (DSBP-DEC-0092)."""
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
    """Taken over from B36's test (DSBP-DEC-0097)."""
    text = RELEASE_FILES["--out"].read_text(encoding="utf-8")
    assert not re.search(r"\b(ScopedSequence|evidenceRow|sourceRow|ScopeUnits)\b", text)


def test_check_sh_runs_this_test():
    """check.sh runs the batches' tests from batch_suite.py's list (DSBP-DEC-0103)."""
    text = (HERE.parents[2] / "scripts" / "check.sh").read_text(encoding="utf-8")
    assert "ds_business_process/batches/batch_suite.py tests" in text
    out = subprocess.run([sys.executable, str(HERE.parent / "batch_suite.py"), "tests"], capture_output=True, check=True)
    assert "ds_business_process/batches/B37-core-c2-processes/test_b37_core_c2_processes.py" in out.stdout.decode().split()
