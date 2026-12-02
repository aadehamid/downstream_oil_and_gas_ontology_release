"""Tests for batch B36, the 17 Environment, Health & Safety processes the owner approved (DSBP-DEC-0111).

* The 17 processes get the next free neutral IDs in the file's order, their labels, parents, levels, schemes,
  notations, change notes, definitions and scope notes, and cite exactly the sources their evidence rows name. The new
  source records carry what check V6 asks; the two sources the core held are unchanged.
* Each boundary is written on both sides, and the 4 existing processes gain one scope note and one change note each.
* ISO 45001 is cited by link and title only: its evidence row quotes nothing and backs no term alone, and no 5-word
  run of the ISO text quoted elsewhere is in the batch's files or in what it adds to the core.
* The term check covers all 17 definitions, and no term it marks not backed is in a definition.
* Bad input is refused, each case with a tamper test.
* Nothing else changes: the core is B28's plus the new triples, and the maps and the removals list are B28's.
* Checks V2 to V4 and V6 to V8 pass, V5 stays at 3, and the taxonomy gate holds with B28's list.
* The README, the decision row, BUILD-STATUS and B28's dated note state the figures, each computed from the data.
* The release files are what build_candidate.py writes, byte for byte (DSBP-DEC-0050). This batch's test takes that
  comparison over from B28's.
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

_spec = importlib.util.spec_from_file_location("b36_build_candidate", HERE / "build_candidate.py")
b36 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(b36)

IGNORE = frozenset({SKOS.notation})
V5 = 3
EHS = "DSBP-P-000678"
IDS = {"C1-PS": 716, "C1-PS-PSI": 717, "C1-PS-PHA": 718, "C1-PS-OP": 719, "C1-PS-TRN": 720, "C1-PS-CON": 721,
       "C1-PS-PSSR": 722, "C1-PS-MI": 723, "C1-PS-HW": 724, "C1-PS-MOC": 725, "C1-PS-II": 726, "C1-PS-EP": 727,
       "C1-PS-CA": 728, "C1-OHS": 729, "C1-AIR": 730, "C1-SPILL": 731, "C1-WW": 732}
EXISTING_NOTES = ("DSBP-P-000715", "DSBP-P-000396", "DSBP-P-000228", "DSBP-P-000688")
TAXONOMY_FAILS = 4  # B28's taxonomy-known.csv: TX-3's 2 and TX-4's 2
# The first 16 hex digits of the SHA-256 of each 5-word run (lower case, letters and digits only) of the ISO 45001
# text that the research's evidence file and batch B7's evidence.md quote from iso.org, less the runs of the standard's
# title. The hashes, not the text, so that this file quotes nothing of it.
ISO_RUNS = frozenset({
    "047c2814f9af8c99", "0d7de81db4cc41e9", "106e863d1906f001", "16faf6554467aecf", "17e57796f5eb3f90",
    "1b9ed02ff95af2e0", "1beba48fe42c5dab", "2038a0dfe1a97f6f", "232a2a5daaf82d38", "2584d2126e8906d0",
    "29bae44f543c85bc", "2dcd98ae171092cf", "3d59f269df0a1bd5", "3f349893e897702b", "46bcd1c6e42c2f72",
    "4766e31fae8f7ea4", "49bdde98a0d481a5", "49d86121ef2da2e8", "4ae319b4aa05bfae", "4bf39c0a3e73b269",
    "4d27d978db6abcce", "4e650b332f87698c", "4f03a3f15e639735", "65fbfc2391199c47", "6b52afab9fbef2e6",
    "6c5b01c189289cdc", "705c72c9c247468e", "712f82143433ec04", "749360a3f5e9a1e1", "793c0eb82063d979",
    "83b6ee3f023c4dc2", "8aeede26969ec964", "8e15153d32fc684a", "90b818727e82cfcc", "91f07505477227a0",
    "95d2cda9a3db03e2", "97991eb91c9a1746", "988f270f3f9c128e", "995d2a11058e2106", "9af63e1bf384fe9d",
    "9cb0dbbf5c3e60c3", "a9d71d5fe413c3fb", "add273eae196ad2b", "addfd17bfa58b417", "ae05e5735475d233",
    "aeaf08ea8336acba", "b03876d8267b4c2d", "b23dcbd907a50b9b", "b48933e551b25f42", "b5a012979b4ca6d1",
    "b7ee6888263f03d7", "bf7ee8b2425daf8c", "c362a81160ae6002", "cd54456062585717", "cea20a0d42417208",
    "d04645f3ecbddd17", "d11ab54bda509f6d", "d2c96650e9a0c42a", "d3165e84ff063d36", "d45770a2d5a44e0d",
    "d5ad5f9dd3786b48", "d85e2d166ea9a8cf", "d96e72017a5a13ca", "db31441794f5b487", "e04bdf2a69b29e1c",
    "ecb66523158300f8", "ef50c8c023faac85", "fae1844ec36bebaf", "fb99e5d1cd3d775b", "fd1217ede98da1ae",
    "fddf01d93792ffef",
})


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
def b28():
    return b36.B28.build()


@pytest.fixture(scope="module")
def built():
    return b36.build()


def fresh(b28) -> rdflib.Graph:
    g = rdflib.Graph()
    for t in b28[0]:
        g.add(t)
    return g


def inputs():
    return (b36.read_expected(), b36.read_evidence(), b36.read_sources(), b36.read_scope_notes())


# The new processes ----------------------------------------------------------------------------------------------------

def test_the_ids_are_the_next_free_ones_in_the_file_s_order(b28, built):
    expected = b36.read_expected()
    assert [r["key"] for r in expected] == list(IDS)
    assert b36.next_number(b28[0], b28[1]) == min(IDS.values())
    assert [r["id"] for r in built[7]] == [nid(k) for k in IDS]
    assert all(proc(nid(k)) not in set(b28[0].subjects()) for k in IDS)


def test_each_new_process_has_what_the_files_give(b28, built):
    g = built[0]
    expected = {r["key"]: r for r in b36.read_expected()}
    notes = {r["target"]: r for r in b36.read_scope_notes()}
    scheme = b28[0].value(proc(EHS), SKOS.inScheme)
    for key, r in expected.items():
        s = proc(nid(key))
        parent = proc(nid(r["new_parent"])) if r["new_parent"] in IDS else proc(r["new_parent"])
        assert (s, RDF.type, SKOS.Concept) in g
        assert list(g.objects(s, SKOS.prefLabel)) == [Literal(r["new_label"], lang="en")]
        assert list(g.objects(s, SKOS.definition)) == [Literal(r["draft_definition"], lang="en")]
        assert list(g.objects(s, SKOS.scopeNote)) == [Literal(notes[key]["scope_note"], lang="en")]
        assert list(g.objects(s, SKOS.notation)) == [Literal(nid(key))]
        assert list(g.objects(s, SKOS.broader)) == [parent]
        assert d.level(g, s) == int(r["expected_level"]) == d.level(g, parent) + 1
        assert list(g.objects(s, SKOS.inScheme)) == [scheme]
        assert list(g.objects(s, SKOS.changeNote)) == [Literal("Added by batch B36 under DSBP-DEC-0111.", lang="en")]


def test_five_sit_at_level_2_under_ehs_and_twelve_at_level_3_under_process_safety(built):
    g = built[0]
    under_ehs = [k for k in IDS if g.value(proc(nid(k)), SKOS.broader) == proc(EHS)]
    under_ps = [k for k in IDS if g.value(proc(nid(k)), SKOS.broader) == proc(nid("C1-PS"))]
    assert under_ehs == ["C1-PS", "C1-OHS", "C1-AIR", "C1-SPILL", "C1-WW"]
    assert len(under_ps) == 12 and all(k.startswith("C1-PS-") for k in under_ps)


def test_each_cites_exactly_the_sources_its_evidence_rows_name(built):
    g = built[0]
    sources = {r["key"]: r["url"] for r in rows_of("sources.csv")} | b36.EXISTING
    by_key: dict[str, set] = {}
    for e in rows_of("evidence.csv"):
        by_key.setdefault(e["process_key"], set()).add(URIRef(sources[e["source_key"]]))
    for key in IDS:
        assert set(g.objects(proc(nid(key)), DCTERMS.source)) == by_key[key], key


def test_every_listed_evidence_id_is_a_row_of_its_key():
    evidence = {r["evidence_id"]: r for r in rows_of("evidence.csv")}
    for r in b36.read_expected():
        for eid in b36.evidence_ids(r):
            assert evidence[eid]["process_key"] == r["key"]


def test_the_new_source_records_are_complete_and_the_held_ones_unchanged(b28, built):
    g = built[0]
    for r in rows_of("sources.csv"):
        iri = URIRef(r["url"])
        assert (iri, RDF.type, DCTERMS.BibliographicResource) in g
        assert d._public(g, iri) == [], r["key"]
        assert (iri, None, None) not in b28[0]
    for iri in map(URIRef, b36.EXISTING.values()):
        assert set(g.predicate_objects(iri)) == set(b28[0].predicate_objects(iri))


def iso_runs(text: str) -> set[str]:
    """The 5-word runs of text that are runs of the ISO 45001 text quoted elsewhere."""
    import hashlib
    w = re.findall(r"[a-z0-9]+", text.lower())
    runs = {" ".join(w[i:i + 5]) for i in range(len(w) - 4)}
    return {r for r in runs if hashlib.sha256(r.encode()).hexdigest()[:16] in ISO_RUNS}


def test_iso_45001_is_cited_by_link_and_title_only(b28, built):
    rows = [r for r in rows_of("evidence.csv") if r["source_key"] in b36.LINK_ONLY]
    assert [r["evidence_id"] for r in rows] == ["E-ISO45001"]
    assert all(not r["passage"] for r in rows)
    assert rows[0]["date_or_version"] == "edition 1, 2018-03"
    # No 5-word run of the quoted ISO text is in a file of this batch or in a literal the batch adds.
    assert len(ISO_RUNS) == 71
    for path in sorted(HERE.iterdir()):
        if path.is_file() and path.suffix in {".csv", ".md", ".py"}:
            assert not iso_runs(path.read_text(encoding="utf-8")), path.name
    for t in set(built[0]) - set(b28[0]):
        if isinstance(t[2], Literal):
            assert not iso_runs(str(t[2])), t
    # No term rests on ISO 45001 alone.
    for r in rows_of("term-check.csv"):
        if r["evidence"].strip() == "E-ISO45001":
            assert r["verdict"].startswith("not backed")


def test_the_term_check_covers_all_seventeen_and_closes_keep_current(built):
    check = rows_of("term-check.csv")
    assert {r["key"] for r in check} == set(IDS)
    assert all(r["verdict"].strip() for r in check)
    dropped = [r for r in check if r["verdict"].startswith("not backed")]
    assert [r["term"] for r in dropped][0] == "keep current"
    for key in {r["key"] for r in dropped}:
        definition = str(built[0].value(proc(nid(key)), SKOS.definition))
        for r in (x for x in dropped if x["key"] == key):
            assert r["term"].split(";")[0] not in definition


# The boundaries --------------------------------------------------------------------------------------------------------

def test_each_boundary_is_written_on_both_sides():
    marks: dict[str, set] = {}
    for r in b36.read_scope_notes():
        for b in (x.strip() for x in r["boundaries"].split(";") if x.strip()):
            marks.setdefault(b, set()).add(r["target"])
    assert sorted(marks) == ["1", "2", "3", "4", "5", "6", "Q1"]
    assert marks["1"] >= {"DSBP-P-000715", "C1-OHS", "C1-AIR"}
    assert marks["2"] >= {"DSBP-P-000396", "C1-PS-TRN", "C1-PS-CON"}
    assert marks["3"] == {"DSBP-P-000228", "C1-AIR"}
    assert marks["4"] == {"DSBP-P-000688", "C1-PS-MI"}
    assert marks["5"] == {"C1-PS-EP", "C1-SPILL"}
    assert marks["6"] == {"C1-SPILL", "DSBP-P-000715"}  # Manage Pipeline Integrity's side comes with the second batch
    assert marks["Q1"] == {"C1-SPILL", "DSBP-P-000715"}


def test_the_stand_in_s_sentences_are_written(built):
    g = built[0]
    reporting = " ".join(map(str, g.objects(proc("DSBP-P-000715"), SKOS.scopeNote)))
    assert ("The immediate notice of a discharge or release that a rule requires within hours of its discovery is given "
            "as part of the response, under Prevent and Respond to Spills and Releases. This process files the written "
            "and periodic reports, with their content supplied by the process that owns the work") in reporting
    assert "pipeline accident reports" in reporting
    spill = str(g.value(proc(nid("C1-SPILL")), SKOS.scopeNote))
    assert "written follow-up and periodic reports are filed by Regulatory Reporting" in spill
    assert "Pipeline accident reports are filed by Regulatory Reporting" in spill
    # C1-S-1 keeps DSBP-P-000396's side: site execution, initial notification at the site among it.
    assert ("At company-managed terminal and fleet sites, the site's incident response, including initial notification "
            "at the site, is carried out by Manage Safety (Materials, Staff, Contractor).") in spill
    assert any("initial notification" in str(n) for n in g.objects(proc("DSBP-P-000396"), SKOS.scopeNote))


def test_the_new_sentences_claim_only_what_the_evidence_backs(built):
    g = built[0]
    notes = {r["target"]: r["scope_note"] for r in b36.read_scope_notes()}
    assert "management system" not in notes["DSBP-P-000396"] and "management of" not in notes["C1-OHS"]
    assert notes["DSBP-P-000688"].endswith("this process schedules the integrity program's inspection and "
                                           "maintenance windows.")
    spill = str(g.value(proc(nid("C1-SPILL")), SKOS.definition))
    prevent = spill.split("; detect ")[0]
    assert prevent.startswith("Prevent discharges of oil ") and "pipeline" not in prevent and "regulated" not in prevent
    assert "carry out" not in spill
    assert "UST" not in spill and "connected underground piping of underground storage tank systems" in spill
    # The PR verdict bot's five findings: each definition claims only what its passage says.
    assert "immediately notify the National Response Center as soon as the person in charge" in spill
    assert "to the implementing agency within 24 hours or another reasonable period it specifies" in spill
    definition = {r["key"]: str(g.value(proc(nid(r["key"])), SKOS.definition)) for r in rows_of("expected-changes.csv")}
    assert ("each employee presently involved in operating a process, and each employee before being involved "
            "in operating a newly assigned process") in definition["C1-PS-TRN"]
    assert "before they are assigned" not in definition["C1-PS-TRN"]
    assert ("manage each covered process that is subject to that standard under Program 3 of EPA's requirements "
            "for owners or operators of stationary sources concerning the prevention of accidental releases, unless "
            "it meets the requirements of 40 CFR 68.10(g)") in definition["C1-PS"]
    assert "of the processes subject to that standard" not in definition["C1-PS"]
    assert "before highly hazardous chemicals are introduced" in definition["C1-PS-PSSR"]
    assert ("for each source subject to 40 CFR part 70, a permit to operate that assures compliance by the source"
            in definition["C1-AIR"]) and "each source holds a permit" not in definition["C1-AIR"]
    # Quick check 3: each qualifier its passage gives is restored.
    assert ("respond to a confirmed release from a petroleum or hazardous substance underground storage tank system, "
            "other than tanks that 40 CFR 280.10(b) excludes and systems subject to RCRA Subtitle C corrective action") in spill
    assert "a discharge of oil in violation of section 311(b)(3) of the Act" in spill
    assert "could reasonably be expected to cause substantial harm to the environment" in spill
    assert "completely buried tanks of the non-transportation-related facilities" in prevent
    assert "into or upon the navigable waters of the United States or adjoining shorelines" in prevent
    assert "where the piping routinely contains product" in spill and "or in the surrounding area" in spill
    assert "a catastrophic release of a highly hazardous chemical in the workplace" in definition["C1-PS-II"]
    assert "release of a hazardous chemical" not in definition["C1-PS-II"]
    assert "the highly hazardous chemicals used or produced by a covered process" in definition["C1-PS-PSI"]
    assert "into waters of the United States" in definition["C1-WW"]
    assert "at all times when regulated material is routed to it" in definition["C1-AIR"]
    assert "safe work practices applicable to the employee's job tasks" in definition["C1-PS-TRN"]
    assert "known potential fire, explosion or toxic release hazards" in definition["C1-PS-CON"]
    assert "outside acceptable limits" in definition["C1-PS-MI"]
    assert "29 CFR 1910.252(a)" in definition["C1-PS-HW"] and "29 CFR 1910.38" in definition["C1-PS-EP"]


def test_the_four_existing_processes_gain_a_scope_note_and_a_change_note_only(b28, built):
    before, after = b28[0], built[0]
    notes = {r["target"]: r for r in b36.read_scope_notes()}
    for ident in EXISTING_NOTES:
        s = proc(ident)
        added = set(after.triples((s, None, None))) - set(before.triples((s, None, None)))
        assert added == {(s, SKOS.scopeNote, Literal(notes[ident]["scope_note"], lang="en")),
                         (s, SKOS.changeNote, Literal("Scope note extended by batch B36 under DSBP-DEC-0111.",
                                                      lang="en"))}, ident


def test_no_note_names_a_process_the_core_does_not_hold_yet():
    """Manage Pipeline Integrity comes with the second batch; until then the notes name its work, not its label."""
    assert all("Manage Pipeline Integrity" not in r["scope_note"] for r in b36.read_scope_notes())


# Refusals -------------------------------------------------------------------------------------------------------------

def tamper(b28, **changes):
    expected, evidence, sources, notes = inputs()
    expected, evidence, sources, notes = map(copy.deepcopy, (expected, evidence, sources, notes))
    for name, fn in changes.items():
        fn({"expected": expected, "evidence": evidence, "sources": sources, "notes": notes}[name])
    g = fresh(b28)
    return b36.apply(g, b28[1], expected, evidence, sources, notes)


def test_the_untampered_inputs_apply(b28):
    approved, table = tamper(b28)
    assert len(table) == len(IDS)


def test_a_parent_that_is_not_a_process_is_refused(b28):
    with pytest.raises(ValueError, match="neither a process"):
        tamper(b28, expected=lambda rows: rows[0].update(new_parent="DSBP-P-999999"))


def test_a_wrong_level_is_refused(b28):
    with pytest.raises(ValueError, match="level 3 under a level-1 parent"):
        tamper(b28, expected=lambda rows: rows[0].update(expected_level="3"))


def test_a_label_another_process_holds_is_refused(b28):
    with pytest.raises(ValueError, match="already a process's label"):
        tamper(b28, expected=lambda rows: rows[0].update(new_label="Regulatory Reporting"))


def test_an_evidence_id_of_another_key_is_refused(b28):
    with pytest.raises(ValueError, match="is not an evidence row of C1-PS"):
        tamper(b28, expected=lambda rows: rows[0].update(evidence="E-1904.0"))


def test_a_source_in_no_list_is_refused(b28):
    with pytest.raises(ValueError, match="neither a key of sources.csv"):
        tamper(b28, evidence=lambda ev: ev["E-68.1"].update(source_key="no-such-source"))


def test_a_new_source_the_core_already_holds_is_refused(b28):
    url = "https://www.iso.org/standard/45001"
    with pytest.raises(ValueError, match="already in B28's core"):
        tamper(b28, sources=lambda src: src["ecfr-40-68-1"].update(url=url))


def test_an_existing_process_under_a_wrong_label_is_refused(b28):
    def wrong(notes):
        next(n for n in notes if n["target"] == "DSBP-P-000715")["label"] = "Reporting"
    with pytest.raises(ValueError, match="not a process of B28's core labelled"):
        tamper(b28, notes=wrong)


def test_a_new_process_with_no_scope_note_is_refused(b28):
    def drop(notes):
        notes[:] = [n for n in notes if n["target"] != "C1-WW"]
    with pytest.raises(ValueError, match="C1-WW: a new process with no scope note"):
        tamper(b28, notes=drop)


def test_an_evidence_row_with_no_passage_is_refused_unless_link_only(tmp_path):
    rows = rows_of("evidence.csv")
    next(r for r in rows if r["evidence_id"] == "E-68.1")["passage"] = ""
    path = tmp_path / "evidence.csv"
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    with pytest.raises(ValueError, match="E-68.1: an evidence row needs its passage"):
        b36.read_evidence(path)


def test_a_link_only_row_that_carries_a_passage_is_refused(tmp_path):
    rows = rows_of("evidence.csv")
    next(r for r in rows if r["evidence_id"] == "E-ISO45001")["passage"] = "a passage"
    path = tmp_path / "evidence.csv"
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    with pytest.raises(ValueError, match="E-ISO45001: an evidence row needs its passage, except for a source cited by"):
        b36.read_evidence(path)


# Nothing else changes, and the checks pass ----------------------------------------------------------------------------

@pytest.fixture(scope="module")
def counts(b28, built):
    before, after = set(b28[0]), set(built[0])
    added = after - before
    new_procs = {proc(nid(k)) for k in IDS}
    new_sources = {URIRef(r["url"]) for r in rows_of("sources.csv")}
    return {"new": len(IDS), "l2": sum(1 for k in IDS if d.level(built[0], proc(nid(k))) == 2),
            "l3": sum(1 for k in IDS if d.level(built[0], proc(nid(k))) == 3),
            "removed": len(before - after), "added": len(added),
            "on_procs": sum(1 for t in added if t[0] in new_procs),
            "on_sources": sum(1 for t in added if t[0] in new_sources),
            "on_existing": sum(1 for t in added if t[0] not in new_procs | new_sources),
            "existing": len(EXISTING_NOTES), "sources": len(new_sources),
            "processes_before": len(d.processes(b28[0])), "processes": len(d.processes(built[0])),
            "evidence": len(rows_of("evidence.csv")),
            "approved_added": len(built[2] - b28[2]), "first": min(IDS.values()), "last": max(IDS.values())}


def test_nothing_else_changes(b28, built, counts):
    assert counts["removed"] == 0
    assert counts["added"] == counts["on_procs"] + counts["on_sources"] + counts["on_existing"]
    assert counts["on_existing"] == 2 * counts["existing"]
    for i in (1, 3, 4, 5, 6):
        assert built[i] == b28[i], i
    assert b28[2] <= built[2]
    assert built[2] - b28[2] == {nid(k) for k in IDS} | {r["url"] for r in rows_of("sources.csv")}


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
    assert figures(r"The core gains N processes: N at level 2 under Environment, Health & Safety, and N at level 3",
                   text) == [c["new"], c["l2"], c["l3"]]
    for r in built[7]:
        assert (f"| {r['key']} | {r['id']} | {r['label']} | {r['parent']} | {r['level']} |") in text, r["key"]
    assert figures(r"The core holds N processes, up from N", text) == [c["processes"], c["processes_before"]]
    assert figures(r"The core gains N triples: N on the N new processes, N on the N new source records and N on "
                   r"the N existing processes", text) == [c["added"], c["on_procs"], c["new"], c["on_sources"],
                                                          c["sources"], c["on_existing"], c["existing"]]
    assert figures(r"`sources.csv` lists the N sources new to the core", text) == [c["sources"]]
    assert figures(r"N in all", text) == [c["evidence"]]
    assert figures(r"gains the N new IDs and the N new source records", text) == [c["new"], c["sources"]]
    assert figures(r"V5 stays at N", text) == [V5, V5]  # the result and the tests
    assert figures(r"N failures, TX-3's", text) == [TAXONOMY_FAILS]


def test_the_decision_row_holds_the_figures(counts):
    text, c = row(b36.DECISION), counts
    cells = text.split(" | ")
    assert cells[2].endswith(" Proposed, pending the independent review.") or cells[2].endswith(" Decided.")
    assert figures(r"N processes under Environment, Health & Safety \(DSBP-P-000678\), N at level 2 and N at level 3",
                   text) == [c["new"], c["l2"], c["l3"]]
    assert figures(r"grows from N processes to N and gains N triples", text) == [
        c["processes_before"], c["processes"], c["added"]]
    assert figures(r"The core gains N source records", text) == [c["sources"]]
    assert figures(r"V5 stays at N", text) == [V5]
    assert f"DSBP-P-{c['first'] + 1:06d} to DSBP-P-{c['first'] + 12:06d} under Manage Process Safety" in text
    assert re.search(r"decided by stand-in (?:under DSBP-DEC-0104 )?"
                     r"\(decision pack 5, C1-S-1 to C1-S-3 and C2-S-5\)", text)
    assert '"Add all 23, in two batches"' in text and '"Link only, no quotes"' in text
    assert "its test takes the byte comparison over from B28's" in text
    assert not re.search(r"\d held", text)


def test_build_status_records_the_batch(counts):
    status = flat(HERE.parents[1] / "BUILD-STATUS.md")
    assert "B36 applied on top (DSBP-DEC-0111, " in status
    assert "B36 (the 17 EHS processes) applied" in status
    assert figures(r"so the core holds N processes \(`batches/B36-ehs-processes/`\)", status) == [counts["processes"]]
    assert f"DSBP-P-{counts['first']:06d} to DSBP-P-{counts['last']:06d}" in status


def test_b28s_readme_notes_the_handover():
    b28 = flat(HERE.parent / "B28-code-list-notations" / "README.md")
    assert "(Note of 2026-12-02: batch B36's test takes the release files over, DSBP-DEC-0111;" in b28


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
    """check.sh lists this test, or runs the batches' tests from batch_suite.py's list."""
    me = "ds_business_process/batches/B36-ehs-processes/test_b36_ehs_processes.py"
    text = (HERE.parents[2] / "scripts" / "check.sh").read_text(encoding="utf-8")
    if "ds_business_process/batches/batch_suite.py tests" in text:
        out = subprocess.run([sys.executable, str(HERE.parent / "batch_suite.py"), "tests"], capture_output=True,
                             check=True)
        assert me in out.stdout.decode().split()
    else:
        assert me in text
