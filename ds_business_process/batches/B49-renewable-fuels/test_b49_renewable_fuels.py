"""Tests for batch B49, the Renewable Fuels area (DSBP-DEC-0129).

* The area and its 4 processes get the IDs the integrator reserved (DSBP-P-000860 to 000864), their labels, parents,
  levels, schemes, notations, change notes, definitions and scope notes, and cite exactly the sources their evidence
  rows name. The new source records carry what check V6 asks; the sources the core held are unchanged.
* Manage Renewable Feedstock Traceability and Carbon-Intensity Evidence moves under the pathway process with its ID,
  label and definition unchanged, at level 3, and its migration-map row records the move.
* Crude/Feed Supply Chain Management's note keeps its words and gains one dated sentence; each boundary is written on
  both sides; each existing process changes only as the files say.
* The term check covers every definition, each term rests on rows of its own process, and every verdict is "backed".
* Bad input is refused, each case with a tamper test.
* Nothing else changes: the core is the one below's (B48's since the integration of 2026-12-02) with the triples
  above; the term, source and fact maps and the removals list are the one below's, and the process map differs only in
  the moved process's note.
* Checks V2 to V4 and V6 to V8 pass, V5 stays at 3, and the taxonomy gate holds with B28's list.
* The README, the decision row, BUILD-STATUS and the superseded DSBP-DEC-0023 state what the batch did.
* The release files are what build_candidate.py writes, byte for byte (DSBP-DEC-0050). This batch's test takes that
  comparison over from B48's, since its integration of 2026-12-02; it was built taking it over from B37's.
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

_spec = importlib.util.spec_from_file_location("b49_build_candidate", HERE / "build_candidate.py")
b49 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(b49)

IGNORE = frozenset({SKOS.notation})
V5 = 3
IDS = {"R-AREA": 860, "R-FEED": 861, "R-PRE": 862, "R-PROD": 863, "R-CI": 864}
PARENTS = {"R-AREA": "DSBP-P-000676", "R-FEED": "DSBP-P-000860", "R-PRE": "DSBP-P-000860",
           "R-PROD": "DSBP-P-000860", "R-CI": "DSBP-P-000860"}
LEVELS = {"R-AREA": 1, "R-FEED": 2, "R-PRE": 2, "R-PROD": 2, "R-CI": 2}
MOVED = "DSBP-P-000365"
APPENDED = ("DSBP-P-000347", "DSBP-P-000349", "DSBP-P-000733", MOVED)
AMENDED = ("DSBP-P-000359",)
TAXONOMY_FAILS = 4  # B28's taxonomy-known.csv: TX-3's 2 and TX-4's 2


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
    return b49.BELOW.build()


@pytest.fixture(scope="module")
def built():
    return b49.build()


def fresh(below) -> tuple[rdflib.Graph, list[dict]]:
    g = rdflib.Graph()
    for t in below[0]:
        g.add(t)
    return g, copy.deepcopy(below[1])


def inputs():
    return (b49.read_expected(), b49.read_evidence(), b49.read_sources(), b49.read_scope_notes(),
            b49.read_amendments(), b49.read_moves())


# The new processes ----------------------------------------------------------------------------------------------------

def test_the_ids_are_the_reserved_ones(built):
    assert {r["key"]: r["id"] for r in built[7]} == {k: nid(k) for k in IDS}
    assert all(n in b49.RESERVED for n in IDS.values())


def test_each_new_process_has_what_the_files_give(built):
    g = built[0]
    notes = {r["target"]: r["scope_note"] for r in rows_of("scope-notes.csv") if r["mode"] == "new"}
    for r in rows_of("expected-changes.csv"):
        s = proc(nid(r["key"]))
        assert str(g.value(s, SKOS.prefLabel)) == r["new_label"]
        assert [str(o) for o in g.objects(s, SKOS.definition)] == [r["draft_definition"]]
        assert [str(o) for o in g.objects(s, SKOS.scopeNote)] == [notes[r["key"]]]
        assert [str(o) for o in g.objects(s, SKOS.notation)] == [nid(r["key"])]
        assert [d.local_id(str(o)) for o in g.objects(s, SKOS.broader)] == [PARENTS[r["key"]]]
        assert d.level(g, s) == LEVELS[r["key"]] == int(r["expected_level"])
        assert g.value(s, SKOS.inScheme) == g.value(proc("DSBP-P-000676"), SKOS.inScheme)
        assert [str(o) for o in g.objects(s, SKOS.changeNote)] == [b49.ADDED_NOTE]
        assert (s, RDF.type, SKOS.Concept) in g


def test_the_area_sits_beside_the_other_downstream_areas(built):
    g = built[0]
    siblings = {str(g.value(s, SKOS.prefLabel)) for s in g.subjects(SKOS.broader, proc("DSBP-P-000676"))}
    assert {"Refining", "Petrochemicals", "Lubricants & Specialties", "Renewable Fuels"} <= siblings


def test_each_cites_exactly_the_sources_its_evidence_rows_name(built):
    g = built[0]
    sources = {r["key"]: r["url"] for r in rows_of("sources.csv")} | b49.EXISTING
    for r in rows_of("expected-changes.csv"):
        want = {sources[e["source_key"]] for e in rows_of("evidence.csv") if e["process_key"] == r["key"]}
        assert {str(o) for o in g.objects(proc(nid(r["key"])), DCTERMS.source)} == want, r["key"]


def test_every_evidence_row_names_its_source_s_address():
    sources = {r["key"]: r["url"] for r in rows_of("sources.csv")} | b49.EXISTING
    for e in rows_of("evidence.csv"):
        assert e["source_url"] == sources[e["source_key"]], e["evidence_id"]
        assert e["passage"].strip() and e["access_date"] == "2026-12-02"
        assert e["tier"] in {"1", "2"} and (e["tier"] == "2") == bool(e["company"]), e["evidence_id"]


def test_the_new_source_records_are_complete_and_the_held_ones_unchanged(below, built):
    for r in rows_of("sources.csv"):
        s = URIRef(r["url"])
        assert (s, RDF.type, DCTERMS.BibliographicResource) not in below[0]
        for p in (DCTERMS.title, DCTERMS.publisher, DCTERMS.hasVersion, d.DSBP.accessDate):
            assert built[0].value(s, p) is not None, (r["key"], p)
    for iri in b49.EXISTING.values():
        s = URIRef(iri)
        assert set(below[0].predicate_objects(s)) == set(built[0].predicate_objects(s))


def test_each_process_rests_on_tier_1_or_three_companies():
    """The evidence rule: a standard or regulator, or 3 or more independent companies (DSBP-DEC-0002)."""
    for r in rows_of("expected-changes.csv"):
        own = [e for e in rows_of("evidence.csv") if e["process_key"] == r["key"]]
        companies = {e["company"] for e in own if e["tier"] == "2"}
        assert any(e["tier"] == "1" for e in own) or len(companies) >= 3, r["key"]


def test_the_pretreatment_rests_on_three_companies_and_epa():
    own = [e for e in rows_of("evidence.csv") if e["process_key"] == "R-PRE"]
    assert len({e["company"] for e in own if e["tier"] == "2"}) == 3
    assert any(e["tier"] == "1" for e in own)


# The move and the existing processes ---------------------------------------------------------------------------------

def test_the_feedstock_records_process_moves_with_its_words_unchanged(below, built):
    before, after = below[0], built[0]
    s = proc(MOVED)
    assert [d.local_id(str(o)) for o in before.objects(s, SKOS.broader)] == ["DSBP-P-000360"]
    assert [d.local_id(str(o)) for o in after.objects(s, SKOS.broader)] == [nid("R-CI")]
    assert d.level(before, s) == 5 and d.level(after, s) == 3
    for p in (SKOS.prefLabel, SKOS.definition, SKOS.notation, DCTERMS.source):
        assert set(before.objects(s, p)) == set(after.objects(s, p)), p
    assert b49.MOVED_NOTE in {str(o) for o in after.objects(s, SKOS.changeNote)}
    row = next(r for r in built[1] if r["new_iri"] == str(s))
    assert row["note"].endswith(f"; moved from DSBP-P-000360 to {nid('R-CI')} (DSBP-DEC-0129)")
    assert row["status"] == "retained"
    others = [r for r in built[1] if r["new_iri"] != str(s)]
    assert others == [r for r in below[1] if r["new_iri"] != str(s)]


def test_the_crude_supply_note_keeps_its_words_and_gains_a_dated_sentence(below, built):
    a = rows_of("amendments.csv")[0]
    s = proc(a["target"])
    assert Literal(a["old"], lang="en") in set(below[0].objects(s, SKOS.scopeNote))
    assert Literal(a["new"], lang="en") in set(built[0].objects(s, SKOS.scopeNote))
    assert a["new"].startswith(a["old"] + " Note of 2026-12-02: ")
    assert "DSBP-DEC-0129" in a["new"] and "Source Renewable Feedstocks" in a["new"]


def test_each_boundary_is_written_on_both_sides():
    notes = rows_of("scope-notes.csv")
    labels = {r["key"]: r["new_label"] for r in rows_of("expected-changes.csv")}

    def text(target):
        return " ".join(r["scope_note"] for r in notes if r["target"] == target)
    # 1. credits: the pathway process and the area name the credit processes, and they name it back.
    assert "Manage Environmental Credits and Clean-Fuel Incentives" in text("R-CI")
    assert "Manage Environmental Credits and Clean-Fuel Incentives" in text("R-AREA")
    for t in ("DSBP-P-000347", "DSBP-P-000349"):
        assert labels["R-CI"] in text(t), t
    # 2. feedstock: crude supply's amended note names the new processes; the feedstock note names crude supply.
    assert "Crude/Feed Supply Chain Management" in text("R-FEED")
    assert labels["R-FEED"] in rows_of("amendments.csv")[0]["new"]
    # 3. co-processing: refinery units and production name each other.
    assert "Operate Refinery Process Units" in text("R-PROD") and labels["R-PROD"] in text("DSBP-P-000733")
    # 4. the moved records process and the pathway process name each other.
    assert "Manage Renewable Feedstock Traceability and Carbon-Intensity Evidence" in text("R-CI")
    assert labels["R-CI"] in text(MOVED)


def test_every_process_a_note_names_is_in_the_core(built):
    """Every run of capitalized words in the new notes is a process label, or two joined by "and", or one of the
    names of a program or document listed here, so a note that names a process the core lacks fails."""
    g = built[0]
    labels = {str(g.value(s, SKOS.prefLabel)) for s in d.processes(g)}
    not_processes = {"California's Tier", "Fuel Pathway Report"}
    word = r"[A-Z][\w/'-]*"
    run = re.compile(rf"{word}(?:(?: and| &| of| or| for)? {word})+")
    texts = [r["scope_note"] for r in rows_of("scope-notes.csv")] + [r["new"] for r in rows_of("amendments.csv")]
    named = {m for t in texts for m in run.findall(t)}
    assert len(named) >= 10
    for name in named - not_processes:
        assert name in labels or all(part in labels for part in name.split(" and ")), name


def test_the_existing_processes_change_only_as_the_files_say(below, built):
    before, after = below[0], built[0]
    for target in APPENDED + AMENDED:
        s = proc(target)
        gained = set(after.predicate_objects(s)) - set(before.predicate_objects(s))
        lost = set(before.predicate_objects(s)) - set(after.predicate_objects(s))
        allowed = {SKOS.scopeNote, SKOS.changeNote}
        if target == MOVED:
            allowed |= {SKOS.broader, d.DSBP.taxonomyLevel, d.CORE.taxonomyLevel}
        assert {p for p, _ in gained | lost} <= allowed, target
        assert len([o for p, o in gained if p == SKOS.scopeNote]) == 1, target


def test_the_term_check_covers_every_definition_and_backs_every_term():
    terms = rows_of("term-check.csv")
    evidence = {e["evidence_id"]: e for e in rows_of("evidence.csv")}
    assert {r["key"] for r in terms} == set(IDS)
    for r in terms:
        assert r["verdict"].startswith("backed"), r["term"]
        ids = [x for x in r["evidence"].split(";") if x]
        assert ids and all(i in evidence for i in ids), r["term"]
        own = [evidence[i] for i in ids if evidence[i]["process_key"] == r["key"]]
        assert own, r["term"]
        companies = {e["company"] for e in own if e["tier"] == "2"}
        assert any(e["tier"] == "1" for e in own) or len(companies) >= 3, r["term"]
        definition = next(x["draft_definition"] for x in rows_of("expected-changes.csv") if x["key"] == r["key"])
        assert r["term"].casefold() in definition.casefold(), r["term"]


STAND_ALONE = "renewable diesel made by hydrotreating the listed feedstocks in a stand-alone reactor"
TIER_1 = ("for California's Tier 1 pathways, which include renewable diesel made by hydrotreating the listed "
          "feedstocks in a stand-alone reactor, from site-specific data and validated by an accredited verification body")


def test_the_tier_1_clause_is_no_wider_than_california_s_rule():
    """Site-specific data and validation are California's Tier 1 application rules (17 CCR 95488.6(a)(1) and (b)(1));
    95488.1(c)(3) only puts renewable diesel from hydrotreating the listed feedstocks in a stand-alone reactor into
    Tier 1 (DSBP-DEC-0129, the pull request's review of 2026-12-03 and the quick check of 5e2204c), so every copy of
    the clause, the scope note's among them, keeps the stand-alone reactor."""
    definition = next(x["draft_definition"] for x in rows_of("expected-changes.csv") if x["key"] == "R-CI")
    assert TIER_1 in definition
    assert "for renewable diesel, from site-specific data" not in definition
    terms = {r["term"]: r["evidence"].split(";") for r in rows_of("term-check.csv") if r["key"] == "R-CI"}
    assert terms["for California's Tier 1 pathways"] == ["C-95488.6(a)(1)", "C-95488.6(b)(1)"]
    assert terms["which include " + STAND_ALONE] == [
        "C-95488.1(c)(3)-ci"]
    assert terms["from site-specific data"] == ["C-95488.6(a)(1)"]
    assert terms["validated by an accredited verification body"] == ["C-95488.6(b)(1)"]
    readme = flat(HERE / "README.md")
    assert "for renewable diesel, a Tier 1 pathway" not in readme
    assert "for California's Tier 1 pathways, which include " + STAND_ALONE + " (95488.1(c)(3))" in readme
    evidence = next(r for r in rows_of("evidence.csv") if r["evidence_id"] == "C-95488.1(c)(3)-ci")
    assert "in a stand-alone reactor" in evidence["passage"] and evidence["term"] == "which include " + STAND_ALONE
    note = next(r["scope_note"] for r in rows_of("scope-notes.csv") if r["target"] == "R-CI")
    assert ("California's Tier 1 pathways for renewable diesel made by hydrotreating oilseed crop-derived oils, "
            "rendered animal fat, distiller's corn oil, distiller's sorghum oil or used cooking oil in a stand-alone "
            "reactor (17 CCR 95488.1(c)(3))") in note
    for text in (definition, note, readme):
        for hit in re.finditer(r"hydrotreating (?:the listed feedstocks|oilseed)[^()]*", text):
            assert "in a stand-alone reactor" in hit.group(0), hit.group(0)


def test_no_definition_names_what_its_rows_do_not():
    """Words the build weighed and left out: no quoted row backs them."""
    text = " ".join(r["draft_definition"] for r in rows_of("expected-changes.csv"))
    for word in ("phosphorus", "metals", "chlorides", "sustainable aviation fuel", "hedge", "Neste", "Darling"):
        assert word.casefold() not in text.casefold(), word



def test_no_new_text_names_a_company():
    """The core stays company-neutral: companies are evidence, cited in sources, never named in a process's own words."""
    texts = [r["draft_definition"] for r in rows_of("expected-changes.csv")]
    texts += [r["scope_note"] for r in rows_of("scope-notes.csv")]
    texts += [r["new"] for r in rows_of("amendments.csv")]
    names = ("Marathon", "MPC", "Valero", "Phillips", "Sinclair", "CVR", "Neste", "Darling", "Diamond Green",
             "Martinez", "Artesia", "Cheyenne", "Rodeo")
    for text in texts:
        for name in names:
            assert not re.search(rf"\b{re.escape(name)}\b", text), name

# Refusals -------------------------------------------------------------------------------------------------------------

def tamper(below, **changes):
    names = ("expected", "evidence", "sources", "notes", "amendments", "moves")
    parts = dict(zip(names, map(copy.deepcopy, inputs())))
    for name, fn in changes.items():
        fn(parts[name])
    g, rows = fresh(below)
    return b49.apply(g, rows, *(parts[n] for n in names))


def test_the_untampered_inputs_apply(below):
    approved, table = tamper(below)
    assert len(table) == len(IDS)


def write_rows(path: Path, rows: list[dict]) -> Path:
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    return path


def test_an_id_outside_the_block_is_refused(tmp_path):
    rows = rows_of("expected-changes.csv")
    rows[0]["neutral_id"] = "DSBP-P-000880"
    with pytest.raises(ValueError, match="not inside the reserved block"):
        b49.read_expected(write_rows(tmp_path / "expected-changes.csv", rows))


def test_an_id_the_core_holds_is_refused(below):
    with pytest.raises(ValueError, match="already holds it"):
        def held(rows):
            rows[0]["neutral_id"] = "DSBP-P-000365"
        tamper(below, expected=held)


def test_a_parent_that_is_not_a_process_is_refused(below):
    with pytest.raises(ValueError, match="neither a process"):
        tamper(below, expected=lambda rows: rows[0].update(new_parent="DSBP-P-999999"))


def test_a_wrong_level_is_refused(below):
    with pytest.raises(ValueError, match="under a level-"):
        tamper(below, expected=lambda rows: rows[1].update(expected_level="3"))


def test_a_label_another_process_holds_is_refused(below):
    with pytest.raises(ValueError, match="already a process's label"):
        tamper(below, expected=lambda rows: rows[1].update(new_label="Refining"))


def test_an_evidence_column_that_misses_a_row_is_refused(below):
    with pytest.raises(ValueError, match="does not name exactly its rows"):
        tamper(below, expected=lambda rows: rows[1].update(evidence=rows[1]["evidence"].split(";", 1)[1]))


def test_a_source_in_no_list_is_refused(below):
    def stray(ev):
        next(iter(ev.values()))["source_key"] = "nowhere"
    with pytest.raises(ValueError, match="neither a key of sources.csv nor one the core holds"):
        tamper(below, evidence=stray)


def test_a_new_source_the_core_already_holds_is_refused(below):
    def held(src):
        src["ecfr-40-80-1426"]["url"] = b49.EXISTING["irs-45z"]
    with pytest.raises(ValueError, match="already in the core below"):
        tamper(below, sources=held)


def test_an_existing_process_under_a_wrong_label_is_refused(below):
    def wrong(notes):
        next(n for n in notes if n["mode"] == "append")["label"] = "Something Else"
    with pytest.raises(ValueError, match="not a process of the core below labelled"):
        tamper(below, notes=wrong)


def test_an_amended_text_the_core_does_not_hold_is_refused(below):
    def wrong(rows):
        rows[0]["old"] = "Not the core's note."
        rows[0]["new"] = "Not the core's note. Note of 2026-12-02: more."
    with pytest.raises(ValueError, match="reads as the old text"):
        tamper(below, amendments=wrong)


def test_a_move_from_a_wrong_parent_is_refused(below):
    with pytest.raises(ValueError, match="gives parents"):
        tamper(below, moves=lambda rows: rows[0].update({"from": "DSBP-P-000359"}))


def test_a_new_process_with_no_scope_note_is_refused(below):
    def drop(notes):
        notes[:] = [n for n in notes if n["target"] != "R-PRE"]
    with pytest.raises(ValueError, match="a new process with no scope note"):
        tamper(below, notes=drop)


def test_a_replacing_scope_note_is_refused(tmp_path):
    rows = rows_of("scope-notes.csv")
    rows[-1]["mode"] = "replace"
    with pytest.raises(ValueError, match="only writes new scope notes and appends"):
        b49.read_scope_notes(write_rows(tmp_path / "scope-notes.csv", rows))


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
            "evidence": len(rows_of("evidence.csv")), "cited_existing": len(b49.EXISTING)}


def test_nothing_else_changes(below, built, counts):
    # The move drops a parent link and a level; the amendment drops the old note.
    assert counts["removed"] == 2 + len(AMENDED)
    assert counts["added"] == counts["on_procs"] + counts["on_sources"] + counts["on_existing"]
    assert counts["existing"] == len(set(APPENDED + AMENDED))
    for i in (3, 4, 5, 6):
        assert built[i] == below[i], i
    assert built[2] - below[2] == {nid(k) for k in IDS} | {r["url"] for r in rows_of("sources.csv")} | set(
        APPENDED + AMENDED) - below[2]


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
    assert figures(r"V5 stays at N", text) == [V5, V5]  # the result and the tests
    assert figures(r"N failures, TX-3's", text) == [TAXONOMY_FAILS]


def test_the_decision_row_holds_the_figures(counts):
    text, c = row(b49.DECISION), counts
    cells = text.split(" | ")
    assert cells[2].endswith(" Proposed, pending the independent review.") or cells[2].endswith(" Decided.")
    assert figures(r"grows from N processes to N and gains N triples; N leave it", text) == [
        c["processes_before"], c["processes"], c["added"], c["removed"]]
    assert figures(r"The core gains N source records", text) == [c["sources"]]
    assert "DSBP-P-000860 to DSBP-P-000864" in text
    assert '"All as recommended"' in text and "supersedes DSBP-DEC-0023" in text
    assert cells[3].endswith(REVIEW_NOTE + " " + QUICK_CHECK_NOTE)


REVIEW_NOTE = ("Pull-request review note (2026-12-03): DSBP-P-000864's definition now ties site-specific data and "
               "validation by an accredited verification body to California's Tier 1 pathways, which include "
               "renewable diesel made by hydrotreating the listed feedstocks (17 CCR 95488.1(c)(3), 95488.6(a)(1) "
               "and (b)(1)), not to renewable diesel as such; the term check splits the clause to match.")
QUICK_CHECK_NOTE = ("(Note of 2026-12-03, on the quick check of 5e2204c: the Tier 1 clause, in the definition, the "
                    "scope note, the term check and the README, now keeps 95488.1(c)(3)'s condition that the "
                    "listed feedstocks are hydrotreated in a stand-alone reactor.)")


def test_dsbp_dec_0023_is_marked_superseded():
    assert "Superseded on 2026-12-02 by DSBP-DEC-0129" in row("DSBP-DEC-0023")


def test_build_status_records_the_batch(counts):
    status = flat(HERE.parents[1] / "BUILD-STATUS.md")
    assert "B49 (the Renewable Fuels area) applied" in status
    assert figures(r"so the core holds N processes \(`batches/B49-renewable-fuels/`\)", status) == [
        counts["processes"]]


def test_b48s_records_hand_the_release_files_over():
    readme = flat(HERE.parent / "B48-refining-depth" / "README.md")
    assert "(Note of 2026-12-02: batch B49's test takes the release files over, DSBP-DEC-0129;" in readme
    assert "(Note of 2026-12-02: batch B49's test compares the release files now, DSBP-DEC-0129.)" in readme
    test = (HERE.parent / "B48-refining-depth" / "test_b48_refining_depth.py").read_text(encoding="utf-8")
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
    """Taken over from B48's test, which took it through B47's, B40's, B43's, B41's and B37's (DSBP-DEC-0092)."""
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
    """Taken over from B48's test, which took it through B47's, B40's, B43's, B41's and B37's (DSBP-DEC-0097)."""
    text = RELEASE_FILES["--out"].read_text(encoding="utf-8")
    assert not re.search(r"\b(ScopedSequence|evidenceRow|sourceRow|ScopeUnits)\b", text)


def test_check_sh_runs_this_test():
    """check.sh runs the batches' tests from batch_suite.py's list (DSBP-DEC-0103)."""
    text = (HERE.parents[2] / "scripts" / "check.sh").read_text(encoding="utf-8")
    assert "ds_business_process/batches/batch_suite.py tests" in text
    out = subprocess.run([sys.executable, str(HERE.parent / "batch_suite.py"), "tests"], capture_output=True, check=True)
    assert "ds_business_process/batches/B49-renewable-fuels/test_b49_renewable_fuels.py" in out.stdout.decode().split()
