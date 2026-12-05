"""Tests for batch B24, the first relationship fact restored on public evidence, written before the release files were
rebuilt (validation first, DSBP-DEC-0011).

* `restored.csv` has one row for each restored fact, and is refused when a row breaks a rule, with a tamper test for
  each rule. Each row's sources, companies and quotations are pinned in full, and the fact read and kept held is not
  in it.
* The core is B23's plus, for each restored fact, its direct triple and a fact node naming its ends and predicate,
  citing its sources with `dcterms:source` and carrying the change note, plus a record for each source this batch adds,
  and nothing else. No node carries `dsbp:evidenceRow`.
* The fact map is B23's with each restored fact's row retained under its new IRI; the removals list is B23's less each
  restored triple; the process, term and source maps are B23's; the approved list is B23's plus each node and each
  source record added.
* Check V5 stays at 4; checks V2 (with the term, source and fact maps) to V4 and V6 to V8 pass (V1 is left to its
  pinned test), V2 fails with B23's fact map and V7 passes with B23's removals too; and the taxonomy gate
  (DSBP-DEC-0045) holds with B22's known failures.
* The README, PLAN.md, VOCABULARY.md, the decision row, BUILD-STATUS and the dated notes in B22's README state the
  facts and the figures, each figure computed from the data: the held facts from B22's dispositions less restored.csv,
  the register's figures from registers/sources.csv, the core's from the built core, and PLAN.md's tables from the
  dispositions and the core's hierarchy.
* The release files were what build_candidate.py writes, byte for byte (DSBP-DEC-0050), until batch B25's test took
  that comparison over (DSBP-DEC-0096). This batch's test had taken it over from B23's, which keeps comparing its own
  `removed-passages.csv`.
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
from rdflib import RDF, Literal, URIRef
from rdflib.namespace import DCTERMS, SKOS

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "validation"))
import dsbp_checks as d  # noqa: E402

_spec = importlib.util.spec_from_file_location("b24_build_candidate", HERE / "build_candidate.py")
b24 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(b24)

IGNORE = frozenset({SKOS.notation})
V5 = 4
FACTS = {"DSBP-F-000001": ("DSBP-P-000611", "governedBy", "DSBP-P-000618",
                           "https://w3id.org/mpc/ontology/fact/CM-1-3-7-3--governedBy--CM-1-3-7-4",
                           "CM-1-3-7-3 governedBy CM-1-3-7-4")}
# read and kept held: the sources speak of suspending deliveries or restricting liftings, not of releasing an order
KEPT = ("DSBP-P-000613", "governedBy", "DSBP-P-000618",
        "https://w3id.org/mpc/ontology/fact/CM-1-3-7-3-2--governedBy--CM-1-3-7-4", "CM-1-3-7-3-2 governedBy CM-1-3-7-4")
PSX = "https://www.sec.gov/Archives/edgar/data/1534701/000153470126000006/psx-20251231.htm"
SOURCES = {"DSBP-F-000001": ["vlo-gtc-2014", "wfs-gtc-na", "husky-gtc-2021", "ngl-10k", PSX]}
COMPANIES = {"DSBP-F-000001": ["Valero Energy", "World Fuel Services", "Cenovus Energy", "NGL Energy Partners",
                               "Phillips 66"]}
SUPPORT = {"DSBP-F-000001": {PSX}}
NEW_SOURCES = {"vlo-gtc-2014", "husky-gtc-2021", "wfs-gtc-na", "ngl-10k"}
QUOTES = {
    "DSBP-F-000001": [
        "If sufficient credit for the transactions under the Agreement is not approved by Seller’s credit department, "
        "within seven (7) days before the first delivery date, or thereafter if sufficient credit has been provided and "
        "Buyer either exceeds such credit limit or Seller has reasonable grounds for insecurity as to Buyer’s "
        "creditworthiness or performance hereunder, Seller may, in its reasonable discretion require Buyer to (i) prepay "
        "Seller the full amount according to Seller’s invoice for any deliveries of Product by wire transfer of "
        "immediately available funds at least two (2) Business Days prior to the delivery date, (ii) post an irrevocable "
        "standby letter of credit that meets the requirements of Section 6.2 of these General Terms, or (iii) provide "
        "some other form of credit support reasonably acceptable to Seller. In the event the above requirements have not "
        "been satisfied within the specified time limits, Seller shall have the option of terminating the Agreement and/or "
        "suspending its performance under the Agreement until the other Party provides such payment.",
        "Any individual transaction not requiring cash in advance shall require credit approval by WFS, which credit "
        "WFS may grant or refuse",
        "Seller may, from time to time, provide a line of credit to Buyer. Seller has absolute discretion to revoke or "
        "reduce any line of credit provided to Buyer, at any time and for any reason without notice.",
        "If Seller reasonably determines that the line of credit provided by Seller to Buyer is insufficient at any time "
        "and for any reason (and if Seller does not elect its remedy in the previous sentence), Seller may, at its sole "
        "and unfettered discretion, immediately require Buyer to provide Performance Assurance.",
        "Seller may immediately suspend deliveries to Buyer pending receipt of any required Performance Assurance.",
        "Procedures and limits for managing credit risk are specified in our credit policy.",
        "Credit risk is monitored daily and exposure is minimized through customer deposits, letters of credit, "
        "monitoring customer receivables relative to previously-approved credit limits, restrictions on product "
        "liftings, entering into master netting agreements that allow for offsetting counterparty receivable and payable "
        "balances for certain transactions, reviewing the receivable aging and suspending sales to customers that have "
        "not timely paid outstanding invoices.",
        "We assess each counterparty’s ability to pay for the products we sell by conducting a credit review.",
        "A credit limit is established for each counterparty based on the outcome of this review."],
}
# triples a node adds: its type, 3 ends and the change note, plus one dcterms:source for each source
NODE_TRIPLES = {f: 5 + len(SOURCES[f]) for f in FACTS}
SOURCE_TRIPLES = 5 * len(NEW_SOURCES) + 2  # type, title, publisher, version, access date; 2 with an issue date
ADDED = len(FACTS) + sum(NODE_TRIPLES.values()) + SOURCE_TRIPLES


@pytest.fixture(scope="module")
def baseline():
    return d.load(d.BASELINE_CORE)


@pytest.fixture(scope="module")
def b23():
    return b24.B23.build()


@pytest.fixture(scope="module")
def built():
    return b24.build()


@pytest.fixture(scope="module")
def restored():
    return b24.read_restored()


def node(f: str) -> URIRef:
    return URIRef(b24.FACT + f)


def proc(x: str) -> URIRef:
    return URIRef(d.NEW_PROC + x)


# The list -----------------------------------------------------------------------------------------------------------

def test_one_row_for_each_restored_fact_with_its_ends_sources_and_quotes(restored):
    assert {r["fact_id"]: (r["subject"], r["predicate"], r["object"], r["baseline_iri"]) for r in restored} == {
        f: v[:4] for f, v in FACTS.items()}
    for r in restored:
        assert b24.source_keys(r) == SOURCES[r["fact_id"]]
        assert list(b24.companies(r).values()) == COMPANIES[r["fact_id"]]
        assert set(b24._split(r["support"])) == SUPPORT[r["fact_id"]]
        assert b24.QUOTE.findall(r["evidence"]) == QUOTES[r["fact_id"]]
        counted = len(b24.counted_companies(r))
        assert counted >= b24.MIN_COMPANIES
        assert figures(r"N independent companies", r["term_check"]) == [counted]
    assert KEPT[3] not in {r["baseline_iri"] for r in restored}
    assert KEPT[3] in b24.held_facts()


def test_the_sources_are_the_four_read_for_this_batch():
    sources = b24.read_sources()
    assert set(sources) == NEW_SOURCES
    assert {s["access_date"] for s in sources.values()} == {"2026-12-01"}
    assert all(s["url"].startswith("https://") for s in sources.values())


def write(tmp_path, rows: list[dict]) -> Path:
    path = tmp_path / "restored.csv"
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=b24.COLUMNS, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    return path


F1 = "DSBP-F-000001"


@pytest.mark.parametrize("fid, change, message", [
    (F1, lambda r: r.update(fact_id="F-1"), "neutral ID"),
    (F1, lambda r: r.update(baseline_iri=r["baseline_iri"].replace("CM-1-3-7-3-", "CM-1-3-7-2-")),
     "not a fact B22 held"),
    (F1, lambda r: r.update(predicate="enabledBy"), "not those of the fact"),
    (F1, lambda r: r.update(object="DSBP-P-000619"), "not those of the fact"),
    (F1, lambda r: r.update(sources=r["sources"] + "; somewhere"), "neither a key"),
    (F1, lambda r: r.update(companies="Valero Energy; World Fuel Services"), "one company for each source"),
    (F1, lambda r: r.update(support="vlo-10k"), "support must be one of"),
    (F1, lambda r: r.update(companies="Valero Energy; Valero Energy; Valero Energy; NGL Energy Partners; Phillips 66"),
     "3 or more independent companies"),
    (F1, lambda r: r.update(support=r["support"] + "; husky-gtc-2021; ngl-10k"), "3 or more independent companies"),
    (F1, lambda r: r.update(evidence=" || ".join(r["evidence"].split(" || ")[:4])), "needs a quotation"),
    (F1, lambda r: r.update(evidence=r["evidence"] + ' || vlo-10k, Item 7A: "credit"'), "needs a quotation"),
    (F1, lambda r: r.update(term_check=" "), "term-by-term"),
])
def test_a_broken_row_is_refused(restored, tmp_path, fid, change, message):
    rows = [dict(r) for r in restored]
    change(next(r for r in rows if r["fact_id"] == fid))
    with pytest.raises(ValueError, match=message):
        b24.read_restored(write(tmp_path, rows))


def test_a_repeated_fact_is_refused(restored, tmp_path):
    rows = [dict(r) for r in restored] + [dict(restored[0], baseline_iri=KEPT[3], subject=KEPT[0])]
    with pytest.raises(ValueError, match="neutral ID"):
        b24.read_restored(write(tmp_path, rows))
    rows = [dict(r) for r in restored] + [dict(restored[0], fact_id="DSBP-F-000002")]
    with pytest.raises(ValueError, match="restored twice"):
        b24.read_restored(write(tmp_path, rows))


def test_a_source_key_shared_with_an_earlier_list_is_refused(tmp_path):
    path = tmp_path / "sources.csv"
    text = (HERE / "sources.csv").read_text(encoding="utf-8").replace("ngl-10k,", "psx-10k,")
    path.write_text(text, encoding="utf-8")
    with pytest.raises(ValueError, match="also a key of an earlier list"):
        b24.read_sources(path)


def test_a_row_that_does_not_match_b23s_core_is_refused(b23, restored):
    g = rdflib.Graph()
    for t in b23[0]:
        g.add(t)
    sources = b24.read_sources()
    first = restored[0]
    g.add((proc(first["subject"]), d.DSBP.governedBy, proc(first["object"])))
    with pytest.raises(ValueError, match="already in B23's core"):
        b24.apply(g, restored[:1], sources, b23[5], b23[6])
    with pytest.raises(ValueError, match="removals do not list"):
        b24.apply(b24.B23.build()[0], restored[:1], sources, b23[5], [])


# The core ------------------------------------------------------------------------------------------------------------

def test_each_fact_has_its_direct_triple_and_a_node_citing_its_sources(built):
    g = built[0]
    assert (proc(KEPT[0]), d.DSBP[KEPT[1]], proc(KEPT[2])) not in g
    for f, (s, p, o, _, _) in FACTS.items():
        n = node(f)
        assert (proc(s), d.DSBP[p], proc(o)) in g
        assert set(g.predicate_objects(n)) - {(DCTERMS.source, x) for x in g.objects(n, DCTERMS.source)} == {
            (RDF.type, d.DSBP.CanonicalFact), (d.DSBP.factSubject, proc(s)), (d.DSBP.factPredicate, d.DSBP[p]),
            (d.DSBP.factObject, proc(o)), (SKOS.changeNote, Literal(b24.NOTE, lang="en"))}
        cited = {str(x) for x in g.objects(n, DCTERMS.source)}
        sources = b24.read_sources()
        assert cited == {sources[k]["url"] if k in sources else k for k in SOURCES[f]}
        for x in cited:
            assert g.value(URIRef(x), d.DSBP.accessDate) is not None
        assert g.value(n, d.DSBP.evidenceRow) is None


def test_only_the_facts_nodes_and_source_records_are_added(b23, built):
    added, removed = set(built[0]) - set(b23[0]), set(b23[0]) - set(built[0])
    assert removed == set()
    assert len(added) == ADDED
    sources = {URIRef(s["url"]) for s in b24.read_sources().values()}
    nodes = {node(f) for f in FACTS}
    directs = {(proc(s), d.DSBP[p], proc(o)) for s, p, o, _, _ in FACTS.values()}
    assert {t for t in added if t not in directs} == {t for t in added if t[0] in nodes | sources}


def test_the_maps_and_the_approvals(b23, built):
    assert built[1] == b23[1] and built[3] == b23[3] and built[4] == b23[4]
    old = {r["baseline_iri"]: r for r in b23[5]}
    new = {r["baseline_iri"]: r for r in built[5]}
    assert set(old) == set(new)
    changed = {k for k in old if old[k] != new[k]}
    assert changed == {v[3] for v in FACTS.values()}
    for f, v in FACTS.items():
        assert new[v[3]]["status"] == "retained" and new[v[3]]["new_iri"] == str(node(f))
        assert new[v[3]]["note"].startswith(f"restored as {f} on public evidence: ")
        assert new[v[3]]["note"].endswith("(DSBP-DEC-0095)")
    assert set(b23[6]) - set(built[6]) == {v[4] for v in FACTS.values()}
    assert set(built[6]) < set(b23[6])
    assert new[KEPT[3]] == old[KEPT[3]] and new[KEPT[3]]["status"] == "excluded" and KEPT[4] in built[6]
    sources = {s["url"] for s in b24.read_sources().values()}
    assert built[2] - b23[2] == {str(node(f)) for f in FACTS} | sources


def test_v5_stays_at_four(built):
    assert len(d.company_neutral(built[0])) == V5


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


def test_v2_fails_with_b23s_fact_map_and_v7_needs_no_new_removal(baseline, b23, built):
    fails = d.facts_dispositioned(baseline, b23[5], built[0], built[1])
    assert sorted(fails) == sorted(f"V2: fact {d.local_id(v[3])} is excluded but its direct triple is still in the "
                                   f"candidate" for v in FACTS.values())
    assert d.relationships_kept(baseline, built[0], built[1], set(b23[6])) == []


def test_v3_fails_without_the_approvals(baseline, b23, built):
    fails = d.only_approved_changed(baseline, built[0], built[1], b23[2], IGNORE)
    assert {f.split()[1] for f in fails} >= {str(node(f)) for f in FACTS}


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
DISPOSITIONS = HERE.parent / "B22-fact-dispositions" / "dispositions.csv"
REGISTER = HERE.parents[1] / "registers" / "sources.csv"
LISTED_IN = "batches/B24-relationships/sources.csv"
# the register as this batch left it: the rows a later batch's list added are left out (batch B25, DSBP-DEC-0096,
# adds 4, which cite no row of this batch's or an earlier list; batch B26, DSBP-DEC-0097, adds 2 more, which do not either)
# batch B29, DSBP-DEC-0102, adds 1, which the lane module cites, not the core; batch B36, DSBP-DEC-0111, adds 27, and
# its citations of two earlier rows, already cited, change no count here; batch B37, DSBP-DEC-0112, adds 16, and
# cites 8 earlier rows, all already cited; batch B32, DSBP-DEC-0107, adds 11, which the party module cites, not the core;
# batch B41, DSBP-DEC-0116, adds 5, which only its new processes cite;
# batch B31, DSBP-DEC-0106, adds 11, which only the organization module cites;
# batch B48, DSBP-DEC-0128, adds 9, and cites 3 earlier rows, all already cited;
# batch B49, DSBP-DEC-0129, adds 4, and cites 7 rows already cited
LATER = {"batches/B25-relationships-2/sources.csv", "batches/B26-relationship-vocabulary/sources.csv",
         "batches/B29-lane-module/sources.csv", "batches/B30-system-module/sources.csv",
         "batches/B31-organization-module/sources.csv",
         "batches/B32-party-module/sources.csv", "batches/B36-ehs-processes/sources.csv",
         "batches/B37-core-c2-processes/sources.csv",
         "batches/B41-hr-it-additions/sources.csv",
         "batches/B43-procurement-lubricants/sources.csv",  # batch B43, DSBP-DEC-0118, adds 6
         "batches/B40-finance-tax/sources.csv",  # batch B40, DSBP-DEC-0115, adds 3
         "batches/B50-lact-boundary/sources.csv",  # batch B50, DSBP-DEC-0130, adds 3
         "batches/B46-transport-lanes/sources.csv",  # batch B46, DSBP-DEC-0126, adds 10
         "batches/B47-handoff-chain/sources.csv",  # batch B47, DSBP-DEC-0127, adds none
         "batches/B48-refining-depth/sources.csv",  # batch B48, DSBP-DEC-0128, adds 9
         "batches/B49-renewable-fuels/sources.csv",  # batch B49, DSBP-DEC-0129, adds 4
         "batches/B34-value-stream-module/sources.csv",
         "batches/B35-kpi-module/sources.csv",
         "batches/B56-core-review-corrections/sources.csv",
         "batches/B57-order-to-cash/sources.csv"}
# rows that a later part of batch B7 added to its own list after this batch: part 16, DSBP-DEC-0099, adds 3, and
# the change that cites them alters no other row's count
LATER_KEYS = {"pbf-10q-q3-2026", "dk-10q-q3-2026", "sun-10q-q3-2026"}
# citations of Phillips 66's 10-K that a later batch adds: batch B37, DSBP-DEC-0112, cites it on 4 new processes and
# on DSBP-P-000688; batch B49, DSBP-DEC-0129, cites it on 3 new processes
LATER_PSX = 8
# processes that cite the Phillips 66 10-K since batch B40, DSBP-DEC-0115 (its Operational Accounting wording and two
# new processes)
LATER_PSX_B40 = {"DSBP-P-000632", "DSBP-P-000772", "DSBP-P-000775"}
CQ39 = ("dependsOnOutputOf", "informedBy")  # with triggeredBy, which has no held fact


def later_psx_citations() -> int:
    """The processes a later batch adds that cite Phillips 66's annual report, besides LATER_PSX's: batch B41,
    DSBP-DEC-0116."""
    with (HERE.parent / "B41-hr-it-additions" / "expected-changes.csv").open(encoding="utf-8") as fh:
        return sum("psx-10k" in [k.strip() for k in r["sources"].split(";")] for r in csv.DictReader(fh))


def figures(pattern: str, text: str) -> list[int]:
    """Every figure the pattern finds, read as a whole number on word boundaries, so a digit put in front fails."""
    found = re.findall(pattern.replace("N", NUM), text)
    return [int(x.replace(",", "")) for m in found for x in (m if isinstance(m, tuple) else (m,))]


def flat(path: Path) -> str:
    """A file's text with its line breaks and runs of spaces read as one space."""
    return " ".join(path.read_text(encoding="utf-8").split())


def readme() -> str:
    return flat(HERE / "README.md")


def row(ident: str) -> str:
    register = (HERE.parents[1] / "registers" / "decision-register.md").read_text(encoding="utf-8")
    return next(line for line in register.splitlines() if line.startswith(f"| {ident} |"))


@pytest.fixture(scope="module")
def counts(built, restored):
    """The figures the records state, each read from the data."""
    with DISPOSITIONS.open(newline="", encoding="utf-8") as fh:
        dispositions = list(csv.DictReader(fh))
    held = [r for r in dispositions if r["disposition"] == "held"]
    with REGISTER.open(newline="", encoding="utf-8") as fh:
        register = [r for r in csv.DictReader(fh) if r["listed_in"] not in LATER and r["key"] not in LATER_KEYS]
    new = [r for r in register if r["listed_in"] == LISTED_IN]
    psx = next(r for r in register if r["address"] == PSX)
    # The register covers the current ontology. B24's figure covers only the core.
    modules = HERE.parents[1] / "ontology"
    current_core = set(d.load(d.WORKING_CORE).subjects(DCTERMS.source, URIRef(PSX)))
    companion_citations = {
        subject for path in modules.glob("*/*.ttl")
        if path.stem == path.parent.name and path.parent.name != "core"
        for subject in d.load(path).subjects(DCTERMS.source, URIRef(PSX))
    } - current_core
    g = built[0]
    procs = d.processes(g)
    restored_ids = {r["baseline_iri"] for r in restored}
    assert restored_ids <= {r["record"] for r in held}
    companies = {len(b24.counted_companies(r)) for r in restored}
    assert len(companies) == 1
    return {
        "excluded": sum(r["kind"] == "fact" for r in dispositions),
        "held": len(held),
        "no_evidence": sum(r["reason"].startswith("no public evidence recorded") for r in held),
        "restored": len(restored),
        "stay": len(held) - len(restored_ids),
        "companies": companies.pop(),
        "cq39": sum(r["predicate"] in CQ39 for r in held),
        "rows": len(register), "cited": sum(int(r["cited_by"]) > 0 for r in register),
        "new_rows": len(new), "new_cited": sum(int(r["cited_by"]) > 0 for r in new),
        "psx": int(psx["cited_by"]) - LATER_PSX - later_psx_citations() - len(LATER_PSX_B40) - len(companion_citations),
        "psx_new": sum(PSX in b24.source_keys(r) for r in restored),
        "processes": len(procs), "uncited": sum((p, DCTERMS.source, None) not in g for p in procs),
        "nodes": len(set(g.subjects(RDF.type, d.DSBP.CanonicalFact))),
        "directs": sum(1 for s, p, o in g if s in procs and o in procs and p in {d.DSBP[x] for x in b24.HELD}),
    }


def test_the_figures_hold_together(counts):
    assert counts["new_rows"] == counts["new_cited"] == len(NEW_SOURCES)
    assert counts["nodes"] == counts["directs"] == counts["restored"] == len(FACTS)


def test_the_readme_states_the_facts_and_figures(counts):
    text, c = readme(), counts
    for f, (s, p, o, _, _) in FACTS.items():
        assert f"{f} | {s} " in text and f"{p} {o}" in text
    assert figures(r"held N of them until a public source", text) == [c["held"]]
    assert figures(r"support N Marketing fact, which this batch restores", text) == [c["restored"]]
    assert figures(r"`sources.csv` lists the N sources this batch adds", text) == [c["new_rows"]]
    assert figures(r"\| N companies: vlo-gtc-2014", text) == [c["companies"]]
    assert "is cited as support and not counted" in text
    assert figures(r"The fact map's N row turns", text) == [c["restored"]]
    assert figures(r"the removals list loses its N direct triple; the approved list gains the N node and the N source "
                   r"records", text) == [c["restored"], c["restored"], c["new_rows"]]
    assert figures(r"grows from N to N rows, and the core cites N of them, up from N", text) == [
        c["rows"] - c["new_rows"], c["rows"], c["cited"], c["cited"] - c["new_cited"]]
    assert figures(r"count of citations rises from N to N", text) == [c["psx"] - c["psx_new"], c["psx"]]
    assert figures(r"The core gains N triples: N direct triple, N on the N node and N on the N source records", text) == [
        ADDED, len(FACTS), sum(NODE_TRIPLES.values()), len(FACTS), SOURCE_TRIPLES, len(NEW_SOURCES)]
    assert figures(r"It still has N processes, N citing nothing", text) == [c["processes"], c["uncited"]]
    assert figures(r"N held facts remain", text) == [c["stay"]]
    assert figures(r"V5 stays at N", text) == [V5, V5]
    assert "the restored fact is `governedBy`, so the query still finds nothing" in text
    assert f"{KEPT[0]} Allocate & Release Order governedBy {KEPT[2]} stays held" in text
    assert figures(r"exactly the N direct triple, the N node and the N source records", text) == [
        c["restored"], c["restored"], c["new_rows"]]
    assert figures(r"except the N fact-map row and the N removal, and the approved list is B23's plus the N node and "
                   r"the N sources", text) == [c["restored"], c["restored"], c["restored"], c["new_rows"]]
    assert figures(r"Restoring N fact ahead of the rest of Marketing", text) == [c["restored"]]
    assert "The author chose to restore it" in text
    for k in NEW_SOURCES:
        assert k in text


def test_the_plan_states_the_figures(counts, built):
    text, c = flat(HERE / "PLAN.md"), counts
    assert figures(r"N Marketing fact on order fulfilment and credit passed", text) == [c["restored"]]
    assert figures(r"N held facts remain", text) == [c["stay"]]
    assert figures(r"excluded all N of 1.2's process-to-process facts", text) == [c["excluded"]]
    assert figures(r"N of them are held in", text) == [c["held"]]
    assert figures(r"N carry the same reason", text) == [c["no_evidence"]]
    assert figures(r"The tables below describe those N", text) == [c["held"]]
    assert figures(r"through the N held `dependsOnOutputOf` and `informedBy`", text) == [c["cq39"]]
    assert "The fact this batch restores is `governedBy`, so CQ 39's graph part still finds nothing." in text
    assert figures(r"Marketing credit: N restored", text) == [c["restored"]]
    assert figures(r"N companies state the link", text) == [c["companies"]]
    assert f"| {KEPT[0]} Allocate & Release Order governedBy {KEPT[2]} Manage Credit & Risk |" in text
    assert "The author chose to restore DSBP-F-000001 ahead of the rest of group 5" in text
    assert "coordinator" not in text


def plan_table(header: str) -> list[list[str]]:
    """The rows of PLAN.md's table under the given header row, each as its cells."""
    lines = (HERE / "PLAN.md").read_text(encoding="utf-8").splitlines()
    start = lines.index(header) + 2
    rows = []
    for line in lines[start:]:
        if not line.startswith("|"):
            break
        rows.append([x.strip() for x in line.strip("|").split("|")])
    return rows


def areas(g: rdflib.Graph) -> dict[str, str]:
    """Each process's area: its ancestor two levels below the root of the process scheme, by label."""
    out = {}
    for p in d.processes(g):
        x = p
        while d.level(g, x) > 2:
            x = g.value(x, SKOS.broader)
        out[d.local_id(str(p))] = str(g.value(x, SKOS.prefLabel))
    return out


def test_the_plans_tables_are_b22s_held_facts(built):
    import collections
    with DISPOSITIONS.open(newline="", encoding="utf-8") as fh:
        held = [r for r in csv.DictReader(fh) if r["disposition"] == "held"]
    by_predicate = collections.Counter(r["predicate"] for r in held)
    table = plan_table("| Predicate | Held | What the source must say |")
    assert {r[0]: int(r[1]) for r in table} == {p: by_predicate[p] for p in (*b24.HELD, "precedes", "triggeredBy")}

    area = areas(built[0])
    pairs = collections.Counter((area[r["subject"]], area[r["object"]]) for r in held)
    table = plan_table("| Subject area | Object area | Held |")
    listed = {}
    for a, b, n in table[:-2]:
        listed[(a, a if b == "same" else b)] = int(n)
    assert all(pairs[k] == n for k, n in listed.items())
    assert listed == dict(pairs.most_common(len(listed)))
    other, total = table[-2], table[-1]
    assert figures(r"N other pairs", other[0]) == [len(pairs) - len(listed)]
    assert int(other[2]) == sum(n for k, n in pairs.items() if k not in listed)
    assert total[2] == f"**{len(held)}**"

    groups = collections.Counter((r["predicate"], area[r["subject"]], area[r["object"]]) for r in held)
    table = plan_table("| Predicate | Area pair | Held |")
    for p, pair, n in table:
        if pair.endswith(", within"):
            a = b = pair[: -len(", within")]
        else:
            a, b = pair.split(" to ")
        assert groups[(p, a, b)] == int(n), (p, pair)
    assert [int(r[2]) for r in table] == sorted((int(r[2]) for r in table), reverse=True)
    assert min(int(r[2]) for r in table) >= sorted(groups.values(), reverse=True)[len(table)]

    text = flat(HERE / "PLAN.md")
    assert figures(r"### 5. Marketing \(N facts, the largest group\)", text) == [pairs[("Marketing", "Marketing")]]
    cross = pairs[("Supply & Trading", "Planning, Scheduling & Optimization")] + \
        pairs[("Planning, Scheduling & Optimization", "Supply & Trading")]
    assert figures(r"Supply & Trading and Planning, Scheduling & Optimization \(N facts\)", text) == [cross]


def test_the_vocabulary_describes_the_core_as_it_is(counts):
    text = flat(HERE / "VOCABULARY.md")
    assert figures(r"the core now holds N direct relationship triple between processes \(`governedBy`\), N fact node",
                   text) == [counts["directs"], counts["nodes"]]
    assert "DSBP-DEC-0040 does not delegate a deprecation" in text
    assert "so the first restored fact uses them" not in text
    assert "The restored fact's node is an instance waiting on this answer." in text


def test_the_decision_row_holds_the_facts_and_figures(counts):
    text, c = row(b24.DECISION), counts
    decision = text.split(" | ")[2]
    assert decision.endswith(" Proposed (delegated under DSBP-DEC-0040), pending the independent review.") or \
        decision.endswith(" Decided (delegated under DSBP-DEC-0040).")
    for f, (s, p, o, _, _) in FACTS.items():
        assert f in decision and s in decision and o in decision
    assert figures(r"restores N of the N facts batch B22 held", decision) == [c["restored"], c["held"]]
    assert figures(r"on N companies whose quoted text names both kinds of work and the link", decision) == [
        c["companies"]]
    assert "so it is cited as support and not counted" in decision
    assert figures(r"The N new sources get records", decision) == [c["new_rows"]]
    assert figures(r"The fact map's N row is retained under the new IRI, the removals list loses the N direct triple, "
                   r"and the approved list gains the N node and the N source records", decision) == [
        c["restored"], c["restored"], c["restored"], c["new_rows"]]
    assert figures(r"grows from N to N rows, N of them cited", decision) == [
        c["rows"] - c["new_rows"], c["rows"], c["cited"]]
    assert figures(r"The core gains N triples and still has N processes, N citing nothing; V5 stays at N", decision) == [
        ADDED, c["processes"], c["uncited"], V5]
    assert f"{KEPT[0]} (Allocate & Release Order) governedBy {KEPT[2]} was read and stays held" in decision
    assert figures(r"N stay held", decision) == [c["stay"]]
    assert figures(r"Restoring N fact ahead of the rest of Marketing", decision) == [c["restored"]]
    assert "restored.csv" in decision and "sources.csv" in decision
    assert "each deprecation or drop among them" in text.split(" | ")[3]


def test_build_status_records_the_batch(counts):
    status, c = flat(HERE.parents[1] / "BUILD-STATUS.md"), counts
    assert "B24 applied on top (DSBP-DEC-0095, " in status
    assert "V5's 3 company-term failures" in status  # 4 until batch B26 (DSBP-DEC-0097) took it to 3
    assert figures(r"N of the N held relationship facts, the first, comes back on the public disclosures of N "
                   r"independent companies", status) == [c["restored"], c["held"], c["companies"]]
    assert figures(r"N stay held, order release governedBy Manage Credit & Risk among them", status) == [c["stay"]]
    assert figures(r"batch B24, DSBP-DEC-0095, restores N of them, a `governedBy` fact, on public evidence, so the core "
                   r"states N relationship between processes; N stay held", status) == [
        c["restored"], c["directs"], c["stay"]]
    assert "question 39's query, which reads `dependsOnOutputOf`, `triggeredBy` and `informedBy`, still finds nothing" \
        in status


def test_b22s_dated_notes_state_what_remains(counts):
    text, c = flat(HERE.parent / "B22-fact-dispositions" / "README.md"), counts
    assert figures(r"adds N rows for the sources of the N fact it restores, all cited", text) == [
        c["new_rows"], c["restored"]]
    assert c["new_cited"] == c["new_rows"]
    assert figures(r"restores N of them, a `governedBy` fact, on public evidence; N stay held and question 39's query "
                   r"still finds nothing", text) == [c["restored"], c["stay"]]


# The taxonomy gate ---------------------------------------------------------------------------------------------------

TAXONOMY = HERE.parents[2] / "skills" / "ontology" / "scripts" / "check_taxonomy.py"
KNOWN = HERE.parent / "B22-fact-dispositions" / "taxonomy-known.csv"
DSBP = "https://w3id.org/ds-bp/ontology/"
CODE_PROPERTIES = (DSBP + "evidenceRow", DSBP + "sourceRow", str(DCTERMS.identifier))


def test_the_core_fails_check_taxonomy_only_where_b22s_list_says(built, tmp_path):
    path = tmp_path / "candidate.ttl"
    built[0].serialize(path, format="turtle")
    out = subprocess.run([sys.executable, str(TAXONOMY), *(f"--code-property={c}" for c in CODE_PROPERTIES),
                          str(path)], capture_output=True, text=True)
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
