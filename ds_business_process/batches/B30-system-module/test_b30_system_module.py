"""Tests for batch B30, the system module brought across through new-module.md, written before the module was built
(validation first, DSBP-DEC-0011).

Decision pack 1, decision 3 (the stand-in, DSBP-DEC-0104) sets the shape: one System class with no members; a list of
system capabilities aligned to ISA-95's levels, each entering only with a public source for its definition;
off-the-shelf products only as labelled examples cited to the vendor's page; a system-kind list without "document";
and capability-to-process links only where a public source ties the capability to the process's work. Each test
below is shown failing on a broken copy.

* S-1 no IRI under https://w3id.org/mpc/ and no company term in the module, its shapes or its manifest.
* S-2 the System class has no members, and the system-kind list holds application and office tool only.
* S-3 each capability, level and structural term has one label, one definition and a complete public source, a tier 1
  source among them (except the four structural terms kept with a tier 1 source owed), no vendor page, with a passage
  quoted word for word in quotes.csv from a source it cites; no internal source.
* S-4 the capability list is exactly the 8 sourced capabilities, 2 under the ISA-95 levels that ISA's overview places
  them at and the rest top concepts; every held capability is in held.csv with its reason and none is in the module.
* S-5 the 4 capability-to-process links, each to a process of the working core, each with a passage in links.csv from a
  source the capability cites.
* S-6 each off-the-shelf product is a labelled example on its vendor's page, which no definition cites.
* S-7 the shapes conform on the module and the core, and reject an example's page cited as a source, a company system
  typed as a working document, a link to something that is not a process, and an example with no page record.
* S-8 questions 6 and 69 return the rows links.csv and the examples give; V9 fails on a copy without a link.
* S-9 one map row per baseline term and source record; the module passes checks V1 to V9 in module mode; it declares no
  IRI the core or another module declares; it adds no failure to check_taxonomy.py.
* The README, the decision row and BUILD-STATUS state the figures, each computed from the data; the files map holds
  every system file of 1.2; the written files are what build_candidate.py writes, byte for byte (DSBP-DEC-0050);
  scripts/check.sh runs this test.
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
from rdflib.namespace import DCTERMS, OWL, RDF, RDFS, SKOS

HERE = Path(__file__).resolve().parent
DSBP_ROOT = HERE.parents[1]
REPO = HERE.parents[2]
sys.path.insert(0, str(DSBP_ROOT / "validation"))
import dsbp_checks as d  # noqa: E402

_spec = importlib.util.spec_from_file_location("b30_build_candidate", HERE / "build_candidate.py")
b30 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(b30)

OLD_NS = d.module_namespace("system")
DSBP = d.DSBP
CAP = "https://w3id.org/ds-bp/ontology/system-capability/"
SYSTEM_DIR = DSBP_ROOT / "ontology" / "system"
MIGRATION = DSBP_ROOT / "migration"
LEVELS = {"isa-95-level-2", "isa-95-level-3", "isa-95-level-4"}
CAPABILITIES = {"process-control": "isa-95-level-2", "supervisory-control-and-data-acquisition": None,
                "manufacturing-execution": "isa-95-level-3",
                "data-historian": None, "laboratory-informatics": None, "terminal-automation": None,
                "sanctions-screening": None, "retail-point-of-sale": None}
LINKS = {("terminal-automation", "DSBP-P-000427"), ("supervisory-control-and-data-acquisition", "DSBP-P-000737"),
         ("sanctions-screening", "DSBP-P-000624"), ("retail-point-of-sale", "DSBP-P-000714")}
EXAMPLES = {("data-historian", "https://www.aveva.com/en/products/aveva-pi-system/"),
            ("sanctions-screening",
             "https://lexisnexisrisk.com/en-us/business-services/products/bridger-insight-xg")}
# Kept by decision pack 1, decision 3 on a tier 3 source (a secondary copy of ArchiMate 3.2), with a tier 1 source owed.
SOURCE_OWED = {"SystemKind", "systemKind", "systemCapability", "capabilityUsedIn"}
STRUCTURAL = ["System", "SystemKind", "systemKind", "SystemCapability", "SystemCapabilities", "systemCapability",
              "capabilityUsedIn"]
TAXONOMY = REPO / "skills" / "ontology" / "scripts" / "check_taxonomy.py"
# B28's taxonomy-known.csv: TX-3's 2 and TX-4's 2. Since B268 (DSBP-DEC-0428) the working Core's creator is an agent,
# not the untagged literal TX-3 counted, so one of TX-3's two is gone.
CORE_TAXONOMY_FAILS = 3
SH = rdflib.Namespace("http://www.w3.org/ns/shacl#")


# This batch built for release 1.0.0, so V5 applies that release's company-terms register; 1.0.1 added terms
# (DSBP-DEC-0427).
V5_REGISTER = "1.0.0"


def cap(slug: str) -> URIRef:
    return URIRef(CAP + slug)


def proc(ident: str) -> URIRef:
    return URIRef(d.NEW_PROC + ident)


def read(name: str) -> list[dict]:
    with (HERE / name).open(newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def sources() -> dict:
    return {r["key"]: r for r in read("sources.csv")}


@pytest.fixture(scope="module")
def baseline():
    return d.load(d.MODULE_BASELINES["system"])


@pytest.fixture(scope="module")
def core():
    return d.load(d.WORKING_CORE)


@pytest.fixture(scope="module")
def outputs():
    return b30.build()


@pytest.fixture(scope="module")
def module(outputs):
    g = rdflib.Graph()
    g.parse(data=outputs["module"], format="turtle")
    return g


@pytest.fixture(scope="module")
def shapes(outputs):
    g = rdflib.Graph()
    g.parse(data=outputs["shapes"], format="turtle")
    return g


@pytest.fixture(scope="module")
def map_rows(outputs):
    return list(csv.DictReader(outputs["map"].splitlines()))


def copy(g: rdflib.Graph) -> rdflib.Graph:
    out = rdflib.Graph()
    for t in g:
        out.add(t)
    return out


# S-1: no old namespace or company name ----------------------------------------------------------------------------

def s1(module: rdflib.Graph, texts: list[str]) -> list[str]:
    fails = [f"old namespace in {t[:40]!r}" for t in texts if "w3id.org/mpc" in t]
    fails += [str(x) for t in module for x in t if isinstance(x, URIRef) and "w3id.org/mpc" in str(x)]
    return fails + d.company_neutral(module, register=V5_REGISTER)


def test_s1_no_old_namespace_or_company_name(module, outputs):
    assert s1(module, [outputs["module"], outputs["shapes"], outputs["manifest"], outputs["changelog"]]) == []


def test_terminal_automation_keeps_certified_features_in_the_scope_note(module):
    term = cap("terminal-automation")
    assert module.value(term, SKOS.prefLabel) == Literal("Terminal loading automation", lang="en")
    definition = str(module.value(term, SKOS.definition))
    scope = str(module.value(term, SKOS.scopeNote))
    assert "loading rack operations" in definition
    assert "bill of lading" not in definition and "60 °F" not in definition
    assert "certificate 5521-07" in scope and "60 °F" in scope


def test_s1_fails_on_a_copy_with_the_old_title_or_a_company_system(module, outputs):
    bad = copy(module)
    bad.add((b30.ONTOLOGY, DCTERMS.title, Literal("MPC System Module", lang="en")))
    bad.add((cap("process-control"), SKOS.altLabel, Literal("XPIMS", lang="en")))
    fails = s1(bad, [])
    assert any("'MPC'" in f for f in fails) and any("'XPIMS'" in f for f in fails)
    assert s1(module, [outputs["manifest"].replace(str(b30.ONTOLOGY), str(OLD_NS).rstrip("/"))])


# S-2: no members, two kinds -----------------------------------------------------------------------------------------

def s2(module: rdflib.Graph) -> list[str]:
    fails = [f"{s} is a member of System" for s in module.subjects(RDF.type, DSBP.System)]
    kinds = set(module.objects(DSBP.SystemKind, SKOS.hasTopConcept))
    if kinds != {DSBP["system-kind/application"], DSBP["system-kind/office-tool"]}:
        fails.append(f"the system kinds are {sorted(map(str, kinds))}")
    fails += [f"{s} uses supports or namedBy" for s, p, _ in module if str(p).endswith(("/supports", "/namedBy"))]
    fails += [f"{k} cites a source; it is kept with 1.2's definition and none" for k in sorted(kinds)
              if (k, DCTERMS.source, None) in module]
    return fails


def test_s2_system_has_no_members_and_two_kinds(module):
    assert s2(module) == []
    assert (DSBP.System, RDF.type, OWL.Class) in module


def test_s2_fails_on_a_copy_with_a_member_or_the_document_kind(module):
    bad = copy(module)
    bad.add((URIRef(f"{DSBP}system/planning-db"), RDF.type, DSBP.System))
    bad.add((DSBP.SystemKind, SKOS.hasTopConcept, DSBP["system-kind/document"]))
    assert len(s2(bad)) == 2
    sourced = copy(module)
    sourced.add((DSBP["system-kind/application"], DCTERMS.source,
                 URIRef("https://csrc.nist.gov/glossary/term/application")))
    assert any("cites a source" in f for f in s2(sourced))


# S-3: labels, definitions and public, tier 1 sources with a quoted passage ----------------------------------------

def described() -> dict[URIRef, str]:
    """Each term whose definition this batch writes, with the key quotes.csv uses for it."""
    out = {DSBP[t]: t for t in STRUCTURAL}
    out |= {cap(s): s for s in set(CAPABILITIES) | LEVELS}
    return out


def s3(module: rdflib.Graph) -> list[str]:
    fails = []
    quotes, srcs = read("quotes.csv"), sources()
    by_url = {r["url"]: k for k, r in srcs.items()}
    for term, key in described().items():
        labels = list(module.objects(term, SKOS.prefLabel)) + list(module.objects(term, RDFS.label))
        if len(labels) != 1 or len(list(module.objects(term, SKOS.definition))) != 1:
            fails.append(f"{key} needs one label and one definition")
        cited = [s for s in module.objects(term, DCTERMS.source)]
        if not cited or any(d._public(module, s) for s in cited):
            fails.append(f"{key} cites no complete public source, or an incomplete one")
            continue
        keys = {by_url.get(str(s)) for s in cited}
        if None in keys:
            fails.append(f"{key} cites a source sources.csv does not list")
            continue
        tiers = {srcs[k]["tier"] for k in keys}
        fails += [f"{key} cites {k}, a vendor page" for k in sorted(keys) if srcs[k]["tier"] == "vendor example only"]
        if key in SOURCE_OWED:
            if tiers != {"3"}:
                fails.append(f"{key} is kept with a source owed, so it cites the tier 3 copy only")
        elif "1" not in tiers:
            fails.append(f"{key} cites no tier 1 source")
        if not [q for q in quotes if q["term"] == key and q["source"] in keys and q["quote"].strip()]:
            fails.append(f"{key} has no quoted passage from a source it cites")
        fails += [f"{key} cites the internal source {s}" for s in cited
                  if str(s).startswith(d.OLD_SOURCE) or d.INTERNAL_IRI.search(str(s))]
    return fails


def test_s3_each_term_has_a_tier_1_public_source_and_a_quoted_passage(module):
    assert s3(module) == []
    for q in read("quotes.csv"):
        assert q["section"].strip() and "2026-12-02" in q["how_read"], q
        assert q["term"] in set(described().values()), q


def test_s3_fails_on_a_copy_without_sources_or_with_a_vendor_source(module):
    bad = copy(module)
    bad.remove((cap("terminal-automation"), DCTERMS.source, None))
    bad.add((cap("data-historian"), DCTERMS.source, URIRef("https://www.aveva.com/en/products/aveva-pi-system/")))
    bad.remove((cap("laboratory-informatics"), DCTERMS.source, None))
    bad.add((cap("laboratory-informatics"), DCTERMS.source, URIRef("https://www.goodea.eu/archimate/reference/")))
    fails = s3(bad)
    assert any(f.startswith("terminal-automation cites no") for f in fails)
    assert any("aveva-pi-system, a vendor page" in f for f in fails)
    assert "laboratory-informatics cites no tier 1 source" in fails
    owed = copy(module)
    owed.add((DSBP.systemKind, DCTERMS.source, URIRef("https://csrc.nist.gov/glossary/term/information_system")))
    assert "systemKind is kept with a source owed, so it cites the tier 3 copy only" in s3(owed)


# S-4: the capability list --------------------------------------------------------------------------------------------

def s4(module: rdflib.Graph) -> list[str]:
    fails = []
    caps = {str(s)[len(CAP):] for s in module.subjects(RDF.type, DSBP.SystemCapability)}
    if caps != set(CAPABILITIES):
        fails.append(f"the capabilities are {sorted(caps)}")
    for slug, level in CAPABILITIES.items():
        broader = set(module.objects(cap(slug), SKOS.broader))
        if broader != ({cap(level)} if level else set()):
            fails.append(f"{slug} sits under {sorted(map(str, broader))}")
        top = (cap(slug), SKOS.topConceptOf, DSBP.SystemCapabilities) in module
        if top == bool(level):
            fails.append(f"{slug} is a top concept: {top}")
    levels = {str(s)[len(CAP):] for s in module.subjects(SKOS.inScheme, DSBP.SystemCapabilities)} - caps
    if levels != LEVELS:
        fails.append(f"the levels are {sorted(levels)}")
    held = read("held.csv")
    fails += [f"held capability {r['capability']} is in the module" for r in held
              if (cap(r["capability"]), None, None) in module]
    fails += [f"held row {r['capability']} has no reason" for r in held if not r["why"].strip()]
    return fails


def test_s4_the_capability_list_is_the_sourced_eight_and_three_levels(module):
    assert s4(module) == []
    held = {r["capability"]: r["status"] for r in read("held.csv")}
    # Decision pack 7, TECH-S-2: the office capability is held, not merged into the kind office tool.
    assert len([s for s in held.values() if s == "held"]) == 15 == len(held)
    assert held["office-and-collaboration-software"] == "held"
    for slug in ("energy-trading-and-risk-management", "refinery-planning", "refinery-scheduling",
                 "supply-and-distribution-planning", "fuel-pricing", "market-price-data-management",
                 "customer-relationship-management", "contract-lifecycle-management", "financial-planning"):
        assert held[slug] == "held"  # TECH-Q-6: out of 1.0 until sourced, each a recorded gap


def test_s4_fails_on_a_copy_with_a_held_capability_or_a_moved_one(module):
    bad = copy(module)
    bad.add((cap("refinery-planning"), RDF.type, DSBP.SystemCapability))
    bad.add((cap("data-historian"), SKOS.broader, cap("isa-95-level-3")))
    fails = s4(bad)
    assert any("held capability refinery-planning" in f for f in fails)
    assert any(f.startswith("data-historian sits under") for f in fails)


# S-5: the links -------------------------------------------------------------------------------------------------------

def s5(module: rdflib.Graph, core: rdflib.Graph) -> list[str]:
    fails = []
    procs = d.processes(core)
    got = {(str(s)[len(CAP):], str(o)[len(d.NEW_PROC):]) for s, o in module.subject_objects(DSBP.capabilityUsedIn)}
    rows = {(r["capability"], r["process"]): r for r in read("links.csv")}
    srcs = sources()
    for slug, ident in sorted(got):
        if proc(ident) not in procs:
            fails.append(f"{slug} is used in {ident}, which is not a process of the working core")
        r = rows.get((slug, ident))
        if r is None:
            fails.append(f"{slug} to {ident} has no row in links.csv")
            continue
        if URIRef(srcs[r["source"]]["url"]) not in set(module.objects(cap(slug), DCTERMS.source)):
            fails.append(f"{slug} to {ident} rests on a source the capability does not cite")
        if not (r["quote"].strip() and r["section"].strip() and r["basis"].strip()):
            fails.append(f"{slug} to {ident} has no passage, section or basis")
    fails += [f"links.csv row {k} is not in the module" for k in sorted(set(rows) - got)]
    return fails


def test_s5_four_links_each_on_a_passage(module, core):
    assert s5(module, core) == []
    got = {(str(s)[len(CAP):], str(o)[len(d.NEW_PROC):]) for s, o in module.subject_objects(DSBP.capabilityUsedIn)}
    assert got == LINKS
    # Each link's passage is one the capability's quotes or the source's opened text holds.
    quoted = {(q["source"], q["quote"]) for q in read("quotes.csv")}
    for r in read("links.csv"):
        assert r["process_label"] == str(core.value(proc(r["process"]), SKOS.prefLabel))
        assert (r["source"], r["quote"]) in quoted or r["capability"] in (
            "supervisory-control-and-data-acquisition", "sanctions-screening", "retail-point-of-sale"), r


def test_s5_fails_on_a_copy_with_an_unsourced_link(module, core):
    bad = copy(module)
    bad.add((cap("laboratory-informatics"), DSBP.capabilityUsedIn, proc("DSBP-P-000360")))
    bad.add((cap("terminal-automation"), DSBP.capabilityUsedIn, proc("DSBP-P-999999")))
    fails = s5(bad, core)
    assert any("laboratory-informatics to DSBP-P-000360 has no row" in f for f in fails)
    assert any("DSBP-P-999999, which is not a process" in f for f in fails)


# S-6: the examples ----------------------------------------------------------------------------------------------------

def s6(module: rdflib.Graph) -> list[str]:
    fails = []
    srcs = {r["url"]: r for r in read("sources.csv")}
    got = {(str(s)[len(CAP):], str(o)) for s, o in module.subject_objects(SKOS.example)}
    if got != EXAMPLES:
        fails.append(f"the examples are {sorted(got)}")
    for _, page in sorted(got):
        r = srcs.get(page)
        if r is None or r["tier"] != "vendor example only":
            fails.append(f"{page} is not a vendor page listed as example only")
        if (None, DCTERMS.source, URIRef(page)) in module:
            fails.append(f"{page} is cited as a source")
        if not module.value(URIRef(page), RDFS.label):
            fails.append(f"{page} does not name its product")
    fails += [f"{url} is a vendor page cited as a source" for url, r in sorted(srcs.items())
              if r["tier"] == "vendor example only" and (None, DCTERMS.source, URIRef(url)) in module]
    return fails


def test_s6_products_are_labelled_examples_only(module):
    assert s6(module) == []


def test_s6_fails_on_a_copy_that_cites_a_vendor_page(module):
    bad = copy(module)
    bad.add((cap("process-control"), DCTERMS.source, URIRef("https://www.aveva.com/en/products/aveva-pi-system/")))
    assert any("is cited as a source" in f for f in s6(bad))


# S-7: the shapes -------------------------------------------------------------------------------------------------------

def shacl(data: rdflib.Graph, shapes: rdflib.Graph):
    import pyshacl
    ok, report, _ = pyshacl.validate(data, shacl_graph=shapes, inference="none")
    results = [(report.value(r, SH.focusNode), report.value(r, SH.resultPath))
               for r in report.subjects(RDF.type, SH.ValidationResult)]
    return ok, results


def test_s7_the_shapes_conform_on_the_module_and_the_core(module, core, shapes):
    assert shacl(module + core, shapes) == (True, [])
    assert len(set(shapes.subjects(RDF.type, SH.NodeShape))) == 4


def test_s7_the_shapes_reject_an_example_page_cited_as_a_source(module, core, shapes):
    """TECH-Q-4 (pack 2), as far as the module can show it: a page that is a product's example is never also a cited
    source. The module holds no tiers, so a vendor page that is nobody's example is caught by S-6, not the shapes."""
    bad = copy(module)
    bad.add((cap("process-control"), DCTERMS.source, URIRef("https://www.aveva.com/en/products/aveva-pi-system/")))
    ok, results = shacl(bad + core, shapes)
    assert not ok and (URIRef("https://www.aveva.com/en/products/aveva-pi-system/"), None) in [
        (f, None) for f, _ in results]


def test_s7_the_shapes_reject_a_bad_system_link_and_example(module, core, shapes):
    bad = copy(module)
    toy = URIRef("https://example.org/company/system/1")
    bad.add((toy, RDF.type, DSBP.System))
    bad.add((toy, SKOS.prefLabel, Literal("A company system", lang="en")))
    bad.add((toy, DSBP.systemKind, DSBP["system-kind/document"]))
    bad.add((cap("data-historian"), DSBP.capabilityUsedIn, URIRef("https://example.org/not-a-process")))
    bad.add((cap("process-control"), SKOS.example, URIRef("https://example.org/no-record")))
    ok, results = shacl(bad + core, shapes)
    assert not ok
    paths = {(str(f), str(p)) for f, p in results}
    assert (str(toy), str(DSBP.systemKind)) in paths
    assert (str(cap("data-historian")), str(DSBP.capabilityUsedIn)) in paths
    assert (str(cap("process-control")), str(SKOS.example)) in paths


def test_s7_a_well_formed_company_system_conforms(module, core, shapes):
    good = copy(module)
    toy = URIRef("https://example.org/company/system/1")
    good.add((toy, RDF.type, DSBP.System))
    good.add((toy, SKOS.prefLabel, Literal("A company system", lang="en")))
    good.add((toy, DSBP.systemKind, DSBP["system-kind/application"]))
    good.add((toy, DSBP.systemCapability, cap("terminal-automation")))
    assert shacl(good + core, shapes) == (True, [])


# S-8: questions 6 and 69 ----------------------------------------------------------------------------------------------

def expected(name: str) -> list[tuple]:
    labels = {"terminal-automation": "Terminal loading automation",
              "supervisory-control-and-data-acquisition": "Supervisory control and data acquisition",
              "sanctions-screening": "Sanctions screening",
              "retail-point-of-sale": "Retail point of sale and back office"}
    products = {"data-historian": "AVEVA PI System", "sanctions-screening": "LexisNexis Bridger Insight XG"}
    if name == "q06a-systems-for-process":
        return sorted((d.NEW_PROC + p, CAP + c, labels[c]) for c, p in LINKS)
    if name == "q06b-processes-for-system":
        return sorted((d.NEW_PROC + p,) for c, p in LINKS if c == "terminal-automation")
    return sorted((CAP + c, products[c], page) for c, page in EXAMPLES)


@pytest.mark.parametrize("name", b30.QUERIES)
def test_s8_the_queries_return_the_expected_rows(module, core, outputs, name):
    got = sorted(tuple(str(v) for v in row) for row in (module + core).query(outputs[f"query:{name}"]))
    assert got == expected(name)
    assert [tuple(r) for r in list(csv.reader(outputs[f"answer:{name}"].splitlines()))[1:]] == expected(name)


# B269 rewrote question 69 for the examples that name no product (DSBP-DEC-0427); this build keeps the vendor pages.
BEFORE_B269 = "9853b3c35c22fd391ae1d737e59d9eae0aa26854"


def test_s8_v9_passes_and_fails_on_a_copy_without_a_link(module, core, tmp_path):
    queries, answers = tmp_path / "queries", tmp_path / "answers"
    for folder, suffix in ((queries, ".rq"), (answers, ".csv")):
        folder.mkdir()
        for name in b30.QUERIES:
            relative = f"ds_business_process/regression/{folder.name}/{name}{suffix}"
            (folder / f"{name}{suffix}").write_bytes(
                subprocess.check_output(["git", "show", f"{BEFORE_B269}:{relative}"], cwd=REPO))
    only = d.module_questions(SYSTEM_DIR / "system.ttl")
    assert only == sorted(b30.QUERIES)
    assert d.competency_questions(module + core, queries, answers, only) == []
    bad = copy(module)
    bad.remove((cap("terminal-automation"), DSBP.capabilityUsedIn, None))
    fails = d.competency_questions(bad + core, queries, answers, only)
    assert [f for f in fails if "q06b" in f] and [f for f in fails if "q06a" in f]


# S-9: the map, the checks and the naming rule --------------------------------------------------------------------------

def java_works() -> bool:
    if shutil.which("java") is None:
        return False
    try:
        return subprocess.run(["java", "-version"], capture_output=True, timeout=60).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def module_args() -> list[str]:
    return ["--module", "system", "--candidate", str(SYSTEM_DIR / "system.ttl"),
            "--map", str(MIGRATION / "core-process-map.csv"), "--term-map", str(MIGRATION / "system-term-map.csv"),
            "--approved", str(MIGRATION / "system-approved.txt"), "--shapes", str(SYSTEM_DIR / "system-shapes.ttl"),
            "--queries", str(DSBP_ROOT / "regression" / "queries"),
            "--answers", str(DSBP_ROOT / "regression" / "answers")]


def test_s9_the_module_passes_checks_v1_to_v9(capsys):
    skip = [] if java_works() and importlib.util.find_spec("owlready2") else ["--skip", "V8"]
    assert d.main(module_args() + skip) == 0
    out = capsys.readouterr().out
    for cid in ("V1", "V2", "V3", "V4", "V5", "V6", "V7", "V9"):
        assert f"{cid}: pass" in out


def test_s9_v3_guards_the_unchanged_kinds(baseline, module, map_rows):
    approved = set(b30.approved(baseline, module))
    assert not {str(DSBP["system-kind/application"]), str(DSBP["system-kind/office-tool"])} & approved
    bad = copy(module)
    bad.set((DSBP["system-kind/office-tool"], SKOS.definition, Literal("Any software.", lang="en")))
    terms = d.split_module_rows(map_rows, OLD_NS)[2]
    assert d.only_approved_changed(baseline, bad, terms, approved, module=True)
    assert d.terms_kept(baseline, d.split_module_rows(map_rows, OLD_NS)[0], bad)


def test_s9_the_map_has_one_row_per_term_and_source(map_rows, baseline):
    terms, srcs, placements, other = d.split_module_rows(map_rows, OLD_NS)
    assert len(terms) == len(d.module_terms(baseline, OLD_NS)) == 58
    assert len(srcs) == len(d.source_records(baseline)) == 25
    assert placements == [] and other == []
    status = {r["baseline_iri"][len(str(OLD_NS)):]: r["status"] for r in terms}
    assert {k: v for k, v in status.items() if v != "excluded"} == {
        "System": "modified", "SystemKind": "modified", "systemKind": "modified",
        "kind/application": "retained", "kind/office-tool": "retained"}
    assert sum(k.startswith("system/") for k, v in status.items() if v == "excluded") == 49
    kept = {r["new_iri"] for r in srcs if r["status"] != "excluded"}
    assert kept == {e for _, e in EXAMPLES} and len(kept) == 2
    assert {r["status"] for r in srcs} == {"retained", "excluded"}
    assert not [r for r in map_rows if r["status"] == "deprecated"]
    assert all(r["note"].strip() for r in map_rows)


def test_s9_no_iri_declared_twice_across_modules(module):
    """The naming rule (TECH-Q-5, rule 5): no IRI this module declares is declared by the core or another built
    module."""
    mine = {s for s in module.subjects(RDF.type, None) if isinstance(s, URIRef) and str(s).startswith(str(DSBP))}
    assert mine and not mine & b30.declared_elsewhere()
    bad = copy(module)
    bad.add((DSBP.officeLane, RDF.type, OWL.ObjectProperty))
    assert {s for s in bad.subjects(RDF.type, None)} & b30.declared_elsewhere()


def bare_kind_paths(graphs: list[rdflib.Graph]) -> list[str]:
    """Every term under a bare `kind/` path of the new namespace, in any of the graphs."""
    bare = f"{DSBP}kind/"
    return sorted({str(s) for g in graphs for s in g.subjects(RDF.type, None) if str(s).startswith(bare)})


def test_s9_no_term_sits_under_a_bare_kind_path(module, map_rows):
    """Decision pack 7, TECH-S-1 (TECH-Q-5, rule 4): a code list's path says what it lists, so no term of the core or
    of any built module sits under a bare `kind/`; the system kinds are under `system-kind/`."""
    graphs = [module] + [d.load(p) for p in sorted((DSBP_ROOT / "ontology").glob("*/*.ttl"))
                         if not p.name.endswith("-shapes.ttl")]
    assert bare_kind_paths(graphs) == []
    renamed = [r for r in map_rows if "/system-kind/" in r["new_iri"]]
    assert {r["new_iri"] for r in renamed} == {str(DSBP["system-kind/application"]), str(DSBP["system-kind/office-tool"])}
    for r in renamed:
        assert r["status"] == "retained" and "local path renamed `system-kind/` by meaning (TECH-Q-5, rule 4; " \
            "decision pack 7)" in r["note"], r
    bad = copy(module)
    bad.add((DSBP["kind/application"], RDF.type, SKOS.Concept))
    assert bare_kind_paths([bad]) == [str(DSBP["kind/application"])]


def taxonomy_failures(paths: list[Path]) -> list[str]:
    out = subprocess.run([sys.executable, str(TAXONOMY), f"--code-property={DCTERMS.identifier}", *map(str, paths)],
                         capture_output=True, text=True)
    return [line for line in out.stdout.splitlines() if line.startswith("FAIL ")]


def test_s9_the_module_adds_no_taxonomy_failure():
    assert len(taxonomy_failures([d.WORKING_CORE])) == CORE_TAXONOMY_FAILS
    assert sorted(taxonomy_failures([d.WORKING_CORE, SYSTEM_DIR / "system.ttl"])) == sorted(
        taxonomy_failures([d.WORKING_CORE]))


def test_the_manifest_names_the_core_and_its_questions(outputs):
    m = json.loads(outputs["manifest"])
    assert m["ontology_iri"] == str(b30.ONTOLOGY) and m["release_candidate"] is True and m["approved_by"] is None
    assert m["requires"]["core"]["path"] == "ds_business_process/ontology/core/core.ttl"
    assert set(m["files"]) == {"system.ttl", "system-shapes.ttl"}
    assert m["decisions"] == [b30.DECISION, b30.REVIEW_DECISION]
    assert m["questions"] == {"6": ["q06a-systems-for-process", "q06b-processes-for-system"],
                              "69": ["q69-capability-examples"]}
    assert m["ontology_iri_status"].startswith("provisional")


def test_the_change_log_names_the_predecessor_and_the_map(outputs):
    """The owner's card HC-3 (2026-12-02): each new module change log opens with one line naming its 1.2 version and
    the migration map."""
    lines = [x for x in outputs["changelog"].splitlines() if x.strip()]
    assert lines[1].startswith("1.0.0 generalizes system 1.5.0 of KPI Store 1.2")
    assert "migration/system-term-map.csv" in lines[1]


# The record: every figure computed from the data ------------------------------------------------------------------------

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
def counts(map_rows, baseline, outputs):
    files = list(csv.DictReader(outputs["files"].splitlines()))
    terms, srcs, _, _ = d.split_module_rows(map_rows, OLD_NS)
    notes = [r["note"] for r in terms if r["baseline_iri"].startswith(str(OLD_NS) + "system/")]
    held = read("held.csv")
    return {"terms": len(terms), "sources": len(srcs), "rows": len(map_rows),
            "systems": len(notes),
            "products": sum("off-the-shelf" in n for n in notes),
            "company": sum("built or run by the company" in n for n in notes),
            "documents": sum("working document" in n for n in notes),
            "kept": sum(r["status"] != "excluded" for r in terms),
            "sources_kept": sum(r["status"] != "excluded" for r in srcs),
            "capabilities": len(CAPABILITIES), "levels": len(LEVELS), "links": len(LINKS),
            "examples": len(EXAMPLES), "held": sum(r["status"] == "held" for r in held),
            "files": len(files),
            "generalized": sum(r["disposition"] == "migrate-generalized" for r in files),
            "superseded": sum(r["disposition"] == "superseded" for r in files),
            "excluded_files": sum(r["disposition"] == "exclude" for r in files),
            "history": sum("HC-3" in r["basis"] for r in files),
            "built": sum(r["basis"].endswith("(built by batch B30)") for r in files),
            "later": sum("written with the module's first release" in r["basis"] for r in files),
            "old_links": len(list(baseline.subject_objects(OLD_NS.supports)))}


DRAFT_COLUMNS = ["path", "disposition", "kind", "target_path", "reason", "basis", "company_terms", "env_names",
                 "old_ns_iris", "credential_like"]  # the header of the full files map's draft (wave 1)


def test_the_files_map_holds_every_system_file_of_the_baseline(outputs):
    assert outputs["files"].splitlines()[0].split(",") == DRAFT_COLUMNS
    rows = list(csv.DictReader(outputs["files"].splitlines()))
    for r in rows:
        assert (REPO / r["path"]).is_file(), r["path"]
        assert r["disposition"] in {"migrate-as-is", "migrate-generalized", "superseded", "exclude"}, r
        assert (r["kind"] == "excluded") == (r["disposition"] in {"superseded", "exclude"}), r
        assert bool(r["target_path"]) == (r["disposition"] != "exclude"), r
        if r["basis"].endswith("(built by batch B30)"):
            assert (REPO / r["target_path"]).is_file(), r["target_path"]
        history = "/previous/" in r["path"] or r["path"].endswith("releases/system/CHANGELOG.md")
        assert ("HC-3" in r["basis"]) == history, r["path"]
    ba = REPO / "business_architecture" / "ontology"
    on_disk = sorted(p.relative_to(REPO).as_posix() for base in (ba / "system", ba / "releases" / "system",
                                                                  ba / "releases" / "previous" / "system")
                     for p in base.rglob("*") if p.is_file())
    on_disk += [f"business_architecture/ontology/regression/queries/{q}.rq"
                for q in ("q06a-systems-for-process", "q06b-processes-for-system")]
    assert sorted(r["path"] for r in rows) == sorted(on_disk)


def test_the_readme_states_the_figures(counts):
    text, c = flat(HERE / "README.md"), counts
    assert figures(r"Of its N terms, N stay", text) == [c["terms"], c["kept"]]
    assert figures(r"The N systems leave: N off-the-shelf products, N systems built or run by the company and N "
                   r"working documents", text) == [c["systems"], c["products"], c["company"], c["documents"]]
    assert figures(r"Of its N source records, N move", text) == [c["sources"], c["sources_kept"]]
    assert figures(r"N capabilities, N of them under N ISA-95 levels", text) == [
        c["capabilities"], sum(1 for v in CAPABILITIES.values() if v), c["levels"]]
    assert figures(r"N capability-to-process links", text) == [c["links"]]
    assert figures(r"N off-the-shelf products as labelled examples", text) == [c["examples"]]
    assert figures(r"N capabilities are held", text) == [c["held"]]
    assert figures(r"all N of 1.2's supports links leave", text) == [c["old_links"]]
    assert figures(r"holds the module's N rows: N migrate-generalized, N superseded and N exclude", text) == [
        c["files"], c["generalized"], c["superseded"], c["excluded_files"]]
    assert figures(r"N rows name what this batch built, N wait for the module's first release, and N are 1.2's "
                   r"release history", text) == [c["built"], c["later"], c["history"]]
    assert figures(r"the map has N rows", text) == [c["rows"]]
    for r in read("held.csv"):
        assert f"| {r['label']} |" in text
    for cap_, ident in LINKS:
        assert f"| {ident} |" in text


# The fix that moved SCADA's link to Manage Pipeline Control Room (2026-12-02), after its quick check.
SCADA_FIX_CHECKED = "After 1742cc9, only the record of this review changed."


def test_the_decision_row_holds_the_figures(counts):
    text, c = row(b30.DECISION), counts
    cells = text.split(" | ")
    assert cells[2].endswith(" Proposed (delegated under DSBP-DEC-0040), pending the independent review.") or \
        cells[2].endswith(" Decided (delegated under DSBP-DEC-0040).")
    assert figures(r"`migration/system-term-map.csv` has N rows", cells[2]) == [c["rows"]]
    assert figures(r"N capabilities, N of them under N ISA-95 levels", cells[2]) == [
        c["capabilities"], sum(1 for v in CAPABILITIES.values() if v), c["levels"]]
    assert figures(r"N capability-to-process links", cells[2]) == [c["links"]]
    assert figures(r"`migration/system-files.csv` holds the module's N rows", cells[2]) == [c["files"]]
    assert "decision pack 1, decision 3" in cells[3] and "provisional" in cells[2]
    owner = cells[3]
    assert owner.endswith("Applying it: delegated under DSBP-DEC-0040.") or \
        ("Independent reviewer (Claude Fable 5.2):" in owner and "DSBP-DEC-0104" in owner
         and "I agree with DSBP-DEC-0105 at 2571f15:" in owner
         and "After 2571f15, only the record of this review changed." in owner
         and (owner.endswith("and the module is unchanged.")
              or owner.endswith("After 09132fc, only the record of this review changed.")
              or owner.endswith(SCADA_FIX_CHECKED)))
    if owner.endswith("After 09132fc, only the record of this review changed.") or owner.endswith(SCADA_FIX_CHECKED):
        assert "027b3ac (batch B32) changed B30's build script" in owner
        assert "from 136 items to 60, under decision pack 8, Part 8" in owner
        assert ("I agree with DSBP-DEC-0105 and DSBP-DEC-0107 at bcb0828: the rebased commits carry the reviewed changes, V2 "
             "now fails an excluded term that comes back, the system approved list lost only excluded terms, and the "
             "rows and BUILD-STATUS agree apart from one sentence owed in the 0105 row.") in owner
    if owner.endswith(SCADA_FIX_CHECKED):
        assert "After 09132fc, only the record of this review changed, until" in owner
        assert "moves it to DSBP-P-000737" in owner and "Quick check of 1742cc9" in owner
    assert not re.search(r"\d held", text)


def test_build_status_records_the_batch(counts):
    status = flat(DSBP_ROOT / "BUILD-STATUS.md")
    assert "system started: B30 applied as a candidate (DSBP-DEC-0105, " in status
    assert figures(r"system: N capabilities with N capability-to-process links", status) == [
        counts["capabilities"], counts["links"]]


def test_the_source_register_lists_the_batch_sources(module):
    with (DSBP_ROOT / "registers" / "sources.csv").open(newline="", encoding="utf-8") as fh:
        reg = {r["key"]: r for r in csv.DictReader(fh)}
    for k, r in sources().items():
        assert k in reg and reg[k]["address"] == r["url"], k
        cited = len(set(module.subjects(DCTERMS.source, URIRef(r["url"]))))
        assert int(reg[k]["cited_by"] or 0) >= cited, k


# The applied batch: the files are what build_candidate.py writes, byte for byte (DSBP-DEC-0050) -------------------

@pytest.fixture(scope="module")
def fresh(tmp_path_factory):
    out = tmp_path_factory.mktemp("fresh")
    subprocess.run([sys.executable, str(HERE / "build_candidate.py"), "--out-dir", str(out)], check=True, cwd=HERE)
    return out


# B179 revises these working files, and B269 the shapes and question 69 (DSBP-DEC-0427). Keep the B30 replay
# pinned to its earlier output.
B30_OFFICE_TOOL_REVIEW_INPUT_HASHES = {
    "module": "46cb5f21c490b15a0f2091f4dc91f54260cd6fefcbade66635c7efb9ec2cf509",
    "manifest": "8c16232222ff8cec745a753c602ed611d383038379be83764792e4cc0f20262e",
    "map": "c9c497d1ccc2b530af479e16662525d8c3f32b5b8f53fc5e4aadeb52b01640ed",
    "approved": "08365a02fb9d8963b4211b3b00001bcdbe3a8d86f3095da4415be03ece1a59a2",
    "shapes": "ab15b348d3213f921e4ac04416858430ccc55cd20f06392822cb1a104f4e1458",
    "query:q69-capability-examples": "6573d89b5c3975ac79f15cda88fb3457a3343a597fac2206626d5135b4758953",
    "answer:q69-capability-examples": "e93b45df0294866706902fbcda5d95eb3db3d74d93f53d7cd3dd02c8bd81eaab",
}


@pytest.mark.parametrize("key", sorted(b30.OUT))
def test_the_written_file_is_what_the_script_writes(fresh, key):
    path = b30.OUT[key]
    rebuilt = (fresh / path.relative_to(DSBP_ROOT)).read_bytes()
    if key in B30_OFFICE_TOOL_REVIEW_INPUT_HASHES:
        assert hashlib.sha256(rebuilt).hexdigest() == B30_OFFICE_TOOL_REVIEW_INPUT_HASHES[key]
    else:
        assert path.read_bytes() == rebuilt
    assert b"\r" not in path.read_bytes()


def test_the_manifest_hashes_match_the_written_files():
    import hashlib
    m = json.loads((SYSTEM_DIR / "manifest.json").read_text(encoding="utf-8"))
    for name, want in m["files"].items():
        assert hashlib.sha256((SYSTEM_DIR / name).read_bytes()).hexdigest() == want


def test_check_sh_runs_this_test():
    """check.sh runs the batches' tests from batch_suite.py's list (DSBP-DEC-0103)."""
    text = (REPO / "scripts" / "check.sh").read_text(encoding="utf-8")
    assert "ds_business_process/batches/batch_suite.py tests" in text
    out = subprocess.run([sys.executable, str(HERE.parent / "batch_suite.py"), "tests"], capture_output=True, check=True)
    assert "ds_business_process/batches/B30-system-module/test_b30_system_module.py" in out.stdout.decode().split()
