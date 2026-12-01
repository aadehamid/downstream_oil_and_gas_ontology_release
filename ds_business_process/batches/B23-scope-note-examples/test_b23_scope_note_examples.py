"""Tests for batch B23, the company passages in seven scope notes leave them, 3 kept as quoted examples, written before
the release files were rebuilt (validation first, DSBP-DEC-0011).

* `texts.csv` has one row for each of the 7 scope notes V5 fails on, and is refused when a row breaks a rule, with a
  tamper test for each rule.
* Each scope note is B22's with exactly its row's passage replaced, compared as a whole literal (value, language tag and
  datatype), and each new passage is the old one with words removed, beyond the two pinned additions. Each of the 3
  examples is pinned in full, with the scope note's language tag, and its quote is in its source row word for word.
  The 4 dropped passages are `removed-passages.csv`'s rows.
* The core is B22's less the 7 old scope notes, plus the 7 new ones, 3 examples and 7 change notes, and nothing else.
  The process map, term map, source map, fact map and removals list are B22's; the approved list is B22's plus the 7
  processes.
* Check V5 falls from 13 to 4, losing exactly the 9 scope-note failures; checks V2 (with the term, source and fact maps)
  to V4 and V6 to V8 pass (V1 is left to its pinned test), and the taxonomy gate (DSBP-DEC-0045) holds with B22's known
  failures.
* The README, the decision row, BUILD-STATUS and the earlier batches' dated notes state the rule and the figures.
* The release files and `removed-passages.csv` are what build_candidate.py writes, byte for byte (DSBP-DEC-0050). This
  batch's test takes that comparison over from B22's.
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

_spec = importlib.util.spec_from_file_location("b23_build_candidate", HERE / "build_candidate.py")
b23 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(b23)

IGNORE = frozenset({SKOS.notation})
V5_BEFORE, V5_AFTER = 13, 4
NOTES, FAILURES = 7, 9  # the scope notes and their V5 failures
QUOTED, DROPPED = 3, 4  # passages kept as quoted examples, and passages dropped
OLD_HEADER = 3  # the ontology's own IRI and its 2 version IRIs
PROCESSES = {"DSBP-P-000114", "DSBP-P-000347", "DSBP-P-000359", "DSBP-P-000360", "DSBP-P-000365", "DSBP-P-000473",
             "DSBP-P-000657"}
CITATION = b23.CITATION
EXAMPLES = {
    "DSBP-P-000114": "MPLX LP's FY2025 Form 10-K (Note 2, Summary of Principal Accounting Policies, Imbalances) says: "
                     '"Within our pipelines and storage assets, we experience volume gains and losses due to pressure '
                     'and temperature changes, evaporation and variances in meter readings and other measurement '
                     'methods. Until settled, positive imbalances are recorded as other current assets and negative '
                     'imbalances are recorded as accounts payable. Positive and negative imbalances are settled in '
                     'cash, settled by physical delivery of volumes from a different source, or tracked and settled '
                     'in the future."',
    "DSBP-P-000347": "MPC's FY2025 Form 10-K (Item 1, Renewable Diesel) says: \"The produced renewable diesel "
                     'generates federal RINs, 45Z tax credits and LCFS credits when sold in California or similar '
                     'markets".',
    "DSBP-P-000360": "MPC's FY2025 Form 10-K (Item 1) says: \"The transportation links that connect our refineries "
                     'allow the movement of intermediate products between refineries to optimize operations, produce '
                     'higher margin products and efficiently utilize our processing capacity."',
}
SOURCES = {"DSBP-P-000114": "loss-gain-and-feedstock-evidence.md LG-01",
           "DSBP-P-000347": "loss-gain-and-feedstock-evidence.md FT-03",
           "DSBP-P-000360": "loss-gain-and-feedstock-evidence.md LG-02"}
ADDED = {"DSBP-P-000365": "evidence",
         "DSBP-P-000657": "a per-barrel fee a refining segment pays its logistics affiliate"}


def none_count(g: rdflib.Graph) -> int:
    return sum(1 for s in d.processes(g) if not any(g.objects(s, DCTERMS.source)))


@pytest.fixture(scope="module")
def baseline():
    return d.load(d.BASELINE_CORE)


@pytest.fixture(scope="module")
def b22():
    return b23.B22.build()


@pytest.fixture(scope="module")
def built():
    return b23.build()


@pytest.fixture(scope="module")
def texts():
    return b23.read_texts()


# The list -----------------------------------------------------------------------------------------------------------

def test_one_row_for_each_scope_note_v5_fails_on(b22, texts):
    assert {d.local_id(r["subject"]) for r in texts} == PROCESSES and len(texts) == NOTES
    fails = [f for f in d.company_neutral(b22[0]) if "skos:scopeNote" in f]
    assert len(fails) == FAILURES
    assert {f.split()[1] for f in fails} == PROCESSES


def write(tmp_path, rows: list[dict]) -> Path:
    path = tmp_path / "texts.csv"
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=b23.COLUMNS, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    return path


def row_of(rows: list[dict], ident: str) -> dict:
    return next(r for r in rows if d.local_id(r["subject"]) == ident)


@pytest.mark.parametrize("ident, change, message", [
    ("DSBP-P-000114", lambda r: r.update(subject="https://w3id.org/ds-bp/ontology/cadence"), "neutral IRI"),
    ("DSBP-P-000114", lambda r: r.update(old="no company here"), "names no company term"),
    ("DSBP-P-000114", lambda r: r.update(old=r["old"].replace("(MPLX FY2025 Form 10-K, Note 2, Imbalances)", "MPLX")),
     "cites no filing"),
    ("DSBP-P-000114", lambda r: r.update(new=r["new"] + " MPC"), "keeps"),
    ("DSBP-P-000114", lambda r: r.update(reason=""), "needs"),
    ("DSBP-P-000114", lambda r: r.update(new=r["old"]), "needs"),
    # a word added to a new passage, or a pinned addition changed
    ("DSBP-P-000347",
     lambda r: r.update(new=r["new"].replace("The note", "Every refiner audits them yearly. The note")), "adds words"),
    ("DSBP-P-000359", lambda r: r.update(new=r["new"].replace("run", "usually run")), "adds words"),
    ("DSBP-P-000365", lambda r: r.update(new=r["new"].replace("evidence", "documentary evidence")), "adds words"),
    ("DSBP-P-000657", lambda r: r.update(new=r["new"].replace("a per-barrel fee", "the per-barrel fee")),
     "must add"),
    # an example that is not its source's words, attributed as the passage cited
    ("DSBP-P-000114", lambda r: r.update(quote_source=""), "must quote"),
    ("DSBP-P-000347", lambda r: r.update(example=r["example"].replace("federal RINs", "RINs")), "word for word"),
    ("DSBP-P-000360", lambda r: r.update(example=r["example"].replace("(Item 1)", "(Item 7)")), "attribution"),
    ("DSBP-P-000114", lambda r: r.update(example=r["example"].replace("MPLX LP's", "MPC's")), "attribution"),
    ("DSBP-P-000360", lambda r: r.update(example=r["example"].replace(" says: ", " ")), "must quote"),
    ("DSBP-P-000360", lambda r: r.update(example=r["example"] + " It runs them daily."), "must quote"),
    ("DSBP-P-000360", lambda r: r.update(quote_source="loss-gain-and-feedstock-evidence.md FT-01"), "word for word"),
    ("DSBP-P-000360", lambda r: r.update(quote_source="../mpc/x.md LG-02"), "no such file"),
    ("DSBP-P-000657", lambda r: r.update(example="MPC's FY2025 Form 10-K (Item 7) says: \"$3.69 per barrel\"",
                                         quote_source="pricing-domain-evidence.md E9"), "word for word"),
])
def test_a_broken_row_is_refused(texts, tmp_path, ident, change, message):
    rows = [dict(r) for r in texts]
    change(row_of(rows, ident))
    with pytest.raises(ValueError, match=message):
        b23.read_texts(write(tmp_path, rows))


def test_the_added_words_are_pinned():
    assert b23.ADDED == ADDED


def test_a_repeated_subject_is_refused(texts, tmp_path):
    with pytest.raises(ValueError, match="one row for each process"):
        b23.read_texts(write(tmp_path, [dict(r) for r in texts] + [dict(texts[0])]))


def test_an_example_naming_a_company_system_is_refused(texts, tmp_path, monkeypatch):
    system = next(t for t, _, kind in d.read_terms() if kind == "system")
    rows = [dict(r) for r in texts]
    r = row_of(rows, "DSBP-P-000360")
    r["example"] = r["example"].replace("our refineries", f"our refineries and {system}")
    real = b23.quote_row
    monkeypatch.setattr(b23, "quote_row", lambda source: r["example"] if source == r["quote_source"] else real(source))
    with pytest.raises(ValueError, match="company-built system"):
        b23.read_texts(write(tmp_path, rows))


def test_a_dropped_date_is_refused(texts, tmp_path):
    rows = [dict(r) for r in texts]
    rows[0]["old"] += " (the decision of 2026-10-19)"
    with pytest.raises(ValueError, match="drops a date"):
        b23.read_texts(write(tmp_path, rows))


def test_a_row_that_does_not_match_b22s_core_is_refused(b22, texts):
    g = copy(b22[0])
    rows = [dict(r) for r in texts]
    rows[0]["old"] = rows[0]["old"].replace("Gains", "Gain")
    with pytest.raises(ValueError, match="exactly once"):
        b23.apply(g, rows)


def copy(g: rdflib.Graph) -> rdflib.Graph:
    out = rdflib.Graph()
    for t in g:
        out.add(t)
    return out


# The texts ----------------------------------------------------------------------------------------------------------

def test_each_scope_note_is_b22s_with_the_passage_replaced(b22, built, texts):
    before, after = b22[0], built[0]
    for r in texts:
        s = URIRef(r["subject"])
        old = [o for o in before.objects(s, SKOS.scopeNote) if r["old"] in str(o)]
        assert len(old) == 1
        want = Literal(str(old[0]).replace(r["old"], r["new"]), lang=old[0].language, datatype=old[0].datatype)
        others = set(before.objects(s, SKOS.scopeNote)) - {old[0]}
        assert set(after.objects(s, SKOS.scopeNote)) == others | {want}
        assert want.language == "en" and want.datatype is None


def test_each_example_is_pinned_and_quotes_its_source(built, texts):
    g = built[0]
    for r in texts:
        ident = d.local_id(r["subject"])
        got = list(g.objects(URIRef(r["subject"]), SKOS.example))
        if ident in EXAMPLES:
            assert got == [Literal(EXAMPLES[ident], lang="en")] and r["quote_source"] == SOURCES[ident]
            quote = b23.EXAMPLE.fullmatch(EXAMPLES[ident])["quote"]
            assert quote in b23.quote_row(SOURCES[ident]), ident
        else:
            assert got == [] and r["example"] == r["quote_source"] == ""
    assert len(EXAMPLES) == QUOTED and len(texts) - QUOTED == DROPPED


def test_each_new_passage_is_the_old_with_words_removed(texts):
    for r in texts:
        ident = d.local_id(r["subject"])
        new = r["new"].replace(ADDED[ident], "", 1) if ident in ADDED else r["new"]
        left = iter(b23.TOKEN.findall(r["old"]))
        assert all(tok in left for tok in b23.TOKEN.findall(new)), ident
        assert len(b23.TOKEN.findall(new)) < len(b23.TOKEN.findall(r["old"]))


def test_the_dropped_passages_are_recorded_with_their_citations(texts):
    with (HERE / "removed-passages.csv").open(newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    assert rows == b23.removed(texts)
    assert {r["subject"] for r in rows} == PROCESSES - set(EXAMPLES) and len(rows) == DROPPED
    for r in rows:
        assert r["citation"] and f"({r['citation']})" in r["passage"] or f", {r['citation']})" in r["passage"]
        assert r["reason"].startswith("Dropped: ")


def test_only_the_scope_notes_examples_and_change_notes_differ(b22, built, texts):
    before, after = set(b22[0]), set(built[0])
    gone, new = before - after, after - before
    assert len(gone) == NOTES and {p for _, p, _ in gone} == {SKOS.scopeNote}
    assert len(new) == 2 * NOTES + QUOTED
    assert collections_count(new) == {SKOS.scopeNote: NOTES, SKOS.example: QUOTED, SKOS.changeNote: NOTES}
    assert {d.local_id(str(s)) for s, _, _ in gone | new} == PROCESSES
    assert {str(o) for _, p, o in new if p == SKOS.changeNote} == {"Revised by batch B23 under DSBP-DEC-0094."}
    assert len(after) - len(before) == NOTES + QUOTED
    assert len(d.processes(built[0])) == 556 and none_count(built[0]) == 19


def collections_count(triples) -> dict:
    out = {}
    for _, p, _ in triples:
        out[p] = out.get(p, 0) + 1
    return out


def test_the_maps_are_b22s_and_the_approvals_are_the_changes(b22, built):
    for i in (1, 3, 4, 5, 6):
        assert built[i] == b22[i]
    assert built[2] == b22[2] | PROCESSES


def test_v5_loses_only_the_scope_note_failures(b22, built):
    before, after = d.company_neutral(b22[0]), d.company_neutral(built[0])
    assert (len(before), len(after)) == (V5_BEFORE, V5_AFTER)
    assert set(after) < set(before)
    assert len([f for f in before if f not in after]) == FAILURES
    assert all("skos:scopeNote" in f for f in before if f not in after)
    assert len([f for f in after if f.startswith("V5: the IRI https://w3id.org/mpc/")]) == OLD_HEADER
    assert [f for f in after if not f.startswith("V5: the IRI")] == [
        "V5: reference-model-assumption skos:definition contains 'MPC'"]


def test_the_built_core_passes_the_release_checks(baseline, built):
    g, rows, approved, term_rows, source_rows, fact_rows, removals = built
    assert d.nothing_lost(baseline, rows, g) == []
    assert d.terms_moved(baseline, term_rows, g) == []
    assert d.sources_moved(baseline, source_rows, g) == []
    assert d.facts_dispositioned(baseline, fact_rows, g, rows) == []
    assert d.only_approved_changed(baseline, g, rows, approved, IGNORE) == []
    assert d.structure(g) == []
    assert d.evidence(baseline, g, rows) == []
    assert d.relationships_kept(baseline, g, rows, set(removals)) == []


def test_v3_fails_without_the_approvals(baseline, b22, built):
    """Without this batch's approvals, check V3 fails only on the changed processes the earlier batches' approvals do
    not cover: DSBP-P-000114, new to the list, and DSBP-P-000365, on it under its neutral ID alone. The other 5 are
    approved under their old IDs too, from earlier batches."""
    g, rows, approved = built[:3]
    fails = d.only_approved_changed(baseline, g, rows, approved - PROCESSES, IGNORE)
    assert sorted(re.findall(r"\(now (DSBP-P-\d{6})\)", " ".join(fails))) == ["DSBP-P-000114", "DSBP-P-000365"]
    assert len(fails) == 2
    assert d.only_approved_changed(baseline, g, rows, b22[2], IGNORE) == [
        f for f in fails if "DSBP-P-000114" in f]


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
    """The owner's rule: no company system name anywhere in the release."""
    terms = [(t, rx) for t, rx, kind in d.read_terms() if kind == "system"]
    for path in sorted(HERE.iterdir()):
        if path.is_file() and path.suffix in {".md", ".csv", ".py"}:
            text = path.read_text(encoding="utf-8")
            assert [t for t, rx in terms if rx.search(text)] == [], path.name


# The records state the figures --------------------------------------------------------------------------------------

NUM = r"(?<![\d,])(\d[\d,]*)(?![\d,])"


def figures(pattern: str, text: str) -> list[int]:
    """Every figure the pattern finds, read as a whole number on word boundaries, so a digit put in front fails."""
    found = re.findall(pattern.replace("N", NUM), text)
    return [int(x.replace(",", "")) for m in found for x in (m if isinstance(m, tuple) else (m,))]


def readme() -> str:
    return (HERE / "README.md").read_text(encoding="utf-8")


def row(ident: str) -> str:
    register = (HERE.parents[1] / "registers" / "decision-register.md").read_text(encoding="utf-8")
    return next(line for line in register.splitlines() if line.startswith(f"| {ident} |"))


def test_the_readme_states_the_counts(texts, b22):
    text = readme()
    assert figures(r"V5 falls from N to N", text) == [V5_BEFORE, V5_AFTER] * 2
    assert figures(r"check V5 \(company neutrality\) fails on N places", text) == [V5_BEFORE]
    assert figures(r"its N version IRIs", text) == [2, 2]
    assert figures(r"and N failures on N scope notes", text) == [FAILURES, NOTES]
    assert figures(r"Those N scope notes", text) == [NOTES]
    assert figures(r"one row for each of the N scope notes", text) == [NOTES]
    assert figures(r"N examples quote the filing and N passages are dropped", text) == [QUOTED, DROPPED]
    assert figures(r"except in N scope notes that gain words", text) == [2]
    assert figures(r"Each of the N processes gets", text) == [NOTES]
    assert figures(r"DSBP-P-000114 joins it; the other N were on it", text) == [len(PROCESSES & b22[2])]
    assert figures(r"The core gains N triples, N examples and N change notes, and the N scope notes", text) == [
        NOTES + QUOTED, QUOTED, NOTES, NOTES]
    assert figures(r"still has N processes, and N still cite nothing", text) == [556, 19]
    assert figures(r"losing only the N scope-note failures", text) == [FAILURES] * 2
    assert figures(r"N of V5's N failures are the ontology's own IRI", text) == [OLD_HEADER, V5_AFTER]
    table = [line for line in text.splitlines() if line.startswith("| DSBP-P-")]
    assert {line.split()[1] for line in table} == PROCESSES
    assert sum("| Quoted:" in line for line in table) == QUOTED
    assert sum("| Dropped:" in line for line in table) == DROPPED
    assert "No verified MPC procedure supports it" in text
    for rule in ("GOAL.md's done line 4", "VISION.md lines 12 and 13", "DSBP-DEC-0043 (H-1)",
                 '"as a named, quoted example of a definition it published"', "judgement call the owner can reverse",
                 '"is dropped, not kept as an example"'):
        assert rule in text, rule


def test_the_decision_row_holds_the_rule_and_the_figures(b22):
    text = row(b23.DECISION)
    decision = text.split(" | ")[2]
    assert decision.endswith(" Proposed (delegated under DSBP-DEC-0040), pending the independent review.") or \
        decision.endswith(" Decided (delegated under DSBP-DEC-0040).")
    if decision.endswith(" Decided (delegated under DSBP-DEC-0040)."):
        assert "Independent reviewer (" in text
    assert figures(r"out of N scope notes, which V5 failed N times", decision) == [NOTES, FAILURES]
    assert {f"DSBP-P-{x}" for x in re.findall(r"(?:DSBP-P-)?(\d{6})", decision)} == PROCESSES
    assert figures(r"N examples quote the filing", decision) == [QUOTED]
    assert figures(r"N passages are dropped", decision) == [DROPPED]
    assert figures(r"N gain words", decision) == [2]
    assert figures(r"each of the N processes gets", decision) == [NOTES]
    assert figures(r"DSBP-P-000114 joins it; the other N were on it", decision) == [len(PROCESSES & b22[2])]
    assert figures(r"gains N triples \(N examples and N change notes\)", decision) == [NOTES + QUOTED, QUOTED, NOTES]
    assert figures(r"still has N processes, N citing nothing", decision) == [556, 19]
    assert figures(r"V5 falls from N to N", decision) == [V5_BEFORE, V5_AFTER]
    assert figures(r"losing only the N scope-note failures; N of the N", decision) == [FAILURES, OLD_HEADER, V5_AFTER]
    assert figures(r"its N version IRIs", decision) == [2]
    assert "GOAL.md's done line 4" in decision and "GOAL.md, done line 4" in text
    assert "VISION.md lines 12 and 13 and DSBP-DEC-0043 (H-1)" in decision and "VISION.md, lines 12 and 13" in text
    assert "judgement call the owner can reverse" in decision
    assert "source author's answers, which are internal" in decision
    assert "texts.csv" in decision and "removed-passages.csv" in decision


def test_build_status_states_the_v5_figure():
    status = (HERE.parents[1] / "BUILD-STATUS.md").read_text(encoding="utf-8")
    assert figures(r"V5's N company-term failures", status) == [V5_AFTER, V5_AFTER]
    assert figures(r"N before batch B23", status) == [V5_BEFORE, V5_BEFORE]
    assert figures(r"so that N of the N are IRIs left under the old namespace", status) == [OLD_HEADER, V5_AFTER]
    assert figures(r"the passages of N scope notes that name one company", status) == [NOTES]
    assert figures(r"takes the company passages of N scope notes out, keeping N as quoted examples", status) == [
        NOTES, QUOTED]
    assert figures(r"N stand as those processes' `skos:example`, each a quotation", status) == [QUOTED]
    assert figures(r"and N are dropped, each recorded", status) == [DROPPED]
    assert "B23 applied on top (DSBP-DEC-0094, " in status


def test_the_earlier_batches_notes_state_what_remains():
    """The dated notes this batch added to the earlier batches' records."""
    notes = []
    for p in sorted(HERE.parent.glob("B*/README.md")):
        if p.parent == HERE:
            continue
        notes += re.findall(r"batch B23, DSBP-DEC-0094, takes[^)]*", " ".join(p.read_text(encoding="utf-8").split()))
    counts = [figures(r"V5 counts N", n) for n in notes]
    scoped = [figures(r"those N scope notes", n) for n in notes]
    kept = [figures(r"keeping N as quotations of the companies' filings in `skos:example` and recording the other N",
                    n) for n in notes]
    assert sorted(map(tuple, counts)) == sorted([(V5_AFTER,)] * 5 + [()] * 2)
    assert sorted(map(tuple, scoped)) == sorted([(NOTES,)] * 5 + [()] * 2)
    assert kept == [[QUOTED, DROPPED]] * 7
    b22_note = " ".join((HERE.parent / "B22-fact-dispositions" / "README.md").read_text(encoding="utf-8").split())
    assert figures(r"it keeps N as quotations of the filings and drops N\.\)", b22_note) == [QUOTED, DROPPED]
    assert "VISION.md lines 12 and 13 and DSBP-DEC-0043 (H-1)" in b22_note


# The taxonomy gate ---------------------------------------------------------------------------------------------------

TAXONOMY = HERE.parents[2] / "skills" / "ontology" / "scripts" / "check_taxonomy.py"
KNOWN = HERE.parent / "B22-fact-dispositions" / "taxonomy-known.csv"
DSBP = "https://w3id.org/ds-bp/ontology/"
CODE_PROPERTIES = (DSBP + "evidenceRow", DSBP + "sourceRow", str(DCTERMS.identifier))


def taxonomy_failures(graph: rdflib.Graph, tmp_path) -> list[str]:
    path = tmp_path / "candidate.ttl"
    graph.serialize(path, format="turtle")
    out = subprocess.run([sys.executable, str(TAXONOMY), *(f"--code-property={c}" for c in CODE_PROPERTIES), str(path)],
                         capture_output=True, text=True)
    fails = [line[len("FAIL "):] for line in out.stdout.splitlines() if line.startswith("FAIL ")]
    assert out.returncode == (1 if fails else 0), out.stderr
    return fails


def test_the_core_fails_check_taxonomy_only_where_b22s_list_says(built, tmp_path):
    with KNOWN.open(encoding="utf-8") as fh:
        known = list(csv.DictReader(fh))
    got = {r["id"]: 0 for r in known}
    unlisted = []
    for failure in taxonomy_failures(built[0], tmp_path):
        hits = [r["id"] for r in known if re.fullmatch(r["pattern"], failure)]
        if len(hits) == 1:
            got[hits[0]] += 1
        else:
            unlisted.append(failure)
    assert unlisted == []
    assert got == {r["id"]: int(r["count"]) for r in known}


# The applied batch: the release files are what build_candidate.py writes, byte for byte (DSBP-DEC-0050) -----------

RELEASE = HERE.parents[1]
RELEASE_FILES = {"--out": RELEASE / "ontology" / "core" / "core.ttl",
                 "--map-out": RELEASE / "migration" / "core-process-map.csv",
                 "--approved-out": RELEASE / "migration" / "core-approved.txt",
                 "--term-map-out": RELEASE / "migration" / "core-term-map.csv",
                 "--source-map-out": RELEASE / "migration" / "core-source-map.csv",
                 "--fact-map-out": RELEASE / "migration" / "core-fact-map.csv",
                 "--removals-out": RELEASE / "migration" / "core-removals.txt",
                 "--removed-out": HERE / "removed-passages.csv"}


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
    """Taken over from B22's test, which took it over from B21's (DSBP-DEC-0092): no source the source map excludes or
    re-points to a web address is in the core under the new source namespace."""
    core = d.load(RELEASE_FILES["--out"])
    rows = [r for r in d.read_map(RELEASE_FILES["--source-map-out"]) if r["status"] != "retained"]
    assert rows
    held = {str(x) for t in core for x in t if isinstance(x, URIRef)}
    assert not {d.moved_source_iri(r["baseline_iri"]) for r in rows} & held


def test_the_core_is_still_written_with_the_dsbp_prefix():
    text = RELEASE_FILES["--out"].read_text(encoding="utf-8")
    assert f"@prefix dsbp: <{DSBP}> ." in text.splitlines()
    assert not re.search(r"^@prefix ns\d+:", text, re.MULTILINE)
