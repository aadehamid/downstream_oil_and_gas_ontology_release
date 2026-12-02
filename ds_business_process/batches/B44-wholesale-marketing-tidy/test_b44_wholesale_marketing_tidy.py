"""Tests for batch B44, the wholesale and marketing tidy-up (batch C8 of the balance sweep), written before the release
files were rebuilt (validation first, DSBP-DEC-0011).

* Each merge in `changes.csv` takes a process out of the core; its survivor stays, takes its sources, references, inputs
  and labels, and is listed as modified in the migration map; the merged-away process is excluded there, naming its
  survivor. A survivor that is itself merged away, and a process merged into itself, are refused.
* The fidelity rule (the build brief's six points): every distinctive item of a merged-away process, listed in
  `fidelity.csv`, is in its survivor's text, in the field and words the table gives; every merged-away process has rows;
  a survivor that loses one of those words fails, and so does a merged-away process with no row.
* Each relabel keeps the old label as a prior preferred label; the one move puts the measurement framework under
  Marketing Insight and Metrics Stewardship at level 5; the one addition takes an ID in DSBP-P-000810 to 000819 and sits
  under Channel & Partner Management at level 5. An ID outside the range is refused.
* A text change whose old text is not found exactly once is refused.
* No process outside the survivors' own "formerly" sentences names a merged-away process by its label any more.
* Every changed definition cites a complete public source, and checks V2 to V7 pass; V5 stays at 3; the taxonomy gate
  holds with B28's `taxonomy-known.csv`.
* The README (with the fidelity table), the decision row and BUILD-STATUS state the figures, computed from the data.
* The release files are what build_candidate.py writes, byte for byte (DSBP-DEC-0050). This batch's test takes that
  comparison over from B28's.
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

_spec = importlib.util.spec_from_file_location("b44_build_candidate", HERE / "build_candidate.py")
b44 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(b44)

IGNORE = frozenset({SKOS.notation})
V5 = 3
PROC = "https://w3id.org/ds-bp/ontology/process/"
NEW = "DSBP-P-000810"
MOVED = "DSBP-P-000460"
CARD_SOURCES = {"https://pilotcompany.com/file/titan-fuel-card-terms-and-conditions",
                "https://maverik.com/xfleet-business-account-agreement/",
                "https://www.caseysfleetcard.com/content/dam/legal/terms-conditions/2023-tc/caseys/mc/"
                "NAPCASEMC202302NS.pdf",
                "https://wexdrive.com/tncs/exxonuniv.pdf"}
CARD_SURVIVORS = ("DSBP-P-000584", "DSBP-P-000580", "DSBP-P-000585", "DSBP-P-000582")


def iri(pid: str) -> URIRef:
    return URIRef(PROC + pid)


@pytest.fixture(scope="module")
def baseline():
    return d.load(d.BASELINE_CORE)


@pytest.fixture(scope="module")
def b28():
    return b44.PREV.build()


@pytest.fixture(scope="module")
def built():
    return b44.build()


@pytest.fixture(scope="module")
def table():
    return b44.changes()


@pytest.fixture(scope="module")
def fidelity():
    return b44.read_csv("fidelity.csv")


def copy(g: rdflib.Graph) -> rdflib.Graph:
    out = rdflib.Graph()
    for t in g:
        out.add(t)
    return out


# The merges ------------------------------------------------------------------------------------------------------------

def test_each_merged_process_leaves_and_its_survivor_stays(b28, built):
    g, gone_to = built[0], built[7]
    assert gone_to
    for gone, into in gone_to.items():
        assert (iri(gone), None, None) in b28[0]
        assert (iri(gone), None, None) not in g, gone
        assert (None, None, iri(gone)) not in g, gone
        assert (iri(into), SKOS.prefLabel, None) in g, into


def test_each_survivor_takes_the_merged_process_s_sources_inputs_and_labels(b28, built):
    before, g, gone_to = b28[0], built[0], built[7]
    for gone, into in gone_to.items():
        for p in (DCTERMS.source, DCTERMS.references):
            assert set(before.objects(iri(gone), p)) <= set(g.objects(iri(into), p)), (gone, p)
        # Inputs: all but those the text changes take away, which name the survivor's own merged parts.
        removed = {r["old"] for r in b44.read_csv("text-changes.csv")
                   if r["process"] == into and r["predicate"] == "keyInputFlow" and r["op"] == "remove"}
        kept = {o for o in before.objects(iri(gone), d.DSBP.keyInputFlow) if str(o) not in removed}
        assert kept <= set(g.objects(iri(into), d.DSBP.keyInputFlow)), gone
        names = set(before.objects(iri(gone), SKOS.prefLabel)) | set(before.objects(iri(gone), SKOS.altLabel))
        assert names <= set(g.objects(iri(into), SKOS.altLabel)), gone
        assert Literal(b44.REVISED_NOTE, lang="en") in set(g.objects(iri(into), SKOS.changeNote))


def test_the_map_excludes_each_merged_process_naming_its_survivor(b28, built):
    rows, gone_to = built[1], built[7]
    old_of = {r["new_iri"]: r["baseline_iri"] for r in b28[1] if r.get("new_iri")}
    by_old = {r["baseline_iri"]: r for r in rows}
    assert len([r for r in rows if f"merged by batch {b44.BATCH} into" in r["note"]]) == len(gone_to)
    for gone, into in gone_to.items():
        r = by_old[old_of[str(iri(gone))]]
        assert r["status"] == "excluded" and r["new_iri"] == ""
        assert f"merged by batch {b44.BATCH} into {into} (" in r["note"]
    for into in set(gone_to.values()):
        r = next(x for x in rows if x.get("new_iri") == str(iri(into)))
        assert r["status"] == "modified"
        assert f"widened by batch {b44.BATCH}, {b44.DECISION}, to take in " in r["note"]


def test_a_survivor_that_is_itself_merged_away_is_refused(table):
    rows = [dict(r) for r in table]
    first = next(r for r in rows if r["change"] == "merge")
    rows.append(dict(first, baseline_id=first["into"], into="DSBP-P-000426"))
    with pytest.raises(ValueError, match="itself merged away"):
        b44.merges(rows)


def test_a_process_merged_into_itself_is_refused(table):
    first = next(r for r in table if r["change"] == "merge")
    with pytest.raises(ValueError, match="merges into itself"):
        b44.merges([dict(first, into=first["baseline_id"])])


# The fidelity rule ------------------------------------------------------------------------------------------------------

def test_every_distinctive_item_is_in_its_survivor(built, fidelity):
    assert b44.fidelity_failures(built[0], fidelity, built[7]) == []


def test_every_merged_process_has_fidelity_rows(built, fidelity):
    assert {r["removed"] for r in fidelity} == set(built[7])
    for r in fidelity:
        assert r["survivor"] == built[7][r["removed"]]


def test_a_survivor_that_loses_a_listed_word_fails(built, fidelity):
    r = next(x for x in fidelity if x["field"] == "scopeNote")
    g = copy(built[0])
    s = iri(r["survivor"])
    note = g.value(s, SKOS.scopeNote)
    pattern = re.compile(r"\s+".join(map(re.escape, r["words"].split())), re.IGNORECASE)
    assert pattern.search(str(note))
    g.remove((s, SKOS.scopeNote, note))
    g.add((s, SKOS.scopeNote, Literal(pattern.sub("", str(note)), lang="en")))
    fails = b44.fidelity_failures(g, fidelity, built[7])
    assert any(r["words"] in f for f in fails)


def test_a_merged_process_with_no_rows_fails(built, fidelity):
    gone = fidelity[0]["removed"]
    fails = b44.fidelity_failures(built[0], [r for r in fidelity if r["removed"] != gone], built[7])
    assert fails == [f"fidelity: {gone} has no row"]


def test_every_survivor_definition_stays_downstream_specific(built):
    g = built[0]
    for pid in CARD_SURVIVORS:
        assert "fuel-card or fleet-card program" in str(g.value(iri(pid), SKOS.definition)), pid
    assert "petroleum product prices and volumes" in str(g.value(iri(MOVED), SKOS.definition))


# Relabels, the move and the addition -----------------------------------------------------------------------------------

def test_each_relabel_keeps_the_old_label(b28, built, table):
    for r in table:
        if r["change"] in ("relabel", "relabel-move"):
            s = iri(r["baseline_id"])
            assert built[0].value(s, SKOS.prefLabel) == Literal(r["new_label"], lang="en")
            assert b28[0].value(s, SKOS.prefLabel) in set(built[0].objects(s, d.DSBP.priorPreferredLabel))
            assert Literal(r["new_label"], lang="en") not in set(built[0].objects(s, SKOS.altLabel))


def test_the_measurement_framework_moves_under_marketing_insight(built):
    g = built[0]
    assert g.value(iri(MOVED), SKOS.broader) == iri("DSBP-P-000426")
    assert g.value(iri(MOVED), d.DSBP.taxonomyLevel).toPython() == 5


def test_the_new_process_sits_under_channel_and_partner_management(built):
    g, s = built[0], iri(NEW)
    assert g.value(s, SKOS.broader) == iri("DSBP-P-000550")
    assert g.value(s, d.DSBP.taxonomyLevel).toPython() == 5
    assert g.value(s, SKOS.notation) == Literal(NEW)
    assert "15 U.S.C. 2801(1)(B)(ii)" in str(g.value(s, SKOS.scopeNote))
    assert URIRef("https://www.law.cornell.edu/uscode/text/15/2801") in set(g.objects(s, DCTERMS.source))
    assert len(list(g.objects(s, SKOS.example))) == 5


def test_every_new_process_id_is_in_the_batch_range(b28, built):
    new = d.processes(built[0]) - d.processes(b28[0])
    assert {d.local_id(str(s)) for s in new} == {NEW}
    for s in new:
        assert int(d.local_id(str(s))[-6:]) in b44.ID_RANGE


def test_an_id_outside_the_range_is_refused(table):
    row = next(r for r in table if r["change"] == "add")
    with pytest.raises(ValueError, match="DSBP-P-000810 to 000819 only"):
        b44.additions([dict(row, baseline_id="DSBP-P-000820")])


def test_a_text_change_not_found_once_is_refused(b28):
    g = copy(b28[0])
    row = {"process": MOVED, "predicate": "scopeNote", "op": "replace", "old": "words that are nowhere", "new": "x",
           "kind": "literal"}
    with pytest.raises(ValueError, match="must be found once"):
        b44.apply_text(g, [row])


# Cross-references and evidence ------------------------------------------------------------------------------------------

def test_no_other_process_names_a_merged_process_by_its_label(b28, built):
    """Preferred and alternative labels both: a text that names a merged process by either must be its survivor's own
    "formerly" sentence."""
    before, g, gone_to = b28[0], built[0], built[7]
    labels = {str(o): gone for gone in gone_to
              for o in list(before.objects(iri(gone), SKOS.prefLabel)) + list(before.objects(iri(gone), SKOS.altLabel))}
    formerly = {gone: str(before.value(iri(gone), SKOS.prefLabel)) for gone in gone_to}
    for s in d.processes(g):
        for p in (SKOS.definition, SKOS.scopeNote):
            for o in g.objects(s, p):
                for label, gone in labels.items():
                    if label in str(o):
                        assert d.local_id(str(s)) == gone_to[gone], (s, label)
                        assert f"formerly {formerly[gone]}, {gone}" in str(o), (s, label)


def strip_codes(text: str) -> str:
    """An item's words without its bracketed references, case and spacing ignored."""
    return " ".join(re.sub(r"\s*\([^)]*\)", "", text).lower().split())


def test_every_scope_item_of_a_merged_process_is_accounted_for(b28, built, fidelity):
    """The fidelity table's completeness guard: each item of a merged process's in-scope and out-of-scope lists is in
    its survivor's definition or scope note, word for word without its bracketed codes, or the table has a row for it
    (its item reads "in scope: ..." or "out of scope: ...")."""
    before, g, gone_to = b28[0], built[0], built[7]
    listed = {(r["removed"], r["item"]) for r in fidelity}
    for gone, into in gone_to.items():
        held = strip_codes(" ".join(str(o) for p in (SKOS.definition, SKOS.scopeNote) for o in g.objects(iri(into), p)))
        note = str(before.value(iri(gone), SKOS.scopeNote))
        for line in note.split("\n")[1:]:
            kind, _, items = line.partition(": ")
            for item in items.split(" | "):
                assert strip_codes(item) in held or (gone, f"{kind.lower()}: {item}") in listed, (gone, kind, item)


def test_no_survivor_takes_its_own_merged_parts_as_inputs(b28, built):
    """A survivor's inputs name none of the processes merged into it, by their old codes, nor itself."""
    rows, gone_to = b28[1], built[7]
    code = {r["new_iri"]: d.local_id(r["baseline_iri"]) for r in rows if r.get("new_iri")}
    for into in set(gone_to.values()):
        mine = {code[str(iri(x))] for x in [into] + [k for k, v in gone_to.items() if v == into]}
        for o in built[0].objects(iri(into), d.DSBP.keyInputFlow):
            cited = set(re.findall(r"CM-[\d-]+\d", str(o)))
            assert not cited & mine, (into, str(o))
        inputs = [str(o).lower() for o in built[0].objects(iri(into), d.DSBP.keyInputFlow)]
        assert len(inputs) == len(set(inputs)), into


def test_the_card_survivors_cite_the_four_card_operators_terms(built):
    for pid in CARD_SURVIVORS:
        assert CARD_SOURCES <= {str(o) for o in built[0].objects(iri(pid), DCTERMS.source)}, pid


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


# The record: every figure computed from the data ------------------------------------------------------------------------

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
def counts(b28, built, table, fidelity):
    gone_to = built[7]
    text_rows = b44.read_csv("text-changes.csv")
    listed = set(gone_to.values()) | {r["baseline_id"] for r in table}
    return {"merged": len(gone_to), "survivors": len(set(gone_to.values())),
            "relabeled": sum(r["change"] in ("relabel", "relabel-move") for r in table),
            "added": sum(r["change"] == "add" for r in table),
            "before": len(d.processes(b28[0])), "after": len(d.processes(built[0])),
            "items": len(fidelity), "cross_refs": len({r["process"] for r in text_rows} - listed)}


def test_the_figures_hold_together(counts):
    c = counts
    assert c["after"] == c["before"] - c["merged"] + c["added"]
    assert c["added"] == 1


def test_the_readme_states_the_figures_and_the_fidelity_table(counts, fidelity):
    text, c = flat(HERE / "README.md"), counts
    assert figures(r"merges N processes into N survivors", text) == [c["merged"], c["survivors"]]
    assert figures(r"renames N processes", text) == [c["relabeled"]]
    assert figures(r"The core goes from N processes to N", text) == [c["before"], c["after"]]
    assert figures(r"The fidelity table lists N distinctive items", text) == [c["items"]]
    assert figures(r"updates N cross-references", text) == [c["cross_refs"]]
    assert figures(r"V5 stays at N", text) == [V5]
    lines = (HERE / "README.md").read_text(encoding="utf-8").splitlines()
    for r in fidelity:
        want = (f"| {r['removed']} {r['removed_label']} | {r['item']} | {r['survivor']} {r['field']}: "
                f"\"{r['words']}\" |")
        assert want in lines, want
    assert "DSBP-DEC-0119" in text and "DSBP-DEC-0040" in text


def test_the_decision_row_holds_the_figures(counts):
    text, c = row(b44.DECISION), counts
    decision = text.split(" | ")[2]
    assert decision.endswith(" Proposed (delegated under DSBP-DEC-0040), pending the independent review.") or \
        decision.endswith(" Decided (delegated under DSBP-DEC-0040).")
    assert figures(r"merges N processes into N survivors", decision) == [c["merged"], c["survivors"]]
    assert figures(r"The core goes from N processes to N", decision) == [c["before"], c["after"]]
    assert figures(r"N distinctive items", decision) == [c["items"]]
    assert "Merges and lifts; moves one by one" in text
    assert "its test takes the byte comparison over from B28's" in decision
    assert not re.search(r"\d held", text)


def test_build_status_records_the_batch(counts):
    status, c = flat(HERE.parents[1] / "BUILD-STATUS.md"), counts
    assert "B44 applied on top (DSBP-DEC-0119, " in status
    assert figures(r"B44 applied on top \(DSBP-DEC-0119, \w+\): the wholesale and marketing tidy-up merges N processes "
                   r"into N survivors", status) == [c["merged"], c["survivors"]]


def test_b28s_readme_says_this_batch_takes_the_release_files_over():
    b28_readme = flat(HERE.parent / "B28-code-list-notations" / "README.md")
    assert "(Note of 2026-12-02: batch B44's test takes the release files over, DSBP-DEC-0119.)" in b28_readme


# The applied batch: the release files are what build_candidate.py writes, byte for byte (DSBP-DEC-0050) ---------------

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
    """check.sh runs the batches' tests from batch_suite.py's list (DSBP-DEC-0103)."""
    out = subprocess.run([sys.executable, str(HERE.parent / "batch_suite.py"), "tests"], capture_output=True, check=True)
    assert ("ds_business_process/batches/B44-wholesale-marketing-tidy/test_b44_wholesale_marketing_tidy.py"
            in out.stdout.decode().split())
