"""Tests for batch B25, a second relationship fact restored on public evidence, written before the release files were
rebuilt (validation first, DSBP-DEC-0011).

* `restored.csv` has one row for each restored fact, and is refused when a row breaks one of batch B24's rules, with a
  tamper test for each rule, or uses a fact ID or a held fact B24 already restored. The row's sources, companies and
  quotations are pinned in full, and the fact read and kept held is not in it.
* The core is B24's plus, for each restored fact, its direct triple and a fact node naming its ends and predicate,
  citing its sources with `dcterms:source` and carrying the change note, plus a record for each source this batch adds,
  and nothing else. No node carries `dsbp:evidenceRow`.
* The fact map is B24's with each restored fact's row retained under its new IRI; the removals list is B24's less each
  restored triple; the process, term and source maps are B24's; the approved list is B24's plus each node and each
  source record added.
* Check V5 stays at 4; checks V2 (with the term, source and fact maps) to V4 and V6 to V8 pass (V1 is left to its
  pinned test), V2 fails with B24's fact map and V7 passes with B24's removals too; and the taxonomy gate
  (DSBP-DEC-0045) holds with B22's known failures.
* The README, the decision row, BUILD-STATUS and the dated notes in B22's and B24's records state the facts and the
  figures, each figure computed from the data: the held facts from B22's dispositions less both batches' restored.csv,
  the register's figures from registers/sources.csv, and the core's from the built core.
* The release files are what build_candidate.py writes, byte for byte (DSBP-DEC-0050). This batch's test takes that
  comparison over from B24's.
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

_spec = importlib.util.spec_from_file_location("b25_build_candidate", HERE / "build_candidate.py")
b25 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(b25)

IGNORE = frozenset({SKOS.notation})
V5 = 4
FACTS = {"DSBP-F-000002": ("DSBP-P-000574", "governedBy", "DSBP-P-000618",
                           "https://w3id.org/mpc/ontology/fact/CM-1-3-6-6--governedBy--CM-1-3-7-4",
                           "CM-1-3-6-6 governedBy CM-1-3-7-4")}
# read and kept held: the 10-Ks state a condition on the write-off (requires), not an output it consumes
KEPT = ("DSBP-P-000649", "dependsOnOutputOf", "DSBP-P-000648",
        "https://w3id.org/mpc/ontology/fact/CM-1-3-8-3-3--dependsOnOutputOf--CM-1-3-8-3-2",
        "CM-1-3-8-3-3 dependsOnOutputOf CM-1-3-8-3-2")
SOURCES = {"DSBP-F-000002": ["pilot-titan-terms", "maverik-xfleet", "fleetcor-caseys-mc", "wex-exxonmobil-universal"]}
COMPANIES = {"DSBP-F-000002": ["Pilot Travel Centers", "Maverik", "FLEETCOR", "WEX"]}
SUPPORT = {"DSBP-F-000002": set()}
NEW_SOURCES = {"pilot-titan-terms", "maverik-xfleet", "fleetcor-caseys-mc", "wex-exxonmobil-universal"}
QUOTES = {
    "DSBP-F-000002": [
        "any credit is provided to Customer under this Card, which shall be exclusively provided by Pilot.",
        "Pilot may in its sole discretion extend credit through this program to Customer and Signer",
        "Account Users can make purchases on the Account up to the credit limit that is assigned by Issuer.",
        "suspend an Account or refuse to authorize any Transaction",
        "plus the outstanding balance (including Transactions authorized but not yet posted) exceeds the Account’s limit.",
        "Maverik will notify Company of the Credit Limit assigned to the Account.",
        "Company shall ensure that the balance of the Account does not exceed the assigned Credit Limit.",
        "Maverik has sole discretion to determine whether to extend credit to Company.",
        "Maverik may suspend an Account or refuse to authorize any Transaction in its sole discretion for any reason",
        "(b) the amount of the Transaction plus the outstanding balance (including Transactions authorized but not yet "
        "posted) exceeds the Credit Limit.",
        "FLEETCOR and we and our and us mean FLEETCOR Technologies Operating Company, LLC, a Louisiana limited liability "
        "company.",
        "Credit/Spend Limit means the maximum amount of credit that we will extend to your Account.",
        "We may increase or decrease this Credit/Spend Limit at any time with or without providing notice to you.",
        "Additionally, if your Account is over the Credit/Spend Limit or delinquent, we may decline to authorize "
        "additional transactions.",
        "Card Program: ExxonMobil Universal",
        "Issuer may in its sole discretion extend credit and establish Accounts.",
        "Issuer will inform Company of the Credit Limit assigned to the Account.",
        "Issuer may suspend an Account or refuse to authorize any Transaction in its sole discretion for any reason",
        "(b) the amount of the Transaction plus the outstanding balance (including Transactions authorized but not yet "
        "posted) exceed the Credit Limit."],
}
# triples a node adds: its type, 3 ends and the change note, plus one dcterms:source for each source
NODE_TRIPLES = {f: 5 + len(SOURCES[f]) for f in FACTS}
SOURCE_TRIPLES = 5 * len(NEW_SOURCES) + 1  # type, title, publisher, version, access date; 1 with an issue date
ADDED = len(FACTS) + sum(NODE_TRIPLES.values()) + SOURCE_TRIPLES


@pytest.fixture(scope="module")
def baseline():
    return d.load(d.BASELINE_CORE)


@pytest.fixture(scope="module")
def b24():
    return b25.B24.build()


@pytest.fixture(scope="module")
def built():
    return b25.build()


@pytest.fixture(scope="module")
def restored():
    return b25.read_restored()


def node(f: str) -> URIRef:
    return URIRef(b25.FACT + f)


def proc(x: str) -> URIRef:
    return URIRef(d.NEW_PROC + x)


# The list -----------------------------------------------------------------------------------------------------------

def test_one_row_for_each_restored_fact_with_its_ends_sources_and_quotes(restored):
    assert {r["fact_id"]: (r["subject"], r["predicate"], r["object"], r["baseline_iri"]) for r in restored} == {
        f: v[:4] for f, v in FACTS.items()}
    for r in restored:
        assert b25.source_keys(r) == SOURCES[r["fact_id"]]
        assert list(b25.companies(r).values()) == COMPANIES[r["fact_id"]]
        assert set(b25._split(r["support"])) == SUPPORT[r["fact_id"]]
        assert b25.QUOTE.findall(r["evidence"]) == QUOTES[r["fact_id"]]
        counted = len(b25.counted_companies(r))
        assert counted >= b25.MIN_COMPANIES
        assert figures(r"N independent companies", r["term_check"]) == [counted]
        assert "each itself authorizes transactions and extends the credit on the fuel card" in r["term_check"]
        assert "3 of the 4 texts share ancestry" in r["term_check"]
    assert KEPT[3] not in {r["baseline_iri"] for r in restored}
    assert KEPT[3] in b25.B24.held_facts()
    assert KEPT[3] not in {r["baseline_iri"] for r in b25.B24.read_restored()}


def test_the_sources_are_the_four_read_for_this_batch():
    sources = b25.read_sources()
    assert set(sources) == NEW_SOURCES
    assert {s["access_date"] for s in sources.values()} == {"2026-12-01"}
    assert all(s["url"].startswith("https://") for s in sources.values())


def write(tmp_path, rows: list[dict]) -> Path:
    path = tmp_path / "restored.csv"
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=b25.COLUMNS, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    return path


F2 = "DSBP-F-000002"
B24_FACT = "https://w3id.org/mpc/ontology/fact/CM-1-3-7-3--governedBy--CM-1-3-7-4"


@pytest.mark.parametrize("fid, change, message", [
    (F2, lambda r: r.update(fact_id="F-2"), "neutral ID"),
    (F2, lambda r: r.update(baseline_iri=r["baseline_iri"].replace("CM-1-3-6-6-", "CM-1-3-6-5-")),
     "not a fact B22 held"),
    (F2, lambda r: r.update(predicate="enabledBy"), "not those of the fact"),
    (F2, lambda r: r.update(object="DSBP-P-000619"), "not those of the fact"),
    (F2, lambda r: r.update(sources=r["sources"] + "; somewhere"), "neither a key"),
    (F2, lambda r: r.update(companies="Pilot Travel Centers; Maverik"), "one company for each source"),
    (F2, lambda r: r.update(support="vlo-gtc-2014"), "support must be one of"),
    (F2, lambda r: r.update(companies="WEX; Maverik; WEX; WEX"), "3 or more independent companies"),
    (F2, lambda r: r.update(support="maverik-xfleet; fleetcor-caseys-mc"), "3 or more independent companies"),
    (F2, lambda r: r.update(evidence=" || ".join(r["evidence"].split(" || ")[:3])), "needs a quotation"),
    (F2, lambda r: r.update(evidence=r["evidence"] + ' || vlo-gtc-2014, Article 6: "credit"'), "needs a quotation"),
    (F2, lambda r: r.update(term_check=" "), "term-by-term"),
    (F2, lambda r: r.update(fact_id="DSBP-F-000001"), "batch B24 already uses this one"),
])
def test_a_broken_row_is_refused(restored, tmp_path, fid, change, message):
    rows = [dict(r) for r in restored]
    change(next(r for r in rows if r["fact_id"] == fid))
    with pytest.raises(ValueError, match=message):
        b25.read_restored(write(tmp_path, rows))


def test_a_fact_b24_restored_is_refused(restored, tmp_path):
    held = b25.B24.held_facts()[B24_FACT]
    rows = [dict(restored[0], fact_id="DSBP-F-000003", baseline_iri=B24_FACT, subject=held["subject"],
                 object=held["object"])]
    with pytest.raises(ValueError, match="already restored by batch B24"):
        b25.read_restored(write(tmp_path, rows))


def test_a_repeated_fact_is_refused(restored, tmp_path):
    rows = [dict(r) for r in restored] + [dict(restored[0], baseline_iri=KEPT[3], subject=KEPT[0])]
    with pytest.raises(ValueError, match="neutral ID"):
        b25.read_restored(write(tmp_path, rows))
    rows = [dict(r) for r in restored] + [dict(restored[0], fact_id="DSBP-F-000003")]
    with pytest.raises(ValueError, match="restored twice"):
        b25.read_restored(write(tmp_path, rows))


@pytest.mark.parametrize("old, new", [("maverik-xfleet,", "ngl-10k,"),
                                      ("https://maverik.com/xfleet-business-account-agreement/",
                                       "https://www.valero.com/sites/default/files/valero-documents/"
                                       "General%20Terms%20and%20Conditions_0.pdf")])
def test_a_source_key_or_address_shared_with_an_earlier_list_is_refused(tmp_path, old, new):
    path = tmp_path / "sources.csv"
    text = (HERE / "sources.csv").read_text(encoding="utf-8")
    assert old in text
    path.write_text(text.replace(old, new), encoding="utf-8")
    with pytest.raises(ValueError, match="also an earlier list's"):
        b25.read_sources(path)


def test_a_row_that_does_not_match_b24s_core_is_refused(b24, restored):
    g = rdflib.Graph()
    for t in b24[0]:
        g.add(t)
    sources = b25.read_sources()
    first = restored[0]
    g.add((proc(first["subject"]), d.DSBP.governedBy, proc(first["object"])))
    with pytest.raises(ValueError, match="already in B24's core"):
        b25.apply(g, restored[:1], sources, b24[5], b24[6])
    with pytest.raises(ValueError, match="removals do not list"):
        b25.apply(b25.B24.build()[0], restored[:1], sources, b24[5], [])


# The core ------------------------------------------------------------------------------------------------------------

def test_each_fact_has_its_direct_triple_and_a_node_citing_its_sources(built):
    g = built[0]
    assert (proc(KEPT[0]), d.DSBP[KEPT[1]], proc(KEPT[2])) not in g
    for f, (s, p, o, _, _) in FACTS.items():
        n = node(f)
        assert (proc(s), d.DSBP[p], proc(o)) in g
        assert set(g.predicate_objects(n)) - {(DCTERMS.source, x) for x in g.objects(n, DCTERMS.source)} == {
            (RDF.type, d.DSBP.CanonicalFact), (d.DSBP.factSubject, proc(s)), (d.DSBP.factPredicate, d.DSBP[p]),
            (d.DSBP.factObject, proc(o)), (SKOS.changeNote, Literal(b25.NOTE, lang="en"))}
        cited = {str(x) for x in g.objects(n, DCTERMS.source)}
        sources = b25.read_sources()
        assert cited == {sources[k]["url"] for k in SOURCES[f]}
        for x in cited:
            assert g.value(URIRef(x), d.DSBP.accessDate) is not None
        assert g.value(n, d.DSBP.evidenceRow) is None


def test_only_the_facts_nodes_and_source_records_are_added(b24, built):
    added, removed = set(built[0]) - set(b24[0]), set(b24[0]) - set(built[0])
    assert removed == set()
    assert len(added) == ADDED
    sources = {URIRef(s["url"]) for s in b25.read_sources().values()}
    nodes = {node(f) for f in FACTS}
    directs = {(proc(s), d.DSBP[p], proc(o)) for s, p, o, _, _ in FACTS.values()}
    assert {t for t in added if t not in directs} == {t for t in added if t[0] in nodes | sources}


def test_the_maps_and_the_approvals(b24, built):
    assert built[1] == b24[1] and built[3] == b24[3] and built[4] == b24[4]
    old = {r["baseline_iri"]: r for r in b24[5]}
    new = {r["baseline_iri"]: r for r in built[5]}
    assert set(old) == set(new)
    changed = {k for k in old if old[k] != new[k]}
    assert changed == {v[3] for v in FACTS.values()}
    for f, v in FACTS.items():
        assert new[v[3]]["status"] == "retained" and new[v[3]]["new_iri"] == str(node(f))
        assert new[v[3]]["note"] == f"restored as {f} on public evidence: {', '.join(SOURCES[f])} (DSBP-DEC-0096)"
    assert set(b24[6]) - set(built[6]) == {v[4] for v in FACTS.values()}
    assert set(built[6]) < set(b24[6])
    assert new[KEPT[3]] == old[KEPT[3]] and new[KEPT[3]]["status"] == "excluded" and KEPT[4] in built[6]
    sources = {s["url"] for s in b25.read_sources().values()}
    assert built[2] - b24[2] == {str(node(f)) for f in FACTS} | sources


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


def test_v2_fails_with_b24s_fact_map_and_v7_needs_no_new_removal(baseline, b24, built):
    fails = d.facts_dispositioned(baseline, b24[5], built[0], built[1])
    assert sorted(fails) == sorted(f"V2: fact {d.local_id(v[3])} is excluded but its direct triple is still in the "
                                   f"candidate" for v in FACTS.values())
    assert d.relationships_kept(baseline, built[0], built[1], set(b24[6])) == []


def test_v3_fails_without_the_approvals(baseline, b24, built):
    fails = d.only_approved_changed(baseline, built[0], built[1], b24[2], IGNORE)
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
LISTED_IN = "batches/B25-relationships-2/sources.csv"
SHARED_CLAUSE = "plus the outstanding balance (including Transactions authorized but not yet posted)"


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
        held = [r for r in csv.DictReader(fh) if r["disposition"] == "held"]
    with REGISTER.open(newline="", encoding="utf-8") as fh:
        register = list(csv.DictReader(fh))
    new = [r for r in register if r["listed_in"] == LISTED_IN]
    g = built[0]
    procs = d.processes(g)
    restored_ids = {r["baseline_iri"] for r in restored} | {r["baseline_iri"] for r in b25.B24.read_restored()}
    assert restored_ids <= {r["record"] for r in held}
    companies = {len(b25.counted_companies(r)) for r in restored}
    assert len(companies) == 1
    # the sources whose quoted terms hold the refusal clause Pilot, Maverik and WEX Bank share
    parts = [part for r in restored for part in r["evidence"].split(" || ")]
    assert len(parts) == len(NEW_SOURCES)
    return {
        "held": len(held),
        "restored": len(restored),
        "stay": len(held) - len(restored_ids),
        "companies": companies.pop(),
        "shared": sum(SHARED_CLAUSE in part for part in parts), "texts": len(parts),
        "rows": len(register), "cited": sum(int(r["cited_by"]) > 0 for r in register),
        "new_rows": len(new), "new_cited": sum(int(r["cited_by"]) > 0 for r in new),
        "processes": len(procs), "uncited": sum((p, DCTERMS.source, None) not in g for p in procs),
        "nodes": len(set(g.subjects(RDF.type, d.DSBP.CanonicalFact))),
        "directs": sum(1 for s, p, o in g if s in procs and o in procs and p in {d.DSBP[x] for x in b25.HELD}),
    }


def test_the_figures_hold_together(counts):
    assert counts["new_rows"] == counts["new_cited"] == len(NEW_SOURCES)
    assert counts["nodes"] == counts["directs"] == len(b25.B24.read_restored()) + counts["restored"]
    assert counts["restored"] == len(FACTS)


def test_the_readme_states_the_facts_and_figures(counts):
    text, c = readme(), counts
    for f, (s, p, o, _, _) in FACTS.items():
        assert f"{f} | {s} " in text and f"{p} {o}" in text
    assert figures(r"held N of 1.2's process-to-process facts", text) == [c["held"]]
    assert figures(r"`sources.csv` lists the N sources this batch adds", text) == [c["new_rows"]]
    assert figures(r"\| N companies, each the party that extends the credit", text) == [c["companies"]]
    assert figures(r"The fact map's N row turns", text) == [c["restored"]]
    assert figures(r"the removals list loses its N direct triple; the approved list gains the N node and the N source "
                   r"records", text) == [c["restored"], c["restored"], c["new_rows"]]
    assert figures(r"grows from N to N rows, and the core cites N of them, up from N", text) == [
        c["rows"] - c["new_rows"], c["rows"], c["cited"], c["cited"] - c["new_cited"]]
    assert figures(r"The core gains N triples: N direct triple, N on the N node and N on the N source records", text) == [
        ADDED, len(FACTS), sum(NODE_TRIPLES.values()), len(FACTS), SOURCE_TRIPLES, len(NEW_SOURCES)]
    assert figures(r"It still has N processes, N citing nothing", text) == [c["processes"], c["uncited"]]
    assert figures(r"N held facts are left", text) == [c["stay"]]
    assert figures(r"V5 stays at N", text) == [V5, V5]
    assert "the restored fact is `governedBy`, so the query still finds nothing" in text
    assert f"{KEPT[0]} Determine Bad Debt Allowance dependsOnOutputOf {KEPT[2]} Manage Receivables Collections " \
           f"stays held" in text
    assert "That is the core's `requires`" in text
    assert figures(r"exactly the N direct triple, the N node and the N source records", text) == [
        c["restored"], c["restored"], c["new_rows"]]
    assert figures(r"except the N fact-map row and the N removal, and the approved list is B24's plus the N node and "
                   r"the N sources", text) == [c["restored"], c["restored"], c["restored"], c["new_rows"]]
    assert figures(r"Restoring N fact ahead of the rest of Marketing", text) == [c["restored"]]
    assert "The author chose to restore it" in text
    assert figures(r"so N of the N texts share ancestry", text) == [c["shared"], c["texts"]]
    assert "each itself authorizes transactions and extends the credit on the fuel card" in text
    assert "only Pilot and Maverik would remain" in text
    for k in NEW_SOURCES:
        assert k in text


def test_the_decision_row_holds_the_facts_and_figures(counts):
    text, c = row(b25.DECISION), counts
    decision = text.split(" | ")[2]
    assert decision.endswith(" Proposed (delegated under DSBP-DEC-0040), pending the independent review.") or \
        decision.endswith(" Decided (delegated under DSBP-DEC-0040).")
    for f, (s, p, o, _, _) in FACTS.items():
        assert f in decision and s in decision and o in decision
    assert figures(r"restores N more of the N facts batch B22 held", decision) == [c["restored"], c["held"]]
    assert figures(r"on N companies, counted by the party that extends the credit and sets the limit", decision) == [
        c["companies"]]
    assert figures(r"The N new sources get records", decision) == [c["new_rows"]]
    assert figures(r"The fact map's N row is retained under the new IRI, the removals list loses the N direct triple, "
                   r"and the approved list gains the N node and the N source records", decision) == [
        c["restored"], c["restored"], c["restored"], c["new_rows"]]
    assert figures(r"grows from N to N rows, N of them cited", decision) == [
        c["rows"] - c["new_rows"], c["rows"], c["cited"]]
    assert figures(r"The core gains N triples and still has N processes, N citing nothing; V5 stays at N", decision) == [
        ADDED, c["processes"], c["uncited"], V5]
    assert f"{KEPT[0]} (Determine Bad Debt Allowance) dependsOnOutputOf {KEPT[2]} (Manage Receivables Collections) " \
           f"was read and stays held" in decision
    assert figures(r"leaving N of B22's facts out of the core", decision) == [c["stay"]]
    assert figures(r"Restoring N fact ahead of the rest of Marketing", decision) == [c["restored"]]
    assert "restored.csv" in decision and "sources.csv" in decision
    assert "whether DSBP-P-000649's fact may return as requires" in text.split(" | ")[3]


def test_build_status_records_the_batch(counts):
    status, c = flat(HERE.parents[1] / "BUILD-STATUS.md"), counts
    assert "B25 applied on top (DSBP-DEC-0096, " in status
    assert figures(r"a second of the N held relationship facts comes back on the published card terms of N "
                   r"independent companies", status) == [c["held"], c["companies"]]
    assert figures(r"batch B25, DSBP-DEC-0096, restores a second `governedBy` fact, so the core states N relationships "
                   r"between processes; N of B22's facts remain out of the core", status) == [c["directs"], c["stay"]]
    assert "bad-debt allowance dependsOnOutputOf receivables collections kept out of the core" in status


def test_the_earlier_batches_dated_notes_state_what_remains(counts):
    c = counts
    b22 = flat(HERE.parent / "B22-fact-dispositions" / "README.md")
    assert figures(r"batch B25, DSBP-DEC-0096, adds N more rows, for the sources of the N fact it restores, all cited", b22) == [
        c["new_rows"], c["restored"]]
    assert figures(r"batch B25, DSBP-DEC-0096, restores a second `governedBy` fact; N of B22's facts remain out of the "
                   r"core and question 39's query still finds nothing", b22) == [c["stay"]]
    b24 = HERE.parent / "B24-relationships"
    for name in ("README.md", "PLAN.md"):
        assert figures(r"batch B25, DSBP-DEC-0096, restores N more, DSBP-F-000002, so N of B22's facts remain out of the "
                       r"core", flat(b24 / name)) == [c["restored"], c["stay"]], name
    assert figures(r"batch B25, DSBP-DEC-0096, restores a second `governedBy` fact, so the core holds N direct "
                   r"relationship triples and N fact nodes", flat(b24 / "VOCABULARY.md")) == [c["directs"], c["nodes"]]
    assert "batch B25's test takes the release files over, DSBP-DEC-0096" in flat(b24 / "README.md")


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
    """Taken over from B24's test (DSBP-DEC-0092): no source the source map excludes or re-points to a web address is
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
