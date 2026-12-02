"""Tests for batch B31, the organization module brought across through new-module.md, written before the module was
built (validation first, DSBP-DEC-0011).

The reference/company split is decision pack 1, decision 1, and the stand-in's ORG-S-1 to ORG-S-9 (decision pack 2,
part 4). The tests O-1 to O-12 come from the module research (`research/modules/organization.md`, section 7, and the
wave 1 split proposal, section 8); each that can fail is shown failing on a broken copy.

* O-1 no IRI under https://w3id.org/mpc/ and no company term in the module, its shapes or its manifest.
* O-2 no 1.2 company title or team name in any literal (MPC, RVCO, CPVC, GFVC, CCI, BP&A and the rest of the register).
* O-3 a responsibility assignment points at a process of the working core; the module holds none yet.
* O-4 the map pairs each of 1.2's 940 assignments, 60 role titles, 15 vocabulary terms and 1 source record with one row.
* O-5 the RACI pattern holds: one role, one process, one level and one source per assignment (the shapes).
* O-6 and O-11 each role type and unit type has one label, one definition and a complete tier 1 public source, with
  each cited source's passages recorded word for word and each definition term checked against them.
* O-7 and O-9 1.2's RACI queries, moved to the new prefix, answer on a worked example and give nothing on the old one.
* O-8 the control relationship shape accepts a valid control and rejects one without its date.
* O-12 no typical RACI row is in the module; each owed row names its stand-in decision and its target.
* The held terms (sourceRoleText, R07, R08, R15 to R20) are not in the module; the naming rule holds (no IRI the core or
  lane declares, no label shared); the role families sit on the core's L1 areas.
* The module passes checks V1 to V9 in module mode and adds no failure to check_taxonomy.py.
* The README, the decision row and BUILD-STATUS state the figures, each computed from the data; the written files are
  what build_candidate.py writes, byte for byte (DSBP-DEC-0050), and scripts/check.sh runs this test.
"""
from __future__ import annotations

import csv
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
from rdflib.namespace import DCTERMS, OWL, RDF, RDFS, SKOS, XSD

HERE = Path(__file__).resolve().parent
DSBP_ROOT = HERE.parents[1]
REPO = HERE.parents[2]
sys.path.insert(0, str(DSBP_ROOT / "validation"))
import dsbp_checks as d  # noqa: E402

_spec = importlib.util.spec_from_file_location("b31_build_candidate", HERE / "build_candidate.py")
b31 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(b31)

ORG = rdflib.Namespace("http://www.w3.org/ns/org#")
SH = rdflib.Namespace("http://www.w3.org/ns/shacl#")
OLD_NS = d.module_namespace("organization")
OLD_QUERIES = REPO / "business_architecture" / "ontology" / "regression" / "queries"
MODULE_DIR = DSBP_ROOT / "ontology" / "organization"
MIGRATION = DSBP_ROOT / "migration"
TAXONOMY = REPO / "skills" / "ontology" / "scripts" / "check_taxonomy.py"
CORE_TAXONOMY_FAILS = 4  # B28's taxonomy-known.csv: TX-3's 2 and TX-4's 2
RACI_QUERIES = ("q03a-raci", "q03b-assignments-resolve", "q04a-no-accountable", "q04b-raci-has-accountable", "q05-roles")
COMPANY_WORDS = ("MPC", "Marathon", "MPLX", "RVCO", "CPVC", "GFVC", "CCI", "BP&A")
HELD = {"commercial-scheduler", "refinery-planner", "head-of-finance", "head-of-legal", "head-of-refining",
        "head-of-commercial-supply-and-trading", "head-of-logistics", "head-of-human-resources"}


def read(name: str) -> list[dict]:
    with (HERE / name).open(newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


@pytest.fixture(scope="module")
def baseline():
    return d.load(d.MODULE_BASELINES["organization"])


@pytest.fixture(scope="module")
def core():
    return d.load(d.WORKING_CORE)


@pytest.fixture(scope="module")
def outputs():
    return b31.build()


def parse(text: str) -> rdflib.Graph:
    g = rdflib.Graph()
    g.parse(data=text, format="turtle")
    return g


@pytest.fixture(scope="module")
def module(outputs):
    return parse(outputs["module"])


@pytest.fixture(scope="module")
def shapes(outputs):
    return parse(outputs["shapes"])


@pytest.fixture(scope="module")
def map_rows(outputs):
    return list(csv.DictReader(outputs["map"].splitlines()))


@pytest.fixture(scope="module")
def process_rows():
    return d.read_map(MIGRATION / "core-process-map.csv")


def copy(g: rdflib.Graph) -> rdflib.Graph:
    out = rdflib.Graph()
    for t in g:
        out.add(t)
    return out


def proc(ident: str) -> URIRef:
    return URIRef(f"{d.NEW_PROC}{ident}")


def role(slug: str) -> URIRef:
    return URIRef(f"{d.DSBP}role-type/{slug}")


def unit(slug: str) -> URIRef:
    return URIRef(f"{d.DSBP}unit-type/{slug}")


def built_rows() -> list[dict]:
    return [r for r in read("role-types.csv") if r["status"] == "built"]


def term_iri(r: dict) -> URIRef:
    return role(r["slug"]) if r["kind"] == "role type" else unit(r["slug"])


# O-1 and O-2: no old namespace, no company name or title ---------------------------------------------------------

def o1(module: rdflib.Graph, texts: list[str]) -> list[str]:
    fails = [f"old namespace in {t[:40]!r}" for t in texts if "w3id.org/mpc" in t]
    fails += [str(x) for t in module for x in t if isinstance(x, URIRef) and "w3id.org/mpc" in str(x)]
    return fails + d.company_neutral(module)


def o2(module: rdflib.Graph) -> list[str]:
    return [f"{w!r} in {str(o)[:50]!r}" for _, _, o in module if isinstance(o, Literal)
            for w in COMPANY_WORDS if re.search(rf"(?<![A-Za-z]){re.escape(w)}(?![A-Za-z])", str(o))]


def test_o1_no_old_namespace_or_company_name(module, outputs):
    assert o1(module, [outputs["module"], outputs["shapes"], outputs["manifest"]]) == []
    assert o2(module) == []


def test_o1_fails_on_a_copy_with_the_old_title(module, outputs):
    bad = copy(module)
    bad.add((b31.ONTOLOGY, DCTERMS.title, Literal("MPC Organization Module", lang="en")))
    assert any("'MPC'" in f for f in o1(bad, []))
    assert o1(module, [outputs["manifest"].replace(str(b31.ONTOLOGY), str(OLD_NS).rstrip("/"))])
    bad = copy(module)
    bad.add((role("trader"), SKOS.prefLabel, Literal("x", lang="en")))
    bad.add((URIRef(str(OLD_NS) + "role/trader"), SKOS.prefLabel, Literal("x", lang="en")))
    assert o1(bad, [])


def test_o2_fails_on_a_copy_with_a_company_title(module):
    bad = copy(module)
    bad.add((role("trader"), SKOS.altLabel, Literal("RVCO Advisor", lang="en")))
    assert o2(bad) == ["'RVCO' in 'RVCO Advisor'"]


# O-3: an assignment points at a process of the working core ------------------------------------------------------

def o3(module: rdflib.Graph, core: rdflib.Graph) -> list[str]:
    procs = d.processes(core)
    return [f"{a} is for {p}, not a process of the working core" for a, p in module.subject_objects(d.DSBP.forProcess)
            if p not in procs]


def example_assignment(g: rdflib.Graph, process: URIRef, level: str = "accountable", name: str = "a1") -> URIRef:
    a = URIRef(f"https://example.org/assignment/{name}")
    g.add((a, RDF.type, d.DSBP.ResponsibilityAssignment))
    g.add((a, d.DSBP.forProcess, process))
    g.add((a, d.DSBP.assignedRole, role("trader")))
    g.add((a, d.DSBP.raciLevel, URIRef(f"{d.DSBP}raci-level/{level}")))
    g.add((a, DCTERMS.source, URIRef("https://www.ecfr.gov/current/title-17/chapter-I/part-23/subpart-J/section-23.600")))
    return a


def test_o3_the_module_holds_no_assignment_and_the_check_reads_the_core(module, core):
    assert not list(module.subjects(RDF.type, d.DSBP.ResponsibilityAssignment))
    assert o3(module, core) == []
    good = copy(module)
    example_assignment(good, proc("DSBP-P-000230"))
    assert o3(good, core) == []


def test_o3_fails_on_an_assignment_for_an_old_process(module, core):
    bad = copy(module)
    example_assignment(bad, URIRef(f"{d.OLD_PROC}CM-1-1-2-1"))
    assert len(o3(bad, core)) == 1


# O-4: one map row for each term, title, assignment and source of 1.2 ---------------------------------------------

def test_o4_the_map_has_one_row_for_each_term_and_source(map_rows, baseline):
    terms, sources, placements, other = d.split_module_rows(map_rows, OLD_NS)
    assert len(terms) == len(d.module_terms(baseline, OLD_NS)) == 1015
    assert len(sources) == len(d.source_records(baseline)) == 1
    assert placements == [] and other == []
    kinds = {"assignment": 0, "role": 0, "vocabulary": 0}
    for r in terms:
        local = r["baseline_iri"][len(str(OLD_NS)):]
        kinds["assignment" if local.startswith("assignment/") else "role" if local.startswith("role/") else
              "vocabulary"] += 1
    assert kinds == {"assignment": 940, "role": 60, "vocabulary": 15}
    assert [r["status"] for r in sources] == ["excluded"]
    assert not [r for r in map_rows if r["status"] == "deprecated"]


def test_o4_each_assignment_was_on_a_process_the_core_excludes(map_rows, baseline, process_rows):
    status = {r["baseline_iri"]: r["status"] for r in process_rows}
    rows = [r for r in map_rows if "/assignment/" in r["baseline_iri"]]
    assert {r["status"] for r in rows} == {"excluded"}
    for r in rows:
        p = baseline.value(URIRef(r["baseline_iri"]), OLD_NS.forProcess)
        assert status[str(p)] == "excluded", r["baseline_iri"]
        assert d.local_id(str(p)) in r["note"]


def test_o4_each_role_title_names_its_generic_successor(map_rows):
    successors = {r["baseline_iri"]: r["generic_successor"] for r in read("role-successors.csv")}
    rows = [r for r in map_rows if "/role/" in r["baseline_iri"]]
    assert len(rows) == len(successors) == 60
    for r in rows:
        assert r["status"] == "excluded" and not r["new_iri"]
        assert f"generic successor: {successors[r['baseline_iri']]}" in r["note"]
    # Each successor names a role or unit type of role-types.csv by its label and status, or says none was found.
    types = {(t["label"], t["status"]) for t in read("role-types.csv")}
    for s in successors.values():
        named = re.findall(r"(?:role|unit) type (.+?) \((built|held)\)", s)
        assert named or s.startswith(("none", "a team or unit name")), s
        assert all(n in types for n in named), s


def test_o4_the_vocabulary_rows(map_rows):
    rows = {r["baseline_iri"][len(str(OLD_NS)):]: r for r in map_rows if r["baseline_iri"].startswith(str(OLD_NS))
            and "/" not in r["baseline_iri"][len(str(OLD_NS)):]}
    rows |= {k: r for r in map_rows for k in [r["baseline_iri"][len(str(OLD_NS)):]] if k.startswith("raci-level/")}
    assert rows["sourceRoleText"]["status"] == "excluded" and "ORG-S-1" in rows["sourceRoleText"]["note"]
    assert rows["RaciLevel"]["status"] == "relabeled"
    kept = {k for k, r in rows.items() if r["status"] in d.KEEPS_IRI}
    assert kept == {"ControlRelationship", "RaciLevel", "ResponsibilityAssignment", "asOf", "assignedRole",
                    "controlledEntity", "controllingEntity", "forProcess", "ownershipShare", "raciLevel",
                    "raci-level/accountable", "raci-level/consulted", "raci-level/informed", "raci-level/responsible"}
    for k in kept:
        assert rows[k]["new_iri"] == str(d.DSBP) + k


def test_o4_fails_on_a_map_with_one_row_dropped(map_rows, baseline, module, process_rows):
    assert d.module_moved(baseline, map_rows, module, process_rows, OLD_NS) == []
    assert d.module_moved(baseline, map_rows[:-1], module, process_rows, OLD_NS)


# O-5 and O-8: the shapes ------------------------------------------------------------------------------------------

def shacl(data: rdflib.Graph, shapes: rdflib.Graph):
    import pyshacl
    ok, report, _ = pyshacl.validate(data, shacl_graph=shapes, inference="none")
    results = [(report.value(r, SH.focusNode), str(report.value(r, SH.resultMessage)))
               for r in report.subjects(RDF.type, SH.ValidationResult)]
    return ok, results


def test_o5_the_shapes_conform_on_the_module_and_the_core(module, core, shapes):
    assert shacl(module + core, shapes) == (True, [])
    good = copy(module)
    example_assignment(good, proc("DSBP-P-000230"))
    assert shacl(good + core, shapes)[0]


def test_o5_the_shapes_reject_an_assignment_with_two_levels(module, core, shapes):
    bad = copy(module)
    a = example_assignment(bad, proc("DSBP-P-000230"))
    bad.add((a, d.DSBP.raciLevel, URIRef(f"{d.DSBP}raci-level/responsible")))
    ok, results = shacl(bad + core, shapes)
    assert not ok and (a, "An assignment has exactly one RACI level.") in results


def test_o5_the_shapes_no_longer_ask_for_the_source_role_text(shapes):
    assert not list(shapes.subjects(SH.path, d.DSBP.sourceRoleText))
    assert not [t for t in shapes if "sourceRoleText" in " ".join(map(str, t))]


def control(g: rdflib.Graph, dated: bool = True) -> URIRef:
    c, a, b = (URIRef(f"https://example.org/{x}") for x in ("control", "parent", "child"))
    for x in (a, b):
        g.add((x, RDF.type, ORG.FormalOrganization))
    g.add((c, RDF.type, d.DSBP.ControlRelationship))
    g.add((c, d.DSBP.controllingEntity, a))
    g.add((c, d.DSBP.controlledEntity, b))
    g.add((c, d.DSBP.ownershipShare, Literal("0.5", datatype=XSD.decimal)))
    g.add((c, DCTERMS.source, URIRef("https://example.org/filing")))
    if dated:
        g.add((c, d.DSBP.asOf, Literal("2025-12-31", datatype=XSD.date)))
    return c


def test_o8_the_control_shape_accepts_a_dated_control_and_rejects_an_undated_one(module, shapes):
    good = copy(module)
    control(good)
    assert shacl(good, shapes)[0]
    bad = copy(module)
    c = control(bad, dated=False)
    ok, results = shacl(bad, shapes)
    assert not ok and (c, "A control relationship states the date it held.") in results


def test_the_shapes_reject_a_role_type_without_a_definition_or_source(module, shapes):
    for p in (SKOS.definition, DCTERMS.source):
        bad = copy(module)
        bad.remove((role("trader"), p, None))
        ok, results = shacl(bad, shapes)
        assert not ok and {f for f, _ in results} == {role("trader")}
    bad = copy(module)
    bad.remove((unit("risk-management-unit"), SKOS.definition, None))
    assert not shacl(bad, shapes)[0]


# O-6 and O-11: each role type and unit type, its definition and its public source --------------------------------

def sources_by_key() -> dict:
    with (DSBP_ROOT / "registers" / "sources.csv").open(newline="", encoding="utf-8") as fh:
        register = {r["key"]: r for r in csv.DictReader(fh)}
    batch = {r["key"]: r | {"address": r["url"]} for r in read("sources.csv")}
    return {k: register.get(k, {}) | batch.get(k, {}) for k in set(register) | set(batch)}


def o6(module: rdflib.Graph) -> list[str]:
    fails = []
    srcs, quotes = sources_by_key(), read("quotes.csv")
    for r in built_rows():
        t = term_iri(r)
        for p in (SKOS.prefLabel, SKOS.definition):
            if len(list(module.objects(t, p))) != 1:
                fails.append(f"{r['slug']} has {len(list(module.objects(t, p)))} {d.local_id(str(p))}")
        if module.value(t, SKOS.prefLabel) != Literal(r["label"], lang="en"):
            fails.append(f"{r['slug']}'s label is not {r['label']!r}")
        cited = {str(s) for s in module.objects(t, DCTERMS.source)}
        want = {srcs[k]["address"] for k in r["sources"].split()}
        if cited != want:
            fails.append(f"{r['slug']} cites {sorted(cited)}, not {sorted(want)}")
        for s in module.objects(t, DCTERMS.source):
            if d._public(module, s):
                fails.append(f"{r['slug']}'s source {s} lacks {d._public(module, s)}")
        for k in r["sources"].split():
            # The register leaves tier blank on sources carried from 1.2; a federal regulation on eCFR is tier 1.
            if srcs[k].get("tier") != "1" and srcs[k].get("publisher") != "Office of the Federal Register (eCFR)":
                fails.append(f"{r['slug']}'s source {k} is not tier 1")
            if not [q for q in quotes if q["term"] == r["slug"] and q["source"] == k]:
                fails.append(f"{r['slug']} has no recorded passage from {k}")
    return fails


def test_o6_each_role_and_unit_type_has_its_label_definition_and_tier_1_source(module):
    assert o6(module) == []
    assert len(built_rows()) == 21
    assert {r["slug"] for r in read("role-types.csv") if r["status"] == "held"} == HELD


def test_o6_fails_on_a_copy_without_a_source(module):
    bad = copy(module)
    bad.remove((role("refinery-operator"), DCTERMS.source, None))
    assert o6(bad) == ["refinery-operator cites [], not ['https://www.onetonline.org/link/summary/51-8093.00']"]


def test_o11_role_types_map_to_o_net_where_the_source_is_o_net(module):
    for r in built_rows():
        matches = {str(m) for m in module.objects(term_iri(r), SKOS.closeMatch)}
        assert matches == ({r["close_match"]} if r["close_match"] else set()), r["slug"]
        if any(k.startswith("onet-") for k in r["sources"].split()):
            assert r["close_match"], r["slug"]


def test_the_types_and_schemes(module):
    for r in built_rows():
        t = term_iri(r)
        scheme = d.DSBP.RoleTypes if r["kind"] == "role type" else d.DSBP.OrganizationalUnitTypes
        kind = ORG.Role if r["kind"] == "role type" else d.DSBP.OrganizationalUnitType
        assert {(t, RDF.type, SKOS.Concept), (t, RDF.type, kind), (t, SKOS.inScheme, scheme),
                (t, SKOS.topConceptOf, scheme), (scheme, SKOS.hasTopConcept, t)} <= set(module), r["slug"]
        assert [str(x) for x in module.objects(t, SKOS.notation)] == [str(t)[len(str(d.DSBP)):]]  # DSBP-DEC-0100
        assert [str(x) for x in module.objects(t, SKOS.altLabel)] == ([r["alt_label"]] if r["alt_label"] else [])
        assert [str(x) for x in module.objects(t, SKOS.scopeNote)] == ([r["scope_note"]] if r["scope_note"] else [])
    for slug in HELD:
        assert (role(slug), None, None) not in module


def words(text: str) -> list[str]:
    return re.findall(r"[a-z0-9-]+", text.lower().replace("’", "'").replace("'s", "").replace("'", ""))


def test_each_definition_term_is_checked_against_its_passage(module):
    """Each phrase of each definition is in the definition, and its key words are in the passage it rests on."""
    rows, quotes = read("definition-terms.csv"), read("quotes.csv")
    assert {r["term"] for r in rows} == {r["slug"] for r in built_rows()}
    for r in rows:
        t = next(term_iri(b) for b in built_rows() if b["slug"] == r["term"])
        definition = set(words(str(module.value(t, SKOS.definition))))
        assert all(w in definition for w in words(r["phrase"]) if len(w) > 3), r
        q = [x for x in quotes if x["term"] == r["term"] and x["source"] == r["source"] and x["section"] == r["section"]]
        assert len(q) == 1, r
        assert set(words(r["quote_words"])) <= set(words(q[0]["quote"])), r


def test_the_passages_are_whole_and_dated():
    srcs = sources_by_key()
    for q in read("quotes.csv"):
        assert q["source"] in srcs and q["quote"].strip() and q["section"].strip(), q
        assert "2026-12-02" in q["how_read"] and "copied" in q["how_read"]
        assert "..." not in q["quote"] and "…" not in q["quote"]


# O-7 and O-9: 1.2's RACI queries on the new prefix ----------------------------------------------------------------

def example_graph(module: rdflib.Graph, core: rdflib.Graph) -> rdflib.Graph:
    g = copy(module) + core
    example_assignment(g, proc("DSBP-P-000230"), "accountable", "a1")
    example_assignment(g, proc("DSBP-P-000230"), "responsible", "a2")
    example_assignment(g, proc("DSBP-P-000263"), "consulted", "a3")
    return g


@pytest.mark.parametrize("name", RACI_QUERIES)
def test_o9_the_raci_queries_answer_on_the_new_prefix(module, core, name):
    g = example_graph(module, core)
    new = b31.migrated_query(name)
    old = (OLD_QUERIES / f"{name}.rq").read_text(encoding="utf-8")
    assert "w3id.org/mpc" not in new
    old_rows = {str(r[0]) for r in g.query(old)}
    if name == "q04a-no-accountable":  # 1.2's prefixes see no assignment, so even the example's process lacks one
        assert str(proc("DSBP-P-000230")) in old_rows
    else:  # 1.2's prefixes find nothing in the new graph
        assert old_rows == set()
    got = {tuple(str(v) for v in row) for row in g.query(new)}
    trader = str(role("trader"))
    if name == "q03a-raci":
        assert {(r[0], r[1], r[2]) for r in got} == {
            (str(proc("DSBP-P-000230")), f"{d.DSBP}raci-level/accountable", trader),
            (str(proc("DSBP-P-000230")), f"{d.DSBP}raci-level/responsible", trader),
            (str(proc("DSBP-P-000263")), f"{d.DSBP}raci-level/consulted", trader)}
    elif name == "q05-roles":
        assert {(r[0], r[1]) for r in got} == {(str(proc("DSBP-P-000230")), trader), (str(proc("DSBP-P-000263")), trader)}
    elif name == "q04b-raci-has-accountable":  # O-7: a process with RACI has an Accountable role
        assert got == {(str(proc("DSBP-P-000263")),)}
    elif name == "q03b-assignments-resolve":
        assert got == set()
    elif name == "q04a-no-accountable":  # ORG-S-9: information, not a failure
        assert str(proc("DSBP-P-000263")) in {r[0] for r in got} and str(proc("DSBP-P-000230")) not in {r[0] for r in got}
        live = {str(p) for p in d.processes(core) if (p, OWL.deprecated, Literal(True)) not in core
                and (p, d.DSBP.conceptKind, URIRef(f"{d.DSBP}concept-kind/structural-anchor")) not in core}
        assert {r[0] for r in got} == live - {str(proc("DSBP-P-000230"))}


# O-12: typical RACI rows owed -------------------------------------------------------------------------------------

def test_o12_no_typical_raci_row_yet_and_each_owed_row_names_its_decision(module, core):
    assert not list(module.subjects(RDF.type, d.DSBP.ResponsibilityAssignment))
    rows = read("owed-raci.csv")
    assert {r["decision"] for r in rows} == {"ORG-S-2", "ORG-S-7"}
    slugs = {r["slug"] for r in built_rows()}
    for r in rows:
        if r["decision"] == "ORG-S-2":
            assert proc(r["target"]) in d.processes(core), r
            for who in re.split(r"[;,] ?| ", r["responsible"] + " " + r["accountable"] + " "
                                + r["consulted_informed"].replace("I:", "")):
                assert not who or who in slugs, (who, r)
            assert "3 or more downstream companies" in r["enters_when"]
        else:
            assert "not yet in the core" in r["target"]
    quotes = read("quotes.csv")
    assert {(r["source"]) for r in rows} <= {q["source"] for q in quotes}


# The naming rule (stand-in pack 2, TECH-Q5) and the role families --------------------------------------------------

def declared(g: rdflib.Graph) -> set:
    return {s for s in g.subjects(RDF.type, None) if isinstance(s, URIRef) and str(s).startswith(str(d.DSBP))}


def test_no_term_is_declared_twice(module, core):
    lane = d.load(DSBP_ROOT / "ontology" / "lane" / "lane.ttl")
    assert declared(module) & (declared(core) | declared(lane)) == set()
    assert declared(module) & {s for s in core.subjects() if isinstance(s, URIRef)} == set()


def test_no_preferred_label_or_rdfs_label_is_shared(module, core):
    labels: dict = {}
    for g in (module, core):
        for s, o in list(g.subject_objects(SKOS.prefLabel)) + list(g.subject_objects(RDFS.label)):
            labels.setdefault(str(o).casefold(), set()).add(s)
    clashes = {k: v for k, v in labels.items() if len(v) > 1 and any((s, None, None) in module for s in v)}
    assert clashes == {}
    assert module.value(d.DSBP.RaciLevel, RDFS.label) == Literal("RACI levels", lang="en")


def test_the_role_families_sit_on_the_cores_areas(module, core):
    families = list(module.subjects(RDF.type, SKOS.Collection))
    assert len(families) == len(b31.FAMILIES)
    members = set()
    for f in families:
        area = module.value(f, DCTERMS.subject)
        assert core.value(area, d.DSBP.taxonomyLevel) == Literal(1), f
        label = str(module.value(f, SKOS.prefLabel))
        assert label == f"{core.value(area, SKOS.prefLabel)} roles", f
        for m in module.objects(f, SKOS.member):
            assert (m, RDF.type, ORG.Role) in module
            members.add(m)
    want = {role(r["slug"]) for r in built_rows() if r["family"]}
    assert members == want


# The module checks --------------------------------------------------------------------------------------------------

def java_works() -> bool:
    if shutil.which("java") is None:
        return False
    try:
        return subprocess.run(["java", "-version"], capture_output=True, timeout=60).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def module_args() -> list[str]:
    return ["--module", "organization", "--candidate", str(MODULE_DIR / "organization.ttl"),
            "--map", str(MIGRATION / "core-process-map.csv"), "--term-map", str(MIGRATION / "organization-term-map.csv"),
            "--approved", str(MIGRATION / "organization-approved.txt"),
            "--shapes", str(MODULE_DIR / "organization-shapes.ttl"),
            "--queries", str(DSBP_ROOT / "regression" / "queries"),
            "--answers", str(DSBP_ROOT / "regression" / "answers")]


def test_the_module_passes_checks_v1_to_v9(capsys):
    skip = [] if java_works() and importlib.util.find_spec("owlready2") else ["--skip", "V8"]
    assert d.main(module_args() + skip) == 0
    out = capsys.readouterr().out
    for cid in ("V1", "V2", "V3", "V4", "V5", "V6", "V7", "V9"):
        assert f"{cid}: pass" in out


def test_v2_fails_a_retained_term_whose_definition_changed(baseline, map_rows, module, process_rows):
    bad = copy(module)
    bad.set((d.DSBP.forProcess, SKOS.definition, Literal("changed", lang="en")))
    assert d.module_moved(baseline, map_rows, bad, process_rows, OLD_NS)


def test_question_60_answers_from_role_types_csv(module, core, outputs):
    want = sorted((str(term_iri(r)), r["label"], srcs, r["close_match"]) for r in built_rows() if r["kind"] == "role type"
                  for srcs in [sources_by_key()[k]["address"] for k in r["sources"].split()])
    got = sorted(tuple(str(v) if v is not None else "" for v in row) for row in (module + core).query(outputs["query:q60a-role-types"]))
    assert got == want
    assert list(csv.reader(outputs["answer:q60a-role-types"].splitlines()))[1:] == [list(r) for r in want]


def test_v9_fails_on_a_copy_without_a_role_type(module, core):
    queries, answers = DSBP_ROOT / "regression" / "queries", DSBP_ROOT / "regression" / "answers"
    assert d.competency_questions(module + core, queries, answers, ["q60a-role-types"]) == []
    bad = copy(module)
    bad.remove((role("trader"), None, None))
    assert d.competency_questions(bad + core, queries, answers, ["q60a-role-types"])


def taxonomy_failures(paths: list[Path]) -> list[str]:
    out = subprocess.run([sys.executable, str(TAXONOMY), f"--code-property={DCTERMS.identifier}", *map(str, paths)],
                         capture_output=True, text=True)
    return [line for line in out.stdout.splitlines() if line.startswith("FAIL ")]


def test_the_module_adds_no_taxonomy_failure():
    assert len(taxonomy_failures([d.WORKING_CORE])) == CORE_TAXONOMY_FAILS
    assert sorted(taxonomy_failures([d.WORKING_CORE, MODULE_DIR / "organization.ttl"])) == sorted(
        taxonomy_failures([d.WORKING_CORE]))


def test_the_manifest_names_the_core_and_hashes_its_files(outputs):
    m = json.loads(outputs["manifest"])
    assert m["ontology_iri"] == str(b31.ONTOLOGY) and m["release_candidate"] is True and m["approved_by"] is None
    assert m["requires"]["core"]["path"] == "ds_business_process/ontology/core/core.ttl"
    assert set(m["files"]) == {"organization.ttl", "organization-shapes.ttl"}
    assert m["decisions"] == [b31.DECISION] and m["questions"] == {"60": ["q60a-role-types"]}
    assert m["ontology_iri_status"].startswith("provisional")
    assert m["baseline"]["version"] == "2.2.0"


def test_the_change_log_opens_with_its_predecessor(outputs):
    first = outputs["changelog"].splitlines()[0]
    assert "organization 2.2.0" in first and "migration/organization-term-map.csv" in first


# The files map ------------------------------------------------------------------------------------------------------

DRAFT_COLUMNS = ["path", "disposition", "kind", "target_path", "reason", "basis", "company_terms", "env_names",
                 "old_ns_iris", "credential_like"]


def test_the_files_map_holds_every_organization_file_of_the_baseline(outputs):
    assert outputs["files"].splitlines()[0].split(",") == DRAFT_COLUMNS
    rows = list(csv.DictReader(outputs["files"].splitlines()))
    for r in rows:
        assert (REPO / r["path"]).is_file(), r["path"]
        assert r["disposition"] in {"migrate-as-is", "migrate-generalized", "superseded", "exclude"}, r
        if r["basis"].endswith("(built by batch B31)"):
            assert (REPO / r["target_path"]).is_file(), r["target_path"]
        history = "/previous/" in r["path"] or r["path"].endswith("releases/organization/CHANGELOG.md")
        assert history == r["basis"].startswith("HC-3"), r["path"]
        assert (r["kind"] == "excluded") == (r["disposition"] in {"superseded", "exclude"}), r
    on_disk = sorted(p.relative_to(REPO).as_posix() for p in (REPO / "business_architecture").rglob("*")
                     if p.is_file() and "/organization/" in p.relative_to(REPO).as_posix())
    queries = [f"business_architecture/ontology/regression/queries/{q}.rq" for q in RACI_QUERIES + ("q49-who-answers",)]
    assert sorted(r["path"] for r in rows) == sorted(on_disk + queries)


# The record: every figure computed from the data --------------------------------------------------------------------

NUM = r"(?<![\d,])(\d[\d,]*)(?![\d,])"


def figures(pattern: str, text: str) -> list[int]:
    found = re.findall(pattern.replace("N", NUM), text)
    return [int(x.replace(",", "")) for m in found for x in (m if isinstance(m, tuple) else (m,))]


def flat(path: Path) -> str:
    return " ".join(path.read_text(encoding="utf-8").split())


def row(ident: str) -> str:
    register = (DSBP_ROOT / "registers" / "decision-register.md").read_text(encoding="utf-8")
    return next(line for line in register.splitlines() if line.startswith(f"| {ident} |"))


@pytest.fixture(scope="module")
def counts(map_rows, outputs):
    files = list(csv.DictReader(outputs["files"].splitlines()))
    types = read("role-types.csv")
    return {"rows": len(map_rows), "kept": sum(r["status"] in d.KEEPS_IRI for r in map_rows),
            "excluded": sum(r["status"] == "excluded" for r in map_rows),
            "roles": sum(r["kind"] == "role type" and r["status"] == "built" for r in types),
            "units": sum(r["kind"] == "unit type" and r["status"] == "built" for r in types),
            "held": sum(r["status"] == "held" for r in types), "families": len(b31.FAMILIES),
            "owed": len(read("owed-raci.csv")), "files": len(files),
            "passages": len(read("quotes.csv")), "sources": len({q["source"] for q in read("quotes.csv")})}


def test_the_readme_states_the_figures(counts):
    text, c = flat(HERE / "README.md"), counts
    assert figures(r"`migration/organization-term-map.csv` has N rows: N kept and N excluded", text) == [
        c["rows"], c["kept"], c["excluded"]]
    assert figures(r"N role types and N unit types", text) == [c["roles"], c["units"]]
    assert figures(r"N role types are held", text) == [c["held"]]
    assert figures(r"N role families", text) == [c["families"]]
    assert figures(r"N typical RACI rows are owed", text) == [c["owed"]]
    assert figures(r"N passages from N sources", text) == [c["passages"], c["sources"]]
    assert figures(r"`migration/organization-files.csv` holds the module's N rows", text) == [c["files"]]
    for r in read("role-types.csv"):
        assert f"| {r['label']} |" in text
    for k in ("ORG-S-1", "ORG-S-2", "ORG-S-3", "ORG-S-7", "ORG-S-8", "ORG-S-9"):
        assert k in text


def test_the_decision_row_holds_the_figures(counts):
    text, c = row(b31.DECISION), counts
    cells = text.split(" | ")
    assert cells[2].endswith(" Proposed (delegated under DSBP-DEC-0040), pending the independent review.") or \
        cells[2].endswith(" Decided (delegated under DSBP-DEC-0040).")
    assert figures(r"`migration/organization-term-map.csv` has N rows", cells[2]) == [c["rows"]]
    assert figures(r"N role types and N unit types", cells[2]) == [c["roles"], c["units"]]
    assert figures(r"N typical RACI rows are owed", cells[2]) == [c["owed"]]
    assert "provisional" in cells[2] and "ORG-S-2" in cells[2] and "ORG-S-7" in cells[2]
    owner = cells[3]
    assert owner.startswith("Stand-in (the owner's delegation of 2026-12-01), decision pack 1, decision 1, and decision "
                            "pack 2, ORG-S-1 to ORG-S-9")
    assert owner.endswith("Applying it: delegated under DSBP-DEC-0040.") or \
        ("Independent reviewer (Claude Fable 5.2):" in owner
         and owner.endswith("only the status of this decision changed, here, in B31's README and in BUILD-STATUS."))
    assert not re.search(r"\d held", text)


def test_build_status_records_the_batch(counts):
    status = flat(DSBP_ROOT / "BUILD-STATUS.md")
    assert "organization started: B31 applied as a candidate (DSBP-DEC-0106, " in status
    assert figures(r"organization started: B31 .*?N role types and N unit types", status) == [counts["roles"],
                                                                                            counts["units"]]


def test_the_source_register_lists_each_new_source():
    with (DSBP_ROOT / "registers" / "sources.csv").open(newline="", encoding="utf-8") as fh:
        register = {r["key"]: r for r in csv.DictReader(fh)}
    for r in read("sources.csv"):
        assert register[r["key"]]["listed_in"] == "batches/B31-organization-module/sources.csv"
        assert int(register[r["key"]]["cited_by"]) >= 1, r["key"]


# The applied batch: the files are what build_candidate.py writes, byte for byte (DSBP-DEC-0050) ------------------

@pytest.fixture(scope="module")
def fresh(tmp_path_factory):
    out = tmp_path_factory.mktemp("fresh")
    subprocess.run([sys.executable, str(HERE / "build_candidate.py"), "--out-dir", str(out)], check=True, cwd=HERE)
    return out


@pytest.mark.parametrize("key", sorted(b31.OUT))
def test_the_written_file_is_what_the_script_writes(fresh, key):
    path = b31.OUT[key]
    assert path.read_bytes() == (fresh / path.relative_to(DSBP_ROOT)).read_bytes()
    assert b"\r" not in path.read_bytes()


def test_the_manifest_hashes_match_the_written_files():
    import hashlib
    m = json.loads((MODULE_DIR / "manifest.json").read_text(encoding="utf-8"))
    for name, want in m["files"].items():
        assert hashlib.sha256((MODULE_DIR / name).read_bytes()).hexdigest() == want


def test_check_sh_runs_this_test():
    text = (REPO / "scripts" / "check.sh").read_text(encoding="utf-8")
    assert "ds_business_process/batches/B31-organization-module/test_b31_organization_module.py" in text
