"""Tests for batch B47, the refinery handoff chain's link from certified fuel to shipment loading (DSBP-DEC-0127).

* `facts.csv` is pinned: the fact, its ends, predicate, basis, sources, support and quotations. Its one row,
  DSBP-F-000012, is on hold (its limits start "Held: "), so the build adds nothing to the core: the pull-request
  reviewer found on 2026-12-03 that `requires` overstates 40 CFR 1090.1310(b), and the owner has been asked on a card. `QUOTES` pins the
  quotations here; that each is word for word from its source was checked by hand and by the independent review
  against the texts saved beside the review, which are not in the repository. Bad input is refused, with a tamper test
  for each rule, a regulator-or-standard fact on no tier-1 source among them.
* `held.csv` and `held-sources.csv` are pinned: the two links read for the chain that do not pass (DSBP-F-000010 and
  DSBP-F-000011) and the two NIST sources they cite. The script refuses DSBP-F-000010, which rests on a tier 2 source
  only, and nothing of either file is in the core.
* Each fact's ends are what its term check says: the processes' labels are those the core gives them.
* The node's shape, as the script's apply() writes it for a row that is not on hold (tested on a copy of the core
  below): type, ends, predicate, basis, every source cited, the sources it rests on named with
  `dsbp:evidenceSource` and the support left out, the change note, the limits as its one scope note, and no
  `dsbp:evidenceRow`.
* Nothing else changes: the core, the maps, the removals list and the approved list are the one below's (B40's since
  the integration of 2026-12-02).
* Checks V2 to V4 and V6 to V8 pass, V5 stays at 3, and the taxonomy gate holds with B28's list.
* Competency question 39's graph part still finds nothing from the plan: `requires` is not one of its predicates.
* The crude supply fact read for the chain, DSBP-P-000368 dependsOnOutputOf DSBP-P-000128, stays held: it is not in
  the core, and B22's dispositions still hold it.
* The README, the decision row and BUILD-STATUS state the facts and the figures, each computed from the data.
* The release files were what build_candidate.py writes, byte for byte (DSBP-DEC-0050), until batch B48's test took
  that comparison over (DSBP-DEC-0128). This batch's test had taken it over from B40's, on the integration of
  2026-12-02; it was built taking it over from B37's.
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
    "DSBP-F-000012": ("DSBP-P-000106", "requires", "DSBP-P-000734", "regulator-or-standard", [EPA], []),
}
HELD_FACTS = {
    "DSBP-F-000010": ("DSBP-P-000218", "dependsOnOutputOf", "DSBP-P-000128", "regulator-or-standard",
                      ["nist-gcr-19-022", "nist-isa95-ch63", SNF], ["nist-isa95-ch63", SNF]),
    "DSBP-F-000011": ("DSBP-P-000734", "dependsOnOutputOf", "DSBP-P-000218", "regulator-or-standard",
                      ["nist-isa95-ch63", "nist-gcr-19-022", SNF], [SNF]),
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
        "It establishes and modifies the basic plant production schedule for orders received based on resource "
        "availability changes, energy sources available, power demand levels, and maintenance requirements.",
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
ON_HOLD_SINCE = {"DSBP-F-000012": "2026-12-03"}  # held out of the core with DSBP-F-000010 and DSBP-F-000011
HOLD_REASON = ("Held: the rule bars the fuel leaving the facility before the measurements, not the loading, and it has "
               "two exceptions, paragraph (f)'s marine vessels and 40 CFR 1090.1315's in-line blending waiver, so no "
               "predicate in the core's vocabulary states it without overstating it. It can return when a fitting "
               "predicate or wording exists. ")
HELD_READ = "https://w3id.org/mpc/ontology/fact/CM-1-2-5-2-2--dependsOnOutputOf--CM-1-1-4"  # 368 on 128, kept held


# This batch built for release 1.0.0, so V5 applies that release's company-terms register; 1.0.1 added terms
# (DSBP-DEC-0427).
V5_REGISTER = "1.0.0"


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
def below():
    return b47.BELOW.build()


@pytest.fixture(scope="module")
def built():
    return b47.build()


def fresh(below) -> rdflib.Graph:
    g = rdflib.Graph()
    for t in below[0]:
        g.add(t)
    return g


# The facts ------------------------------------------------------------------------------------------------------------

def check_pinned(rows: list[dict], facts: dict) -> None:
    assert [r["fact_id"] for r in rows] == list(facts)
    for r in rows:
        s, p, o, basis, sources, support = facts[r["fact_id"]]
        assert (r["subject"], r["predicate"], r["object"], r["basis"]) == (s, p, o, basis)
        assert b47.source_keys(r) == sources
        assert b47._split(r["support"]) == support
        assert re.findall(r'"([^"]+)"', r["evidence"]) == QUOTES[r["fact_id"]]


def held_sources() -> dict[str, dict]:
    return b47.B5.read_sources(b47.HELD_SOURCES)


def test_the_facts_are_pinned():
    check_pinned(b47.read_facts(), FACTS)


def test_every_fact_is_on_hold_with_its_reason_and_keeps_its_limits():
    """DSBP-F-000012 is held as DSBP-F-000010 and DSBP-F-000011 are, by a limits text that starts "Held: ", and keeps
    its evidence, term check and the rule's limits after the reason (DSBP-DEC-0127, note of 2026-12-03)."""
    rows = b47.read_facts()
    assert [r["fact_id"] for r in rows if b47.on_hold(r)] == list(ON_HOLD_SINCE) == list(FACTS)
    for r in rows:
        assert r["limits"].startswith(HOLD_REASON), r["fact_id"]
        assert r["limits"].removeprefix(HOLD_REASON).startswith("The rule, 40 CFR 1090.1310(b), covers ")
    assert all(b47.on_hold(r) for r in rows_of("held.csv"))
    assert not b47.on_hold(dict(rows[0], limits=rows[0]["limits"].removeprefix(HOLD_REASON)))


def test_the_held_links_are_pinned_and_the_script_refuses_the_one_on_tier_2_only():
    check_pinned(rows_of("held.csv"), HELD_FACTS)
    assert not set(FACTS) & set(HELD_FACTS)
    with pytest.raises(ValueError, match="DSBP-F-000010: a regulator-or-standard fact rests on at least one tier-1"):
        b47.read_facts(b47.HELD, held_sources())
    for r in rows_of("held.csv"):
        assert r["limits"].startswith("Held: ")


def test_each_term_check_names_both_ends_by_their_core_labels(built):
    g = built[0]
    for r in b47.read_facts() + rows_of("held.csv"):
        for end in (r["subject"], r["object"]):
            assert str(g.value(proc(end), SKOS.prefLabel)) == LABELS[end]
            assert LABELS[end] in r["term_check"], (r["fact_id"], end)
        assert r["predicate"] in r["term_check"]


def test_the_batch_adds_no_source_and_the_held_sources_are_nist_s(below):
    assert b47.read_sources() == {}
    held = held_sources()
    assert {k: (s["url"], s["tier"]) for k, s in held.items()} == {"nist-isa95-ch63": (CH63, "1"),
                                                                    "nist-gcr-19-022": (GCR, "2")}
    for url in (SNF, EPA):
        assert (URIRef(url), RDF.type, DCTERMS.BibliographicResource) in below[0]


def test_iso_and_iec_text_is_not_quoted():
    texts = [(HERE / n).read_text(encoding="utf-8") for n in ("facts.csv", "held.csv", "sources.csv",
                                                               "held-sources.csv", "README.md")]
    for text in texts + [row(b47.DECISION)]:
        assert "iso.org" not in text and "webstore.iec.ch" not in text and "webstore.ansi.org" not in text


# The core -------------------------------------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def applied(below):
    """A copy of the core below with every row of facts.csv applied, on hold or not: the node apply() would write."""
    g = fresh(below)
    added = b47.apply(g, b47.read_facts(), b47.read_sources())
    return g, below[1], below[2] | added, below[5]


def test_each_node_has_its_shape(applied):
    g = applied[0]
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
        assert set(g.objects(n, SKOS.scopeNote)) == {Literal(limits(fid), lang="en")}
        assert (n, d.DSBP.evidenceRow, None) not in g
        assert len(list(g.triples((n, None, None)))) == 7 + len(urls) + len(rests)


def limits(fid: str) -> str:
    return next(r["limits"] for r in rows_of("facts.csv") if r["fact_id"] == fid)


def test_the_fact_node_s_scope_note_states_the_rule_s_limits(applied):
    """The limits of 40 CFR 1090.1310(b) reach the graph as the node's one scope note (DSBP-DEC-0127, the pull
    request's review of 2026-12-03): its scope, that it bars the fuel leaving and not the loading, that terminal
    shipments of certified fuel are not covered, and its two exceptions."""
    notes = [str(x) for x in applied[0].objects(node("DSBP-F-000012"), SKOS.scopeNote)]
    assert len(notes) == 1
    for words in ("40 CFR 1090.1310(b)", "gasoline and diesel batches leaving a fuel manufacturer's facility",
                  "not the loading", "shipments from a terminal of fuel already certified", "paragraph (f)",
                  "marine vessel", "40 CFR 1090.1315", "in-line blending", "does not hold batch by batch"):
        assert words in notes[0], words


def test_nothing_of_the_held_links_is_in_the_core(built):
    g = built[0]
    for fid, (s, p, o, *_rest) in {**FACTS, **HELD_FACTS}.items():
        assert (proc(s), d.DSBP[p], proc(o)) not in g
        assert (node(fid), None, None) not in g
    for url in (GCR, CH63):
        assert not any(URIRef(url) in t for t in g)


def test_cq39_s_graph_part_still_finds_nothing_from_the_plan(built):
    """CQ 39 follows dependsOnOutputOf, triggeredBy and informedBy from a changed process to what relies on it."""
    q = """PREFIX dsbp: <https://w3id.org/ds-bp/ontology/>
           SELECT ?affected WHERE { ?affected (dsbp:dependsOnOutputOf|dsbp:triggeredBy|dsbp:informedBy)+ ?changed }"""
    found = {str(r.affected).rsplit("/", 1)[1]
             for r in built[0].query(q, initBindings={"changed": proc("DSBP-P-000128")})}
    assert found == set()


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
    ({"fact_id": "DSBP-F-000020"}, "block"),
    ({"subject": "DSBP-P-000734"}, "two different processes"),
    ({"subject": "CM-1-1-3-6-2"}, "two different processes"),
    ({"predicate": "follows"}, "nine predicates"),
    ({"basis": "source-confirmed"}, "evidence-basis list"),
    ({"basis": "three-companies"}, "does not count companies"),
    ({"sources": f"{EPA}; {EPA}"}, "each source once"),
    ({"sources": f"{EPA}; unknown-key"}, "neither a key"),
    ({"support": EPA}, "at least one source"),
    ({"support": SNF}, "must be one of the row's sources"),
    ({"sources": SNF, "evidence": SNF + ', section 2: "x"'}, "at least one tier-1 source"),
    ({"term_check": " "}, "term check"),
    ({"limits": ""}, "limits"),
])
def test_a_broken_row_is_refused(tmp_path, change, message):
    with pytest.raises(ValueError, match=message):
        b47.read_facts(tampered(tmp_path, **change))


def test_a_quotation_of_a_source_not_named_is_refused(tmp_path):
    r = rows_of("facts.csv")[0]
    with pytest.raises(ValueError, match="one quotation part"):
        b47.read_facts(tampered(tmp_path, evidence=r["evidence"] + ' || ' + SNF + ', section 2: "x"'))


def test_a_source_named_but_not_quoted_is_refused(tmp_path):
    with pytest.raises(ValueError, match="one quotation part"):
        b47.read_facts(tampered(tmp_path, sources=f"{EPA}; {SNF}", support=SNF))


def test_the_same_link_twice_is_refused(tmp_path):
    rows = rows_of("facts.csv")
    rows.append(dict(rows[0], fact_id="DSBP-F-000013"))
    with pytest.raises(ValueError, match="listed twice"):
        b47.read_facts(write(tmp_path, rows))


def test_the_same_id_twice_is_refused(tmp_path):
    rows = rows_of("facts.csv")
    rows.append(dict(rows[0], object="DSBP-P-000218"))
    with pytest.raises(ValueError, match="block"):
        b47.read_facts(write(tmp_path, rows))


def test_wrong_columns_are_refused(tmp_path):
    rows = [{k: v for k, v in r.items() if k != "limits"} for r in rows_of("facts.csv")]
    with pytest.raises(ValueError, match="columns"):
        b47.read_facts(write(tmp_path, rows))


def test_a_source_key_or_address_of_an_earlier_list_is_refused(tmp_path):
    rows = rows_of("held-sources.csv")
    with pytest.raises(ValueError, match="earlier list"):
        b47.read_sources(write(tmp_path, [dict(rows[0], key="ecfr-40-1090-1310")], "sources.csv"))
    with pytest.raises(ValueError, match="earlier list"):
        b47.read_sources(write(tmp_path, [dict(rows[0], url=EPA)], "sources.csv"))


def test_an_end_outside_the_core_is_refused(below):
    rows = b47.read_facts()
    rows[0] = dict(rows[0], subject="DSBP-P-000999")
    with pytest.raises(ValueError, match="not a process"):
        b47.apply(fresh(below), rows, b47.read_sources())


def test_a_link_already_in_the_core_is_refused(below):
    g = fresh(below)
    g.add((proc("DSBP-P-000106"), d.DSBP.requires, proc("DSBP-P-000734")))
    with pytest.raises(ValueError, match="already in the core below"):
        b47.apply(g, b47.read_facts(), b47.read_sources())


def test_a_new_source_the_core_already_holds_is_refused(below):
    g = fresh(below)
    g.add((URIRef(GCR), RDF.type, DCTERMS.BibliographicResource))
    rows = [dict(r, sources=f"{EPA}; nist-gcr-19-022", support="nist-gcr-19-022") for r in b47.read_facts()]
    with pytest.raises(ValueError, match="cite it by its address"):
        b47.apply(g, rows, held_sources())


def test_an_address_the_core_does_not_hold_is_refused(below):
    rows = b47.read_facts()
    rows[0] = dict(rows[0], sources="https://www.ecfr.gov/current/title-40/section-1090.9999")
    with pytest.raises(ValueError, match="not a source"):
        b47.apply(fresh(below), rows, b47.read_sources())


# Nothing else changes, and the checks pass ---------------------------------------------------------------------------

@pytest.fixture(scope="module")
def counts(below, built):
    added, removed = set(built[0]) - set(below[0]), set(below[0]) - set(built[0])
    nodes = {node(f) for f in FACTS}
    procs = d.processes(built[0])
    return {"added": len(added), "removed": len(removed),
            "direct": sum(1 for t in added if t[0] in procs and t[2] in procs),
            "on_nodes": sum(1 for t in added if t[0] in nodes), "nodes": len(nodes),
            "processes": len(procs), "facts": len(set(built[0].subjects(RDF.type, d.DSBP.CanonicalFact))),
            "facts_before": len(set(below[0].subjects(RDF.type, d.DSBP.CanonicalFact)))}


def test_nothing_else_changes(below, built, counts):
    assert counts["removed"] == 0
    assert counts["added"] == counts["direct"] + counts["on_nodes"]
    assert (counts["added"], counts["direct"], counts["on_nodes"]) == (0, 0, 0)  # 10, 1 and 9 until F-000012's hold
    assert counts["facts"] == counts["facts_before"] == 2
    assert set(built[0]) == set(below[0])
    for i in range(1, 7):
        assert built[i] == below[i], i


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
    assert len(d.company_neutral(g, register=V5_REGISTER)) == V5


def test_a_fact_without_its_node_fails_v2(baseline, applied):
    g = rdflib.Graph()
    for t in applied[0]:
        g.add(t)
    g.remove((node("DSBP-F-000012"), None, None))
    assert any("DSBP-P-000106 requires DSBP-P-000734 has no canonical fact" in f
               for f in d.facts_dispositioned(baseline, applied[3], g, applied[1]))


def test_without_the_approvals_v3_fails(baseline, applied):
    g, rows, approved = applied[0], applied[1], applied[2]
    fails = d.only_approved_changed(baseline, g, rows, approved - {str(node("DSBP-F-000012"))}, IGNORE)
    assert any("DSBP-F-000012" in f for f in fails)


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
    for fid, (s, p, o, *_rest) in {**FACTS, **HELD_FACTS}.items():
        assert f"| {fid} | {s} {LABELS[s]} | {p} {o} {LABELS[o]} |" in text, fid
    assert figures(r"The core gains N triples and loses none", text) == [c["added"]]
    assert figures(r"It holds N processes and N fact nodes, as the core below does", text) == [
        c["processes"], c["facts"]]
    assert "## Held for the owner: shipment loading on certified fuel" in text
    assert "(Note of 2026-12-03: 10 triples, 1 direct triple and 9 on the fact node, until DSBP-F-000012 was held" \
        in text
    assert figures(r"V5 stays at N", text) == [V5]
    assert figures(r"N failures, TX-3's", text) == [TAXONOMY_FAILS]


def test_the_decision_row_holds_the_facts_and_figures(counts):
    text, c = row(b47.DECISION), counts
    cells = text.removesuffix(" |").split(" | ")
    assert cells[2].endswith(" Proposed, pending the independent review.") or cells[2].endswith(" Decided.")
    for fid in FACTS:
        assert fid in text
    assert figures(r"The core gains N triples", text) == [c["added"]]
    assert ("(Note of 2026-12-03: 9 triples until the pull request's review fix gave the fact node a scope note "
            "stating the rule's limits, then 10 triples and 3 fact nodes until DSBP-F-000012 was held out of the core, "
            "as the note at the end of this row says)") in text
    assert cells[3].endswith(HOLD_NOTE)
    assert figures(r"it holds N processes and N fact nodes", text) == [c["processes"], c["facts"]]
    assert figures(r"reports B28's N known failures", text) == [TAXONOMY_FAILS]
    assert figures(r"V5 stays at N", text) == [V5]
    for fid in HELD_FACTS:
        assert fid in text
    assert '"All as recommended"' in text
    assert "its test takes the byte comparison over from B40's" in text
    register = (HERE.parents[1] / "registers" / "decision-register.md").read_text(encoding="utf-8")
    ids = re.findall(r"^\| (DSBP-DEC-\d{4}) \|", register, re.MULTILINE)
    assert ids == sorted(ids) and b47.DECISION in ids


HOLD_NOTE = ("(Note of 2026-12-03: on the pull-request reviewer's finding that `requires` overstates 40 CFR "
             "1090.1310(b), DSBP-F-000012 is held out of the core with DSBP-F-000010 and DSBP-F-000011; this is the "
             "recommended answer on a card put to the owner on 2026-12-03, and the owner's answer will be recorded "
             "here.)")


def test_build_status_records_the_batch():
    status = flat(HERE.parents[1] / "BUILD-STATUS.md")
    assert "B47 applied on top (DSBP-DEC-0127, " in status
    assert ("DSBP-F-000012, DSBP-F-000010 and DSBP-F-000011 stay out, so the batch adds nothing to the core") in status
    assert "DSBP-F-000012, Administer Scheduled Shipment Loading requires" not in status


def test_b40s_records_hand_the_release_files_over():
    readme = flat(HERE.parent / "B40-finance-tax" / "README.md")
    assert "(Note of 2026-12-02: batch B47's test takes the release files over, DSBP-DEC-0127;" in readme
    assert "(Note of 2026-12-02: batch B47's test compares the release files now, DSBP-DEC-0127.)" in readme
    test = (HERE.parent / "B40-finance-tax" / "test_b40_finance_tax.py").read_text(encoding="utf-8")
    assert not re.search(r"^RELEASE_FILES = ", test, re.MULTILINE)


def test_no_file_of_the_batch_holds_a_number_sign_before_digits():
    for path in HERE.iterdir():
        if path.suffix in {".csv", ".md"}:
            assert not re.search(r"#\d", path.read_text(encoding="utf-8")), path.name


# scripts/check.sh runs this test; batch B48's test compares the release files (DSBP-DEC-0128) -------------------------


def test_check_sh_runs_this_test():
    """check.sh runs the batches' tests from batch_suite.py's list (DSBP-DEC-0103)."""
    text = (HERE.parents[2] / "scripts" / "check.sh").read_text(encoding="utf-8")
    assert "ds_business_process/batches/batch_suite.py tests" in text
    out = subprocess.run([sys.executable, str(HERE.parent / "batch_suite.py"), "tests"], capture_output=True, check=True)
    assert "ds_business_process/batches/B47-handoff-chain/test_b47_handoff_chain.py" in out.stdout.decode().split()
