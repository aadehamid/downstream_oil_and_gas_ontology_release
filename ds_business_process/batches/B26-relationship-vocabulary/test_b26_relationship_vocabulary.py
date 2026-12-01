"""Tests for batch B26, the relationship vocabulary cleaned up for public evidence, written before the release files
were rebuilt (validation first, DSBP-DEC-0011).

* `terms.csv` lists 21 dropped, 4 revised and 3 added terms, each pinned, and is refused when a row breaks a rule,
  with a tamper test for each; `apply` refuses a dropped or revised term B25's core lacks, an added one it has, and a
  dropped term something else still uses.
* The core is B25's without the dropped terms, with the revised and added terms as listed, each new or rewritten
  definition citing a public source, and the two restored fact nodes moved onto the new terms: each names its basis,
  `three-companies`, and the sources it rests on with `dsbp:evidenceSource`, and keeps every `dcterms:source`. Nothing
  else changes, and no dropped term is left anywhere in the core.
* The term map is B25's with each dropped term excluded and each revised term modified; the process, source and fact
  maps and the removals list are B25's; the approved list is B25's plus each changed or added term and each new
  source record.
* Check V5 falls from 4 to 3; checks V2 (with the term, source and fact maps) to V4 and V6 to V8 pass (V1 is left to
  its pinned test), V2 fails with B25's term map and V3 without the approvals; and the taxonomy gate (DSBP-DEC-0045)
  holds with this batch's `taxonomy-known.csv`.
* The README, the decision row, BUILD-STATUS and the dated notes in B24's and B25's records state the facts and the
  figures, each computed from the data.
* The release files are what build_candidate.py writes, byte for byte (DSBP-DEC-0050). This batch's test takes that
  comparison over from B25's.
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
from rdflib import RDF, RDFS, Literal, URIRef
from rdflib.namespace import DCTERMS, OWL, SKOS

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "validation"))
import dsbp_checks as d  # noqa: E402

_spec = importlib.util.spec_from_file_location("b26_build_candidate", HERE / "build_candidate.py")
b26 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(b26)

IGNORE = frozenset({SKOS.notation})
V5_BEFORE, V5 = 4, 3
DSBP = "https://w3id.org/ds-bp/ontology/"
SCOPE_UNITS = ["delivery-period", "demurrage-claim", "forecast-version", "physical-movement", "plan-selection-decision",
               "posting", "quote-version", "replenishment-requirement", "scheduling-horizon", "transaction"]
SEQUENCE_PROPERTIES = ["earlierProcess", "laterProcess", "sequenceScope", "sequenceCondition", "refinesSequence",
                       "sourceRow"]
DROPPED = (["ScopedSequence", *SEQUENCE_PROPERTIES, "ScopeUnits", *(f"scope-unit/{x}" for x in SCOPE_UNITS),
            "evidenceRow", "evidence-basis/reference-model-assumption", "evidence-basis/source-confirmed"])
REVISED = {"CanonicalFact": "w3c-nary-relations", "linksToAncestor": "https://www.w3.org/TR/skos-reference/",
           "evidenceBasis": "w3c-prov-o", "EvidenceBases": "w3c-prov-o"}
ADDED = {"evidenceSource": "w3c-prov-o", "evidence-basis/regulator-or-standard": "w3c-prov-o",
         "evidence-basis/three-companies": "w3c-prov-o"}
NEW_SOURCES = {"w3c-nary-relations", "w3c-prov-o"}
DEFINITIONS = {
    "CanonicalFact": "One relationship fact between two processes, as a node that names its subject, predicate and "
                     "object and the public sources that support it. The direct triple stays; the node is its "
                     "evidence record.",
    "linksToAncestor": "True when one end of the relationship fact is an ancestor of the other in the process taxonomy. "
                       "Allowed only where public evidence of a kind the evidence-basis list names states that link "
                       "explicitly.",
}
FACTS = {"DSBP-F-000001": "B24", "DSBP-F-000002": "B25"}
# the Phillips 66 10-K is cited on DSBP-F-000001 as support only, so it gets no evidence source
SUPPORT_ONLY = {"DSBP-F-000001": {"https://www.sec.gov/Archives/edgar/data/1534701/000153470126000006/psx-20251231.htm"}}
EXPECTED_V5 = {f"V5: the IRI https://w3id.org/mpc/ontology/modules/core{x} contains 'MPC'" for x in ("", "/2.3.0",
                                                                                                     "/2.4.0")}


@pytest.fixture(scope="module")
def baseline():
    return d.load(d.BASELINE_CORE)


@pytest.fixture(scope="module")
def b25():
    return b26.B25.build()


@pytest.fixture(scope="module")
def built():
    return b26.build()


@pytest.fixture(scope="module")
def terms():
    return b26.read_terms()


def iri(t: str) -> URIRef:
    return URIRef(DSBP + t)


# The list -----------------------------------------------------------------------------------------------------------

def test_the_list_names_the_proposal_s_terms(terms):
    by = {c: [r["term"] for r in terms if r["change"] == c] for c in b26.CHANGES}
    assert by["drop"] == ["ScopedSequence", *SEQUENCE_PROPERTIES, "ScopeUnits", "scope-unit/*", "evidenceRow",
                          "evidence-basis/reference-model-assumption", "evidence-basis/source-confirmed"]
    assert {r["term"]: r["sources"] for r in terms if r["change"] == "revise"} == REVISED
    assert {r["term"]: r["sources"] for r in terms if r["change"] == "add"} == ADDED
    for r in terms:
        if r["change"] != "drop":
            for word in ("workbook", "source author", "MPC", "assumption"):
                assert word not in r["definition"], (r["term"], word)
    defs = {r["term"]: r["definition"] for r in terms}
    for t, text in DEFINITIONS.items():
        assert defs[t] == text
    assert "three or more independent companies" in defs["evidence-basis/three-companies"]
    assert "a regulator's rule" in defs["evidence-basis/regulator-or-standard"]


def test_the_sources_are_the_two_read_for_this_batch():
    sources = b26.read_sources()
    assert set(sources) == NEW_SOURCES
    assert {s["access_date"] for s in sources.values()} == {"2026-12-01"}
    assert {s["publisher"] for s in sources.values()} == {"World Wide Web Consortium (W3C)"}


def write(tmp_path, rows: list[dict]) -> Path:
    path = tmp_path / "terms.csv"
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    return path


@pytest.mark.parametrize("term, change, message", [
    ("ScopedSequence", lambda r: r.update(change="deprecate"), "unknown change"),
    ("ScopedSequence", lambda r: r.update(kind="property"), "unknown change"),
    ("ScopedSequence", lambda r: r.update(definition="x"), "takes only a reason"),
    ("ScopedSequence", lambda r: r.update(note=" "), "takes only a reason"),
    ("CanonicalFact", lambda r: r.update(sources=""), "needs a label, a definition and a source"),
    ("CanonicalFact", lambda r: r.update(note=""), "needs a note"),
    ("evidenceSource", lambda r: r.update(definition=""), "needs a label, a definition and a source"),
])
def test_a_broken_row_is_refused(terms, tmp_path, term, change, message):
    rows = [dict(r) for r in terms]
    change(next(r for r in rows if r["term"] == term))
    with pytest.raises(ValueError, match=message):
        b26.read_terms(write(tmp_path, rows))


def test_a_term_listed_twice_is_refused(terms, tmp_path):
    with pytest.raises(ValueError, match="listed twice"):
        b26.read_terms(write(tmp_path, [dict(r) for r in terms] + [dict(terms[0])]))


@pytest.mark.parametrize("term, kind, change, message", [
    ("nextSequence", "class", "drop", "not a term of B25's core"),
    ("NoSuchClass", "class", "revise", "not a class of B25's core"),
    ("factSubject", "object property", "add", "already in B25's core"),
])
def test_apply_refuses_a_term_that_does_not_match_b25s_core(b25, terms, term, kind, change, message):
    row = {"term": term, "change": change, "kind": kind, "label": "x" if change != "drop" else "",
           "sources": "w3c-prov-o" if change != "drop" else "", "definition": "x" if change != "drop" else "",
           "note": "x"}
    with pytest.raises(ValueError, match=message):
        b26.apply(b26.B25.build()[0], [*terms, row], b26.read_sources(), b25[3])


def test_apply_refuses_a_dropped_term_still_in_use(b25, terms):
    g = b26.B25.build()[0]
    g.add((URIRef(b26.B24.FACT + "DSBP-F-000001"), iri("sourceRow"), Literal("x")))
    with pytest.raises(ValueError, match="still used"):
        b26.apply(g, terms, b26.read_sources(), b25[3])


@pytest.mark.parametrize("old, new", [("w3c-prov-o,", "iso-690,"),
                                      ("https://www.w3.org/TR/prov-o/", "https://www.iso.org/standard/72642.html")])
def test_a_source_key_or_address_shared_with_an_earlier_list_is_refused(tmp_path, old, new):
    path = tmp_path / "sources.csv"
    text = (HERE / "sources.csv").read_text(encoding="utf-8")
    assert old in text
    path.write_text(text.replace(old, new), encoding="utf-8")
    with pytest.raises(ValueError, match="also an earlier list's"):
        b26.read_sources(path)


# The core ------------------------------------------------------------------------------------------------------------

def test_no_dropped_term_is_left(built):
    g = built[0]
    gone = {iri(t) for t in DROPPED}
    assert not {x for t in g for x in t if x in gone}
    assert not {x for t in g for x in t if isinstance(x, URIRef) and str(x).startswith(DSBP + "scope-unit/")}


def test_each_revised_or_added_term_has_its_label_definition_source_and_note(built, terms):
    g = built[0]
    sources = b26.read_sources()
    for r in terms:
        if r["change"] == "drop":
            continue
        t = iri(r["term"])
        assert g.value(t, SKOS.definition) == Literal(r["definition"], lang="en")
        label = SKOS.prefLabel if r["kind"].startswith("code") else RDFS.label
        assert list(g.objects(t, label)) == [Literal(r["label"], lang="en")]
        key = r["sources"]
        assert (t, DCTERMS.source, URIRef(sources[key]["url"] if key in sources else key)) in g
        note = b26.REVISED_NOTE if r["change"] == "revise" else b26.ADDED_NOTE
        assert (t, SKOS.changeNote, Literal(note, lang="en")) in g
        assert (t, RDF.type, b26.KINDS[r["kind"]]) in g
    assert g.value(iri("CanonicalFact"), DCTERMS.bibliographicCitation) is None
    for p in ("linksToAncestor", "evidenceBasis", "evidenceSource"):
        assert list(g.objects(iri(p), RDFS.domain)) == [iri("CanonicalFact")]
    assert list(g.objects(iri("evidenceSource"), RDFS.range)) == [DCTERMS.BibliographicResource]
    assert (iri("evidenceSource"), RDFS.isDefinedBy, b26.ONTOLOGY) in g
    values = {iri(t) for t in ADDED if t.startswith("evidence-basis/")}
    assert set(g.objects(iri("EvidenceBases"), SKOS.hasTopConcept)) == values
    for v in values:
        assert (v, SKOS.inScheme, iri("EvidenceBases")) in g and (v, SKOS.topConceptOf, iri("EvidenceBases")) in g


def test_the_restored_facts_name_their_basis_and_evidence_sources(b25, built):
    g, before = built[0], b25[0]
    for f in FACTS:
        n = URIRef(b26.B24.FACT + f)
        cited = set(g.objects(n, DCTERMS.source))
        assert cited == set(before.objects(n, DCTERMS.source))
        evidence = set(g.objects(n, d.DSBP.evidenceSource))
        assert evidence == cited - {URIRef(x) for x in SUPPORT_ONLY.get(f, set())}
        assert list(g.objects(n, d.DSBP.evidenceBasis)) == [iri("evidence-basis/three-companies")]
        assert (n, SKOS.changeNote, Literal(b26.REVISED_NOTE, lang="en")) in g
        for x in evidence:
            assert (x, RDF.type, DCTERMS.BibliographicResource) in g


def changed_subjects(terms) -> set[URIRef]:
    return ({iri(r["term"]) for r in terms if r["change"] != "drop"} | {iri(t) for t in DROPPED}
            | {URIRef(b26.B24.FACT + f) for f in FACTS}
            | {URIRef(s["url"]) for s in b26.read_sources().values()})


def test_nothing_else_changes(b25, built, terms):
    added, removed = set(built[0]) - set(b25[0]), set(b25[0]) - set(built[0])
    subjects = changed_subjects(terms)
    assert {t[0] for t in added | removed} <= subjects


def test_the_maps_and_the_approvals(b25, built, terms):
    assert built[1] == b25[1] and built[4] == b25[4] and built[5] == b25[5] and built[6] == b25[6]
    old = {r["baseline_iri"]: r for r in b25[3]}
    new = {r["baseline_iri"]: r for r in built[3]}
    assert set(old) == set(new)
    base = str(d.CORE)
    excluded = {k for k, r in new.items() if r["status"] == "excluded"}
    modified = {k for k, r in new.items() if r["status"] == "modified"}
    assert excluded == {base + t for t in DROPPED}
    assert modified == {base + t for t in REVISED}
    for k in excluded:
        assert new[k]["new_iri"] == "" and new[k]["note"].endswith("(DSBP-DEC-0097)")
    for k in modified:
        assert new[k]["new_iri"] == old[k]["new_iri"] and new[k]["note"].startswith(old[k]["note"] + "; ")
    assert {k for k in old if old[k] != new[k]} == excluded | modified
    assert new[base + "evidenceRow"]["note"].count("dsbp:evidenceSource") == 1
    assert built[2] - b25[2] == {str(s) for s in changed_subjects(terms)} - b25[2]
    assert b25[2] <= built[2]


def test_v5_falls_from_four_to_three(b25, built):
    assert len(d.company_neutral(b25[0])) == V5_BEFORE
    assert set(d.company_neutral(built[0])) == EXPECTED_V5 and len(EXPECTED_V5) == V5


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


def test_v2_fails_with_b25s_term_map_and_v3_without_the_approvals(baseline, b25, built):
    fails = d.terms_moved(baseline, b25[3], built[0])
    assert {f.split()[2] for f in fails} == {d.local_id(t) for t in DROPPED}
    fails = d.only_approved_changed(baseline, built[0], built[1], b25[2], IGNORE)
    assert fails


def test_v6_fails_when_a_rewritten_definition_loses_its_source(baseline, built):
    g = rdflib.Graph()
    for t in built[0]:
        g.add(t)
    g.remove((iri("CanonicalFact"), DCTERMS.source, None))
    assert d.evidence(baseline, g, built[1]) == [
        "V6: CanonicalFact has a new or changed definition without a complete public source (no source)"]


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


# The record: every figure computed from the data ----------------------------------------------------------------------

NUM = r"(?<![\d,])(\d[\d,]*)(?![\d,])"
REGISTER = HERE.parents[1] / "registers" / "sources.csv"
LISTED_IN = "batches/B26-relationship-vocabulary/sources.csv"


def figures(pattern: str, text: str) -> list[int]:
    """Every figure the pattern finds, read as a whole number on word boundaries, so a digit put in front fails."""
    found = re.findall(pattern.replace("N", NUM), text)
    return [int(x.replace(",", "")) for m in found for x in (m if isinstance(m, tuple) else (m,))]


def flat(path: Path) -> str:
    """A file's text with its line breaks and runs of spaces read as one space."""
    return " ".join(path.read_text(encoding="utf-8").split())


def row(ident: str) -> str:
    register = (HERE.parents[1] / "registers" / "decision-register.md").read_text(encoding="utf-8")
    return next(line for line in register.splitlines() if line.startswith(f"| {ident} |"))


@pytest.fixture(scope="module")
def counts(b25, built, terms):
    with REGISTER.open(newline="", encoding="utf-8") as fh:
        register = list(csv.DictReader(fh))
    new = [r for r in register if r["listed_in"] == LISTED_IN]
    g = built[0]
    procs = d.processes(g)
    added, removed = set(g) - set(b25[0]), set(b25[0]) - set(g)
    return {
        "dropped": len(DROPPED), "revised": len(REVISED), "added": len(ADDED),
        "units": len(SCOPE_UNITS), "seq_props": len(SEQUENCE_PROPERTIES),
        "rows": len(register), "cited": sum(int(r["cited_by"]) > 0 for r in register),
        "new_rows": len(new), "new_cited": sum(int(r["cited_by"]) > 0 for r in new),
        "processes": len(procs), "uncited": sum((p, DCTERMS.source, None) not in g for p in procs),
        "triples_added": len(added), "triples_removed": len(removed),
        "facts": len(FACTS),
        "approved": len(built[2] - b25[2]),
        "retained": sum(r["status"] == "retained" for r in built[3]), "terms": len(built[3]),
        "tx": {name: known(path) for name, path in (("before", KNOWN_BEFORE), ("after", KNOWN))},
        "values_dropped": sum(t.startswith(("scope-unit/", "evidence-basis/")) for t in DROPPED),
        "values_added": sum(t.startswith("evidence-basis/") for t in ADDED),
        "basis_dropped": sum(t.startswith("evidence-basis/") for t in DROPPED),
        "prov": sum(r["sources"] == "w3c-prov-o" for r in terms),
        "companies": {len(b26.B24.counted_companies(r)) for r in b26.B24.read_restored() + b26.B25.read_restored()},
        "versions": len(EXPECTED_V5) - 1,
    }


def known(path: Path) -> dict[str, int]:
    """A taxonomy-known list's counts, by ID."""
    with path.open(encoding="utf-8") as fh:
        return {r["id"]: int(r["count"]) for r in csv.DictReader(fh)}


def test_the_figures_hold_together(counts):
    tx = counts["tx"]
    assert tx["before"]["TX-1"] - counts["values_dropped"] + counts["values_added"] == tx["after"]["TX-1"]
    assert tx["before"]["TX-3"] - 1 == tx["after"]["TX-3"]
    assert len(counts["companies"]) == 1
    assert counts["new_rows"] == counts["new_cited"] == len(NEW_SOURCES)
    assert counts["approved"] == counts["dropped"] + counts["revised"] + counts["added"] + counts["new_rows"]
    assert counts["retained"] + counts["dropped"] + counts["revised"] == counts["terms"]


def test_the_readme_states_the_facts_and_figures(counts):
    text, c = flat(HERE / "README.md"), counts
    assert figures(r"It drops N terms", text) == [c["dropped"]]
    assert figures(r"the scoped-sequence class, its N properties", text) == [c["seq_props"]]
    assert figures(r"the scope-unit list with its N values", text) == [c["units"]]
    assert figures(r"revises N terms and adds N", text) == [c["revised"], c["added"]]
    assert figures(r"The term map's N rows for the dropped terms turn `excluded`, and the N rows for the revised terms "
                   r"turn `modified`; N stay `retained`", text) == [c["dropped"], c["revised"], c["retained"]]
    assert figures(r"approved list gains N entries", text) == [c["approved"]]
    assert figures(r"grows from N to N rows, and the core cites N of them, up from N", text) == [
        c["rows"] - c["new_rows"], c["rows"], c["cited"], c["cited"] - c["new_cited"]]
    assert figures(r"The core loses N triples and gains N", text) == [c["triples_removed"], c["triples_added"]]
    assert figures(r"It still has N processes, N citing nothing", text) == [c["processes"], c["uncited"]]
    assert figures(r"V5 falls from N to N", text) == [V5_BEFORE, V5, V5_BEFORE, V5]
    assert figures(r"The N restored fact nodes", text) == [c["facts"]]
    assert figures(r"`sources.csv` lists the N public sources this batch adds", text) == [c["new_rows"]]
    assert figures(r"each rests on 3 or more independent companies \(N each\)", text) == list(c["companies"])
    assert figures(r"TX-1 falls from N to N \(N values dropped, N added\) and TX-3 from N to N", text) == [
        c["tx"]["before"]["TX-1"], c["tx"]["after"]["TX-1"], c["values_dropped"], c["values_added"],
        c["tx"]["before"]["TX-3"], c["tx"]["after"]["TX-3"]]
    assert figures(r"The N left are the ontology's own IRI and its N version IRIs", text) == [V5, c["versions"]]
    assert "The note is a Working Group Note, not a standard" in text
    assert "a later validation batch should add it to V2" in text
    assert "Question 5 of B24's `VOCABULARY.md`" in text and "so it stays open" in text
    assert "Competency question 39's graph part stays empty" in text
    for k in NEW_SOURCES:
        assert k in text


def test_the_decision_row_holds_the_facts_and_figures(counts):
    text, c = row(b26.DECISION), counts
    cells = text.split(" | ")
    decision, words = cells[2], cells[3]
    assert decision.endswith(" Proposed (delegated under DSBP-DEC-0040), pending the independent review.") or \
        decision.endswith(" Decided (delegated under DSBP-DEC-0040).")
    assert words.startswith('Owner, on the decision card of 2026-12-01 in the project thread: chose "Apply as proposed '
                            '(drop)"')
    assert '"Same, but deprecate"' in words and '"Show me the proposal first"' in words
    assert "Clean up the relationship vocabulary as proposed, before facts come back?" in words
    assert figures(r"drops N terms", decision) == [c["dropped"]]
    assert figures(r"revises N and adds N", decision) == [c["revised"], c["added"]]
    assert figures(r"grows from N to N rows, N of them cited", decision) == [
        c["rows"] - c["new_rows"], c["rows"], c["cited"]]
    assert figures(r"The core loses N triples and gains N and still has N processes, N citing nothing; V5 falls from "
                   r"N to N", decision) == [c["triples_removed"], c["triples_added"], c["processes"], c["uncited"],
                                            V5_BEFORE, V5]
    assert figures(r"the scoped-sequence class, its N properties and the scope-unit list with its N values", decision) == [
        c["seq_props"], c["units"]]
    assert figures(r"\(source for these N terms: PROV-O", decision) == [c["prov"]]
    assert figures(r"The N restored fact nodes", decision) == [c["facts"]]
    assert figures(r"the ontology's own IRI and its N version IRIs", decision) == [c["versions"]]
    assert "Question 5, the Marketing sample, is about the research plan, not the vocabulary, and stays open" in decision
    assert "The choice accepts question 4 of `VOCABULARY.md`" in decision
    assert not re.search(r"\d held", text)


def test_build_status_records_the_batch(counts):
    status = flat(HERE.parents[1] / "BUILD-STATUS.md")
    assert "B26 applied on top (DSBP-DEC-0097, " in status
    assert "B26 (the relationship vocabulary cleaned up for public evidence) applied" in status
    assert figures(r"N before batch B26", status) == [V5_BEFORE, V5_BEFORE]
    assert figures(r"Check V5's N company-term failures", status) == [V5]
    assert figures(r"V5's N company-term failures wait for", status) == [V5]
    c = counts
    assert figures(r"the scoped-sequence class, its N properties, the scope-unit list with its N values, `evidenceRow` and "
                   r"the evidence-basis list's N values", status) == [c["seq_props"], c["units"], c["basis_dropped"]]
    assert figures(r"the N restored fact nodes name their basis", status) == [c["facts"]]
    assert figures(r"so that the N left are those IRIs", status) == [V5]
    assert figures(r"such as the N code-list values with no notation \(N until batch B26, DSBP-DEC-0097, dropped N and "
                   r"added N\)", status) == [c["tx"]["after"]["TX-1"], c["tx"]["before"]["TX-1"], c["values_dropped"],
                                             c["values_added"]]


def test_the_earlier_batches_dated_notes_state_the_change(counts):
    b24 = HERE.parent / "B24-relationships"
    vocab = flat(b24 / "VOCABULARY.md")
    assert "Note of 2026-12-01: the owner chose \"Apply as proposed (drop)\"" in vocab
    assert "Batch B26, DSBP-DEC-0097, applies it" in vocab
    assert "batch B26's test takes the release files over, DSBP-DEC-0097" in flat(b24 / "README.md")
    b25 = flat(HERE.parent / "B25-relationships-2" / "README.md")
    assert "batch B26's test takes the release files over, DSBP-DEC-0097" in b25
    assert "batch B26, DSBP-DEC-0097, moves both fact nodes onto `dsbp:evidenceSource`" in b25
    assert figures(r"V5 falls from N to N", vocab) == [V5_BEFORE, V5]
    # each V5 note this batch added to an earlier batch's record gives the count after it
    notes = []
    for name in ("B17-core-header", "B19-core-title", "B20-module-namespace", "B21-source-namespace",
                 "B22-fact-dispositions", "B23-scope-note-examples"):
        notes += [(name, n) for n in re.findall(r"batch B26, DSBP-DEC-0097, drops[^)]*", flat(HERE.parent / name / "README.md"))
                  if "V5" in n]
    assert sorted(name for name, _ in notes) == ["B17-core-header", "B17-core-header", "B19-core-title",
                                                 "B20-module-namespace", "B21-source-namespace",
                                                 "B22-fact-dispositions", "B23-scope-note-examples"]
    for name, n in notes:
        assert figures(r"V5 counts N", n) == [V5] or n.endswith("so V5 no longer fails on it."), (name, n)


# The taxonomy gate ---------------------------------------------------------------------------------------------------

TAXONOMY = HERE.parents[2] / "skills" / "ontology" / "scripts" / "check_taxonomy.py"
KNOWN = HERE / "taxonomy-known.csv"
KNOWN_BEFORE = HERE.parent / "B22-fact-dispositions" / "taxonomy-known.csv"


def test_the_core_fails_check_taxonomy_only_where_this_batch_s_list_says(built, tmp_path):
    path = tmp_path / "candidate.ttl"
    built[0].serialize(path, format="turtle")
    out = subprocess.run([sys.executable, str(TAXONOMY), f"--code-property={DCTERMS.identifier}", str(path)],
                         capture_output=True, text=True)
    fails = [line[len("FAIL "):] for line in out.stdout.splitlines() if line.startswith("FAIL ")]
    with KNOWN.open(encoding="utf-8") as fh:
        known = list(csv.DictReader(fh))
    got = {r["id"]: 0 for r in known}
    unlisted = []
    for failure in fails:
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
    """Taken over from B25's test (DSBP-DEC-0092): no source the source map excludes or re-points to a web address is
    in the core under the new source namespace."""
    core = d.load(RELEASE_FILES["--out"])
    rows = [r for r in d.read_map(RELEASE_FILES["--source-map-out"]) if r["status"] != "retained"]
    assert rows
    held = {str(x) for t in core for x in t if isinstance(x, URIRef)}
    assert not {d.moved_source_iri(r["baseline_iri"]) for r in rows} & held


def test_the_core_is_still_written_with_the_dsbp_prefix():
    text = RELEASE_FILES["--out"].read_text(encoding="utf-8")
    assert f"@prefix dsbp: <{DSBP}> ." in text.splitlines()
    assert not re.search(r"^@prefix ns\d+:", text, re.MULTILINE)


def test_no_dropped_term_is_named_in_the_release_core():
    text = RELEASE_FILES["--out"].read_text(encoding="utf-8")
    for t in DROPPED:
        assert f"dsbp:{t} " not in text and f"<{DSBP}{t}>" not in text, t
    assert not re.search(r"\b(ScopedSequence|evidenceRow|sourceRow|ScopeUnits)\b", text)
