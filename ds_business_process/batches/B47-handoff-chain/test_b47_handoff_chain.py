"""Tests for batch B47, the refinery handoff chain added on public evidence (DSBP-DEC-0127).

* `facts.csv` is pinned: the 3 facts, their ends, predicates, bases, sources, support and quotations. Each quotation
  is word for word from the text saved beside the review (`QUOTES` below pins them here). Bad input is refused, with a
  tamper test for each rule.
* Each fact's ends are what its term check says: the processes' labels are those the core gives them.
* Each node's shape: type, ends, predicate, basis, every source cited, the sources it rests on named with
  `dsbp:evidenceSource` and the support left out, the change note, and no `dsbp:evidenceRow`.
* Nothing else changes: the core is B37's with the 3 direct triples, the 3 nodes and the 2 new source records; the
  maps and the removals list are B37's; the approved list is B37's with the 3 nodes and the 2 sources.
* Checks V2 to V4 and V6 to V8 pass, V5 stays at 3, and the taxonomy gate holds with B28's list.
* Competency question 39's graph part now finds the chain: what depends on the plan and on the schedule.
* The crude supply fact read for the chain, DSBP-P-000368 dependsOnOutputOf DSBP-P-000128, stays held: it is not in
  the core, and B22's dispositions still hold it.
* The README, the decision row and BUILD-STATUS state the facts and the figures, each computed from the data.
* The release files are what build_candidate.py writes, byte for byte (DSBP-DEC-0050). This batch's test takes that
  comparison over from B37's.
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
from rdflib.namespace import DCTERMS, RDF, SKOS

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "validation"))
import dsbp_checks as d  # noqa: E402

_spec = importlib.util.spec_from_file_location("b47_build_candidate", HERE / "build_candidate.py")
b47 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(b47)

IGNORE = frozenset({SKOS.notation})
V5 = 3
TAXONOMY_FAILS = 4  # B28's taxonomy-known.csv: TX-3's 2 and TX-4's 2
SNF = "https://snf.no/media/2uvkatl3/r29_08.pdf"
EPA = "https://www.ecfr.gov/current/title-40/section-1090.1310"
GCR = "https://nvlpubs.nist.gov/nistpubs/gcr/2019/NIST.GCR.19-022.pdf"
CH63 = "https://tsapps.nist.gov/publication/get_pdf.cfm?pub_id=821207"
FACTS = {
    "DSBP-F-000010": ("DSBP-P-000218", "dependsOnOutputOf", "DSBP-P-000128", "regulator-or-standard",
                      ["nist-gcr-19-022", "nist-isa95-ch63", SNF], ["nist-isa95-ch63", SNF]),
    "DSBP-F-000011": ("DSBP-P-000734", "dependsOnOutputOf", "DSBP-P-000218", "regulator-or-standard",
                      ["nist-isa95-ch63", "nist-gcr-19-022", SNF], [SNF]),
    "DSBP-F-000012": ("DSBP-P-000106", "requires", "DSBP-P-000734", "regulator-or-standard", [EPA], []),
}
LABELS = {"DSBP-P-000128": "Refinery Planning and Optimization", "DSBP-P-000218": "Production Scheduling",
          "DSBP-P-000734": "Blend and Certify Finished Fuels", "DSBP-P-000106": "Administer Scheduled Shipment Loading"}
QUOTES = {
    "DSBP-F-000010": [
        "ISA-95 level 4 is concerned with developing a production plan, i.e., determining what products should be "
        "produced and when they should be available, where the time intervals of concern can be week, months, or even "
        "quarters.",
        "In the ISA-95 framework, the resulting production plan is passed from Level 4 to Level 3.",
        "ISA-95 Level 3 consumes the production plan, creates a production schedule, consisting of individual "
        "processing steps, perhaps with start/finish times, and invokes the execution capabilities of Levels 2, 1 and "
        "0.",
        "The material in the following sections is taken from Annex D and Section 5.1 of ANSI/ISA-S95.00.01-2000, "
        "Enterprise-Control System Integration Part 1: Models and Terminology (ANSI/ISA 2000).",
        "Level 4 performs the following major functions: capacity planning, plant production scheduling, materials "
        "requirements planning, and all manufacturing-related purchasing.",
        "The crude oil scheduling is based on the current information on arrival of crude oil vessels or carriers, "
        "crude composition in different tanks, and the optimal crude feed to the crude distillation units (CDUs) from "
        "the production plan."],
    "DSBP-F-000011": [
        "Dispatching- manage the flow of production in the form of jobs, orders, batches, lots, and work orders by "
        "dispatching production to specific equipment and personnel. The flow is governed by the sequence of "
        "operations, which determines the order the work is done and the time that work starts and stops.",
        "Operations and detailed scheduling - generate sequences that optimize some objective (such as minimize set-up "
        "time) based on priorities, attributes, characteristics, and production rules associated with specific "
        "production equipment and specific product characteristics.",
        "ISA-95 Level 3 consumes the production plan, creates a production schedule, consisting of individual "
        "processing steps, perhaps with start/finish times, and invokes the execution capabilities of Levels 2, 1 and "
        "0.",
        "Ultimately, Level 3 must translate the production schedule into tasks or jobs that are executable by the base "
        "system, through the control actions at Levels 2, 1 and 0.",
        "Planning of refinery activities ranges from determining which crude oil types to acquire to which products "
        "that should be produced and sold in the market. The scheduling ranges from scheduling of crude oil unloading "
        "and blending to blending of components to finished products."],
    "DSBP-F-000012": [
        "A fuel manufacturer, fuel additive manufacturer, or regulated blendstock producer must perform the following "
        "measurements before fuel, fuel additive, or regulated blendstock from a given batch leaves the facility, "
        "except as specified in paragraph (f) of this section and § 1090.1315:",
        "Perform testing for each batch of ULSD (including nonpetroleum diesel fuel), 500 ppm LM diesel fuel, and ECA "
        "marine fuel to demonstrate compliance with sulfur standards.",
        "Perform testing for each batch of gasoline to demonstrate compliance with sulfur standards and perform testing "
        "for each batch of summer gasoline to demonstrate compliance with RVP standards."],
}
HELD_READ = "https://w3id.org/mpc/ontology/fact/CM-1-2-5-2-2--dependsOnOutputOf--CM-1-1-4"  # 368 on 128, kept held


def proc(ident: str) -> URIRef:
    return URIRef(d.NEW_PROC + ident)


def node(fid: str) -> URIRef:
    return URIRef(b47.FACT + fid)


def rows_of(name: str) -> list[dict]:
    with (HERE / name).open(newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


@pytest.fixture(scope="module")
def baseline():
    return d.load(d.BASELINE_CORE)


@pytest.fixture(scope="module")
def b37():
    return b47.B37.build()


@pytest.fixture(scope="module")
def built():
    return b47.build()


def fresh(b37) -> rdflib.Graph:
    g = rdflib.Graph()
    for t in b37[0]:
        g.add(t)
    return g


# The facts ------------------------------------------------------------------------------------------------------------

def test_the_facts_are_pinned():
    rows = b47.read_facts()
    assert [r["fact_id"] for r in rows] == list(FACTS)
    for r in rows:
        s, p, o, basis, sources, support = FACTS[r["fact_id"]]
        assert (r["subject"], r["predicate"], r["object"], r["basis"]) == (s, p, o, basis)
        assert b47.source_keys(r) == sources
        assert b47._split(r["support"]) == support
        assert re.findall(r'"([^"]+)"', r["evidence"]) == QUOTES[r["fact_id"]]


def test_each_term_check_names_both_ends_by_their_core_labels(built):
    g = built[0]
    for r in b47.read_facts():
        for end in (r["subject"], r["object"]):
            assert str(g.value(proc(end), SKOS.prefLabel)) == LABELS[end]
            assert LABELS[end] in r["term_check"], (r["fact_id"], end)
        assert r["predicate"] in r["term_check"]


def test_the_new_sources_are_nist_s_and_the_others_are_in_b37s_core(b37):
    sources = b47.read_sources()
    assert {k: s["url"] for k, s in sources.items()} == {"nist-isa95-ch63": CH63, "nist-gcr-19-022": GCR}
    for url in (SNF, EPA):
        assert (URIRef(url), RDF.type, DCTERMS.BibliographicResource) in b37[0]


def test_iso_and_iec_text_is_not_quoted():
    for name in ("facts.csv", "sources.csv", "README.md"):
        text = (HERE / name).read_text(encoding="utf-8")
        assert "iso.org" not in text and "webstore.iec.ch" not in text and "webstore.ansi.org" not in text


# The core -------------------------------------------------------------------------------------------------------------

def test_each_node_has_its_shape(built):
    g = built[0]
    for fid, (s, p, o, basis, sources, support) in FACTS.items():
        n = node(fid)
        urls = [b47.read_sources()[k]["url"] if not k.startswith("https://") else k for k in sources]
        rests = [u for k, u in zip(sources, urls) if k not in support]
        assert (proc(s), d.DSBP[p], proc(o)) in g
        assert set(g.objects(n, RDF.type)) == {d.DSBP.CanonicalFact}
        assert (g.value(n, d.DSBP.factSubject), g.value(n, d.DSBP.factPredicate), g.value(n, d.DSBP.factObject)) \
            == (proc(s), d.DSBP[p], proc(o))
        assert set(g.objects(n, d.DSBP.evidenceBasis)) == {URIRef(b47.BASIS + basis)}
        assert set(g.objects(n, DCTERMS.source)) == {URIRef(u) for u in urls}
        assert set(g.objects(n, d.DSBP.evidenceSource)) == {URIRef(u) for u in rests}
        assert set(g.objects(n, SKOS.changeNote)) == {Literal(b47.NOTE, lang="en")}
        assert (n, d.DSBP.evidenceRow, None) not in g
        assert len(list(g.triples((n, None, None)))) == 6 + len(urls) + len(rests)


def test_the_new_source_records_are_complete(built):
    g = built[0]
    for src in b47.read_sources().values():
        iri = URIRef(src["url"])
        for p in (DCTERMS.title, DCTERMS.publisher, DCTERMS.hasVersion, DCTERMS.issued, d.DSBP.accessDate):
            assert g.value(iri, p) is not None, (iri, p)


def test_the_chain_runs_from_the_plan_to_shipment(built):
    g = built[0]
    chain = [("DSBP-P-000218", "dependsOnOutputOf", "DSBP-P-000128"),
             ("DSBP-P-000734", "dependsOnOutputOf", "DSBP-P-000218"),
             ("DSBP-P-000106", "requires", "DSBP-P-000734")]
    assert all((proc(s), d.DSBP[p], proc(o)) in g for s, p, o in chain)


def test_cq39_s_graph_part_finds_the_chain(built):
    """CQ 39 follows dependsOnOutputOf, triggeredBy and informedBy from a changed process to what relies on it."""
    q = """PREFIX dsbp: <https://w3id.org/ds-bp/ontology/>
           SELECT ?affected WHERE { ?affected (dsbp:dependsOnOutputOf|dsbp:triggeredBy|dsbp:informedBy)+ ?changed }"""
    found = {str(r.affected).rsplit("/", 1)[1]
             for r in built[0].query(q, initBindings={"changed": proc("DSBP-P-000128")})}
    assert found == {"DSBP-P-000218", "DSBP-P-000734"}


def test_the_crude_supply_fact_read_stays_held(built):
    g = built[0]
    assert (proc("DSBP-P-000368"), d.DSBP.dependsOnOutputOf, proc("DSBP-P-000128")) not in g
    with (HERE.parent / "B22-fact-dispositions" / "dispositions.csv").open(newline="", encoding="utf-8") as fh:
        held = {r["record"]: r for r in csv.DictReader(fh)}
    assert held[HELD_READ]["disposition"] == "held"
    assert (held[HELD_READ]["subject"], held[HELD_READ]["object"]) == ("DSBP-P-000368", "DSBP-P-000128")
    row = next(r for r in built[5] if r["baseline_iri"] == HELD_READ)
    assert row["status"] == "excluded" and row["note"].startswith("held: ")


def test_no_fact_of_1_2_is_restored_or_named(built):
    for r in rows_of("facts.csv"):
        assert "w3id.org/mpc" not in "".join(r.values())


# Bad input is refused ------------------------------------------------------------------------------------------------

def write(tmp_path, rows: list[dict], name: str = "facts.csv") -> Path:
    path = tmp_path / name
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    return path


def tampered(tmp_path, **change) -> Path:
    rows = rows_of("facts.csv")
    rows[0].update(change)
    return write(tmp_path, rows)


@pytest.mark.parametrize("change, message", [
    ({"fact_id": "DSBP-F-000003"}, "block"),
    ({"fact_id": "DSBP-F-000011"}, "block"),
    ({"subject": "DSBP-P-000128"}, "two different processes"),
    ({"subject": "CM-1-1-4"}, "two different processes"),
    ({"predicate": "follows"}, "nine predicates"),
    ({"basis": "source-confirmed"}, "evidence-basis list"),
    ({"basis": "three-companies"}, "does not count companies"),
    ({"sources": "nist-gcr-19-022; nist-gcr-19-022"}, "each source once"),
    ({"sources": "nist-gcr-19-022; nist-isa95-ch63; unknown-key"}, "neither a key"),
    ({"support": "nist-gcr-19-022; nist-isa95-ch63; " + SNF}, "at least one source"),
    ({"support": EPA}, "must be one of the row's sources"),
    ({"term_check": " "}, "term check"),
    ({"limits": ""}, "limits"),
])
def test_a_broken_row_is_refused(tmp_path, change, message):
    with pytest.raises(ValueError, match=message):
        b47.read_facts(tampered(tmp_path, **change))


def test_a_quotation_of_a_source_not_named_is_refused(tmp_path):
    r = rows_of("facts.csv")[0]
    with pytest.raises(ValueError, match="one quotation part"):
        b47.read_facts(tampered(tmp_path, evidence=r["evidence"] + ' || ' + EPA + ', (b): "x"'))


def test_a_source_named_but_not_quoted_is_refused(tmp_path):
    r = rows_of("facts.csv")[0]
    with pytest.raises(ValueError, match="one quotation part"):
        b47.read_facts(tampered(tmp_path, evidence=r["evidence"].split(" || ", 1)[1]))


def test_the_same_link_twice_is_refused(tmp_path):
    rows = rows_of("facts.csv")
    rows.append(dict(rows[0], fact_id="DSBP-F-000013"))
    with pytest.raises(ValueError, match="listed twice"):
        b47.read_facts(write(tmp_path, rows))


def test_wrong_columns_are_refused(tmp_path):
    rows = [{k: v for k, v in r.items() if k != "limits"} for r in rows_of("facts.csv")]
    with pytest.raises(ValueError, match="columns"):
        b47.read_facts(write(tmp_path, rows))


def test_a_source_key_or_address_of_an_earlier_list_is_refused(tmp_path):
    rows = rows_of("sources.csv")
    with pytest.raises(ValueError, match="earlier list"):
        b47.read_sources(write(tmp_path, [dict(rows[0], key="ecfr-40-1090-1310")], "sources.csv"))
    with pytest.raises(ValueError, match="earlier list"):
        b47.read_sources(write(tmp_path, [dict(rows[0], url=EPA)], "sources.csv"))


def test_an_end_outside_the_core_is_refused(b37):
    rows = b47.read_facts()
    rows[0] = dict(rows[0], subject="DSBP-P-000999")
    with pytest.raises(ValueError, match="not a process"):
        b47.apply(fresh(b37), rows, b47.read_sources())


def test_a_link_already_in_the_core_is_refused(b37):
    g = fresh(b37)
    g.add((proc("DSBP-P-000218"), d.DSBP.dependsOnOutputOf, proc("DSBP-P-000128")))
    with pytest.raises(ValueError, match="already in B37's core"):
        b47.apply(g, b47.read_facts(), b47.read_sources())


def test_a_new_source_the_core_already_holds_is_refused(b37):
    g = fresh(b37)
    g.add((URIRef(GCR), RDF.type, DCTERMS.BibliographicResource))
    with pytest.raises(ValueError, match="cite it by its address"):
        b47.apply(g, b47.read_facts(), b47.read_sources())


def test_an_address_the_core_does_not_hold_is_refused(b37):
    rows = b47.read_facts()
    rows[2] = dict(rows[2], sources="https://www.ecfr.gov/current/title-40/section-1090.9999")
    with pytest.raises(ValueError, match="not a source"):
        b47.apply(fresh(b37), rows, b47.read_sources())


# Nothing else changes, and the checks pass ---------------------------------------------------------------------------

@pytest.fixture(scope="module")
def counts(b37, built):
    added, removed = set(built[0]) - set(b37[0]), set(b37[0]) - set(built[0])
    nodes = {node(f) for f in FACTS}
    new_sources = {URIRef(s["url"]) for s in b47.read_sources().values()}
    procs = d.processes(built[0])
    return {"added": len(added), "removed": len(removed),
            "direct": sum(1 for t in added if t[0] in procs and t[2] in procs),
            "on_nodes": sum(1 for t in added if t[0] in nodes), "nodes": len(nodes),
            "on_sources": sum(1 for t in added if t[0] in new_sources), "sources": len(new_sources),
            "processes": len(procs), "facts": len(set(built[0].subjects(RDF.type, d.DSBP.CanonicalFact))),
            "facts_before": len(set(b37[0].subjects(RDF.type, d.DSBP.CanonicalFact)))}


def test_nothing_else_changes(b37, built, counts):
    assert counts["removed"] == 0
    assert counts["added"] == counts["direct"] + counts["on_nodes"] + counts["on_sources"]
    assert counts["direct"] == len(FACTS)
    for i in (1, 3, 4, 5, 6):
        assert built[i] == b37[i], i
    assert built[2] - b37[2] == {str(node(f)) for f in FACTS} | {GCR, CH63}
    assert b37[2] <= built[2]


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
    assert len(d.company_neutral(g)) == V5


def test_a_fact_without_its_node_fails_v2(baseline, built):
    g = rdflib.Graph()
    for t in built[0]:
        g.add(t)
    g.remove((node("DSBP-F-000012"), None, None))
    assert any("DSBP-P-000106 requires DSBP-P-000734 has no canonical fact" in f
               for f in d.facts_dispositioned(baseline, built[5], g, built[1]))


def test_without_the_approvals_v3_fails(baseline, built):
    g, rows, approved = built[0], built[1], built[2]
    fails = d.only_approved_changed(baseline, g, rows, approved - {str(node("DSBP-F-000010")), GCR}, IGNORE)
    assert any("DSBP-F-000010" in f for f in fails) and any("NIST.GCR.19-022" in f for f in fails)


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


def test_the_readme_states_the_facts_and_figures(counts):
    text, c = flat(HERE / "README.md"), counts
    for fid, (s, p, o, *_rest) in FACTS.items():
        assert f"| {fid} | {s} {LABELS[s]} | {p} {o} {LABELS[o]} |" in text, fid
    assert figures(r"The core gains N triples: N direct triples, N on the N fact nodes and N on the N new source "
                   r"records", text) == [c["added"], c["direct"], c["on_nodes"], c["nodes"], c["on_sources"],
                                         c["sources"]]
    assert figures(r"It holds N processes and N fact nodes, up from N", text) == [
        c["processes"], c["facts"], c["facts_before"]]
    assert figures(r"V5 stays at N", text) == [V5, V5]
    assert figures(r"N failures, TX-3's", text) == [TAXONOMY_FAILS]


def test_the_decision_row_holds_the_facts_and_figures(counts):
    text, c = row(b47.DECISION), counts
    cells = text.removesuffix(" |").split(" | ")
    assert cells[2].endswith(" Proposed, pending the independent review.") or cells[2].endswith(" Decided.")
    for fid in FACTS:
        assert fid in text
    assert figures(r"The core gains N triples", text) == [c["added"]]
    assert figures(r"V5 stays at N", text) == [V5]
    assert '"All as recommended"' in text
    assert "its test takes the byte comparison over from B37's" in text
    register = (HERE.parents[1] / "registers" / "decision-register.md").read_text(encoding="utf-8")
    ids = re.findall(r"^\| (DSBP-DEC-\d{4}) \|", register, re.MULTILINE)
    assert ids == sorted(ids) and b47.DECISION in ids


def test_build_status_records_the_batch(counts):
    status = flat(HERE.parents[1] / "BUILD-STATUS.md")
    assert "B47 applied on top (DSBP-DEC-0127, " in status
    assert "DSBP-F-000010 to DSBP-F-000012" in status


def test_b37s_readme_notes_the_handover():
    b37 = flat(HERE.parent / "B37-core-c2-processes" / "README.md")
    assert "(Note of 2026-12-02: batch B47's test takes the release files over, DSBP-DEC-0127;" in b37
    assert "(Note of 2026-12-02: batch B47's test compares the release files now, DSBP-DEC-0127.)" in b37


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
    """Taken over from B37's test (DSBP-DEC-0092)."""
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
    """Taken over from B37's test (DSBP-DEC-0097)."""
    text = RELEASE_FILES["--out"].read_text(encoding="utf-8")
    assert not re.search(r"\b(ScopedSequence|evidenceRow|sourceRow|ScopeUnits)\b", text)


def test_check_sh_runs_this_test():
    """check.sh runs the batches' tests from batch_suite.py's list (DSBP-DEC-0103)."""
    text = (HERE.parents[2] / "scripts" / "check.sh").read_text(encoding="utf-8")
    assert "ds_business_process/batches/batch_suite.py tests" in text
    out = subprocess.run([sys.executable, str(HERE.parent / "batch_suite.py"), "tests"], capture_output=True, check=True)
    assert "ds_business_process/batches/B47-handoff-chain/test_b47_handoff_chain.py" in out.stdout.decode().split()
