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
* The module passes checks V1 to V7 and V9 in module mode, and check V8 on the module as written (asOf's xsd:date
  range read as rdfs:Literal, DSBP-DEC-0107) and on a copy without that range; it adds no failure to check_taxonomy.py.
* The README, the decision row and BUILD-STATUS state the figures, each computed from the data; the written files are
  what build_candidate.py writes, byte for byte (DSBP-DEC-0050), and scripts/check.sh runs this test from
  batch_suite.py's list.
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
# B28's taxonomy-known.csv: TX-3's 2 and TX-4's 2. Since B268 (DSBP-DEC-0428) the working Core's creator is an agent,
# not the untagged literal TX-3 counted, so one of TX-3's two is gone.
CORE_TAXONOMY_FAILS = 3
RACI_QUERIES = b31.RACI_QUERIES
COMPANY_WORDS = ("MPC", "Marathon", "MPLX", "RVCO", "CPVC", "GFVC", "CCI", "BP&A")
HELD = {"commercial-scheduler", "refinery-planner", "head-of-finance", "head-of-legal", "head-of-refining",
        "head-of-commercial-supply-and-trading", "head-of-logistics", "head-of-human-resources",
        "trader", "internal-auditor"}


# This batch built for release 1.0.0, so V5 applies that release's company-terms register; 1.0.1 added terms
# (DSBP-DEC-0427).
V5_REGISTER = "1.0.0"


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
    return fails + d.company_neutral(module, register=V5_REGISTER)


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
    bad.add((role("credit-analyst"), SKOS.prefLabel, Literal("x", lang="en")))
    bad.add((URIRef(str(OLD_NS) + "role/trader"), SKOS.prefLabel, Literal("x", lang="en")))
    assert o1(bad, [])


def test_o2_fails_on_a_copy_with_a_company_title(module):
    bad = copy(module)
    bad.add((role("credit-analyst"), SKOS.altLabel, Literal("RVCO Advisor", lang="en")))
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
    g.add((a, d.DSBP.assignedRole, role("credit-analyst")))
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



def test_raci_rejects_an_unlisted_value_even_if_it_claims_membership(module, shapes):
    graph = copy(module)
    subject = URIRef("https://example.org/untyped-record")
    value = URIRef("https://example.org/unlisted-raci-level")
    graph.add((subject, d.DSBP.raciLevel, value))
    graph.add((value, SKOS.inScheme, d.DSBP.RaciLevel))
    from pyshacl import validate

    conforms, report, _ = validate(graph, shacl_graph=shapes, inference="none")
    assert not conforms
    result, = report.subjects(RDF.type, SH.ValidationResult)
    assert (result, SH.focusNode, value) in report
    assert (result, SH.sourceConstraintComponent, SH.InConstraintComponent) in report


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


def test_the_control_shape_rejects_an_as_of_value_that_is_not_a_date(module, shapes):
    bad = copy(module)
    c = control(bad, dated=False)
    bad.add((c, d.DSBP.asOf, Literal("2025-12-31T00:00:00", datatype=XSD.dateTime)))
    ok, results = shacl(bad, shapes)
    assert not ok and (c, "A control relationship states the date it held.") in results


# OWL 2's datatype map (OWL 2 Structural Specification, Second Edition, 11 December 2012, section 4). 1.2's range
# xsd:date on asOf is the module's one range outside it, and it is kept (semantic identity). Check V8 reads such a range
# as rdfs:Literal for the reasoner (validation/dsbp_checks.py, NOT_OWL2_DATATYPES; batch B32, DSBP-DEC-0107), so V8 runs
# on the module as written; whether that reading settles the range is owed, as the manifest's owed list says.
OWL2_DATATYPES = {XSD[x] for x in (
    "decimal", "integer", "nonNegativeInteger", "nonPositiveInteger", "positiveInteger", "negativeInteger", "long", "int",
    "short", "byte", "unsignedLong", "unsignedInt", "unsignedShort", "unsignedByte", "double", "float", "string",
    "normalizedString", "token", "language", "Name", "NCName", "NMTOKEN", "boolean", "hexBinary", "base64Binary",
    "anyURI", "dateTime", "dateTimeStamp")} | {OWL.real, OWL.rational, RDF.PlainLiteral, RDF.XMLLiteral, RDFS.Literal}


def outside_owl2(g: rdflib.Graph) -> set:
    return {(p, RDFS.range, r) for p in g.subjects(RDF.type, OWL.DatatypeProperty) for r in g.objects(p, RDFS.range)
            if r not in OWL2_DATATYPES}


def test_the_only_range_outside_owl_2s_datatype_map_is_1_2s_date_range(module):
    assert outside_owl2(module) == {(d.DSBP.asOf, RDFS.range, XSD.date)}
    assert any("check V8" in x and "xsd:date" in x for x in b31.OWED)


def test_the_range_check_fails_on_another_range_outside_the_map(module):
    bad = copy(module)
    bad.add((d.DSBP.ownershipShare, RDFS.range, XSD.gYear))
    assert outside_owl2(bad) == {(d.DSBP.asOf, RDFS.range, XSD.date), (d.DSBP.ownershipShare, RDFS.range, XSD.gYear)}


def test_the_shapes_reject_a_role_type_without_a_definition_or_source(module, shapes):
    for p in (SKOS.definition, DCTERMS.source):
        bad = copy(module)
        bad.remove((role("credit-analyst"), p, None))
        ok, results = shacl(bad, shapes)
        assert not ok and {f for f, _ in results} == {role("credit-analyst")}
    bad = copy(module)
    bad.remove((unit("risk-management-unit"), SKOS.definition, None))
    assert not shacl(bad, shapes)[0]



def test_the_shapes_reject_a_unit_type_whose_name_is_not_english(module, shapes):
    """The PR reviewer's finding: the unit type shape says "exactly one English name", as the role shape does, so it
    asks for the language tag "en" too."""
    bad = copy(module)
    t = unit("risk-management-unit")
    bad.set((t, SKOS.prefLabel, Literal("unité de gestion des risques", lang="fr")))
    ok, results = shacl(bad, shapes)
    assert not ok and results == [(t, "A unit type has exactly one English name.")]

# O-6 and O-11: each role type and unit type, its definition and its public source --------------------------------

def sources_by_key() -> dict:
    with (DSBP_ROOT / "registers" / "sources.csv").open(newline="", encoding="utf-8") as fh:
        register = {r["key"]: r for r in csv.DictReader(fh)}
    batch = {r["key"]: r | {"address": r["url"]} for r in read("sources.csv")}
    return {k: register.get(k, {}) | batch.get(k, {}) for k in set(register) | set(batch)}


def o6(module: rdflib.Graph, core: rdflib.Graph) -> list[str]:
    records = module + core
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
            if missing := d._public(records, s):
                fails.append(f"{r['slug']}'s source {s} lacks {missing}")
        for k in r["sources"].split():
            # The register leaves tier blank on sources carried from 1.2; a federal regulation on eCFR is tier 1.
            if srcs[k].get("tier") != "1" and srcs[k].get("publisher") != "Office of the Federal Register (eCFR)":
                fails.append(f"{r['slug']}'s source {k} is not tier 1")
            if not [q for q in quotes if q["term"] == r["slug"] and q["source"] == k]:
                fails.append(f"{r['slug']} has no recorded passage from {k}")
    return fails


def test_o6_each_role_and_unit_type_has_its_label_definition_and_tier_1_source(module, core):
    assert o6(module, core) == []
    assert len(built_rows()) == 19
    assert {r["slug"] for r in read("role-types.csv") if r["status"] == "held"} == HELD


def test_o6_fails_on_a_copy_without_a_source(module, core):
    bad = copy(module)
    bad.remove((role("refinery-operator"), DCTERMS.source, None))
    assert o6(bad, core) == ["refinery-operator cites [], not ['https://www.onetonline.org/link/summary/51-8093.00']"]


def o11(module: rdflib.Graph) -> list[str]:
    fails = []
    for r in built_rows():
        matches = {str(m) for m in module.objects(term_iri(r), SKOS.closeMatch)}
        if matches != ({r["close_match"]} if r["close_match"] else set()):
            fails.append(f"{r['slug']} matches {sorted(matches)}")
        if any(k.startswith("onet-") for k in r["sources"].split()) and not r["close_match"]:
            fails.append(f"{r['slug']} rests on O*NET but has no match")
    return fails


def test_o11_role_types_map_to_o_net_where_the_source_is_o_net(module):
    assert o11(module) == []


def test_o11_fails_on_a_copy_without_a_match(module):
    bad = copy(module)
    bad.remove((role("refinery-operator"), SKOS.closeMatch, None))
    assert o11(bad) == ["refinery-operator matches []"]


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


# Words a definition may hold outside its checked phrases: connecting words, and the head noun of a type's kind.
LINKING = {"which", "that", "with", "from", "such", "this", "those", "their", "them", "they", "have", "been", "into",
           "where", "whom", "also", "more", "than", "only", "under", "over", "about", "shall", "will", "does", "person",
           "persons", "team", "unit", "individual", "including", "whether", "upon", "both", "within", "same", "many"}


def stem(word: str) -> str:
    return word[:5]


# Words a checked phrase may hold that its passage need not: function words, and the head nouns a type's kind supplies.
STOPWORDS = {"a", "an", "the", "of", "in", "on", "to", "and", "or", "for", "by", "with", "at", "as", "is", "be", "it",
             "its", "that", "which", "who", "from", "into", "any", "each", "such"}
KIND_NOUNS = {"person", "persons", "individual", "team", "unit"}


def root(word: str) -> str:
    """A word with one ending (-ing, -ed, -es, -e, -s) taken off, on its first 5 letters, so that "signs" meets
    "signing" and "gauge" meets "gauging"."""
    for end in ("ing", "ed", "es", "e", "s"):
        if word.endswith(end) and len(word) >= len(end) + 3:
            word = word[:-len(end)]
            break
    return word[:5]


def not_in_passage(phrase: str, passage: str) -> list[str]:
    """The phrase's own content words (not a function word or a kind's head noun) that its passage does not hold."""
    held = {root(w) for w in words(passage)}
    return [w for w in words(phrase) if w not in STOPWORDS | KIND_NOUNS and root(w) not in held]


def uncovered(definition: str, phrases: list[str]) -> list[str]:
    """The content words of a definition (more than 3 letters, not a connecting word) that no checked phrase holds,
    compared on their first 5 letters, so that inflections match."""
    held = {stem(w) for p in phrases for w in words(p)}
    return [w for w in words(definition) if len(w) > 3 and w not in LINKING and stem(w) not in held]


def in_order(phrase: list[str], text: list[str]) -> bool:
    """The phrase's words are one unbroken run of the text's words (the quick check of 23f1d4a..f628f02: a phrase's
    words found anywhere in the definition let a dropped qualifier or a changed subject pass)."""
    return any(text[i:i + len(phrase)] == phrase for i in range(len(text) - len(phrase) + 1))


def definition_term_fails(module: rdflib.Graph, rows: list[dict], quotes: list[dict]) -> list[str]:
    """Each phrase of each definition is in the definition, and its key words are in the passage it rests on; together
    the phrases cover every content word of the definition (review round 2, finding 2). The row records the actor the
    passage names: "defined term" only where the passage is in a section the term's row of role-types.csv names as
    defining it (defined_at), and a passage in a subsection of it needs the defining lead-in quoted too; otherwise the
    actor's words are in the passage or in its quoted lead-in (a passage at a section the row's section starts with),
    and where the actor is not the term itself the definition names that actor too. Each phrase's own content words are in
    its passage too, not only the quote_words the row picks (the PR reviewer's finding on "on the employer's behalf"):
    a word the passage lacks passes only when the row lists it in unquoted_words with a reason, and the term's scope
    note names it, so the reader is told (as for "the organization", which stands for 17 CFR 23.600's "registrant")."""
    fails = []
    types = {b["slug"]: b for b in built_rows()}
    if {r["term"] for r in rows} != set(types):
        fails.append("the terms checked are not the built ones")
    for slug, b in types.items():
        text = str(module.value(term_iri(b), SKOS.definition))
        sourced_text = text.removeprefix("A role held by ") if b["kind"] == "role type" else text
        left = uncovered(sourced_text, [r["phrase"] for r in rows if r["term"] == slug])
        if left:
            fails.append(f"{slug}: no checked phrase holds {left}")
    for r in rows:
        if r["term"] not in types:
            continue
        b = types[r["term"]]
        text = str(module.value(term_iri(b), SKOS.definition))
        if not in_order(words(r["phrase"]), words(text)):
            fails.append(f"{r['term']}: {r['phrase']!r} is not in its definition")
        q = [x for x in quotes if x["term"] == r["term"] and x["source"] == r["source"] and x["section"] == r["section"]]
        if len(q) != 1:
            fails.append(f"{r['term']}: {len(q)} passages for {r['source']} {r['section']}")
            continue
        if not set(words(r["quote_words"])) <= set(words(q[0]["quote"])):
            fails.append(f"{r['term']}: {r['quote_words']!r} is not in its passage")
        missing, allowed = not_in_passage(r["phrase"], q[0]["quote"]), words(r.get("unquoted_words") or "")
        scope = words(str(module.value(term_iri(b), SKOS.scopeNote) or ""))
        if [w for w in missing if w not in allowed]:
            fails.append(f"{r['term']}: {r['phrase']!r} holds {[w for w in missing if w not in allowed]}, "
                         "which its passage does not")
        if allowed and (sorted(allowed) != sorted(missing) or not (r.get("reason") or "").strip()
                        or not set(allowed) <= set(scope)):
            fails.append(f"{r['term']}: {r['phrase']!r} lists unquoted words {allowed} without a reason, the scope "
                         "note's word or the need")
        lead = [x["quote"] for x in quotes if x["term"] == r["term"] and x["source"] == r["source"]
                and x["section"] != r["section"] and r["section"].startswith(x["section"])]
        if r["actor"] == "defined term":
            at = [x for x in b["defined_at"].split(";") if x and r["section"].startswith(x)]
            if not at:
                fails.append(f"{r['term']}: {r['source']} {r['section']} does not define it")
            elif r["section"] not in at and not any(
                    x["section"] in at for x in quotes if x["term"] == r["term"] and x["source"] == r["source"]):
                fails.append(f"{r['term']}: the lead-in of {r['source']} {at[0]} is not quoted")
        elif not any(r["actor"].casefold() in x.casefold() for x in [q[0]["quote"]] + lead):
            fails.append(f"{r['term']}: the actor {r['actor']!r} is not in the passage")
        elif r["actor_is_term"] == "no" and max(words(r["actor"]), key=len).rstrip("s") not in text.casefold():
            fails.append(f"{r['term']}: the definition does not name the actor {r['actor']!r}")
        if r["actor_is_term"] not in ("yes", "no"):
            fails.append(f"{r['term']}: actor_is_term is {r['actor_is_term']!r}")
    return fails


def test_role_definitions_distinguish_a_role_from_its_holder(module):
    for subject in module.subjects(RDF.type, URIRef("http://www.w3.org/ns/org#Role")):
        definition = str(module.value(subject, SKOS.definition))
        assert definition.startswith("A role held by "), f"{subject} describes its holder instead of the role"


def test_each_definition_term_is_checked_against_its_passage(module):
    assert definition_term_fails(module, read("definition-terms.csv"), read("quotes.csv")) == []


def test_swap_registrant_approval_duties_are_scoped_to_the_correct_role(module):
    roles = {row["slug"]: row for row in built_rows()}
    duties = (
        ("governing-body", "the governing body", "annually",
         "The board can support management with constructive challenge, strategic guidance "
         "and specialist advice and hold management to account."),
        ("senior-management", "senior management", "quarterly",
         "As management, the officers implement board policies on risk management and internal control "
         "and take day-to-day responsibility for those policies."),
    )
    for slug, actor, cadence, responsibility in duties:
        role = term_iri(roles[slug])
        definition = str(module.value(role, SKOS.definition))
        scope_note = str(module.value(role, SKOS.scopeNote))
        assert responsibility in definition
        assert "This rule covers swap dealers and major swap participants." in scope_note
        assert "risk tolerance limits" not in definition
        assert (
            f"Under § 23.600(c)(1)(i), {actor} of a covered registrant "
            f"must review and approve its risk tolerance limits {cadence}."
        ) in scope_note


def test_the_definition_term_check_fails_on_a_duty_read_as_a_definition(module):
    """Review round 1, finding 1: a duty the rule gives someone else is not the term's definition."""
    rows = read("definition-terms.csv") + [
        {"term": "credit-analyst", "phrase": "credit", "source": "ecfr-17-23-600", "section": "(c)(4)(ii)(B)",
         "quote_words": "counterparty credit limits", "actor": "defined term", "actor_is_term": "yes"}]
    quotes = read("quotes.csv") + [
        {"term": "credit-analyst", "source": "ecfr-17-23-600", "section": "(c)(4)(ii)(B)",
         "quote": "(B) Monitoring and reporting of violations of counterparty credit limits performed by personnel that "
                  "are independent of the business trading unit; and", "how_read": ""}]
    assert definition_term_fails(module, rows, quotes) == [
        "credit-analyst: ecfr-17-23-600 (c)(4)(ii)(B) does not define it"]
    bad = copy(module)
    t = unit("process-hazard-analysis-team")
    bad.set((t, SKOS.definition, Literal("A team.", lang="en")))
    assert definition_term_fails(bad, read("definition-terms.csv"), read("quotes.csv"))
    rows = [r | ({"actor": "the risk management unit", "actor_is_term": "no"} if r["section"] == "(o)(1)" else {})
            for r in read("definition-terms.csv")]
    assert set(definition_term_fails(module, rows, read("quotes.csv"))) == {
        "process-safety-compliance-auditor: the actor 'the risk management unit' is not in the passage"}


def test_the_definition_term_check_fails_on_a_clause_added_to_a_definition(module):
    """Review round 2, finding 2: a clause added to a definition, with no phrase row for it, fails."""
    bad = copy(module)
    t = role("credit-analyst")
    bad.set((t, SKOS.definition, Literal(str(module.value(t, SKOS.definition)).rstrip(".") + ", and who monitors and "
             "reports violations of counterparty credit limits independently of the business trading unit.", lang="en")))
    assert definition_term_fails(bad, read("definition-terms.csv"), read("quotes.csv")) == [
        "credit-analyst: no checked phrase holds ['monitors', 'reports', 'violations', 'counterparty', 'limits', "
        "'independently', 'business', 'trading']"]


def test_the_definition_term_check_fails_on_a_phrase_word_its_passage_lacks(module):
    """The PR reviewer's finding: "on the employer's behalf" rested on the quote_words "employer shall investigate",
    which (m)(1) holds, though (m)(1) has no "behalf". A phrase's own content words must be in its passage."""
    rows = [r | ({"phrase": "which the employer shall investigate on the employer's behalf"}
                 if r["phrase"] == "which the employer shall investigate" else {}) for r in read("definition-terms.csv")]
    bad = copy(module)
    t = unit("incident-investigation-team")
    bad.set((t, SKOS.definition, Literal(str(module.value(t, SKOS.definition)).replace(
        "which the employer shall investigate", "which the employer shall investigate on the employer's behalf"),
        lang="en")))
    assert definition_term_fails(bad, rows, read("quotes.csv")) == [
        "incident-investigation-team: \"which the employer shall investigate on the employer's behalf\" holds "
        "['behalf'], which its passage does not"]
    rows = [r | ({"unquoted_words": "", "reason": ""} if r["term"] == "business-trading-unit" else {})
            for r in read("definition-terms.csv")]
    assert definition_term_fails(module, rows, read("quotes.csv")) == [
        "business-trading-unit: 'on behalf of the organization' holds ['organization'], which its passage does not"]
    rows = [r | ({"reason": ""} if r["term"] == "business-trading-unit" else {}) for r in read("definition-terms.csv")]
    assert definition_term_fails(module, rows, read("quotes.csv")) == [
        "business-trading-unit: 'on behalf of the organization' lists unquoted words ['organization'] without a "
        "reason, the scope note's word or the need"]


OLD_RISK_UNIT = ("A unit with sufficient authority, qualified personnel and financial, operational and other resources to "
                 "carry out the risk management program, which reports directly to senior management and is independent "
                 "from the business trading unit.")
OLD_PHA_TEAM = ("A team with expertise in engineering and process operations that performs a process hazard analysis, "
                "including at least one employee who has experience and knowledge specific to the process being evaluated "
                "and one member knowledgeable in the analysis methodology being used.")


def with_definition(module: rdflib.Graph, t: URIRef, text: str) -> rdflib.Graph:
    bad = copy(module)
    bad.set((t, SKOS.definition, Literal(text, lang="en")))
    return bad


def test_the_definition_term_check_fails_on_the_old_risk_management_unit_definition(module):
    """The PR reviewer's finding: in the old wording the comma-which made the program, not the unit, the one that
    reports to senior management and is independent; 17 CFR 23.600(b)(5) says "The risk management unit shall report
    directly to senior management and shall be independent from the business trading unit"."""
    t = unit("risk-management-unit")
    assert "program, which reports" not in str(module.value(t, SKOS.definition))
    assert definition_term_fails(with_definition(module, t, OLD_RISK_UNIT), read("definition-terms.csv"),
                                 read("quotes.csv")) == [
        "risk-management-unit: 'that reports directly to senior management' is not in its definition",
        "risk-management-unit: 'that is independent from the business trading unit' is not in its definition"]


def test_the_definition_term_check_fails_on_the_old_process_hazard_analysis_team_definition(module):
    """The PR reviewer's finding: 29 CFR 1910.119(e)(4) asks for a member knowledgeable in "the specific process hazard
    analysis methodology being used", not in any analysis methodology."""
    t = unit("process-hazard-analysis-team")
    assert "the specific process hazard analysis methodology being used" in str(module.value(t, SKOS.definition))
    assert definition_term_fails(with_definition(module, t, OLD_PHA_TEAM), read("definition-terms.csv"),
                                 read("quotes.csv")) == [
        "process-hazard-analysis-team: 'knowledgeable in the specific process hazard analysis methodology being used' is "
        "not in its definition"]


def test_the_definition_term_check_fails_without_the_lead_in(module):
    """Review round 2, finding 4: a duty under a lead-in needs the lead-in that gives it to the term."""
    quotes = [q for q in read("quotes.csv") if not (q["term"] == "chief-compliance-officer" and q["section"] == "(d)")]
    assert definition_term_fails(module, read("definition-terms.csv"), quotes) == [
        "chief-compliance-officer: the actor 'The chief compliance officer' is not in the passage"] * 2
    quotes = [q for q in read("quotes.csv") if not (q["term"] == "governing-body" and q["section"] == "(a)(4)")]
    assert set(definition_term_fails(module, read("definition-terms.csv"), quotes)) == {
        "governing-body: the lead-in of ecfr-17-23-600 (a)(4) is not quoted"}


def passage_fails(quotes: list[dict], hashes: list[dict]) -> list[str]:
    """Each passage is dated, says how it was copied (the whole paragraph, or one unbroken run of a longer one), has no
    ellipsis, and matches the SHA-256 hash recorded when it was read."""
    import hashlib
    srcs, fails = sources_by_key(), []
    want = {(h["term"], h["source"], h["section"]): h["sha256"] for h in hashes}
    if len(want) != len(quotes):
        fails.append(f"{len(want)} hashes for {len(quotes)} passages")
    for q in quotes:
        key = (q["term"], q["source"], q["section"])
        if q["source"] not in srcs or not q["quote"].strip() or not q["section"].strip():
            fails.append(f"{key}: no source, passage or section")
        if not re.search(r"Read on \d{4}-\d{2}-\d{2}", q["how_read"]) or not re.search(
                r"copied (whole|as one unbroken run)", q["how_read"]):
            fails.append(f"{key}: the record of how it was read is incomplete")
        if "..." in q["quote"] or "…" in q["quote"]:
            fails.append(f"{key}: an ellipsis")
        if hashlib.sha256(q["quote"].encode("utf-8")).hexdigest() != want.get(key):
            fails.append(f"{key}: the passage differs from the one read")
    return fails


def test_the_passages_are_dated_and_unchanged_since_read():
    assert passage_fails(read("quotes.csv"), read("quote-hashes.csv")) == []


def test_the_passage_check_fails_on_an_edited_passage():
    quotes = read("quotes.csv")
    quotes = [q | ({"quote": q["quote"].replace("Operate", "Operate and repair")} if q["term"] == "refinery-operator"
                   else {}) for q in quotes]
    assert passage_fails(quotes, read("quote-hashes.csv")) == [
        "('refinery-operator', 'onet-51-8093-00', 'description'): the passage differs from the one read"]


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
    new = b31.OUT[f"query:{name}"].read_text(encoding="utf-8")
    assert new == b31.migrated_query(name)
    old = (OLD_QUERIES / f"{name}.rq").read_text(encoding="utf-8")
    assert "w3id.org/mpc" not in new
    old_rows = {str(r[0]) for r in g.query(old)}
    # 1.2's prefixes find nothing in the new graph. Since B268 (DSBP-DEC-0428) the working Core's processes are no
    # longer in 1.2's scheme either, so q04a, which once listed every process as lacking an accountable role, finds
    # none.
    assert old_rows == set()
    got = {tuple(str(v) for v in row) for row in g.query(new)}
    trader = str(role("credit-analyst"))  # the worked example's role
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


def test_raci_assignment_resolution_query_reports_unknown_targets(module, core):
    graph = example_graph(module, core)
    assignment = example_assignment(graph, URIRef("https://example.org/unknown-process"), name="unknown-process")
    invalid_role = example_assignment(graph, proc("DSBP-P-000230"), name="unknown-role")
    graph.set((invalid_role, d.DSBP.assignedRole, URIRef("https://example.org/unknown-role")))
    query = b31.OUT["query:q03b-assignments-resolve"].read_text(encoding="utf-8")
    assert {row.a for row in graph.query(query)} == {assignment, invalid_role}


# O-12: typical RACI rows owed -------------------------------------------------------------------------------------

def test_o12_no_typical_raci_row_yet_and_each_owed_row_names_its_decision(module, core):
    assert not list(module.subjects(RDF.type, d.DSBP.ResponsibilityAssignment))
    rows = read("owed-raci.csv")
    assert {r["decision"] for r in rows} == {"ORG-S-2", "ORG-S-7"}
    assert o12(rows, core) == []
    assert {r["source"] for r in rows} <= {q["source"] for q in read("quotes.csv")}
    # a letter the rule does not give that role is marked as an interpretation (review round 2, finding 6)
    assert {r["section"] for r in rows if "is an interpretation" in r["enters_when"]
            or "are both interpretations" in r["enters_when"]} == {"(b)(3)", "(d)(1)", "(c)(2)(i)", "(c)(4)(ii)(B)",
                                                                   "(d)(10)"}


def o12(rows: list[dict], core: rdflib.Graph) -> list[str]:
    """Each owed row names its roles by role-types.csv's slugs (a held one too, which the row then waits for), or a
    party role the party module builds; each row targets a process of the core. An ORG-S-7 row's process came into the
    core with the process safety and control room processes (batches B36 and B37), after this batch's decision, so the
    row says its link is owed to a follow-up batch (the PR reviewer's finding)."""
    fails = []
    slugs = {r["slug"] for r in read("role-types.csv")}
    for r in rows:
        names = re.split(r"[;,] ?| ", r["responsible"] + " " + r["accountable"] + " " + r["consulted_informed"].replace("I:", ""))
        if r["responsible"].endswith("built by the party module)"):
            names = re.split(r"[;,] ?| ", r["accountable"] + " " + r["consulted_informed"].replace("I:", ""))
        fails += [f"{r['duty']}: {who} is not a role or unit type" for who in names if who and who not in slugs]
        if proc(r["target"]) not in d.processes(core):
            fails.append(f"{r['duty']}: {r['target']} is not a process of the core")
        if r["decision"] == "ORG-S-2" and "3 or more downstream companies" not in r["enters_when"]:
            fails.append(f"{r['duty']}: does not wait for 3 or more companies")
        if r["decision"] == "ORG-S-7" and "owed to a follow-up batch" not in r["enters_when"]:
            fails.append(f"{r['duty']}: does not say its link is owed to a follow-up batch")
        if r["decision"] == "ORG-S-2" and any(w in slugs - {b["slug"] for b in built_rows()} for w in names) \
                and "held" not in r["enters_when"]:
            fails.append(f"{r['duty']}: names a held role type but does not wait for it")
    return fails


def test_o12_fails_on_an_owed_row_with_an_unknown_team(core):
    rows = read("owed-raci.csv")
    bad = [r | ({"responsible": "no-such-team"} if r["responsible"] == "process-hazard-analysis-team" else {})
           for r in rows]
    assert o12(bad, core) == ["perform a process hazard analysis: no-such-team is not a role or unit type"]


def test_o12_fails_on_an_owed_row_whose_process_is_not_in_the_core(core):
    rows = read("owed-raci.csv")
    bad = [r | ({"target": "core process for 29 CFR 1910.119(m), not yet in the core"}
                if r["responsible"] == "incident-investigation-team" else {}) for r in rows]
    assert o12(bad, core) == ["investigate a process safety incident: core process for 29 CFR 1910.119(m), not yet in "
                              "the core is not a process of the core"]
    bad = [r | ({"enters_when": "the core batch adds the process safety processes"}
                if r["responsible"] == "incident-investigation-team" else {}) for r in rows]
    assert o12(bad, core) == ["investigate a process safety incident: does not say its link is owed to a follow-up "
                              "batch"]


# The naming rule (stand-in pack 2, TECH-Q5) and the role families --------------------------------------------------

def declared(g: rdflib.Graph) -> set:
    return {s for s in g.subjects(RDF.type, None) if isinstance(s, URIRef) and str(s).startswith(str(d.DSBP))}


@pytest.fixture(scope="module")
def lane():
    return d.load(DSBP_ROOT / "ontology" / "lane" / "lane.ttl")


def declared_twice(module: rdflib.Graph, core: rdflib.Graph, lane: rdflib.Graph) -> set:
    """The module's declared terms that the core or the lane module declares too, or that the core uses at all."""
    return declared(module) & (declared(core) | declared(lane) | {s for s in core.subjects() if isinstance(s, URIRef)})


def test_no_term_is_declared_twice(module, core, lane):
    """Across the core, the lane module and this one; batch B30's test checks declarations across every built module."""
    assert declared_twice(module, core, lane) == set()


def test_the_naming_test_fails_on_a_copy_that_declares_a_core_term(module, core, lane):
    bad = copy(module)
    bad.add((proc("DSBP-P-000230"), RDF.type, SKOS.Concept))
    assert declared_twice(bad, core, lane) == {proc("DSBP-P-000230")}


LABELS = (SKOS.prefLabel, SKOS.altLabel, RDFS.label)


def shared_labels(module: rdflib.Graph, *others: rdflib.Graph) -> dict:
    """Labels (preferred, alternative or RDFS) that name more than one thing, where one of them is the module's."""
    labels: dict = {}
    for g in (module, *others):
        for p in LABELS:
            for s, o in g.subject_objects(p):
                labels.setdefault(str(o).casefold(), set()).add(s)
    return {k: v for k, v in labels.items() if len(v) > 1 and any((s, None, None) in module for s in v)}


def test_no_label_is_shared(module, core, lane):
    """Among the core, the lane module and this one."""
    assert shared_labels(module, core, lane) == {}
    assert module.value(d.DSBP.RaciLevel, RDFS.label) == Literal("RACI levels", lang="en")


def test_the_label_test_fails_on_shared_labels(module, core, lane):
    bad = copy(module)
    bad.set((d.DSBP.RaciLevel, RDFS.label, Literal("RACI level", lang="en")))  # 1.2's label, the property's too
    assert set(shared_labels(bad, core, lane)) == {"raci level"}
    bad = copy(module)
    bad.add((role("credit-analyst"), SKOS.altLabel, Literal("Front Office", lang="en")))  # a lane's label
    assert set(shared_labels(bad, core, lane)) == {"front office"}


def family_fails(module: rdflib.Graph, core: rdflib.Graph) -> list[str]:
    """Each family is a collection on an L1 area, named after it; its members are exactly the built role types whose
    family it is, and each member's process (family_basis) sits under that area."""
    fails = []
    families = list(module.subjects(RDF.type, SKOS.Collection))
    if len(families) != len(b31.FAMILIES):
        fails.append(f"{len(families)} families, not {len(b31.FAMILIES)}")
    members = set()
    basis = {term_iri(r): proc(r["family_basis"]) for r in built_rows() if r["family"]}
    for f in families:
        area = module.value(f, DCTERMS.subject)
        if core.value(area, d.DSBP.taxonomyLevel) != Literal(1):
            fails.append(f"{f} is not on an L1 area")
            continue
        if str(module.value(f, SKOS.prefLabel)) != f"{core.value(area, SKOS.prefLabel)} roles":
            fails.append(f"{f} is not named after its area")
        if "this module's reading" not in str(module.value(f, SKOS.scopeNote)):
            fails.append(f"{f}'s note does not say the match is a reading")
        for m in module.objects(f, SKOS.member):
            members.add(m)
            if (m, RDF.type, ORG.Role) not in module or m not in basis or b31.area_of(core, basis[m]) != area:
                fails.append(f"{m} is in {f} without a process of its area")
            elif core.value(basis[m], d.DSBP.taxonomyLevel) == Literal(1):
                fails.append(f"{m} rests on the area itself, not on a process in it")
            elif str(basis[m]) .rsplit("/", 1)[1] not in str(module.value(f, SKOS.scopeNote)):
                fails.append(f"{f}'s note does not name {m}'s process")
    if members != set(basis):
        fails.append("the members are not the built role types with a family")
    return fails


# B31's recorded figures predate the Renewable Fuels and New Product & Service Development areas.
LATER_AREAS = {"DSBP-P-000860", "DSBP-P-000492"}


def areas(core) -> set:
    """The current Level 1 areas that already had that level in B31's Core."""
    return {p for p in d.processes(core) if core.value(p, d.DSBP.taxonomyLevel) == Literal(1)
            and d.local_id(str(p)) not in LATER_AREAS}


def test_the_role_families_sit_on_the_cores_areas(module, core):
    assert family_fails(module, core) == []
    l1 = areas(core)
    on = {module.value(f, DCTERMS.subject) for f in module.subjects(RDF.type, SKOS.Collection)}
    readme = flat(HERE / "README.md")
    for a in l1 - on:  # the areas with no family are named in the README (review round 2, finding 5)
        assert str(core.value(a, SKOS.prefLabel)) in readme.split("have no family yet")[1].split(".")[0], a


def test_later_core_areas_are_present_without_a_b31_family(module, core):
    full_l1 = {p for p in d.processes(core) if core.value(p, d.DSBP.taxonomyLevel) == Literal(1)}
    later = full_l1 - areas(core)
    assert {d.local_id(str(area)) for area in later} == LATER_AREAS == {
        "DSBP-P-000860", "DSBP-P-000492",
    }
    assert not any(flag.toPython() is True for area in later for flag in core.objects(area, OWL.deprecated))
    readme = flat(HERE / "README.md")
    assert "Note of 2026-12-02: B49 and DSBP-DEC-0129 add Renewable Fuels. It has no B31 role family." in readme
    assert ("Note of 2026-12-06: B95 and DSBP-DEC-0221 move New Product & Service Development to Level 1. "
            "It has no B31 role family. The counts above describe B31's original areas.") in readme
    decision = row("DSBP-DEC-0106")
    assert "Note of 2026-12-06: these counts describe B31's Core snapshot." in decision
    assert ("Renewable Fuels (DSBP-DEC-0129) and New Product & Service Development (DSBP-DEC-0221) "
            "are now Level 1 areas and have no B31 role family.") in decision
    assert {str(core.value(area, SKOS.prefLabel, any=False)) for area in later} == {
        "Renewable Fuels", "New Product & Service Development",
    }
    family_areas = {module.value(family, DCTERMS.subject) for family in module.subjects(RDF.type, SKOS.Collection)}
    assert later.isdisjoint(family_areas)


def test_the_family_test_fails_on_a_member_outside_its_area(module, core):
    bad = copy(module)
    bad.add((b31.family_iri("midstream-and-logistics"), SKOS.member, role("credit-analyst")))
    assert family_fails(bad, core)


def test_the_family_test_fails_on_a_member_resting_on_the_area_itself(module, core, monkeypatch):
    rows = [r | ({"family": "midstream-and-logistics", "family_basis": "DSBP-P-000682"}
                 if r["slug"] == "refinery-operator" else {}) for r in built_rows()]
    monkeypatch.setattr(sys.modules[__name__], "built_rows", lambda: rows)
    bad = copy(module)
    bad.add((b31.family_iri("midstream-and-logistics"), SKOS.member, role("refinery-operator")))
    assert family_fails(bad, core) == [f"{role('refinery-operator')} rests on the area itself, not on a process in it"]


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


def test_the_module_passes_checks_v1_to_v7_and_v9(capsys):
    """V1 to V7 and V9 on the module as written; V8 is the next test."""
    assert d.main(module_args() + ["--skip", "V8"]) == 0
    out = capsys.readouterr().out
    for cid in ("V1", "V2", "V3", "V4", "V5", "V6", "V7", "V9"):
        assert f"{cid}: pass" in out


@pytest.mark.skipif(not (java_works() and importlib.util.find_spec("owlready2")),
                    reason="check V8's reasoner needs owlready2 and a working Java")
def test_v8_passes_on_the_module_as_written_and_without_the_date_range(module, core):
    """asOf's range xsd:date is outside OWL 2's datatype map. V8 reads it as rdfs:Literal for the reasoner (batch B32,
    DSBP-DEC-0107), so it passes on the module as written, and it passes on a copy without the ranges outside OWL 2's
    datatype map (review round 2's quick check, point 3). The range itself stays owed."""
    assert (d.DSBP.asOf, RDFS.range, XSD.date) in module
    g = core + module
    assert d.logic(g) == []
    for t in outside_owl2(module):
        g.remove(t)
    assert d.logic(g) == []


def test_the_records_keep_the_decision_on_the_asof_range_owed():
    after_heading = flat(DSBP_ROOT / "BUILD-STATUS.md").split("organization started: B31", 1)[1]
    status, owed, _ = after_heading.partition("(DSBP-DEC-0107; the range itself is owed)")
    assert owed
    for text in (flat(HERE / "README.md"), row(b31.DECISION), status):
        assert "V1 to V7 and V9" in text and "V8" in text and "V1 to V9 pass" not in text
        assert "passes checks V1 to V9" not in text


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
    bad.remove((role("credit-analyst"), None, None))
    assert d.competency_questions(bad + core, queries, answers, ["q60a-role-types"])


def taxonomy_failures(paths: list[Path]) -> list[str]:
    out = subprocess.run([sys.executable, str(TAXONOMY), f"--code-property={DCTERMS.identifier}", *map(str, paths)],
                         capture_output=True, text=True)
    return [line for line in out.stdout.splitlines() if line.startswith("FAIL ")]


def test_the_module_adds_no_taxonomy_failure():
    assert len(taxonomy_failures([d.WORKING_CORE])) == CORE_TAXONOMY_FAILS
    assert sorted(taxonomy_failures([d.WORKING_CORE, MODULE_DIR / "organization.ttl"])) == sorted(
        taxonomy_failures([d.WORKING_CORE]))


def manifest_fails(m: dict) -> list[str]:
    want = {"ontology_iri": str(b31.ONTOLOGY), "release_candidate": True, "approved_by": None,
            "decisions": [b31.DECISION, b31.REVIEW_DECISION, b31.OWNERSHIP_DECISION, "DSBP-DEC-0288"], "questions": {"60": ["q60a-role-types"]}, "owed": b31.OWED}
    fails = [f"{k} is {m.get(k)!r}" for k, v in want.items() if m.get(k) != v]
    if m.get("requires", {}).get("core", {}).get("path") != "ds_business_process/ontology/core/core.ttl":
        fails.append("it does not name the working core")
    if set(m.get("files", {})) != {"organization.ttl", "organization-shapes.ttl"}:
        fails.append("its files are not the module and its shapes")
    if not str(m.get("ontology_iri_status", "")).startswith("provisional"):
        fails.append("the module IRI is not marked provisional")
    if m.get("baseline", {}).get("version") != "2.2.0":
        fails.append("the baseline is not 2.2.0")
    return fails


def test_the_wording_says_no_more_than_the_data(outputs, module):
    """Review round 2, finding 7: the sources include government guidance, a label the rule does not use is marked as
    the module's, and the module says it is a pre-release copy (decision pack 2, H-4) with the grant owed."""
    texts = [outputs["changelog"], outputs["manifest"]] + [str(o) for o in module.objects()]
    assert not any("occupational standard or regulation" in x for x in texts)
    assert sum("a regulation or government guidance" in x for x in texts) >= 3
    for slug in ("process-safety-compliance-auditor", "process-hazard-analysis-team"):
        t = role(slug) if (role(slug), None, None) in module else unit(slug)
        assert str(module.value(t, SKOS.scopeNote)).endswith("the label is this module's."), slug
    assert [str(x) for x in module.objects(b31.ONTOLOGY, DCTERMS.rights)] == [
        "Pre-release working copy. On release this module is licensed under CC BY 4.0."]
    assert any("CC BY 4.0 grant" in x and "H-4" in x for x in b31.OWED)
    for slug in ("governing-body", "business-trading-unit"):
        t = role(slug) if (role(slug), None, None) in module else unit(slug)
        assert "registrant" not in str(module.value(t, SKOS.definition)), slug
        assert "stands for the rule's \"registrant\"" in str(module.value(t, SKOS.scopeNote)), slug


def match_target_fails(module: rdflib.Graph, targets: list[dict]) -> list[str]:
    """Each close match is the URL of one of the term's sources, or a recorded mapping target with its title, its
    organization and the date and way it was opened (review round 2, finding 8)."""
    srcs, fails = sources_by_key(), []
    for r in built_rows():
        for m in module.objects(term_iri(r), SKOS.closeMatch):
            if str(m) in {srcs[k].get("address") for k in r["sources"].split()}:
                continue
            rec = [x for x in targets if x["term"] == r["slug"] and x["target"] == str(m)]
            if len(rec) != 1 or not all(rec[0][k] for k in ("title", "organization", "read_on", "how_read")) \
                    or rec[0]["read_on"] not in rec[0]["how_read"]:
                fails.append(f"{r['slug']}: its match {m} has no record")
    return fails


def test_each_close_match_is_a_source_or_a_recorded_target(module):
    assert match_target_fails(module, read("match-targets.csv")) == []


def test_the_match_check_fails_without_the_record(module):
    targets = [row for row in read("match-targets.csv") if row["term"] != "refinery-operator"]
    assert match_target_fails(module, targets) == [
        "refinery-operator: its match "
        "https://www.onetcenter.org/ctdl/resources/ce-634f76ad-b71c-11ef-8f5a-005056bdd76e has no record"]


def test_occupational_mappings_identify_occupations_and_keep_their_report_trace(module):
    path = MODULE_DIR / "mappings.sssom.tsv"
    with path.open(encoding="utf-8") as stream:
        rows = list(csv.DictReader((line for line in stream if not line.startswith("#")), delimiter="\t"))
    targets = {row["term"]: row for row in read("match-targets.csv")}
    assert len(rows) == len(targets) == 8
    for row in rows:
        slug = row["subject_id"].removeprefix("dsbp:role-type/")
        record = targets[slug]
        expected = "https://www.onetcenter.org/ctdl/resources/" + row["object_id"].removeprefix("onet:")
        assert row["predicate_id"] == "skos:closeMatch" and record["target"] == expected
        assert set(module.objects(role(slug), SKOS.closeMatch)) == {URIRef(expected)}
        assert record["report"] == "https://www.onetonline.org/link/summary/" + record["code"]
        assert record["report"] != record["target"]


def test_the_manifest_names_the_core_and_hashes_its_files(outputs):
    assert manifest_fails(json.loads(outputs["manifest"])) == []
    assert any("OMG Commons" in x for x in b31.OWED) and any("question 60" in x for x in b31.OWED)


def test_the_manifest_check_fails_on_a_wrong_baseline(outputs):
    m = json.loads(outputs["manifest"])
    m["baseline"]["version"] = "2.1.0"
    m["owed"] = []
    assert manifest_fails(m) == ["owed is []", "the baseline is not 2.2.0"]


def changelog_fails(text: str) -> list[str]:
    first = text.splitlines()[0] if text else ""
    return [] if "organization 2.2.0" in first and "migration/organization-term-map.csv" in first else [
        "the change log does not open with its 1.2 predecessor and the map (HC-3)"]


def test_the_change_log_opens_with_its_predecessor(outputs):
    assert changelog_fails(outputs["changelog"]) == []
    assert changelog_fails("# Change log\n" + outputs["changelog"])


# The files map ------------------------------------------------------------------------------------------------------

DRAFT_COLUMNS = ["path", "disposition", "kind", "target_path", "reason", "basis", "company_terms", "env_names",
                 "old_ns_iris", "credential_like"]


def files_fails(rows: list[dict]) -> list[str]:
    fails = []
    for r in rows:
        if not (REPO / r["path"]).is_file():
            fails.append(f"{r['path']} is not a file")
        if r["disposition"] not in {"migrate-as-is", "migrate-generalized", "superseded", "exclude"}:
            fails.append(f"{r['path']}: disposition {r['disposition']}")
        if r["basis"].endswith("(built by batch B31)") and not (REPO / r["target_path"]).is_file():
            fails.append(f"{r['path']}: its built target {r['target_path']} is missing")
        if (r["disposition"] == "superseded") != bool(r["target_path"]) and r["disposition"] != "migrate-generalized":
            fails.append(f"{r['path']}: superseded needs a successor, and only superseded and migrated rows have one")
        history = "/previous/" in r["path"] or r["path"].endswith("releases/organization/CHANGELOG.md")
        if history != r["basis"].startswith("HC-3") or (history and r["disposition"] != "exclude"):
            fails.append(f"{r['path']}: release history is an exclusion under HC-3, and only it")
        if (r["kind"] == "excluded") != (r["disposition"] in {"superseded", "exclude"}):
            fails.append(f"{r['path']}: kind {r['kind']} for {r['disposition']}")
    on_disk = sorted(p.relative_to(REPO).as_posix() for p in (REPO / "business_architecture").rglob("*")
                     if p.is_file() and "/organization/" in p.relative_to(REPO).as_posix())
    queries = [f"business_architecture/ontology/regression/queries/{q}.rq" for q in RACI_QUERIES + ("q49-who-answers",)]
    if sorted(r["path"] for r in rows) != sorted(on_disk + queries):
        fails.append("the rows are not the module's files")
    return fails


def test_the_files_map_holds_every_organization_file_of_the_baseline(outputs):
    assert outputs["files"].splitlines()[0].split(",") == DRAFT_COLUMNS
    assert files_fails(list(csv.DictReader(outputs["files"].splitlines()))) == []


def test_the_files_map_check_fails_on_a_dropped_row_and_a_history_row_kept(outputs):
    rows = list(csv.DictReader(outputs["files"].splitlines()))
    assert files_fails(rows[1:]) == ["the rows are not the module's files"]
    bad = [r | ({"disposition": "superseded"} if r["basis"].startswith("HC-3") else {}) for r in rows]
    assert len(files_fails(bad)) == 2 * sum(r["basis"].startswith("HC-3") for r in rows)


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
def counts(map_rows, outputs, core, baseline, module):
    files = list(csv.DictReader(outputs["files"].splitlines()))
    types, owed, quotes = read("role-types.csv"), read("owed-raci.csv"), read("quotes.csv")
    built = [r for r in types if r["status"] == "built"]
    terms = d.split_module_rows(map_rows, OLD_NS)[0]
    local = [r["baseline_iri"][len(str(OLD_NS)):] for r in terms]
    l1 = areas(core)
    by_source = {k: sum(r["source"] == k for r in owed) for k in ("ecfr-17-23-600", "src-osha-psm-001", "ecfr-49-195-2")}
    disp = [r["disposition"] for r in files]
    return {
        "rows": len(map_rows), "kept": sum(r["status"] in d.KEEPS_IRI for r in map_rows),
        "retained": sum(r["status"] == "retained" for r in map_rows),
        "relabeled": sum(r["status"] == "relabeled" for r in map_rows),
        "excluded": sum(r["status"] == "excluded" for r in map_rows),
        "vocabulary": sum(r["status"] in d.KEEPS_IRI for r in terms),
        "titles": sum(x.startswith("role/") for x in local), "assignments": sum(x.startswith("assignment/") for x in local),
        "roles": sum(r["kind"] == "role type" for r in built), "units": sum(r["kind"] == "unit type" for r in built),
        "held": sum(r["status"] == "held" for r in types), "families": len(b31.FAMILIES),
        "no_family_areas": len(l1) - len(b31.FAMILIES),
        "no_family_roles": sum(r["kind"] == "role type" and not r["family"] for r in built),
        "on_2360": sum("ecfr-17-23-600" in r["sources"].split() for r in built),
        "on_psm": sum("src-osha-psm-001" in r["sources"].split() for r in built),
        "owed": len(owed), "owed_2360": by_source["ecfr-17-23-600"], "owed_psm": by_source["src-osha-psm-001"],
        "owed_195": by_source["ecfr-49-195-2"],
        "owed_waiting": sum(r["decision"] == "ORG-S-2" and ("interpretation" in r["enters_when"] or "held" in
                                                            r["enters_when"]) for r in owed),
        "owed_party": sum("party module" in r["responsible"] for r in owed),
        "passages": len(quotes), "sources": len({q["source"] for q in quotes}),
        "onet_pages": len({q["source"] for q in quotes if q["source"].startswith("onet-")}),
        "raci_queries": len(RACI_QUERIES) + 1, "raci_run": len(RACI_QUERIES), "example_rows": 3,
        "other_levels": len(list(baseline.subjects(SKOS.inScheme, OLD_NS.RaciLevel))) - 1,
        "files": len(files), "generalized": disp.count("migrate-generalized"), "superseded": disp.count("superseded"),
        "excluded_files": disp.count("exclude"),
        "history": sum(r["basis"].startswith("HC-3") for r in files),
        "company_files": sum(r["disposition"] == "exclude" and not r["basis"].startswith("HC-3") for r in files),
        "readmes": sum(r["path"].split("/")[-1].startswith("README") for r in files),
        "levels": len(list(baseline.subjects(SKOS.inScheme, OLD_NS.RaciLevel))),
        "control_properties": len(set(module.subjects(RDFS.domain, d.DSBP.ControlRelationship))),
        "heads": sum(r["status"] == "held" and r["slug"].startswith("head-of-") for r in types),
        "owed_core": sum(r["decision"] == "ORG-S-7" for r in owed),
    }


README_FIGURES = [
    (r"Its N vocabulary terms move", ["vocabulary"]),
    (r"`raci:accountable` and the other N levels", ["other_levels"]),
    (r"1\.2's N company role titles", ["titles"]),
    (r"1\.2's N RACI rows: every one", ["assignments"]),
    (r"adds N role types and N unit types", ["roles", "units"]),
    (r"N terms rest on it", ["on_2360"]),
    (r"N types from 29 CFR 1910\.119 are built", ["on_psm"]),
    (r"There are N role families", ["families"]),
    (r"The other N areas of the core have no family yet", ["no_family_areas"]),
    (r"N role types sit in no family", ["no_family_roles"]),
    (r"N role types are held", ["held"]),
    (r"That is N passages from N sources", ["passages", "sources"]),
    (r"N O\*.ET occupation pages", ["onet_pages"]),
    (r"N typical RACI rows are owed", ["owed"]),
    (r"N rest on 17 CFR 23\.600 alone", ["owed_2360"]),
    (r"N of them also wait on an interpretation or a held role type", ["owed_waiting"]),
    (r"N rest on 29 CFR 1910\.119 and name", ["owed_psm"]),
    (r"N of them also waits for the party module", ["owed_party"]),
    (r"N rests on 49 CFR 195\.2", ["owed_195"]),
    (r"The predecessor has N RACI queries", ["raci_queries"]),
    (r"runs N of them", ["raci_run"]),
    (r"a worked example of N rows", ["example_rows"]),
    (r"`migration/organization-term-map.csv` has N rows: N kept and N excluded", ["rows", "kept", "excluded"]),
    (r"The kept rows are the N retained terms", ["retained"]),
    (r"The excluded rows are the N RACI rows, the N titles", ["assignments", "titles"]),
    (r"`migration/organization-files.csv` holds the module's N rows", ["files"]),
    (r"N migrate-generalized, N superseded, each with its successor, and N excluded: N company-only files and N files "
     r"of release history", ["generalized", "superseded", "excluded_files", "company_files", "history"]),
    (r"the N README files", ["readmes"]),
    (r"the N Organization queries go to", ["raci_run"]),
    (r"the N release-history files", ["history"]),
]
ROW_FIGURES = [
    (r"keeps 1\.2's RACI pattern .*?: N terms, moved", ["vocabulary"]),
    (r"its RACI list and N levels", ["levels"]),
    (r"the class `ControlRelationship` with its N properties", ["control_properties"]),
    (r"N heads of function until", ["heads"]),
    (r"the last N waiting for processes", ["owed_core"]),
    (r"The N RACI queries of 1\.2", ["raci_queries"]),
    (r"1\.2's N company role titles", ["titles"]),
    (r"its N RACI rows, every one", ["assignments"]),
    (r"adds N role types and N unit types", ["roles", "units"]),
    (r"The N terms resting on 17 CFR 23\.600", ["on_2360"]),
    (r"There are N role families", ["families"]),
    (r"the other N areas have none yet", ["no_family_areas"]),
    (r"N role types are held", ["held"]),
    (r"N passages from N sources", ["passages", "sources"]),
    (r"N typical RACI rows are owed, N on 17 CFR 23\.600 alone \(ORG-S-2\), N on 29 CFR 1910\.119 and N on 49 CFR "
     r"195\.2", ["owed", "owed_2360", "owed_psm", "owed_195"]),
    (r"`migration/organization-term-map.csv` has N rows: N kept \(N retained and N relabeled\) and N excluded",
     ["rows", "kept", "retained", "relabeled", "excluded"]),
    (r"holds the module's N rows: N migrate-generalized, N superseded and N excluded, N of them release history",
     ["files", "generalized", "superseded", "excluded_files", "history"]),
]
STATUS_FIGURES = [
    (r"organization started: B31 .*?drops sourceRoleText and 1\.2's N company titles and N RACI rows",
     ["titles", "assignments"]),
    (r"organization started: B31 .*?adds N role types and N unit types", ["roles", "units"]),
    (r"organization started: B31 .*?with N role families", ["families"]),
    (r"organization started: B31 .*?N role types are held and N typical RACI rows are owed", ["held", "owed"]),
]


def figure_fails(text: str, table: list, counts: dict) -> list[str]:
    return [f"{pattern}: {figures(pattern, text)} not {[counts[k] for k in keys]}" for pattern, keys in table
            if figures(pattern, text) != [counts[k] for k in keys]]


def test_the_readme_states_the_figures(counts):
    text = flat(HERE / "README.md")
    assert figure_fails(text, README_FIGURES, counts) == []
    for r in read("role-types.csv"):
        assert f"| {r['label']} |" in text
        # the table's held rows say what role-types.csv says (review round 2, finding 9)
        if r["status"] == "held":
            assert f"| {r['id']} | {r['kind']} | {r['label']} | held | none yet | {r['reason']} |" in text, r["id"]
    assert "source passage" not in text and "source section" in text
    for k in ("ORG-S-1", "ORG-S-2", "ORG-S-3", "ORG-S-7", "ORG-S-8", "ORG-S-9"):
        assert k in text


def test_the_figure_check_fails_on_a_changed_figure(counts):
    text = flat(HERE / "README.md").replace(f"{counts['owed_psm']} rest on 29 CFR", f"{counts['owed_psm'] + 1} rest on 29 CFR")
    assert len(figure_fails(text, README_FIGURES, counts)) == 1
    text = row(b31.DECISION).replace(f"{counts['held']} role types are held", f"{counts['held'] + 1} role types are held")
    assert len(figure_fails(text, ROW_FIGURES, counts)) == 1


def test_the_decision_row_holds_the_figures(counts):
    text = row(b31.DECISION)
    cells = text.split(" | ")
    assert cells[2].endswith(" Proposed (delegated under DSBP-DEC-0040), pending the independent review.") or \
        cells[2].endswith(" Decided (delegated under DSBP-DEC-0040).")
    assert figure_fails(cells[2], ROW_FIGURES, counts) == []
    assert "provisional" in cells[2] and "ORG-S-2" in cells[2] and "ORG-S-7" in cells[2] and "OMG Commons" in cells[2]
    owner = cells[3]
    assert owner.startswith("Stand-in (DSBP-DEC-0104), decision pack 1, decision 1, and decision "
                            "pack 2, ORG-S-1 to ORG-S-9")
    assert owner.endswith("Applying it: delegated under DSBP-DEC-0040.") or \
        ("Independent reviewer (DSBP-DEC-0055):" in owner
         and owner.endswith("only the status of this decision changed, here, in B31's README and in BUILD-STATUS.")) or \
        owner.endswith(FIX_CHECKED) or owner.endswith(PR_RECORDED)
    assert not re.search(r"\d held", text)


def test_build_status_records_the_batch(counts):
    status = flat(DSBP_ROOT / "BUILD-STATUS.md")
    assert "organization started: B31 applied as a candidate (DSBP-DEC-0106, " in status
    assert figure_fails(status, STATUS_FIGURES, counts) == []


def test_the_skill_gap_rows_state_the_figures(counts):
    with (DSBP_ROOT / "registers" / "skill-gaps.csv").open(newline="", encoding="utf-8") as fh:
        gaps = {r["id"]: r for r in csv.DictReader(fh)}
    assert figures(r"defines N role and unit types from 17 CFR 23\.600", gaps["SG-46"]["what_we_did_instead"]) == [
        counts["on_2360"]]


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


HISTORICAL_OUTPUT_HASHES = {
    "module": "12ec47e8925edacd4676ca44492109bed826add0809ef491d5c30ffc05c03543",
    "manifest": "8617e8ab18d82c3d97acc4b5808bc80422d6aa59070a42520d71ab39b3fdf4e4",
    "map": "d0ac8782c1076764158798dc1badd856542c6f3c4df2ff1f05de0bcc53eafb20",
    "approved": "0f0d89d28b830d537be5951b799868e580355c26dd35d172820382a573d9ca26",
}


@pytest.mark.parametrize("key", sorted(b31.OUT))
def test_the_written_file_is_what_the_script_writes(fresh, key):
    import hashlib

    path = b31.OUT[key]
    rebuilt = (fresh / path.relative_to(DSBP_ROOT)).read_bytes()
    if key in HISTORICAL_OUTPUT_HASHES:
        assert hashlib.sha256(rebuilt).hexdigest() == HISTORICAL_OUTPUT_HASHES[key]
    else:
        assert path.read_bytes() == rebuilt
    assert b"\r" not in path.read_bytes()


def test_the_manifest_hashes_match_the_written_files():
    import hashlib
    m = json.loads((MODULE_DIR / "manifest.json").read_text(encoding="utf-8"))
    for name, want in m["files"].items():
        assert hashlib.sha256((MODULE_DIR / name).read_bytes()).hexdigest() == want


def test_check_sh_runs_this_test():
    """check.sh runs the batches' tests from batch_suite.py's list (DSBP-DEC-0103)."""
    text = (REPO / "scripts" / "check.sh").read_text(encoding="utf-8")
    assert "ds_business_process/batches/batch_suite.py tests" in text
    out = subprocess.run([sys.executable, str(HERE.parent / "batch_suite.py"), "tests"], capture_output=True, check=True)
    assert "ds_business_process/batches/B31-organization-module/test_b31_organization_module.py" in out.stdout.decode().split()


def skill_gap_ids(text: str) -> list[int]:
    """The skill-gap numbers a passage names: each SG-<n>, and each range "SG-<a> to SG-<b>" in full."""
    out = []
    for a, b in re.findall(r"SG-(\d+)(?: to SG-(\d+))?", text):
        out += list(range(int(a), int(b or a) + 1))
    return out


def status_gap_batches(status: str) -> list[tuple[int, set[str]]]:
    """Each skill gap that BUILD-STATUS's next step 5 names in a clause ending "from batch B<n>" (or "batches"), with
    those batches."""
    passage = status.split("Turn the rest of `registers/skill-gaps.csv`")[1].split(" into skills pull requests")[0]
    out = []
    for clause in passage.split("; "):
        start = 0
        for m in re.finditer(r"from batch(?:es)? (B\d+(?:(?:, | and )B\d+)*)", clause):
            out += [(n, set(re.findall(r"B\d+", m.group(1)))) for n in skill_gap_ids(clause[start:m.start()])]
            start = m.end()
    return out


def gap_batch_fails(status: str, gaps: dict) -> list[str]:
    fails = []
    named = status_gap_batches(status)
    counts: dict = {}
    for n, _ in named:
        counts[n] = counts.get(n, 0) + 1
    fails += [f"SG-{n:02d} is named {c} times" for n, c in counts.items() if c > 1]
    for n, batches in named:
        row = gaps.get(f"SG-{n:02d}")
        if row is None:
            fails.append(f"SG-{n:02d} is not in skill-gaps.csv")
        elif not any(re.search(rf"\b{b}\b", " ".join(row.values())) for b in batches):
            fails.append(f"SG-{n:02d} is not a gap of {', '.join(sorted(batches))}")
    return fails


def test_build_status_names_each_skill_gap_by_its_register_id():
    """BUILD-STATUS's next step 5 names each open gap with the batch it came from; each ID must be that batch's row of
    registers/skill-gaps.csv (the integration's quick check, B1: renumbering B31's gaps once renamed B30's and B32's)."""
    with (DSBP_ROOT / "registers" / "skill-gaps.csv").open(newline="", encoding="utf-8") as fh:
        gaps = {r["id"]: r for r in csv.DictReader(fh)}
    status = flat(DSBP_ROOT / "BUILD-STATUS.md")
    named = dict(status_gap_batches(status))
    assert all(named.get(n) == {"B31"} for n in range(45, 50))
    assert f"`registers/skill-gaps.csv` ({len(gaps)} rows;" in status
    assert gap_batch_fails(status, gaps) == []


def test_the_skill_gap_test_fails_on_a_renamed_gap():
    with (DSBP_ROOT / "registers" / "skill-gaps.csv").open(newline="", encoding="utf-8") as fh:
        gaps = {r["id"]: r for r in csv.DictReader(fh)}
    status = flat(DSBP_ROOT / "BUILD-STATUS.md")
    bad = status.replace("SG-37, naming new terms", "SG-45, naming new terms")
    assert bad != status
    assert gap_batch_fails(bad, gaps) == ["SG-45 is named 2 times", "SG-45 is not a gap of B30"]


INTEGRATION_CHECKED = ("After 8ce8cac, only the rebase, the record of this review, the skill-gap count in BUILD-STATUS "
                       "(48 rows to 49, with a test of it, c05cc21) and the frozen list's refresh after the rebase "
                       "(f815925) changed.")
FIX_QUOTE = ('"I agree with DSBP-DEC-0106 as integrated at f815925: the supplied count correction, assertion, and '
             'reported freeze refresh are sound."')
FIX_CHECKED = ("After f815925, only the record of this review, in this row, the batch README and its test, the frozen "
               "list, and the merge of the base branch changed.")
PR_NOTE = ("PR review note (2026-12-02): the PR reviewer's seven findings were fixed in 2030ca7 (tests) and f628f02: "
           "three definitions (the risk management unit, the process hazard analysis team and the incident investigation "
           "team) are now worded within their quoted passages, the unit type name shape asks for the language tag \"en\", "
           "the definition-term check asks that each phrase's own content words be in its passage, SG-49 describes the "
           "check V8 runs, and the five owed ORG-S-7 RACI rows now name their processes, which are in the core, with "
           "their links owed to a follow-up batch. The quick check of 23f1d4a..f628f02 (reviews/B31/pr123-quick.md in "
           "the project files) asked for two smaller fixes, made in 2d57659 (tests) and 7be3f71.")
INTEGRATION_QUOTE = ('"I agree with DSBP-DEC-0106 as integrated at 8ce8cac: the organization module\'s nine built files are '
                     'byte-identical to a fresh run of `build_candidate.py`')
# Each reviewed commit and its commit after the rebase onto 3d03902 (the integration's commit map).
COMMIT_MAP = {"64fac88": "46771ba", "54e5662": "7d1f349", "48c1c36": "6e37cce", "5a92639": "e901fdf",
              "d9e1923": "986901f", "e1da0b7": "5c3bff0", "bb4de46": "0c7ad0b", "8d4ca33": "46d93bb"}
PR_QUOTE = ('"I agree with DSBP-DEC-0106 as fixed at 7ad74a3: both new tests reject the old definitions restored in '
            'memory, in_order() correctly checks contiguous words and all 90 current rows pass, the README and dated '
            'review notes accurately describe 2030ca7, f628f02, 2d57659 and 7be3f71, and added text contains no person '
            'or login, hash followed by digits, or number directly before "held"."')
PR_RECORDED = ("After 7ad74a3, the README's ORG-S-7 status row was corrected to name batch B36 alone (ca51aec), and "
               "the record of this review was added here, in the README and in its test.")


def test_the_row_records_the_quick_check_of_the_integration():
    """The row ends with the approved quick check of the integration, quoted, says that only the rebase and the record
    of that review changed after it, and maps each reviewed commit to its commit in this branch; then the dated note
    of the PR reviewer's findings and the quick check of their fixes."""
    owner = row(b31.DECISION).split(" | ")[3]
    assert INTEGRATION_CHECKED + " The quick check of c05cc21 and f815925 (Codex GPT 6.1 Sol, 2026-12-02, " in owner
    assert "reviews/B31/quick3-codex.md" in owner and FIX_QUOTE in owner
    assert FIX_CHECKED + " " + PR_NOTE + " The quick check of f628f02..7ad74a3 (Codex GPT 6.1 Sol, 2026-12-02, " in owner
    assert "reviews/B31/pr123-quick2.md" in owner and PR_QUOTE in owner
    assert owner.endswith(PR_QUOTE + " " + PR_RECORDED)
    assert INTEGRATION_QUOTE in owner
    assert "rebased onto b4ddd6d and onto 3d03902" in owner
    for old, new in COMMIT_MAP.items():
        assert f"{old} as {new}" in owner
    assert INTEGRATION_QUOTE in flat(HERE / "README.md") and INTEGRATION_CHECKED in flat(HERE / "README.md")
    readme = flat(HERE / "README.md")
    assert FIX_CHECKED + " " + PR_NOTE in readme and PR_RECORDED in readme
    assert "reviews/B31/pr123-quick2.md" in readme and PR_QUOTE + " " + PR_RECORDED in readme



def test_shared_regulations_are_cited_and_described_only_by_core(module, core):
    for source in b31.CORE_SOURCES:
        assert (source, RDF.type, DCTERMS.BibliographicResource) in core
        assert (source, None, None) not in module
        assert len(set(core.objects(source, d.DSBP.accessDate))) == 1
        assert any(module.subjects(DCTERMS.source, source))
        assert not d._public(core + module, source)


def test_builder_refuses_a_missing_shared_regulatory_record(core, baseline):
    altered = copy(core)
    source = min(b31.CORE_SOURCES)
    altered.remove((source, None, None))
    with pytest.raises(ValueError, match="Core must supply the bibliography record"):
        b31.build_module(baseline, altered)
