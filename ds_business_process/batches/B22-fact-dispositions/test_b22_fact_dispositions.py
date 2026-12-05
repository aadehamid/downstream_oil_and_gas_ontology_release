"""Tests for batch B22, every canonical fact and scoped sequence gets a disposition on its evidence, written before the
release files were rebuilt (validation first, DSBP-DEC-0011).

* Every one of the 639 canonical facts and 17 scoped sequences left under the old namespace has exactly one
  disposition, and none is promoted, since none carries public evidence: 208 facts are dropped as one organization's
  order of work (172 step orders between siblings and 30 orders between processes under different parents,
  `precedes` or `triggeredBy`) or as a link from a process to its own ancestor (6); 431 facts are held for a
  relationship batch to restore with public evidence, the one link from a process to its own descendant among them;
  and the 17 sequences are dropped, 9 the source author confirmed as one organization's order and 8 the author's
  assumption. A record citing anything else is refused.
* The fact map has exactly one row for each of the baseline's 640 facts and 17 sequences: the 656 this batch excludes,
  each with its disposition and reason, and the one fact batch B8 removed with its moved step. Check V2 passes on it.
* The built core is B21's without the 656 records and the 639 direct triples the facts record, and nothing else: no
  other triple is lost or added, and every literal left is B21's. No IRI is left in the old namespace's fact or
  sequence path; what stays under the old namespace is the ontology's own IRI and its 2 version IRIs.
* Check V5 falls from 669 to 13, losing exactly the 656 records' IRI failures and gaining none.
* The process map, the term map and the source map are B21's. The approved list is B21's plus each removed record and
  each process whose own statements lose a direct triple. The removals list names the 639 direct triples, each a
  statement of the baseline; check V7 passes with it and fails on exactly those 639 without it.
* Checks V2 (with the term, source and fact maps) to V4 and V6 to V8 pass (V1 is left to its pinned test), and the
  taxonomy gate (DSBP-DEC-0045) holds with B21's known failures, unchanged.
* The release files were what build_candidate.py writes, byte for byte (DSBP-DEC-0050), until batch B23's test took
  that comparison over (DSBP-DEC-0094). This batch's test had taken it over from B21's, and added the fact map and the
  removals list. `dispositions.csv` is still what build_candidate.py writes, byte for byte.
"""
from __future__ import annotations

import collections
import csv
import importlib.util
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import rdflib
from rdflib import RDF, Literal, URIRef
from rdflib.namespace import DCTERMS, SKOS

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "validation"))
import dsbp_checks as d  # noqa: E402

_spec = importlib.util.spec_from_file_location("b22_build_candidate", HERE / "build_candidate.py")
b22 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(b22)

IGNORE = frozenset({SKOS.notation})
V5_BEFORE, V5_AFTER = 669, 13
FACTS, SEQUENCES, BASELINE_FACTS = 639, 17, 640
# Each record's kind and disposition, and the facts by disposition, predicate and where their ends sit.
KINDS = {("fact", "dropped"): 208, ("fact", "held"): 431, ("sequence", "dropped"): 17}
DROPPED = KINDS[("fact", "dropped")] + KINDS[("sequence", "dropped")]
HELD = KINDS[("fact", "held")]
OTHER = "different parents"
BY_PREDICATE = {
    ("dropped", "precedes", "sibling"): 155, ("dropped", "precedes", OTHER): 27,
    ("dropped", "triggeredBy", "sibling"): 17, ("dropped", "triggeredBy", OTHER): 3,
    ("dropped", "governedBy", "ancestor"): 6, ("held", "governedBy", "descendant"): 1,
    ("held", "dependsOnOutputOf", OTHER): 130, ("held", "dependsOnOutputOf", "sibling"): 60,
    ("held", "informedBy", OTHER): 73, ("held", "informedBy", "sibling"): 25,
    ("held", "enabledBy", OTHER): 64, ("held", "enabledBy", "sibling"): 29,
    ("held", "governedBy", OTHER): 15, ("held", "governedBy", "sibling"): 13,
    ("held", "constrainedBy", OTHER): 7, ("held", "constrainedBy", "sibling"): 4,
    ("held", "assuredBy", OTHER): 2, ("held", "assuredBy", "sibling"): 3,
    ("held", "requires", OTHER): 5,
}
# The sequences by evidence basis and by the source author's answer they cite.
BASES = {"source-confirmed": 9, "reference-model-assumption": 8}
SOURCES = {"urn:epm:comment:6115309253": 11, "urn:epm:comment:6116668059": 6}
# The README's table: each disposition by what it covers.
TABLE = {"dropped, sibling step order": 172, "dropped, order between processes under different parents": 30,
         "dropped, link to its own ancestor": 6, "dropped, scoped sequence": 17, "held": HELD, "promoted": 0}
OLD_HEADER = 3  # the ontology's own IRI and its 2 version IRIs


def none_count(g: rdflib.Graph) -> int:
    return sum(1 for s in d.processes(g) if not any(g.objects(s, DCTERMS.source)))


@pytest.fixture(scope="module")
def baseline():
    return d.load(d.BASELINE_CORE)


@pytest.fixture(scope="module")
def b21():
    return b22.B21.build()


@pytest.fixture(scope="module")
def built():
    return b22.build()


def copy(g: rdflib.Graph) -> rdflib.Graph:
    out = rdflib.Graph()
    for t in g:
        out.add(t)
    return out


# Every record gets one disposition ----------------------------------------------------------------------------------

def test_every_record_left_has_one_disposition_and_none_is_promoted(b21, built):
    records = d.relationship_records(b21[0])
    assert sum(1 for r in records if str(r).startswith(d.OLD_FACT)) == FACTS
    assert sum(1 for r in records if str(r).startswith(d.OLD_SEQUENCE)) == SEQUENCES
    table = built[7]
    assert sorted(t["record"] for t in table) == sorted(map(str, records))
    assert collections.Counter((t["kind"], t["disposition"]) for t in table) == KINDS
    facts = [t for t in table if t["kind"] == "fact"]
    assert collections.Counter((t["disposition"], t["predicate"], t["position"]) for t in facts) == BY_PREDICATE
    assert all(t["rows"] and all(re.fullmatch(r"REL-\d{5}", x) for x in t["rows"].split()) for t in table)
    assert all(t["reason"] for t in table)


def test_the_rules_decide_each_disposition(built):
    for t in built[7]:
        if t["kind"] == "sequence" or t["position"] == "ancestor" or t["predicate"] in {"precedes", "triggeredBy"}:
            assert t["disposition"] == "dropped", t["record"]
        else:
            assert t["disposition"] == "held", t["record"]
        if t["disposition"] == "dropped" and t["position"] != "ancestor":
            assert "no physical or logical necessity was assessed (SG-12)" in t["reason"], t["record"]
    # SG-11 rejects a link to an ancestor only: the one link from a process to its own descendant is held.
    down = [t for t in built[7] if t["position"] == "descendant"]
    assert [(t["subject_label"], t["predicate"], t["object_label"], t["disposition"]) for t in down] == [
        ("Accounting", "governedBy", "Maintain Trading Accounting Procedures and Guidance", "held")]
    assert "SG-11 rejects only a link to an ancestor" in down[0]["reason"]


def test_the_sequences_cite_the_source_authors_answers(b21, built):
    seqs = [t for t in built[7] if t["kind"] == "sequence"]
    assert collections.Counter(t["basis"] for t in seqs) == BASES
    assert collections.Counter(t["sources"] for t in seqs) == SOURCES
    g = b21[0]
    for t in seqs:
        r = URIRef(t["record"])
        assert t["basis"] == str(g.value(r, d.DSBP.evidenceBasis)).rsplit("/", 1)[-1]
        assert t["sources"] == " ".join(sorted(map(str, g.objects(r, DCTERMS.source))))
        assert t["reason"] == b22.REASONS[("dropped", t["basis"])] and "1.2's source author" in t["reason"]
    assert all(not t["sources"] and not t["basis"] for t in built[7] if t["kind"] == "fact")
    for path in (HERE / "build_candidate.py", HERE / "README.md", HERE / "dispositions.csv",
                 HERE.parents[1] / "migration" / "core-fact-map.csv"):
        assert "reviewer's comment" not in path.read_text(encoding="utf-8"), path.name
    assert "reviewer's comment" not in row(b22.DECISION)


def test_the_position_is_read_from_the_hierarchy(b21, built):
    g = b21[0]
    by_id = {d.local_id(str(p)): p for p in d.processes(g)}
    for t in built[7]:
        s, o = by_id[t["subject"]], by_id[t["object"]]
        assert t["subject_label"] == str(g.value(s, SKOS.prefLabel))
        if t["position"] == "ancestor":
            assert o in b22.ancestors(g, s)
        elif t["position"] == "descendant":
            assert s in b22.ancestors(g, o)
        elif t["position"] == "sibling":
            assert g.value(s, SKOS.broader) == g.value(o, SKOS.broader)
            assert o not in b22.ancestors(g, s) and s not in b22.ancestors(g, o)
        else:
            assert t["position"] == OTHER
            assert g.value(s, SKOS.broader) != g.value(o, SKOS.broader)
            assert o not in b22.ancestors(g, s) and s not in b22.ancestors(g, o)


def split(table, order: bool) -> dict:
    """The records between processes under different parents, ordered or held, by the level both ends sit under:
    the same third-level process or deeper (3), the same second-level (2), the same top process only (1), or none."""
    picked = [t for t in table if t["kind"] == "fact" and t["position"] == OTHER
              and (t["predicate"] in b22.ORDER) == order]
    return dict(collections.Counter(min(int(t["shared_level"]), 3) for t in picked))


def test_the_shared_level_is_read_from_the_hierarchy(b21, built):
    g = b21[0]
    by_id = {d.local_id(str(p)): p for p in d.processes(g)}

    def chain(x):
        out = [x]
        while (x := g.value(x, SKOS.broader)) is not None:
            out.append(x)
        return out[::-1]
    for t in built[7]:
        a, b = chain(by_id[t["subject"]]), chain(by_id[t["object"]])
        n = next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
        assert int(t["shared_level"]) == n, t["record"]
    assert split(built[7], True) == {3: 25, 2: 2, 1: 1, 0: 2}
    assert split(built[7], False) == {3: 243, 2: 26, 1: 9, 0: 18}


def test_a_record_with_other_evidence_is_refused(b21):
    g = copy(b21[0])
    fact = sorted(x for x in d.relationship_records(g) if str(x).startswith(d.OLD_FACT))[0]
    g.add((fact, DCTERMS.source, URIRef("https://www.example.org/a-standard")))
    with pytest.raises(ValueError, match="evidence weighed"):
        b22.disposition(g, fact)
    g = copy(b21[0])
    seq = sorted(x for x in d.relationship_records(g) if str(x).startswith(d.OLD_SEQUENCE))[0]
    g.add((seq, DCTERMS.source, URIRef("https://www.example.org/a-standard")))
    with pytest.raises(ValueError, match="evidence weighed"):
        b22.disposition(g, seq)


# The fact map ---------------------------------------------------------------------------------------------------

def test_the_fact_map_has_one_row_for_each_baseline_record(baseline, built):
    g, rows, fact_rows = built[0], built[1], built[5]
    assert len(fact_rows) == BASELINE_FACTS + SEQUENCES
    assert {r["baseline_iri"] for r in fact_rows} == {str(x) for x in d.relationship_records(baseline)}
    assert all(r["status"] == "excluded" and not r["new_iri"] for r in fact_rows)
    notes = collections.Counter(r["note"].split(":")[0] for r in fact_rows)
    assert notes == {"dropped": DROPPED, "held": HELD, "excluded": 1}
    b8 = [r for r in fact_rows if r["note"].startswith("excluded:")]
    assert [r["baseline_iri"] for r in b8] == [d.OLD_FACT + "CM-1-1-4--informedBy--CM-1-1-2-9-1"]
    assert "(DSBP-DEC-0069)" in b8[0]["note"]
    assert d.facts_dispositioned(baseline, fact_rows, g, rows) == []


# The core loses the records and their direct triples, and nothing else ---------------------------------------------

def test_only_the_records_and_their_direct_triples_go(b21, built):
    before, after = set(b21[0]), set(built[0])
    assert after <= before
    records = d.relationship_records(b21[0])
    direct = {d._direct(b21[0], r) for r in records if str(r).startswith(d.OLD_FACT)}
    assert len(direct) == FACTS
    gone = {t for t in before if t[0] in records or t[2] in records} | direct
    assert before - after == gone


def test_every_literal_left_is_b21s(b21, built):
    records = d.relationship_records(b21[0])
    want = collections.Counter(o for s, p, o in b21[0] if isinstance(o, Literal) and s not in records)
    got = collections.Counter(o for s, p, o in built[0] if isinstance(o, Literal))
    assert got == want


def test_no_iri_is_left_in_the_fact_or_sequence_path(built):
    g = built[0]
    left = {x for t in g for x in t if isinstance(x, URIRef) and str(x).startswith((d.OLD_FACT, d.OLD_SEQUENCE))}
    assert left == set()
    old = {x for t in g for x in t if isinstance(x, URIRef) and str(x).startswith("https://w3id.org/mpc/")}
    assert len(old) == OLD_HEADER and all(str(x).startswith(str(d.CORE)[:-1]) for x in old)


def test_v5_loses_only_the_records_iri_failures(b21, built):
    before, after = d.company_neutral(b21[0]), d.company_neutral(built[0])
    assert (len(before), len(after)) == (V5_BEFORE, V5_AFTER)
    assert set(after) <= set(before)
    lost = set(before) - set(after)
    assert len(lost) == FACTS + SEQUENCES
    assert all(re.fullmatch(r"V5: the IRI https://w3id\.org/mpc/ontology/(fact|sequence)/\S+ contains 'MPC'", f)
               for f in lost)


def test_no_process_map_term_or_source_row_changes_and_the_approvals_are_the_changes(b21, built):
    g, rows, approved, term_rows, source_rows = built[:5]
    assert (rows, term_rows, source_rows) == (b21[1], b21[3], b21[4])
    assert len(d.processes(g)) == 556 and none_count(g) == 19
    records = {str(r) for r in d.relationship_records(b21[0])}
    new_to_old = {r["new_iri"]: r["baseline_iri"] for r in rows if r.get("new_iri")}
    subjects = {d.local_id(new_to_old[str(d._direct(b21[0], URIRef(r))[0])]) for r in records
                if r.startswith(d.OLD_FACT)}
    assert approved == b21[2] | records | subjects


def test_the_removals_are_the_direct_triples_in_the_baselines_ids(baseline, built):
    removals = built[6]
    assert len(removals) == len(set(removals)) == FACTS
    base = {f"{d.local_id(str(s))} {d.local_id(str(p))} {d.local_id(str(o))}" for s, p, o in baseline
            if str(p).startswith(str(d.CORE))}
    assert set(removals) <= base


def test_the_built_core_passes_the_release_checks(baseline, built):
    g, rows, approved, term_rows, source_rows, fact_rows, removals = built[:7]
    assert d.nothing_lost(baseline, rows, g) == []
    assert d.terms_moved(baseline, term_rows, g) == []
    assert d.sources_moved(baseline, source_rows, g) == []
    assert d.facts_dispositioned(baseline, fact_rows, g, rows) == []
    assert d.only_approved_changed(baseline, g, rows, approved, IGNORE) == []
    assert d.structure(g) == []
    assert d.evidence(baseline, g, rows) == []
    assert d.relationships_kept(baseline, g, rows, set(removals)) == []
    gone = d.relationships_kept(baseline, g, rows)
    assert len(gone) == FACTS and {f[len("V7: "):-len(" is gone")] for f in gone} == set(removals)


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
    """The owner's rule: no company system name anywhere in the release, the migration map included."""
    terms = [(t, rx) for t, rx, kind in d.read_terms() if kind == "system"]
    for path in sorted(HERE.iterdir()) + [HERE.parents[1] / "migration" / "core-fact-map.csv",
                                          HERE.parents[1] / "migration" / "core-removals.txt"]:
        if path.is_file() and path.suffix in {".md", ".csv", ".py", ".txt"}:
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


def register_figures(graph) -> tuple[int, int, int]:
    """The source register's rows, cited rows and flagged rows, read from sources.csv, as this batch left it: the rows
    a later batch's list added are left out (batch B24, DSBP-DEC-0095, adds 4, and batch B25, DSBP-DEC-0096, 4 more; batch B31,
    DSBP-DEC-0106, adds 11, which only the organization module cites)."""
    later = {"batches/B24-relationships/sources.csv", "batches/B25-relationships-2/sources.csv",
             "batches/B26-relationship-vocabulary/sources.csv", "batches/B29-lane-module/sources.csv",
             "batches/B30-system-module/sources.csv",  # batch B30, DSBP-DEC-0105, adds 13
             "batches/B32-party-module/sources.csv",  # batch B32, DSBP-DEC-0107, adds 11, cited by the party module
             "batches/B31-organization-module/sources.csv",  # batch B31, DSBP-DEC-0106, adds 11, cited by the organization module
             "batches/B36-ehs-processes/sources.csv",  # batch B36, DSBP-DEC-0111, adds 27
             "batches/B37-core-c2-processes/sources.csv",  # batch B37, DSBP-DEC-0112, adds 16
             "batches/B41-hr-it-additions/sources.csv",  # batch B41, DSBP-DEC-0116, adds 5
             "batches/B43-procurement-lubricants/sources.csv",  # batch B43, DSBP-DEC-0118, adds 6
             "batches/B40-finance-tax/sources.csv",  # batch B40, DSBP-DEC-0115, adds 3
             "batches/B50-lact-boundary/sources.csv",  # batch B50, DSBP-DEC-0130, adds 3
             "batches/B42-logistics-operations/sources.csv",
             "batches/B58-commercial-hydrocarbon-lifecycle/sources.csv",
             "batches/B46-transport-lanes/sources.csv",  # batch B46, DSBP-DEC-0126, adds 10
             "batches/B47-handoff-chain/sources.csv",  # batch B47, DSBP-DEC-0127, adds none
             "batches/B48-refining-depth/sources.csv",  # batch B48, DSBP-DEC-0128, adds 9
             "batches/B49-renewable-fuels/sources.csv",  # batch B49, DSBP-DEC-0129, adds 4
             "batches/B34-value-stream-module/sources.csv",
             "batches/B35-kpi-module/sources.csv",
             "batches/B56-core-review-corrections/sources.csv",
             "batches/B57-order-to-cash/sources.csv", "batches/B60-data-product/sources.csv",
             "batches/B33-market-data-module/sources.csv",
             "batches/B61-logical-model/sources.csv",
             "batches/B62-technical-graph/sources.csv", "batches/B63-integration/sources.csv"}
    with (HERE.parents[1] / "registers" / "sources.csv").open(newline="", encoding="utf-8") as fh:
        rows = [r for r in csv.DictReader(fh) if r["listed_in"] not in later and r["key"] not in LATER_KEYS]
    cited = set(graph.objects(None, DCTERMS.source))
    citing_rows = sum(any(URIRef(address) in cited for address in (r["address"], *r["also_cited_as"].split()))
                      for r in rows)
    return len(rows), citing_rows, sum(1 for r in rows if r["flag"])


ANSWERS = len(SOURCES)  # the source author's answers, whose register rows go with the sequences
# rows that a later part of batch B7 added to its own list after this batch: part 16, DSBP-DEC-0099, adds 3, and
# the change that cites them alters no other row's count
LATER_KEYS = {"pbf-10q-q3-2026", "dk-10q-q3-2026", "sun-10q-q3-2026",
              "survey-omg-data-product-ontology"}  # Added to the survey during B60.


def test_the_readme_states_the_counts(built):
    text = readme()
    records = FACTS + SEQUENCES
    order = BY_PREDICATE[("dropped", "precedes", "sibling")] + BY_PREDICATE[("dropped", "triggeredBy", "sibling")]
    across = BY_PREDICATE[("dropped", "precedes", OTHER)] + BY_PREDICATE[("dropped", "triggeredBy", OTHER)]
    ancestor = BY_PREDICATE[("dropped", "governedBy", "ancestor")]
    assert figures(r"V5 falls from N to N", text) == [V5_BEFORE, V5_AFTER] * 2
    assert figures(r"the N canonical facts and the N scoped sequences", text) == [FACTS, SEQUENCES] * 2
    assert figures(r"the baseline's N facts and N sequences", text) == [BASELINE_FACTS, SEQUENCES]
    assert figures(r"removes N direct triples", text) == [FACTS]
    assert figures(r"N facts are held", text) == [HELD]
    assert figures(r"still has N processes, and N still cite nothing", text) == [556, 19]
    assert figures(r"one of the N records carries", text) == [records]
    assert figures(r"the N this batch takes", text) == [records]
    assert figures(r"Dropped \(N\)", text) == [DROPPED]
    assert figures(r"Held \(N\)", text) == [HELD]
    assert figures(r"The N facts held", text) == [HELD]
    assert figures(r"N between two processes under the same parent, and N between processes under different parents",
                   text) == [order, across]
    lv = split(built[7], True)
    assert figures(r"Of those N orders, N sit under the same third-level process", text) == [across, lv[3]]
    assert figures(r"N under the same second-level process, N under the same top process only, and N under different "
                   r"top processes", text) == [lv[2], lv[1], lv[0]]
    held = split(built[7], False)
    assert figures(r"Of the N held facts between processes under different parents, N sit", text) == [
        sum(held.values()), held[3]]
    assert figures(r"The N `governedBy` facts from a process to its own ancestor", text) == [ancestor]
    assert figures(r"the N the author confirmed", text) == [BASES["source-confirmed"]]
    assert figures(r"the N the author assumed", text) == [BASES["reference-model-assumption"]]
    assert figures(r"N are `source-confirmed`", text) == [BASES["source-confirmed"]]
    assert figures(r"N are `reference-model-assumption`", text) == [BASES["reference-model-assumption"]]
    assert figures(r"N of V5's N failures are IRIs", text) == [OLD_HEADER, V5_AFTER]
    assert figures(r"failing on exactly those N without it", text) == [FACTS]
    assert figures(r"the source author's N answers", text) == [ANSWERS]
    n, cited, flagged = register_figures(built[0])
    assert figures(r"from N to N rows, from N to N cited, and from N to N flagged", text) == [
        n + ANSWERS, n, cited + ANSWERS, cited, flagged + ANSWERS, flagged]
    assert figures(r"its N properties or the N scope-unit values", text) == [7, 10]


def test_the_readmes_table_matches_the_dispositions(built):
    rows = [line for line in readme().splitlines() if line.startswith("| ") and "|" in line[2:]]
    table = {c[0]: int(c[1]) for c in ([x.strip() for x in r.strip("|").split("|")] for r in rows) if c[0] in TABLE}
    assert table == TABLE
    t = built[7]
    got = {"dropped, sibling step order": sum(1 for x in t if x["predicate"] in {"precedes", "triggeredBy"}
                                              and x["position"] == "sibling"),
           "dropped, order between processes under different parents": sum(
               1 for x in t if x["predicate"] in {"precedes", "triggeredBy"} and x["position"] == OTHER),
           "dropped, link to its own ancestor": sum(1 for x in t if x["kind"] == "fact"
                                                    and x["position"] == "ancestor"),
           "dropped, scoped sequence": sum(1 for x in t if x["kind"] == "sequence"),
           "held": sum(1 for x in t if x["disposition"] == "held"), "promoted": 0}
    assert got == TABLE


def test_the_decision_row_holds_the_rule_and_the_figures(built):
    text = row(b22.DECISION)
    decision = text.split(" | ")[2]
    assert decision.endswith(" Proposed (delegated under DSBP-DEC-0040), pending the independent review.") or \
        decision.endswith(" Decided (delegated under DSBP-DEC-0040).")
    assert figures(r"V5 falls from N to N", decision) == [V5_BEFORE, V5_AFTER]
    assert figures(r"the N canonical facts and the N scoped sequences", decision) == [FACTS, SEQUENCES]
    assert figures(r"N are dropped", decision) == [DROPPED]
    assert figures(r"The other N facts are held", decision) == [HELD]
    assert figures(r"N processes, N citing nothing", decision) == [556, 19]
    order = BY_PREDICATE[("dropped", "precedes", "sibling")] + BY_PREDICATE[("dropped", "triggeredBy", "sibling")]
    across = BY_PREDICATE[("dropped", "precedes", OTHER)] + BY_PREDICATE[("dropped", "triggeredBy", OTHER)]
    assert figures(r"Of the N records", decision) == [FACTS + SEQUENCES]
    assert figures(r"the N `precedes` and `triggeredBy` facts \(N step orders between siblings and N orders",
                   decision) == [order + across, order, across]
    assert figures(r"the N scoped sequences, as one", decision) == [SEQUENCES]
    assert figures(r"the N `governedBy` facts from a process to its own ancestor", decision) == [
        BY_PREDICATE[("dropped", "governedBy", "ancestor")]]
    assert "the one `governedBy` fact from a process to its own descendant" in decision
    assert figures(r"N of them confirmed by the author", decision) == [BASES["source-confirmed"]]
    assert figures(r"and N the author's assumption", decision) == [BASES["reference-model-assumption"]]
    assert figures(r"the baseline's N facts and N sequences: the N this batch", decision) == [
        BASELINE_FACTS, SEQUENCES, FACTS + SEQUENCES]
    assert figures(r"names the N direct triples", decision) == [FACTS]
    assert figures(r"losing only the N records' IRI failures; the N IRIs left", decision) == [
        FACTS + SEQUENCES, OLD_HEADER]
    n, cited, flagged = register_figures(built[0])
    assert figures(r"the N author's answers", decision) == [ANSWERS]
    assert figures(r"N to N rows, N to N cited, N to N flagged", decision) == [
        n + ANSWERS, n, cited + ANSWERS, cited, flagged + ANSWERS, flagged]
    assert "competency question 39" in decision
    assert "cmsg_" not in text and "Yes, move them" in text and "decision card of 2026-12-01" in text


def test_build_status_states_the_v5_figure():
    status = (HERE.parents[1] / "BUILD-STATUS.md").read_text(encoding="utf-8")
    # Batch B23 (DSBP-DEC-0094) brings V5 to 4, and batch B26 (DSBP-DEC-0097) to 3; the figure this batch left stands
    # as "13 before batch B23".
    assert figures(r"V5's N company-term failures", status) == [3, 3]
    assert figures(r"N before batch B22", status) == [V5_BEFORE, V5_BEFORE]
    assert figures(r"N before batch B23", status) == [V5_AFTER, V5_AFTER]
    assert "--fact-map migration/core-fact-map.csv --removals migration/core-removals.txt" in status
    assert figures(r"each of the N facts and the N scoped sequences", status) == [FACTS, SEQUENCES]
    assert figures(r"the baseline's N facts and N sequences", status) == [BASELINE_FACTS, SEQUENCES]
    assert figures(r"The N facts held", status) == [HELD]
    assert "competency question 39" in status
    assert "4. Extend check V2 to the Step 4 facts before any migration runs. (Done 2026-12-01: batch B22" in status


def test_the_earlier_batches_notes_state_what_remains():
    """The dated notes this batch added to the earlier batches' records: 3 old IRIs remain, V5 counts 13, and the
    records excluded are the 639 facts and 17 sequences."""
    texts = {p: " ".join(p.read_text(encoding="utf-8").split()) for p in sorted(HERE.parent.glob("B*/*"))
             if p.parent != HERE and p.suffix in {".md", ".py"}}
    remain, counts, records = [], [], []
    for text in texts.values():
        for note in re.findall(r"batch B22, DSBP-DEC-0093, excludes[^)]*", text):
            remain += figures(r"so N (?:such IRIs )?remain\b", note)
            counts += figures(r"V5 counts N", note)
            records += figures(r"the N canonical facts and the N scoped sequences", note)
    assert remain == [OLD_HEADER] * 9
    assert counts == [V5_AFTER] * 4
    assert records == [FACTS, SEQUENCES] * 8


# The taxonomy gate ---------------------------------------------------------------------------------------------------

TAXONOMY = HERE.parents[2] / "skills" / "ontology" / "scripts" / "check_taxonomy.py"
KNOWN = HERE / "taxonomy-known.csv"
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


def test_the_core_fails_check_taxonomy_only_where_listed(built, tmp_path):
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


def test_the_known_list_is_b21s():
    assert KNOWN.read_bytes() == (HERE.parent / "B21-source-namespace" / "taxonomy-known.csv").read_bytes()


# The batch's own record: dispositions.csv is what build_candidate.py writes, byte for byte (DSBP-DEC-0050); batch B23's
# test compares the release files (DSBP-DEC-0094) ------------------------------------------------------------------

RELEASE = HERE.parents[1]
OUTPUTS = ["--out", "--map-out", "--approved-out", "--term-map-out", "--source-map-out", "--fact-map-out",
           "--removals-out", "--dispositions-out"]


@pytest.fixture(scope="module")
def fresh_build(tmp_path_factory):
    out = tmp_path_factory.mktemp("fresh")
    paths = {flag: out / flag.strip("-") for flag in OUTPUTS}
    subprocess.run([sys.executable, str(HERE / "build_candidate.py"),
                    *[x for flag, path in paths.items() for x in (flag, str(path))]], check=True, cwd=HERE)
    return paths


def test_the_dispositions_are_what_the_script_writes(fresh_build):
    assert (HERE / "dispositions.csv").read_bytes() == fresh_build["--dispositions-out"].read_bytes()


def test_b3s_approved_list_is_gone():
    assert not (RELEASE / "migration" / "core-b3-approved.txt").exists()
