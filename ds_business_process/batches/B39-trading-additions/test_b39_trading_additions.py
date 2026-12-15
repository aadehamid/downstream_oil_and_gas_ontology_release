"""Tests for batch B39, the trading additions and trims (C4), written before the release files were rebuilt (validation
first, DSBP-DEC-0011).

* Fidelity (the owner's rule of 2026-12-02 02:21 UTC): every distinctive item `fidelity.csv` lists for a removed
  process stands, in those words, in the named field of its survivor; every removed process has a migration-map row,
  excluded with no new IRI, whose note names its survivor; and no removed process is left in the core.
* A removed process's labels, sources, key inputs, cadences and editorial notes are on its survivor; the survivor carries
  the label, definition, scope note, purpose and output of `survivors.csv`, and its old label as its prior label.
* No process's definition, scope note, key inputs, output or purpose still cites a removed process, by code (dashed,
  dotted or in a short run) or by label; history is left as written.
* The two additions sit at level 5 under their parents with the reserved IDs, cite sources the core holds with access
  dates, and quote the 10-Ks as examples. The two relabels and the related links are as listed.
* The script refuses a merge whose fidelity words are missing, a removed process with children, an ID outside the
  reserved range, a source the core does not hold, and a text edit whose old text is not in its field once.
* Checks V2 to V4 and V6 to V8 pass (V8 where Java runs), V5 stays at 3; expected-changes.csv matches the lists; the README, the decision
  row and BUILD-STATUS state the figures, each computed from the data.
* The builder reproduces the seven files from the B39 snapshot byte for byte (DSBP-DEC-0050).
"""
from __future__ import annotations

import csv
import hashlib
import importlib.util
import json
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

_spec = importlib.util.spec_from_file_location("b39_build_candidate", HERE / "build_candidate.py")
b39 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(b39)

V5 = 3
IGNORE = frozenset({SKOS.notation})


# This batch built for release 1.0.0, so V5 applies that release's company-terms register; 1.0.1 added terms
# (DSBP-DEC-0427).
V5_REGISTER = "1.0.0"


def rows(name: str) -> list[dict]:
    with (HERE / name).open(newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


MERGES, SURVIVORS, ADDITIONS = rows("merges.csv"), rows("survivors.csv"), rows("additions.csv")
RELABELS, RELATED, FIDELITY = rows("relabels.csv"), rows("related.csv"), rows("fidelity.csv")
node = b39.node


@pytest.fixture(scope="module")
def baseline():
    return d.load(d.BASELINE_CORE)


@pytest.fixture(scope="module")
def before():
    return b39.before()


@pytest.fixture(scope="module")
def built():
    return b39.build()


@pytest.fixture(scope="module")
def code_of(before):
    return b39.codes(before[1])


@pytest.fixture(scope="module")
def current_reference_text(code_of):
    """Read the reviewed citations in the current notation, using the predecessor map."""
    survivors = {m["removed"]: m["survivor"] for m in MERGES}
    references = {code: f"DSBP-P-{survivors.get(ident, ident)}" for ident, code in code_of.items()}
    mentions = re.compile(r"\bCM-\d+(?:-\d+)*(?:/-\d+)*\b")

    def translate(match):
        first, *rest = match.group().split("/-")
        parent = first.rsplit("-", 1)[0]
        return ", ".join(references[code] for code in [first, *(f"{parent}-{part}" for part in rest)])

    return lambda text: mentions.sub(translate, text)


def copy(g: rdflib.Graph) -> rdflib.Graph:
    out = rdflib.Graph()
    for t in g:
        out.add(t)
    return out


# Fidelity -------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("f", FIDELITY, ids=lambda f: f"{f['removed']}-{f['words'][:30]}")
def test_each_distinctive_item_stands_in_its_survivor(built, f, current_reference_text):
    survivor = next(m["survivor"] for m in MERGES if m["removed"] == f["removed"])
    text = " ".join(str(o) for o in built[0].objects(node(survivor), b39.FIELDS[f["survivor_field"]]))
    assert current_reference_text(f["words"]).casefold() in text.casefold()


# Every content word (three letters or more) of a removed process's definition and scope note stands in its survivor's
# written fields, or is on the reviewed allow-list content-words.csv with the reason it is not a loss (round 1 review
# of B39, finding 12). The test proves each quoted phrase of a reason stands in the survivor; whether the reason follows
# is for the reviewer to read.
CONTENT_WORDS = rows("content-words.csv")
STOP = frozenset("""this that with from into which their they them these those when where what while also each other only
such than then there have been being were will would should could shall must does done more most some same over under
upon onto between before after about against within without through across along among both either neither every
process processes including includes include and the for are its not but any all per may can has own was one two via who how why yet nor off out use set""".split())
# The survivor's written fields only: alternative labels, examples and key inputs are carried from the removed process
# by the merge, so they would pass its own words (round 2 review of B39, S4).
SURVIVOR_TEXT = (SKOS.definition, SKOS.scopeNote, SKOS.prefLabel, d.DSBP.primaryPurpose, d.DSBP.primaryOutputFlow)


def content_words(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z][a-z-]*", text.casefold()) if len(w) >= 3 and w not in STOP}


def survivor_text(g: rdflib.Graph, ident: str) -> str:
    return " ".join(str(o) for p in SURVIVOR_TEXT for o in g.objects(node(ident), p))


def test_every_content_word_of_a_removed_process_stands_in_its_survivor_or_is_allowed(before, built):
    allowed = {(r["removed"], r["word"]) for r in CONTENT_WORDS}
    missing, unused = [], set(allowed)
    for m in MERGES:
        old = " ".join(str(o) for p in (SKOS.definition, SKOS.scopeNote) for o in before[0].objects(node(m["removed"]), p))
        for w in sorted(content_words(old) - content_words(survivor_text(built[0], m["survivor"]))):
            unused.discard((m["removed"], w))
            if (m["removed"], w) not in allowed:
                missing.append((m["removed"], w))
    assert missing == []
    assert unused == set(), "an allow-list row no longer names a missing word"


def test_each_allow_list_reason_quotes_its_survivor_truly(built, current_reference_text):
    survivor = {m["removed"]: m["survivor"] for m in MERGES}
    for r in CONTENT_WORDS:
        assert r["why"], r
        text = survivor_text(built[0], survivor[r["removed"]]).casefold()
        for q in re.findall(r'"([^"]+)"', r["why"]):
            for part in q.split(" ... "):
                assert current_reference_text(part).casefold() in text, (r["removed"], r["word"], part)


def test_every_removed_process_has_fidelity_rows_and_kinds():
    assert {f["removed"] for f in FIDELITY} == {m["removed"] for m in MERGES}
    for m in MERGES:
        assert len([f for f in FIDELITY if f["removed"] == m["removed"]]) >= 3, m["removed"]
    assert all(f["survivor_field"] in b39.FIELDS for f in FIDELITY)


def test_every_removed_process_maps_to_its_survivor(built, code_of):
    by_old = {d.local_id(r["baseline_iri"]): r for r in built[1]}
    label = {s["id"]: s["label"] for s in SURVIVORS}
    for m in MERGES:
        r = by_old[code_of[m["removed"]]]
        assert r["status"] == "excluded" and r["new_iri"] == ""
        assert f"merged into DSBP-P-{m['survivor']} ({label[m['survivor']]}) by batch B39 under DSBP-DEC-0114" in r["note"]
        assert (node(m["removed"]), None, None) not in built[0]
        assert (None, None, node(m["removed"])) not in built[0]


def test_each_survivor_row_is_modified_and_names_what_it_absorbs(built, code_of):
    by_old = {d.local_id(r["baseline_iri"]): r for r in built[1]}
    for s in SURVIVORS:
        r = by_old[code_of[s["id"]]]
        assert r["status"] == "modified"
        for m in (m for m in MERGES if m["survivor"] == s["id"]):
            assert f"DSBP-P-{m['removed']}" in r["note"]


def test_a_removed_process_hands_its_labels_sources_inputs_and_notes_to_its_survivor(before, built):
    g0, g = before[0], built[0]
    for m in MERGES:
        old, new = node(m["removed"]), node(m["survivor"])
        alts = set(g.objects(new, SKOS.altLabel))
        assert g0.value(old, SKOS.prefLabel) in alts
        assert set(g0.objects(old, SKOS.altLabel)) <= alts
        assert set(g0.objects(old, DCTERMS.source)) <= set(g.objects(new, DCTERMS.source))
        assert set(g0.objects(old, d.DSBP.cadence)) <= set(g.objects(new, d.DSBP.cadence))
        for p in b39.HISTORY:
            notes = [str(n) for n in g.objects(new, p)]
            for n in g0.objects(old, p):
                assert any(x.startswith(f"Merged from DSBP-P-{m['removed']} (") and x.endswith(str(n)) for x in notes)


def test_a_removed_process_hands_its_key_inputs_to_its_survivor_or_the_tidy_list_drops_them(before, built):
    """A key input is re-pointed (codes) on the way, so it is matched by the words before its bracket; input-tidy.csv
    drops an input that became the survivor's own output or repeats another of its inputs."""
    g0, g = before[0], built[0]
    tidied = {(r["id"], r["input"].split(" (")[0]) for r in rows("input-tidy.csv")}
    for m in MERGES:
        inputs = [str(x).split(" (")[0] for x in g.objects(node(m["survivor"]), d.DSBP.keyInputFlow)]
        for i in g0.objects(node(m["removed"]), d.DSBP.keyInputFlow):
            head = str(i).split(" (")[0]
            assert head in inputs or (m["survivor"], head) in tidied, (m["removed"], str(i))


def test_each_tidied_input_was_on_its_survivor_and_has_a_reason(before, built):
    survivors = {m["survivor"] for m in MERGES}
    for r in rows("input-tidy.csv"):
        assert r["id"] in survivors and r["why"], r
        assert Literal(r["input"], lang="en") not in set(built[0].objects(node(r["id"]), d.DSBP.keyInputFlow))


def test_each_survivor_carries_its_written_text_and_prior_label(before, built, current_reference_text):
    g0, g = before[0], built[0]
    for s in SURVIVORS:
        n = node(s["id"])
        assert [str(x) for x in g.objects(n, SKOS.prefLabel)] == [s["label"]]
        assert [str(x) for x in g.objects(n, SKOS.definition)] == [current_reference_text(s["definition"])]
        assert [str(x) for x in g.objects(n, SKOS.scopeNote)] == [current_reference_text(s["scope_note"])]
        assert [str(x) for x in g.objects(n, d.DSBP.primaryPurpose)] == [s["primary_purpose"]]
        assert [str(x) for x in g.objects(n, d.DSBP.primaryOutputFlow)] == [s["primary_output"]]
        assert g0.value(n, SKOS.prefLabel) in set(g.objects(n, d.DSBP.priorPreferredLabel))
        assert Literal(s["label"], lang="en") not in set(g.objects(n, SKOS.altLabel))
        assert Literal(b39.CHANGE_NOTE, lang="en") in set(g.objects(n, SKOS.changeNote))


def test_each_survivor_names_its_dimension(built):
    for s in SURVIVORS:
        assert "DSBP-DEC-0114" in s["scope_note"] or s["trim"] in ("T7", "T9", "T11"), s["id"]
        assert "In scope: " in s["scope_note"] and "Out of scope: " in s["scope_note"], s["id"]


# Nothing cites a removed process any more ---------------------------------------------------------------------------

def test_no_process_cites_a_removed_process_in_its_work_fields(before, built, code_of):
    g0, g = before[0], built[0]
    codes = [code_of[m["removed"]] for m in MERGES]
    labels = [str(g0.value(node(m["removed"]), SKOS.prefLabel)) for m in MERGES]
    retired = {f"DSBP-P-{m['removed']}" for m in MERGES}
    left = []
    for s in d.processes(g):
        for p in b39.TEXT_FIELDS:
            for o in g.objects(s, p):
                t = str(o)
                left.extend((d.local_id(str(s)), ident) for ident in retired.intersection(
                    re.findall(r"\bDSBP-P-\d{6}\b", t)))
                for c in codes:
                    if re.search(rf"(?<![-\d]){re.escape(c)}(?![-\d])", t) or \
                            re.search(rf"{re.escape(b39.dotted(c))}(?!\d|\.\d)", t):
                        left.append((d.local_id(str(s)), c))
                for m in b39.SHORTHAND.finditer(t):
                    parent = m.group(1).rsplit("-", 1)[0]
                    left += [(d.local_id(str(s)), m.group(0)) for x in m.group(2).split("/")[1:] if parent + x in codes]
                left += [(d.local_id(str(s)), lab) for lab in labels if lab in t]
    assert left == []


def test_a_relabeled_process_is_cited_by_its_new_label(before, built, code_of):
    g0, g = before[0], built[0]
    for r in [*RELABELS, *SURVIVORS]:
        old = str(g0.value(node(r["id"]), SKOS.prefLabel))
        if old == r["label"]:
            continue
        for s in d.processes(g):
            for p in b39.TEXT_FIELDS:
                for o in g.objects(s, p):
                    t = str(o)
                    assert f"{old} ({code_of[r['id']]}" not in t, (d.local_id(str(s)), old)
                    assert f"{b39.dotted(code_of[r['id']])} {old}" not in t.replace(f"{b39.dotted(code_of[r['id']])} {r['label']}", ""), (d.local_id(str(s)), old)
                    # the old label alone stands only as the start of the new label
                    assert old not in t.replace(r["label"], ""), (d.local_id(str(s)), old)


def test_the_short_runs_and_dotted_codes_are_re_pointed():
    to = {"CM-1-2-4-1-13": "CM-1-2-4-1-12", "CM-1-2-4-1-4": "CM-1-2-4-1-12", "CM-1-2-4-1-5": "CM-1-2-4-1-12",
          "CM-1-2-4-3-4": "CM-1-2-4-3-3"}
    assert b39.shorthand("(CM-1-2-4-1-12/-13/-4/-5)", to) == "(CM-1-2-4-1-12)"
    assert b39.shorthand("(CM-1-2-4-3-2/-3/-4/-5)", to) == "(CM-1-2-4-3-2/-3/-5)"
    assert b39.shorthand("(CM-1-2-5-1-3/-4)", to) == "(CM-1-2-5-1-3/-4)"
    assert b39.dotted("CM-1-2-4-1-12") == "CM 1.2.4.1.12"
    assert b39.collapse("Settle X (CM-1), Settle X (CM-1) and Settle X (CM-1)", "Settle X (CM-1)") == "Settle X (CM-1)"


def test_replay_collapses_merged_citations_and_preserves_both_claim_steps(built):
    graph = built[0]
    scope = str(graph.value(node("000256"), SKOS.scopeNote, any=False))
    phrase = "Manage Product Exchange Agreements and Utilization (DSBP-P-000392)"
    assert phrase in scope and f"{phrase} and {phrase}" not in scope
    claims = str(graph.value(node("000351"), SKOS.scopeNote, any=False))
    assert claims.count("(DSBP-P-000352, DSBP-P-000355)") == 2
    assert ", -5" not in claims


def test_active_fields_have_no_legacy_or_stranded_suffixes(built):
    import re

    graph = built[0]
    stranded = re.compile(r"DSBP-P-\d{6}(?:(?:/\d+)|(?: through |\.\.)-\d+|, via -\d)")
    legacy = re.compile(r"\bCM[- ]\d+(?:[-.]\d+)+")
    assert not [
        (str(subject), str(text))
        for subject in d.processes(graph)
        for predicate in b39.TEXT_FIELDS
        for text in graph.objects(subject, predicate)
        if stranded.search(str(text)) or legacy.search(str(text))
    ]
    assert Literal("The channel-communication strategies (DSBP-P-000479, DSBP-P-000480, DSBP-P-000481, "
                   "DSBP-P-000482, DSBP-P-000483, DSBP-P-000484)", lang="en") in set(
        graph.objects(node("000485"), d.DSBP.keyInputFlow)
    )
    assert Literal("brand direction and standards (DSBP-P-000433, via DSBP-P-000537)", lang="en") in set(
        graph.objects(node("000531"), d.DSBP.keyInputFlow)
    )
    strategy = str(graph.value(node("000426"), SKOS.scopeNote, any=False))
    assert "DSBP-P-000432, DSBP-P-000455" in strategy


@pytest.mark.parametrize("text, expected", [
    ("DSBP-P-000384/3", "DSBP-P-000392, DSBP-P-000385"),
    ("DSBP-P-000298 through -6", "DSBP-P-000297, DSBP-P-000302"),
    ("CM-1-2-3-1-2..-6", "DSBP-P-000297, DSBP-P-000302"),
])
def test_a_compact_reference_uses_the_retired_heads_predecessor_stem(before, text, expected):
    graph = copy(before[0])
    subject = node("000485")
    graph.add((subject, d.DSBP.keyInputFlow, Literal(f"Inputs ({text})", lang="en")))
    b39.apply(graph, before[1])
    assert (subject, d.DSBP.keyInputFlow, Literal(f"Inputs ({expected})", lang="en")) in graph


def test_history_is_left_as_written(before, built):
    g0, g = before[0], built[0]
    for s in d.processes(g):
        for p in (*b39.HISTORY, SKOS.changeNote):
            assert set(g0.objects(s, p)) <= set(g.objects(s, p)), (s, p)


# Additions, relabels and links -----------------------------------------------------------------------------------

@pytest.mark.parametrize("a", ADDITIONS, ids=lambda a: a["key"])
def test_each_addition_sits_under_its_parent_with_its_sources_and_quotes(built, a):
    g, n = built[0], node(a["id"])
    assert int(a["id"]) in b39.RESERVED
    assert g.value(n, SKOS.broader) == node(a["parent"])
    assert d.level(g, n) == d.level(g, node(a["parent"])) + 1 == 5
    assert str(g.value(n, SKOS.prefLabel)) == a["label"]
    assert str(g.value(n, SKOS.notation)) == f"DSBP-P-{a['id']}"
    srcs = set(g.objects(n, DCTERMS.source))
    assert {URIRef(x) for x in a["sources"].split("|")} == srcs
    assert all(g.value(x, d.DSBP.accessDate) is not None for x in srcs)
    examples = [str(x) for x in g.objects(n, SKOS.example)]
    assert sorted(examples) == sorted(a["examples"].split(" || "))
    assert all(re.search(r"'s FY2025 Form 10-K \([^)]+\) says: \"", x) for x in examples)
    companies = {x.split("'s FY2025")[0] for x in examples}
    assert len(companies) >= 3
    notes = set(g.objects(n, SKOS.changeNote))
    assert Literal(b39.ADDED_NOTE, lang="en") in notes
    assert Literal(b39.CHANGE_NOTE, lang="en") not in notes


def test_the_relabels_keep_their_definitions(before, built):
    g0, g = before[0], built[0]
    for r in RELABELS:
        n = node(r["id"])
        assert [str(x) for x in g.objects(n, SKOS.prefLabel)] == [r["label"]]
        assert set(g0.objects(n, SKOS.definition)) == set(g.objects(n, SKOS.definition))
        assert g0.value(n, SKOS.prefLabel) in set(g.objects(n, d.DSBP.priorPreferredLabel))


def test_the_related_links_run_both_ways(before, built):
    retired = {node(m["removed"]) for m in MERGES}
    prior = {(s, o) for s, o in before[0].subject_objects(SKOS.related) if s not in retired and o not in retired}
    forward = {(node(r["a"]), node(r["b"])) for r in RELATED}
    assert set(built[0].subject_objects(SKOS.related)) == prior | forward | {(b, a) for a, b in forward}


def test_the_new_source_is_cited_where_quoted(built):
    g = built[0]
    src = URIRef(rows("source-records.csv")[0]["url"])
    assert g.value(src, d.DSBP.accessDate) is not None
    assert {str(s)[-6:] for s in g.subjects(DCTERMS.source, src)} == {q["process"] for q in rows("quotes.csv")}


# Refusals -----------------------------------------------------------------------------------------------------------

def test_a_merge_whose_fidelity_words_are_missing_is_refused(built, code_of):
    redirects = {entry["removed"]: entry["survivor"] for entry in MERGES}
    target_ids = {code: f"DSBP-P-{redirects.get(ident, ident)}" for ident, code in code_of.items()}
    graph = built[0]
    b39.check_fidelity(graph, MERGES, FIDELITY, target_ids)
    original = next(entry for entry in FIDELITY if "(CM-" in entry["words"])
    mutated = {**original, "words": "a phrase no survivor holds"}
    with pytest.raises(ValueError, match=f"{original['removed']}:.*is not in"):
        b39.check_fidelity(graph, MERGES, [mutated if entry is original else entry for entry in FIDELITY], target_ids)


def test_apply_rejects_corrupted_reference_after_fidelity_normalization(before, monkeypatch):
    from re import search

    original = next(row for row in FIDELITY if "(CM-" in row["words"])
    code = search(r"CM-\d+(?:-\d+)*", original["words"])[0]
    survivor = next(row["survivor"] for row in MERGES if row["removed"] == original["removed"])
    field = b39.FIELDS[original["survivor_field"]]
    update = b39.PREVIOUS.update_current_references

    def damage_active_field(graph, rows, predicates):
        changed = update(graph, rows, predicates)
        target = b39.PREVIOUS.current_reference_targets(rows)[code]
        subject = node(survivor)
        old = next(value for value in graph.objects(subject, field) if target in str(value))
        graph.remove((subject, field, old))
        graph.add((subject, field, Literal(str(old).replace(target, "DSBP-P-999999"), lang=old.language)))
        return changed

    monkeypatch.setattr(b39.PREVIOUS, "update_current_references", damage_active_field)
    with pytest.raises(ValueError, match=rf"{original['removed']}:.*is not in"):
        b39.apply(copy(before[0]), before[1])


def test_a_removed_process_without_fidelity_rows_is_refused(built):
    with pytest.raises(ValueError, match="no fidelity rows"):
        b39.check_fidelity(built[0], MERGES, [f for f in FIDELITY if f["removed"] != MERGES[0]["removed"]])


def test_a_removed_process_with_children_is_refused(before):
    g = copy(before[0])
    labels = {d.local_id(str(s))[len("DSBP-P-"):]: str(g.value(s, SKOS.prefLabel)) for s in d.processes(g)}
    with pytest.raises(ValueError, match="children"):
        b39.merge(g, [{"removed": "000306", "survivor": "000310", "trim": "T1"}],
                  [dict(SURVIVORS[0])], labels)


def test_an_id_outside_the_reserved_range_is_refused(before):
    with pytest.raises(ValueError, match="reserved range"):
        b39.add(copy(before[0]), [dict(ADDITIONS[0], id="000770")])


def test_a_source_the_core_does_not_hold_is_refused(before):
    with pytest.raises(ValueError, match="not a source record"):
        b39.add(copy(before[0]), [dict(ADDITIONS[0], sources="https://example.org/no-such-source")])


def test_a_text_edit_whose_old_text_is_missing_is_refused(before):
    e = dict(rows("text-edits.csv")[0], old="words the field does not hold")
    with pytest.raises(ValueError, match="exactly once"):
        b39.edit(copy(before[0]), [e])


def test_a_tidy_row_for_a_process_that_is_not_a_survivor_is_refused(before):
    with pytest.raises(ValueError, match="not a survivor"):
        b39.tidy(copy(before[0]), [{"id": "000289", "input": "x", "why": "y"}], {"000310"})


def test_a_tidy_row_whose_input_is_missing_is_refused(before):
    with pytest.raises(ValueError, match="no key input"):
        b39.tidy(copy(before[0]), [{"id": "000310", "input": "an input it does not hold", "why": "y"}], {"000310"})


# The checks ---------------------------------------------------------------------------------------------------------

def test_the_built_core_passes_the_release_checks(baseline, built):
    g, rows_, approved, term_rows, source_rows, fact_rows, removals, _ = built
    assert d.nothing_lost(baseline, rows_, g) == []
    assert d.terms_moved(baseline, term_rows, g) == []
    assert d.sources_moved(baseline, source_rows, g) == []
    assert d.facts_dispositioned(baseline, fact_rows, g, rows_) == []
    assert d.only_approved_changed(baseline, g, rows_, approved, IGNORE) == []
    assert d.structure(g) == []
    assert d.evidence(baseline, g, rows_) == []
    assert d.relationships_kept(baseline, g, rows_, set(removals)) == []
    assert len(d.company_neutral(g, register=V5_REGISTER)) == V5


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


def test_expected_changes_match_the_lists():
    exp = rows("expected-changes.csv")
    assert [r["change"] for r in exp].count("merge") == len(MERGES)
    assert [r["change"] for r in exp].count("modify") == len(SURVIVORS)
    assert [r["change"] for r in exp].count("rename") == len(RELABELS)
    assert [r["change"] for r in exp].count("add") == len(ADDITIONS)
    assert all(r["decision"].startswith("DSBP-DEC-0114") for r in exp)
    adds = {r["key"]: r for r in exp if r["change"] == "add"}
    for a in ADDITIONS:
        assert adds[a["key"]]["new_label"] == a["label"] and adds[a["key"]]["draft_definition"] == a["definition"]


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
def counts(before, built):
    return {"removed": len(MERGES), "survivors": len(SURVIVORS), "added": len(ADDITIONS), "relabels": len(RELABELS),
            "related": len(RELATED), "fidelity": len(FIDELITY), "repointed": len(built[7]),
            "before": len(d.processes(before[0])), "after": len(d.processes(built[0])),
            "trims": len({m["trim"] for m in MERGES})}


def test_the_figures_hold_together(counts):
    c = counts
    assert c["after"] == c["before"] - c["removed"] + c["added"]
    assert c["trims"] == 8


def test_the_readme_states_the_figures(counts):
    text, c = flat(HERE / "README.md"), counts
    assert figures(r"merges N processes into N survivors", text) == [c["removed"], c["survivors"]]
    assert figures(r"adds N processes", text) == [c["added"]]
    assert figures(r"relabels N processes", text) == [c["relabels"]]
    assert figures(r"links N pairs", text) == [c["related"]]
    assert figures(r"The fidelity table has N rows", text) == [c["fidelity"]]
    assert figures(r"updates active references in N processes", text) == [c["repointed"]]
    assert figures(r"from N processes to N", text) == [c["before"], c["after"]]
    assert figures(r"V5 stays at N", text) == [V5]
    assert figures(r"N sentences are edited by hand", text) == [len(rows("text-edits.csv"))]
    for m in MERGES:
        assert f"DSBP-P-{m['removed']}" in text


def test_the_decision_row_states_the_figures(counts):
    text, c = row(b39.DECISION), counts
    decision = text.split(" | ")[2]
    assert decision.endswith(" Proposed (delegated under DSBP-DEC-0040), pending the independent review.") or \
        decision.endswith(" Decided (delegated under DSBP-DEC-0040).")
    assert figures(r"merges N processes into N survivors", decision) == [c["removed"], c["survivors"]]
    assert figures(r"adds N processes", decision) == [c["added"]]
    historical = figures(r"from N processes to N", decision)
    assert historical == [556, 537]
    assert historical[1] == historical[0] - c["removed"] + c["added"]
    assert "DSBP-DEC-0104" in decision
    assert "02:19 UTC" in text and "02:20 UTC" in text and "02:21 UTC" in text
    assert not re.search(r"\d held", text)


def test_build_status_records_the_batch(counts):
    status, c = flat(HERE.parents[1] / "BUILD-STATUS.md"), counts
    assert "B39 applied on top (DSBP-DEC-0114, " in status
    assert figures(r"batch B39 merges N processes into N survivors and adds N", status) == [
        c["removed"], c["survivors"], c["added"]]


@pytest.fixture(scope="module")
def transport_followup():
    spec = importlib.util.spec_from_file_location("b39_transport_followup", HERE / "build_transport_followup.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_transport_followup_preserves_only_live_placements_and_all_modes(before, built, transport_followup):
    from pyshacl import validate

    original_builder = transport_followup.load("b46_transport_before_b39", HERE.parent / "B46-transport-lanes/build_candidate.py")
    original = original_builder.build_module(before[0])
    outputs = transport_followup.build()
    graph = rdflib.Graph().parse(data=outputs["transport-mode.ttl"], format="turtle")
    removed = {
        ("000297", "pipeline"), ("000298", "truck"), ("000299", "rail"), ("000300", "marine"),
        ("000310", "pipeline"), ("000311", "rail"), ("000320", "truck"), ("000321", "marine"),
    }
    marine = d.DSBP["transport-mode/marine"]
    old_note = original.value(marine, SKOS.scopeNote, any=False)
    new_note = graph.value(marine, SKOS.scopeNote, any=False)
    assert "processes for vessel and barge actualization" in str(old_note)
    assert "processes for vessel and barge actualization" not in str(new_note)
    assert "reports refinery receipts of crude oil by tanker and by barge" in str(new_note)
    placements = {(node(process), d.DSBP.transportMode, d.DSBP[f"transport-mode/{mode}"]) for process, mode in removed}
    assert set(original) - set(graph) == placements | {(marine, SKOS.scopeNote, old_note)}
    assert set(graph) - set(original) == {(marine, SKOS.scopeNote, new_note)}
    for mode in ("rail", "truck"):
        assert not list(graph.subjects(d.DSBP.transportMode, d.DSBP[f"transport-mode/{mode}"]))
    assert set(graph.subjects(RDF.type, SKOS.Concept)) == {
        d.DSBP[f"transport-mode/{mode}"] for mode in ("pipeline", "marine", "rail", "truck", "terminal-transfer")
    }
    assert set(graph.subjects(d.DSBP.transportMode)) <= d.processes(built[0])
    assert {name: hashlib.sha256(text.encode('utf-8')).hexdigest() for name, text in outputs.items()} == {
        "manifest.json": "3e3e04ae4b07ebd7acbe71171ca0acc51eb577eab3c94968b1d2fd8841c92ac5",
        "transport-mode-shapes.ttl": "be4e12a352531dc6d1af9704dc0c8b5cd4a8c0fe30591b5ffb240b0be3639147",
        "transport-mode.ttl": "7922be1a0d083e6dccd3605a9cd4e355b8c310f5ecd06e8b150de313b00e3b74",
    }
    manifest = json.loads(outputs["manifest.json"])
    assert manifest["decisions"] == ["DSBP-DEC-0126", "DSBP-DEC-0134", "DSBP-DEC-0152"]
    assert manifest["triples"] == len(graph)
    assert manifest["files"] == {
        name: hashlib.sha256(content.encode("utf-8")).hexdigest()
        for name, content in outputs.items() if name.endswith(".ttl")
    }
    assert d.company_neutral(graph, register=V5_REGISTER) == []
    assert d.evidence(rdflib.Graph(), graph, [], records=graph + built[0]) == []
    shapes = rdflib.Graph().parse(data=outputs["transport-mode-shapes.ttl"], format="turtle")
    conforms, _, report = validate(graph + built[0], shacl_graph=shapes, advanced=True)
    assert conforms, report


@pytest.mark.parametrize("problem, message", [
    ("duplicate", "must occur once"),
    ("unknown placement", "must occur once"),
    ("dangling", "Retired processes still have Transport Mode placements"),
    ("000297", "Multi-mode survivors still have Transport Mode placements"),
    ("000310", "Multi-mode survivors still have Transport Mode placements"),
])
def test_transport_followup_rejects_invalid_placement_dispositions(transport_followup, problem, message):
    placements = rows("transport-placements.csv")
    if problem == "duplicate":
        placements.append(dict(placements[0]))
    elif problem == "unknown placement":
        placements[0]["process"] = "DSBP-P-999999"
    else:
        omitted = "000298" if problem == "dangling" else problem
        placements = [placement for placement in placements if placement["process"] != f"DSBP-P-{omitted}"]
    with pytest.raises(ValueError, match=message):
        transport_followup.build(placements)


def test_transport_followup_refuses_an_unrecognized_marine_note(transport_followup, monkeypatch):
    load = transport_followup.load

    def with_changed_note(name, path):
        module = load(name, path)
        if name == "transport_predecessor":
            build_module = module.build_module

            def build_changed_module(core):
                graph = build_module(core)
                graph.set((d.DSBP["transport-mode/marine"], SKOS.scopeNote, Literal("Changed note", lang="en")))
                return graph

            monkeypatch.setattr(module, "build_module", build_changed_module)
        return module

    monkeypatch.setattr(transport_followup, "load", with_changed_note)
    with pytest.raises(ValueError, match="historical Marine scope note changed"):
        transport_followup.build()


# Historical build outputs (DSBP-DEC-0050) ------------------------------------------------------------------------

RELEASE = HERE.parents[1]
CORE_FILES = {"--out": RELEASE / "ontology" / "core" / "core.ttl",
                 "--map-out": RELEASE / "migration" / "core-process-map.csv",
                 "--approved-out": RELEASE / "migration" / "core-approved.txt",
                 "--term-map-out": RELEASE / "migration" / "core-term-map.csv",
                 "--source-map-out": RELEASE / "migration" / "core-source-map.csv",
                 "--fact-map-out": RELEASE / "migration" / "core-fact-map.csv",
                 "--removals-out": RELEASE / "migration" / "core-removals.txt"}


@pytest.fixture(scope="module")
def fresh_build(tmp_path_factory):
    out = tmp_path_factory.mktemp("fresh")
    paths = {flag: out / path.name for flag, path in CORE_FILES.items()}
    subprocess.run([sys.executable, str(HERE / "build_candidate.py"),
                    *[x for flag, path in paths.items() for x in (flag, str(path))]], check=True, cwd=HERE)
    return paths


# These hashes pin the corrected B39 build before B42.
def test_the_historical_core_snapshot_is_reproduced(fresh_build):
    expected = {
        "core-approved.txt": "44d2104d1c956c68eec7d31f551f6fc68a2136bf4f6846c4982d010337db2d14",
        "core-fact-map.csv": "525a413be1ee59c1e69c0c6bf5c23ae66ea9eaa6afed090686764ba4d781dbc3",
        "core-process-map.csv": "7c250340493a8568270bdad50ae23b2801420ea26d1a8ed719d9cc1899f88b70",
        "core-removals.txt": "05f7df059e6bee94fd0c9e381dfb60f4ea917d075a216b60bb770c8aa70311f4",
        "core-source-map.csv": "9419f2b14258f38b1115eba52676b2c675487e73b4137f62b848d1506a598fe1",
        "core-term-map.csv": "2348870649aea4c4208097ba757bc750d3729e5b7007d3daee6592a4a9aa2a91",
        "core.ttl": "dd6c276066edef43532d623c9a9a4a982d290698d45b5ea5ba984868e86caa96",
    }
    assert {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in fresh_build.values()} == expected


@pytest.mark.parametrize("flag", ["--map-out", "--term-map-out", "--source-map-out", "--fact-map-out"])
def test_the_release_maps_have_their_columns_and_unix_line_ends(flag):
    data = CORE_FILES[flag].read_bytes()
    assert data.splitlines()[0] == b"baseline_iri,new_iri,status,note"
    assert b"\r" not in data


def test_the_release_approved_list_is_the_batch_list(built):
    assert d.read_approved(CORE_FILES["--approved-out"]) >= built[2]


def test_the_release_removals_are_the_batch_list(built):
    assert d.read_removals(CORE_FILES["--removals-out"]) == set(built[6])


def test_the_release_maps_pass_v2(baseline):
    core = d.load(CORE_FILES["--out"])
    rows_ = d.read_map(CORE_FILES["--map-out"])
    assert d.nothing_lost(baseline, rows_, core) == []
    assert d.terms_moved(baseline, d.read_map(CORE_FILES["--term-map-out"]), core) == []
    assert d.sources_moved(baseline, d.read_map(CORE_FILES["--source-map-out"]), core) == []
    assert d.facts_dispositioned(baseline, d.read_map(CORE_FILES["--fact-map-out"]), core, rows_) == []


def test_the_release_core_holds_no_excluded_or_re_pointed_source_under_the_new_namespace():
    """Taken over from B28's test (DSBP-DEC-0092)."""
    core = d.load(CORE_FILES["--out"])
    rows_ = [r for r in d.read_map(CORE_FILES["--source-map-out"]) if r["status"] != "retained"]
    assert rows_
    held = {str(x) for t in core for x in t if isinstance(x, URIRef)}
    assert not {d.moved_source_iri(r["baseline_iri"]) for r in rows_} & held


def test_the_core_is_still_written_with_the_dsbp_prefix():
    text = CORE_FILES["--out"].read_text(encoding="utf-8")
    assert f"@prefix dsbp: <{d.DSBP}> ." in text.splitlines()
    assert not re.search(r"^@prefix ns\d+:", text, re.MULTILINE)


def test_no_term_b26_dropped_is_named_in_the_release_core():
    """Taken over from B28's test (DSBP-DEC-0097)."""
    text = CORE_FILES["--out"].read_text(encoding="utf-8")
    assert not re.search(r"\b(ScopedSequence|evidenceRow|sourceRow|ScopeUnits)\b", text)


def test_check_sh_runs_this_test():
    """check.sh runs the batches' tests from batch_suite.py's list (DSBP-DEC-0103)."""
    text = (HERE.parents[2] / "scripts" / "check.sh").read_text(encoding="utf-8")
    assert "ds_business_process/batches/batch_suite.py tests" in text
    out = subprocess.run([sys.executable, str(HERE.parent / "batch_suite.py"), "tests"], capture_output=True, check=True)
    assert "ds_business_process/batches/B39-trading-additions/test_b39_trading_additions.py" in out.stdout.decode().split()
