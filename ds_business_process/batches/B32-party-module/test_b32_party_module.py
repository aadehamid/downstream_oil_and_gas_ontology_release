"""Tests for batch B32, the party module brought across through new-module.md, written before the module was built
(validation first, DSBP-DEC-0011).

The tests P-1 to P-11 come from the wave-1 party research (its hand-back, "Tests: P-1 to P-9 ... plus P-10 and P-11");
each is shown failing on a broken copy.

* P-1 no IRI under https://w3id.org/mpc/ and no company term or working-file name in the module, its shapes or manifest.
* P-2 the map has one row per baseline term and source record; a held item is excluded with a "held:" note; vendor
  names supplier as its successor; every row agrees with the research or with this batch's decisions.
* P-3 the kept classes and properties keep their domains and ranges, moved, and governedBy becomes worksUnderAgreement.
* P-4 the 19 lifecycle-stage links point at the processes the core's process map gives them, one to one.
* P-5 each new or changed definition, and each relabel, cites a complete public source and has a recorded quotation
  from a source it cites that names the term.
* P-6 each customer class and product cites a tier-1 source or three independent companies.
* P-7 no party-role label names a system, a company or a system's partner function.
* P-8 one name, one meaning: no IRI is declared by the party module and by the core or the lane module.
* P-9 the shapes conform on the module and the working core, and reject a role without a start date, a lifecycle stage
  with a process it does not have, and a class assignment that names a grouping.
* P-10 the questions' answers are the baseline's, moved through the maps, except where this batch changes a label or
  a definition, as named here; the two must-be-empty questions return nothing.
* P-11 the module passes checks V1 to V9 in module mode, and adds no failure to check_taxonomy.py.
* The README, the decision row, BUILD-STATUS and the source register state the figures, each computed from the data.
* The historical builder output is pinned byte for byte (DSBP-DEC-0050). Later batches check the patched files.
  scripts/check.sh runs this test from batch_suite.py's list.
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

_spec = importlib.util.spec_from_file_location("b32_build_candidate", HERE / "build_candidate.py")
b32 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(b32)

OLD_NS = d.module_namespace("party")
OLD_QUERIES = REPO / "business_architecture" / "ontology" / "regression" / "queries"
PARTY_DIR = DSBP_ROOT / "ontology" / "party"
MIGRATION = DSBP_ROOT / "migration"
SH = rdflib.Namespace("http://www.w3.org/ns/shacl#")
TAXONOMY = REPO / "skills" / "ontology" / "scripts" / "check_taxonomy.py"
# B28's taxonomy-known.csv: TX-3's 2 and TX-4's 2. Since B268 (DSBP-DEC-0428) the working Core's creator is an agent,
# not the untagged literal TX-3 counted, so one of TX-3's two is gone.
CORE_TAXONOMY_FAILS = 3
# The 19 lifecycle links (research, "Party lifecycle links: all 19 are re-pointed"), as stage -> new processes.
STAGES = {
    "offboarding": {"DSBP-P-000597", "DSBP-P-000623"},
    "onboarding": {"DSBP-P-000597", "DSBP-P-000603", "DSBP-P-000605", "DSBP-P-000620", "DSBP-P-000624"},
    "payment-management": {"DSBP-P-000640", "DSBP-P-000642", "DSBP-P-000648"},
    "prospect": {"DSBP-P-000556", "DSBP-P-000575", "DSBP-P-000620"},
    "relationship-management": {"DSBP-P-000557", "DSBP-P-000610", "DSBP-P-000620", "DSBP-P-000630"},
    "risk-management": {"DSBP-P-000621", "DSBP-P-000622"},
}
ROLE_LABELS = {"bill-to": "Invoicee", "carrier": "Carrier", "consignee": "Consignee", "consignor": "Consignor",
               "dealer": "Retailer", "delivery-party": "Delivery Party", "exchange-counterparty": "Exchange Counterparty",
               "franchisee": "Franchisee", "franchisor": "Franchisor", "importer": "Importer", "jobber": "Distributor",
               "loading-authorized-party": "Loading-Authorized Party", "payer": "Payer",
               "position-holder": "Position Holder", "refiner": "Refiner", "seller": "Seller", "sold-to": "Buyer",
               "supplier": "Supplier", "surety": "Guarantor", "terminal-operator": "Terminal Operator",
               "throughput-holder": "Shipper"}


# Fixtures -------------------------------------------------------------------------------------------------------------

# This batch built for release 1.0.0, so V5 applies that release's company-terms register; 1.0.1 added terms
# (DSBP-DEC-0427).
V5_REGISTER = "1.0.0"


@pytest.fixture(scope="module")
def baseline():
    return d.load(d.MODULE_BASELINES["party"])


@pytest.fixture(scope="module")
def core():
    return d.load(d.WORKING_CORE)


@pytest.fixture(scope="module")
def outputs():
    return b32.build()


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


def read(name: str) -> list[dict]:
    with (HERE / name).open(newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def copy(g: rdflib.Graph) -> rdflib.Graph:
    out = rdflib.Graph()
    for t in g:
        out.add(t)
    return out


def new(term: str) -> URIRef:
    return URIRef(f"{d.DSBP}{term}")


def old(term: str) -> URIRef:
    return URIRef(f"{OLD_NS}{term}")


# P-1: no old namespace, company term or working file -------------------------------------------------------------------

def p1(module: rdflib.Graph, texts: list[str]) -> list[str]:
    fails = [f"old namespace in {t[:40]!r}" for t in texts if "w3id.org/mpc" in t]
    fails += [str(x) for t in module for x in t if isinstance(x, URIRef) and "w3id.org/mpc" in str(x)]
    for word in ("SAP", "RightAngle", "Salesforce", "Dealer Master", "10-K", "Polaris"):
        fails += [f"{word} in {s}" for s, o in module.subject_objects() if isinstance(o, Literal)
                  and re.search(rf"(?<![A-Za-z]){re.escape(word)}(?![A-Za-z])", str(o))
                  and not (s, RDF.type, DCTERMS.BibliographicResource) in module]
    return fails + d.company_neutral(module, register=V5_REGISTER)


def test_p1_no_old_namespace_or_company_term(module, outputs):
    assert p1(module, [outputs["module"], outputs["shapes"], outputs["manifest"]]) == []


def test_p1_fails_on_copies_with_a_company_name_or_a_system(module, outputs):
    bad = copy(module)
    bad.add((b32.ONTOLOGY, DCTERMS.title, Literal("MPC Party Module", lang="en")))
    assert any("'MPC'" in f for f in p1(bad, []))
    bad = copy(module)
    bad.add((new("party-role/sold-to"), SKOS.scopeNote, Literal("Mastered in SAP MDG.", lang="en")))
    assert any(f.startswith("SAP in") for f in p1(bad, []))
    assert p1(module, [outputs["manifest"].replace(str(b32.ONTOLOGY), str(OLD_NS).rstrip("/"))])


# P-2: the map ---------------------------------------------------------------------------------------------------------

def p2(map_rows: list[dict], baseline: rdflib.Graph) -> list[str]:
    fails = []
    want = {str(t) for t in d.module_terms(baseline, OLD_NS)} | {str(s) for s in d.source_records(baseline)}
    got = [r["baseline_iri"] for r in map_rows]
    if sorted(got) != sorted(want):
        fails.append(f"the map's rows are not the baseline's {len(want)} terms and source records, one each")
    research = {r["baseline_iri"]: r for r in read("research-dispositions.csv")}
    decided = {r["term"]: r for r in read("decisions.csv")}
    for r in map_rows:
        res = research[r["baseline_iri"]]
        dec = decided.get(r["baseline_iri"][len(str(OLD_NS)):]) if r["baseline_iri"].startswith(str(OLD_NS)) else None
        if dec is not None:
            if r["status"] != dec["status"]:
                fails.append(f"{r['baseline_iri']}: status {r['status']}, not the decided {dec['status']}")
        elif res["status"] == "held":
            if r["status"] != "excluded" or not r["note"].startswith("held: "):
                fails.append(f"{r['baseline_iri']}: held by the research, but not excluded with a held note")
        elif r["status"] != res["status"]:
            fails.append(f"{r['baseline_iri']}: status {r['status']}, not the research's {res['status']}")
        if bool(r["new_iri"]) != (r["status"] != "excluded"):
            fails.append(f"{r['baseline_iri']}: new IRI and status disagree")
        if not r["note"].strip():
            fails.append(f"{r['baseline_iri']}: no note")
    return fails


def test_p2_the_map_has_one_row_per_item_with_its_decided_status(map_rows, baseline):
    assert p2(map_rows, baseline) == []
    terms, sources, placements, other = d.split_module_rows(map_rows, OLD_NS)
    assert len(terms) == len(d.module_terms(baseline, OLD_NS)) == 658
    assert len(sources) == len(d.source_records(baseline)) == 21 and {r["status"] for r in sources} == {"excluded"}
    assert placements == [] and other == []
    vendor = next(r for r in map_rows if r["baseline_iri"] == str(old("party-role/vendor")))
    assert vendor["status"] == "excluded" and str(new("party-role/supplier")) in vendor["note"]
    governed = next(r for r in map_rows if r["baseline_iri"] == str(old("governedBy")))
    assert governed["status"] == "excluded" and "worksUnderAgreement" in governed["note"]


# Every departure from the research's status, as the README lists them. A new decision that departs from the research
# (such as one keeping a held item) fails here until it is listed, and so in the README, too.
DEPARTURES = {
    ("retained", "modified"): {"Brand", "CustomerAccount", "Site", "SiteBrandAssignment", "agreement-type/fuel-supply", "atSite", "classValue",
                               "coversBrand", "customer-class", "customer-class/commercial-industrial-end-user",
                               "party-role/supplier", "Party", "Person", "Organization"},
    ("modified", "retained"): {"accountFacet", "creditTerms", "stageProcess"},
    ("retained", "excluded"): {"correspondsTo", "governedBy"},
    ("relabeled", "modified"): {"operating-model/coco", "operating-model/codo", "operating-model/dodo"},
    ("modified", "excluded"): {"system-stage", "system-stage/execute", "system-stage/master", "system-stage/prospect",
                               "system-stage/record", "system-stage/settle"},
    ("held", "excluded"): None,  # every held item, with a "held: " note (P-2)
}


def departures(map_rows: list[dict]) -> dict:
    research = {r["baseline_iri"]: r["status"] for r in read("research-dispositions.csv")}
    out: dict = {}
    for r in map_rows:
        pair = (research[r["baseline_iri"]], r["status"])
        if pair[0] != pair[1] and pair[0] != "held":
            out.setdefault(pair, set()).add(r["baseline_iri"][len(str(OLD_NS)):])
        elif pair[0] == "held" and pair[1] != "excluded":
            out.setdefault(pair, set()).add(r["baseline_iri"][len(str(OLD_NS)):])
    return out


def test_p2_the_departures_from_the_research_are_the_listed_ones(map_rows):
    assert departures(map_rows) == {k: v for k, v in DEPARTURES.items() if v is not None}


def test_p2_a_decision_keeping_a_held_item_is_a_new_departure(map_rows):
    bad = [dict(r) for r in map_rows]
    held = next(r for r in bad if r["baseline_iri"] == str(old("site-type/airport-location")))
    held.update(status="retained", new_iri=str(new("site-type/airport-location")))
    assert departures(bad)[("held", "retained")] == {"site-type/airport-location"}


def test_p2_fails_on_a_map_without_a_row_or_with_a_held_item_kept(map_rows, baseline):
    assert p2(map_rows[1:], baseline)
    bad = [dict(r) for r in map_rows]
    held = next(r for r in bad if r["baseline_iri"] == str(old("product/asphalt")))
    held.update(status="retained", new_iri=str(new("product/asphalt")))
    assert any("held by the research" in f for f in p2(bad, baseline))


# P-3: classes and properties keep their domains and ranges --------------------------------------------------------

def p3(module: rdflib.Graph, baseline: rdflib.Graph, map_rows: list[dict]) -> list[str]:
    fails = []
    kept = {r["baseline_iri"] for r in map_rows if r["status"] != "excluded"}
    for s in sorted(set(baseline.subjects(RDF.type, OWL.Class)) | set(baseline.subjects(RDF.type, OWL.ObjectProperty))
                    | set(baseline.subjects(RDF.type, OWL.DatatypeProperty)), key=str):
        target = new("worksUnderAgreement") if s == old("governedBy") else d._same_predicate(s)
        if str(s) not in kept and s != old("governedBy"):
            if (target, None, None) in module:
                fails.append(f"{s} is excluded but still declared")
            continue
        for p in (RDFS.domain, RDFS.range, RDFS.subClassOf, OWL.disjointWith, RDF.type):
            want = {d._same_predicate(o) for o in baseline.objects(s, p)}
            if set(module.objects(target, p)) != want:
                fails.append(f"{d.local_id(str(target))}: its {d.local_id(str(p))} changed")
    return fails


def test_p3_classes_and_properties_keep_their_axioms(module, baseline, map_rows):
    assert p3(module, baseline, map_rows) == []
    assert (new("governedBy"), None, None) not in module
    assert module.value(new("worksUnderAgreement"), SKOS.definition).startswith("An agreement the role works under")


def test_party_mapping_dispositions_are_kept_out_of_the_graph(module):
    path = PARTY_DIR / "mappings.sssom.tsv"
    with path.open(encoding="utf-8") as stream:
        rows = list(csv.DictReader((line for line in stream if not line.startswith("#")), delimiter="\t"))
    assert len(rows) == 19
    reviewed_changes = {
        "dsbp:product/no-2-fuel-oil": ("skos:closeMatch", "skos:broadMatch"),
        "dsbp:product/toluene": ("skos:broadMatch", "skos:relatedMatch"),
        "dsbp:product/xylene": ("skos:broadMatch", "skos:relatedMatch"),
    }
    accepted = {row["subject_id"]: row["predicate_id"] for row in rows if not row["predicate_modifier"]}
    rejected = {row["subject_id"]: row["predicate_id"] for row in rows if row["predicate_modifier"] == "Not"}
    assert rejected == {
        "dsbp:product/butane": "skos:broadMatch",
        "dsbp:product/propane": "skos:broadMatch",
        **{subject: before for subject, (before, _) in reviewed_changes.items()},
    }
    for subject, (_, after) in reviewed_changes.items():
        assert accepted[subject] == after
    assert accepted["dsbp:CustomerAccount"] == "skos:relatedMatch"
    assert accepted["dsbp:product/gasoline"] == "skos:closeMatch"
    assert accepted["dsbp:product/blend-grade-gasoline"] == "skos:broadMatch"

    references = {
        "foaf": "http://xmlns.com/foaf/0.1/",
        "org": "http://www.w3.org/ns/org#",
        "oeo": "https://openenergyplatform.org/ontology/oeo/",
    }
    navigation = set()
    for row in rows:
        subject = new(row["subject_id"].split(":", 1)[1])
        prefix, term = row["object_id"].split(":", 1)
        if prefix == "fibo-caa":
            # DSBP-DEC-0333 approves metadata without graph navigation.
            assert row["subject_id"] == "dsbp:CustomerAccount" and term == "CustomerAccount"
            assert (subject, RDFS.seeAlso, URIRef(
                "https://spec.edmcouncil.org/fibo/ontology/FBC/ProductsAndServices/ClientsAndAccounts/" + term
            )) not in module
            continue
        navigation.add((subject, RDFS.seeAlso, URIRef(references[prefix] + term)))
    assert len(navigation) == 15
    assert navigation == {triple for triple in module.triples((None, RDFS.seeAlso, None))
                          if str(triple[2]).startswith(tuple(references.values()))}
    for predicate in (SKOS.closeMatch, SKOS.exactMatch, SKOS.broadMatch, SKOS.narrowMatch, SKOS.relatedMatch):
        assert (None, predicate, None) not in module


def test_p3_fails_on_a_copy_with_a_changed_range(module, baseline, map_rows):
    bad = copy(module)
    bad.set((new("plays"), RDFS.range, new("Party")))
    assert p3(bad, baseline, map_rows) == ["plays: its range changed"]


# P-4: the 19 lifecycle links --------------------------------------------------------------------------------------

def p4(module: rdflib.Graph, baseline: rdflib.Graph, process_rows: list[dict], core: rdflib.Graph) -> list[str]:
    to_new = d.old_to_new(process_rows)
    want = {(d._same_predicate(s), URIRef(to_new[str(o)])) for s, o in baseline.subject_objects(old("stageProcess"))}
    got = set(module.subject_objects(new("stageProcess")))
    fails = [] if want == got else [f"links differ: {sorted(want ^ got)}"]
    procs = d.processes(core)
    fails += [f"{o} is not a process of the working core" for _, o in got if o not in procs]
    return fails


def test_p4_the_19_links_point_at_the_cores_new_processes(module, baseline, process_rows, core):
    assert p4(module, baseline, process_rows, core) == []
    got = {}
    for s, o in module.subject_objects(new("stageProcess")):
        got.setdefault(str(s).rsplit("/", 1)[1], set()).add(d.local_id(str(o)))
    assert got == STAGES and sum(map(len, STAGES.values())) == 19
    assert not list(module.subject_objects(new("correspondsTo")))  # the system stages are held


def test_p4_fails_on_a_copy_with_a_link_dropped(module, baseline, process_rows, core):
    bad = copy(module)
    bad.remove((new("lifecycle-stage/risk-management"), new("stageProcess"), None))
    assert p4(bad, baseline, process_rows, core)


# P-5: each new or changed definition and relabel has a public source and a quotation --------------------------------

def sources_by_url() -> dict[str, dict]:
    return {row["url"]: row for row in b32.sources().values()}


def changed_terms(module: rdflib.Graph, baseline: rdflib.Graph) -> list[URIRef]:
    """Every module term whose definition or preferred or plain label differs from the baseline's, or that is new."""
    out = []
    for s in sorted(set(module.subjects(SKOS.definition, None)), key=str):
        if not str(s).startswith(str(d.DSBP)) or s == b32.ONTOLOGY:
            continue
        o = URIRef(str(s).replace(str(d.DSBP), str(OLD_NS), 1))
        for p in (SKOS.definition, SKOS.prefLabel, RDFS.label):
            if set(module.objects(s, p)) != set(baseline.objects(o, p)):
                out.append(s)
                break
    return out


def p5(module: rdflib.Graph, baseline: rdflib.Graph, core: rdflib.Graph) -> list[str]:
    fails = []
    quotes = read("quotes.csv")
    by_url = sources_by_url()
    records = module + core
    for s in changed_terms(module, baseline):
        term = str(s)[len(str(d.DSBP)):]
        cited = [x for x in module.objects(s, DCTERMS.source) if not d._public(records, x)]
        if not cited:
            fails.append(f"{term} has a new or changed definition or label without a complete public source")
            continue
        keys = {by_url[str(x)]["key"] for x in cited if str(x) in by_url}
        if not [q for q in quotes if q["source"] in keys and term in q["terms"].split(";")]:
            fails.append(f"{term} has no recorded quotation from a source it cites")
    return fails


def test_p5_each_change_has_a_public_source_and_a_quotation(module, baseline, core):
    assert p5(module, baseline, core) == []


def test_party_resolves_the_act_through_core(module, core, baseline):
    url = URIRef(b32.sources()["pmpa-2801"]["url"])
    assert (None, DCTERMS.source, url) in module
    assert not list(module.predicate_objects(url))
    assert not d._public(core, url)
    missing = copy(core)
    missing.remove((url, None, None))
    with pytest.raises(ValueError, match="owning module must supply"):
        b32.build_module(baseline, b32.term_rows(baseline), missing)


@pytest.mark.parametrize(("term", "phrase"), [
    ("terminal-rack-customer", "truck-delivered end users"),
    ("wholesale-marketing", "bulk end users, such as railroads, airlines, and utilities"),
])
def test_resale_class_scope_cites_the_operator_filing_from_core(module, core, term, phrase):
    concept = new(f"customer-class/{term}")
    filing = URIRef("https://www.sec.gov/Archives/edgar/data/1035002/000162828026011499/vlo-20251231.htm")
    assert (concept, DCTERMS.source, filing) in module
    assert (filing, RDF.type, DCTERMS.BibliographicResource) in core
    assert not list(module.predicate_objects(filing))
    assert any(
        row["terms"] == f"customer-class/{term}" and row["source"] == "vlo-10k"
        and phrase in row["quote"]
        for row in read("quotes.csv")
    )


def test_p5_fails_on_a_copy_without_gasoline_sources(module, baseline, core):
    bad = copy(module)
    bad.remove((new("product/gasoline"), DCTERMS.source, None))
    assert any("product/gasoline" in f for f in p5(bad, baseline, core))


def test_product_families_and_site_brand_assignment_match_their_scope(module):
    gasoline = new("product/gasoline")
    assert (new("product/blend-grade-gasoline"), SKOS.broader, gasoline) in module
    assert "blendstocks" in str(module.value(gasoline, SKOS.definition))
    assert (gasoline, DCTERMS.source,
            URIRef("https://www.eia.gov/dnav/pet/TblDefs/pet_move_wkly_tbldef2.asp")) in module
    distillates = new("product/distillates")
    assert (new("product/jet-fuel"), SKOS.broader, distillates) in module
    assert "jet kerosene" in str(module.value(distillates, SKOS.definition))
    assignment = new("SiteBrandAssignment")
    assert "converts" not in str(module.value(assignment, SKOS.definition))
    assert str(module.value(assignment, SKOS.scopeNote)).startswith(
        "In this model the assignment records the dates of authorized brand use."
    )


def test_the_quotations_name_real_sources_and_how_they_were_read(module):
    by_key = {r["key"]: r for r in sources_by_url().values()}
    quotes = read("quotes.csv")
    assert len({q["id"] for q in quotes}) == len(quotes)
    for q in quotes:
        assert q["source"] in by_key, q
        assert q["quote"].strip() and q["section"].strip() and by_key[q["source"]]["access_date"] in q["how_read"], q
        assert "..." not in q["quote"] and "…" not in q["quote"], q  # a joined or cut quote is not a quote
        for term in q["terms"].split(";"):
            assert (new(term), None, None) in module, term
            assert URIRef(by_key[q["source"]]["url"]) in set(module.objects(new(term), DCTERMS.source)), (term, q["id"])


# P-6: customer classes and products rest on tier 1 or three companies ---------------------------------------------

def p6(module: rdflib.Graph) -> list[str]:
    fails = []
    by_url = sources_by_url()
    for scheme in (new("customer-class"), new("product")):
        for c in sorted(set(module.subjects(SKOS.inScheme, scheme)), key=str):
            if (c, SKOS.definition, None) not in module:
                continue
            rows = [by_url.get(str(x)) for x in module.objects(c, DCTERMS.source)]
            tier1 = [r for r in rows if r and r["tier"] == "1"]
            companies = {r["publisher"] for r in rows if r and r["tier"] == "2"}
            if not tier1 and len(companies) < 3:
                fails.append(f"{d.local_id(str(c))} cites no tier-1 source and fewer than 3 companies")
    return fails


def test_p6_customer_classes_and_products_rest_on_tier_1(module):
    assert p6(module) == []
    assert len(set(module.subjects(SKOS.inScheme, new("product")))) == 14
    assert len(set(module.subjects(SKOS.inScheme, new("customer-class")))) == 10


@pytest.mark.parametrize(("identifier", "definition", "scope_example"), [
    ("terminal-rack-customer",
     "A purchaser that buys petroleum products for resale in truckload or smaller quantities and takes title at the terminal.",
     "Terminal racks can also serve buyers purchasing for their own consumption."),
    ("wholesale-marketing",
     "A purchaser that buys petroleum products for resale in an individual transaction exceeding the size of a truckload.",
     "Large-volume purchases can also serve buyers purchasing for their own consumption."),
])
def test_rack_and_bulk_customer_classes_apply_to_resale_purchases(module, identifier, definition, scope_example):
    concept = new(f"customer-class/{identifier}")
    assert set(module.objects(concept, SKOS.definition)) == {Literal(definition, lang="en")}
    assert set(module.objects(concept, SKOS.broader)) == {new("customer-class/sales-for-resale")}
    scope = str(module.value(concept, SKOS.scopeNote, any=False))
    assert scope_example in scope
    assert scope.endswith(
        "Use evidence of qualifying resale purchases to support the account classification. "
        "An account classification does not establish the purpose of an individual purchase."
    )
    assert "Classify each purchase" not in scope
    assert "Each lifting records" not in scope
    assert (concept, DCTERMS.source,
            URIRef("https://www.eia.gov/petroleum/marketing/monthly/pdf/glossary.pdf")) in module


def test_p6_fails_on_a_copy_without_its_source(module):
    bad = copy(module)
    bad.remove((new("product/butane"), DCTERMS.source, None))
    assert p6(bad) == ["butane cites no tier-1 source and fewer than 3 companies"]


# The company group behind each cardlock source, by the web site it is published on: Quick Fuel's page says "Quick
# Fuel, a World Fuel brand", and World Fuel's own site is the same group; PetroCard and C-NRG Fleet name no parent.
# Counting groups by site, not publisher strings or source keys, keeps two pages of one group from counting twice.
CARDLOCK_GROUPS = {"www.petrocard.com": "PetroCard", "www.quickfuel.com": "World Fuel", "www.worldfuel.com": "World Fuel",
                   "www.flyersenergy.com": "World Fuel", "cnrgfleet.com": "C-NRG Fleet"}


def cardlock_groups(module: rdflib.Graph) -> set[str]:
    hosts = [str(x).split("/")[2] for x in module.objects(new("site-type/cardlock"), DCTERMS.source)]
    return {CARDLOCK_GROUPS.get(h, f"unknown: {h}") for h in hosts}


def test_the_cardlock_rests_on_three_independent_companies(module):
    assert cardlock_groups(module) == {"PetroCard", "World Fuel", "C-NRG Fleet"}
    quotes = [q["quote"].lower() for q in read("quotes.csv") if "site-type/cardlock" in q["terms"].split(";")]
    by_source = {}
    for q in read("quotes.csv"):
        if "site-type/cardlock" in q["terms"].split(";"):
            by_source.setdefault(q["source"], "")
            by_source[q["source"]] += " " + q["quote"].lower()
    # each company's passages carry both parts of the definition: unattended (or unstaffed) and used with a card
    keys = {r["url"]: r["key"] for r in read("sources.csv")}
    cited = {keys[str(x)] for x in module.objects(new("site-type/cardlock"), DCTERMS.source)}
    assert set(by_source) == cited  # every cited source has passages for the cardlock
    for key, text in by_source.items():
        assert re.search(r"unattended|unstaffed", text) and "card" in text.replace("cardlock", ""), key
    assert quotes


def test_the_cardlock_fails_on_a_second_page_of_one_group(module):
    bad = copy(module)
    bad.remove((new("site-type/cardlock"), DCTERMS.source, URIRef("https://cnrgfleet.com/cardlock-fueling")))
    bad.add((new("site-type/cardlock"), DCTERMS.source, URIRef("https://www.worldfuel.com/gasoline-diesel/cardlock-fleet-fuel-cards/")))
    assert cardlock_groups(bad) == {"PetroCard", "World Fuel"}  # World Fuel's own page is Quick Fuel's group
    bad.add((new("site-type/cardlock"), DCTERMS.source, URIRef("https://example.org/cardlock")))
    assert "unknown: example.org" in cardlock_groups(bad)


def test_the_brand_classes_quote_a_brand(module):
    """A class whose label names a brand (branded or unbranded) cites a passage that names a brand or a franchise."""
    for c in module.subjects(SKOS.inScheme, new("customer-class")):
        label = str(module.value(c, SKOS.prefLabel))
        if "brand" in label.lower():
            term = str(c)[len(str(d.DSBP)):]
            text = " ".join(q["quote"].lower() for q in read("quotes.csv") if term in q["terms"].split(";"))
            assert re.search(r"brand|franchis", text), term


def test_the_shipper_and_consignor_are_told_apart(module):
    shipper = str(module.value(new("party-role/throughput-holder"), SKOS.scopeNote))
    consignor = str(module.value(new("party-role/consignor"), SKOS.scopeNote))
    assert "position-holder role" in shipper
    assert "the shipper is the party responsible for moving product" in shipper
    assert "the consignor the party that sends a consignment with a carrier" in shipper
    assert "the consignor is the party that sends a consignment with a carrier" in consignor
    assert "the shipper the party responsible for moving product" in consignor and "synonym" in consignor


# P-7: role labels ----------------------------------------------------------------------------------------------------

def p7(module: rdflib.Graph) -> list[str]:
    got = {str(c).rsplit("/", 1)[1]: str(module.value(c, SKOS.prefLabel))
           for c in module.subjects(SKOS.inScheme, new("party-role"))}
    fails = [] if got == ROLE_LABELS else [f"role labels differ: {sorted(set(got.items()) ^ set(ROLE_LABELS.items()))}"]
    fails += [f"{k}: {v!r} is a system's partner function" for k, v in got.items() if re.search(r"-To\b", v)]
    return fails


def test_p7_the_role_labels_are_the_industrys(module):
    assert p7(module) == []
    tops = set(module.objects(new("party-role"), SKOS.hasTopConcept))
    assert tops == {new(f"party-role/{k}") for k in ROLE_LABELS}


def test_p7_fails_on_a_copy_with_a_partner_function_label(module):
    bad = copy(module)
    bad.set((new("party-role/sold-to"), SKOS.prefLabel, Literal("Sold-To", lang="en")))
    assert len(p7(bad)) == 2


# P-8: one name, one meaning ---------------------------------------------------------------------------------------

def declared(g: rdflib.Graph) -> set[URIRef]:
    """Every term the graph says anything about, typed or not, other than a source record."""
    return {s for s in g.subjects() if isinstance(s, URIRef) and str(s).startswith(str(d.DSBP))
            and (s, RDF.type, DCTERMS.BibliographicResource) not in g}


def p8(module: rdflib.Graph, core: rdflib.Graph) -> list[str]:
    lane = d.load(DSBP_ROOT / "ontology" / "lane" / "lane.ttl")
    return [f"{x} is declared by the party module and another" for x in
            sorted(declared(module) & (declared(core) | declared(lane)), key=str)]


def test_p8_no_term_is_declared_twice(module, core):
    assert p8(module, core) == []


def test_p8_fails_on_a_copy_that_declares_the_cores_governed_by(module, core):
    bad = copy(module)
    bad.add((new("governedBy"), RDF.type, OWL.ObjectProperty))
    assert p8(bad, core) == [f"{new('governedBy')} is declared by the party module and another"]
    bad = copy(module)
    bad.add((new("governedBy"), SKOS.definition, Literal("An untyped statement on the core's term.", lang="en")))
    assert p8(bad, core) == [f"{new('governedBy')} is declared by the party module and another"]


# P-9: the shapes -------------------------------------------------------------------------------------------------

def shacl(data: rdflib.Graph, shapes: rdflib.Graph) -> tuple[bool, list[str]]:
    import pyshacl
    ok, report, _ = pyshacl.validate(data, shacl_graph=shapes, inference="none")
    return ok, sorted(str(report.value(r, SH.resultMessage)) for r in report.subjects(RDF.type, SH.ValidationResult))


EX = rdflib.Namespace("https://example.org/party-test/")


def records(module: rdflib.Graph) -> rdflib.Graph:
    """A small, valid set of records: one organization holding a buyer role from a start date."""
    g = rdflib.Graph()
    g.add((EX.org, RDF.type, new("Organization")))
    g.add((EX.org, RDF.type, new("Party")))
    g.add((EX.org, new("legalName"), Literal("Example Co.")))
    g.add((EX.org, new("partyType"), new("party-type/organization")))
    g.add((EX.org, new("plays"), EX.role))
    g.add((EX.role, RDF.type, new("PartyRole")))
    g.add((EX.role, new("roleType"), new("party-role/sold-to")))
    g.add((EX.role, new("validFrom"), Literal("2026-01-01", datatype=rdflib.XSD.date)))
    return g


def test_p9_the_shapes_conform_on_the_module_the_core_and_valid_records(module, core, shapes):
    assert shacl(module + core, shapes) == (True, [])
    assert shacl(module + core + records(module), shapes) == (True, [])


def test_migrated_party_examples_conform_and_answer_q24a(module, core, shapes):
    examples = rdflib.Graph().parse(DSBP_ROOT / "ontology" / "party" / "examples.ttl")
    parties = list(examples.subjects(RDF.type, new("Organization")))
    assert len(parties) == 5
    for party in parties:
        roles = set(examples.objects(party, new("plays")))
        assert len(roles) >= 2
        for role in roles:
            assert set(examples.subjects(new("plays"), role)) == {party}
    assert p1(examples, [(PARTY_DIR / "examples.ttl").read_text(encoding="utf-8")]) == []
    assert d.fixture_defects(examples, module + core, "https://example.org/dsbp/party/") == []
    assert shacl(module + core + examples, shapes) == (True, [])

    regression = DSBP_ROOT / "regression"
    query_name = "q24a-one-party-many-roles"
    query = (regression / "queries" / f"{query_name}.rq").read_text(encoding="utf-8")
    assert d.competency_questions(module + examples, regression / "queries", regression / "answers", [query_name]) == []
    assert not list(module.query(query))
    bad = copy(module)
    bad.remove((new("roleType"), RDFS.domain, new("PartyRole")))
    assert not list((bad + examples).query(query))
    exchange_role = URIRef("https://example.org/dsbp/party/trader-co-exchange")
    examples.remove((exchange_role, new("worksUnderAgreement"), None))
    assert not list((module + examples).query(query))


def test_order_queries_resolve_only_the_unique_recorded_party_role(module):
    examples = rdflib.Graph().parse(DSBP_ROOT / "ontology" / "party" / "examples.ttl")
    regression = DSBP_ROOT / "regression"
    query_name = "q26-one-role-per-order"
    graph = module + examples
    assert d.competency_questions(graph, regression / "queries", regression / "answers", [query_name]) == []
    query = (regression / "queries" / f"{query_name}.rq").read_text(encoding="utf-8")

    # Two associations can refer to the same source order. A second buyer defeats resolution.
    synthetic = rdflib.Namespace("https://example.org/dsbp/party/")
    second = synthetic["second-order-association"]
    graph.add((second, RDF.type, new("PartyTransactionAssociation")))
    graph.add((second, new("transactionKind"), new("transaction-kind/order")))
    graph.add((second, new("transactionReference"), Literal("ORDER-1")))
    graph.add((synthetic["rack-co-sold-to"], new("participatesIn"), second))
    assert {(str(row.orderReference), row.roleType) for row in graph.query(query)} == {
        ("ORDER-1", new("party-role/bill-to")),
        ("ORDER-1", new("party-role/payer")),
    }

    # A role node used by two parties also gives an ambiguous result.
    graph.add((synthetic["rack-co"], new("plays"), synthetic["jobber-co-payer"]))
    assert {row.roleType for row in graph.query(query)} == {new("party-role/bill-to")}


def test_p9_the_shapes_reject_three_broken_copies(module, core, shapes):
    bad = records(module)
    bad.remove((EX.role, new("validFrom"), None))
    ok, messages = shacl(module + core + bad, shapes)
    assert not ok and any("start date" in m for m in messages)
    bad = copy(module)
    bad.add((new("lifecycle-stage/risk-management"), new("stageProcess"), URIRef(f"{d.NEW_PROC}DSBP-P-000597")))
    ok, messages = shacl(bad + core, shapes)
    assert not ok and any("lifecycle-stage/risk-management" in m for m in messages)
    bad = records(module)
    bad.add((EX.acct, RDF.type, new("CustomerAccount")))
    bad.add((EX.org, new("transactsThrough"), EX.acct))
    bad.add((EX.acct, new("classifiedAs"), EX.cls))
    bad.add((EX.cls, RDF.type, new("CustomerClass")))
    bad.add((EX.cls, new("classValue"), new("customer-class/sales-for-resale")))
    bad.add((EX.cls, new("validFrom"), Literal("2026-01-01", datatype=rdflib.XSD.date)))
    ok, messages = shacl(module + core + bad, shapes)
    assert not ok and any("sales-type groupings" in m for m in messages)


def test_party_and_site_identifier_paths(module, core, shapes):
    examples = rdflib.Graph().parse(PARTY_DIR / "examples.ttl")
    graph = module + core + examples
    example = rdflib.Namespace("https://example.org/dsbp/party/")
    assert (example["jobber-co"], new("identifiedBy"), example["jobber-co-tax"]) in graph
    assert (example["jobber-co-tax"], new("issuer"), None) in graph

    graph.add((example["station-1"], new("siteIdentifiedBy"), EX.site_identifier))
    graph.add((EX.site_identifier, RDF.type, new("ExternalIdentifier")))
    graph.add((EX.site_identifier, new("identifierType"), new("identifier-type/industry-code")))
    assert (EX.site_identifier, new("issuer"), None) not in graph
    conforms, messages = shacl(graph, shapes)
    assert conforms, messages

    graph.remove((EX.site_identifier, RDF.type, new("ExternalIdentifier")))
    conforms, messages = shacl(graph, shapes)
    assert not conforms and any("ExternalIdentifier" in message for message in messages)

    graph.add((EX.site_identifier, RDF.type, new("ExternalIdentifier")))
    graph.set((EX.site_identifier, new("identifierType"), EX.unlisted_identifier_type))
    conforms, messages = shacl(graph, shapes)
    assert not conforms and any("identifier-type/industry-code" in message for message in messages)


def test_governed_code_lists_use_the_exact_published_members(module, shapes):
    checked = set()
    for property_shape in shapes.subjects(SH.path, SKOS.inScheme):
        scheme = shapes.value(property_shape, SH.hasValue, any=False)
        if scheme is None:
            continue
        members = {term for term in module.subjects(SKOS.inScheme, scheme)
                   if (term, RDF.type, SKOS.Concept) in module}
        owners = set(shapes.subjects(SH.property, property_shape))
        assert members and owners, scheme
        for owner in owners:
            head = shapes.value(owner, SH["in"], any=False)
            assert head is not None, owner
            actual = list(shapes.items(head))
            expected = members
            if scheme == new("customer-class"):
                expected = members - {new("customer-class/sales-for-resale"), new("customer-class/sales-to-end-users")}
            assert len(actual) == len(expected) and set(actual) == expected, owner
        checked.add(scheme)
    assert checked == {new(term) for term in (
        "address-usage", "agreement-type", "contact-type", "customer-class", "identifier-type", "lifecycle-stage",
        "operating-model", "party-role", "party-type", "product", "relationship-type", "site-type", "transaction-kind",
    )}


@pytest.mark.parametrize(("predicate", "value", "shape"), [
    (new("roleType"), EX.fakeRole, b32.SHAPES_NS.InPartyRole),
    (new("scopedToProduct"), EX.fakeProduct, b32.SHAPES_NS.Product),
    (new("classValue"), new("customer-class/sales-to-end-users"), b32.SHAPES_NS.InCustomerClass),
])
def test_untyped_subjects_still_validate_assigned_code_values(module, core, shapes, predicate, value, shape):
    import pyshacl

    graph = module + core
    graph.add((EX.untyped, predicate, value))
    conforms, report, text = pyshacl.validate(graph, shacl_graph=shapes, inference="none")
    assert not conforms
    assert any((result, SH.sourceShape, shape) in report
               and (result, SH.sourceConstraintComponent, SH.InConstraintComponent) in report
               for result in report.subjects(SH.focusNode, value)), text


def test_p9_every_shape_uses_a_core_shacl_target(shapes):
    """The shared check runs core SHACL only, so a SPARQL target (advanced SHACL) would never fire."""
    assert not list(shapes.subjects(RDF.type, SH.SPARQLTarget))
    assert len(list(shapes.subject_objects(SH.targetNode))) == 6


def test_p9_the_shapes_name_only_kept_terms(shapes, module, core):
    terms = {x for t in module + core for x in t if isinstance(x, URIRef)}
    used = {x for t in shapes for x in t if isinstance(x, URIRef) and str(x).startswith(str(d.DSBP))
            and not str(x).startswith(str(b32.SHAPES_NS))}
    assert used - terms == set()
    assert not [t for t in shapes for x in t if "w3id.org/mpc" in str(x)]


# P-10: the questions ---------------------------------------------------------------------------------------------

def baseline_answer(baseline: rdflib.Graph, name: str, map_rows: list[dict], process_rows: list[dict]) -> list:
    """The baseline query on 1.2's party release and core 2.4.0, each IRI moved through the maps."""
    moves = {r["baseline_iri"]: r["new_iri"] for r in map_rows + process_rows if r.get("new_iri")}
    result = (baseline + d.load(d.BASELINE_CORE)).query((OLD_QUERIES / f"{name}.rq").read_text(encoding="utf-8"))
    return sorted(tuple(moves.get(str(v), str(v)) for v in row) for row in result)


def candidate_answer(module: rdflib.Graph, core: rdflib.Graph, outputs: dict, name: str) -> list:
    return sorted(tuple(str(v) for v in row) for row in (module + core).query(outputs[f"query:{name}"]))


def decided(term: str, field: str) -> str:
    return next(r[field] for r in read("decisions.csv") if r["term"] == term)


def expected(name: str, base: list, module: rdflib.Graph) -> list:
    """The baseline's answer with each difference this batch makes, by name."""
    if name == "q19-party-vs-account":
        return [(base[0][0], decided("CustomerAccount", "definition"))]
    if name == "q20-roles-one-party":
        return sorted((str(new(f"party-role/{k}")), v) for k, v in ROLE_LABELS.items())
    if name == "q23-where-credit-sits":
        return [(base[0][0],)]  # the credit roll-up is held, so the query reads the account only
    if name == "q25-measure-binding":
        return [(base[0][0].replace("the sold-to for sales volume", "the buyer for sales volume"),)]
    # Otherwise only 1.2's citations of its own files are reworded (CITATIONS in the build).
    return sorted(tuple(b32.CITATIONS.get(v, v) for v in row) for row in base)


@pytest.mark.parametrize("name", b32.QUERIES)
def test_p10_the_answers_are_the_baselines_with_the_named_differences(module, core, baseline, outputs, map_rows,
                                                                       process_rows, name):
    base = baseline_answer(baseline, name, map_rows, process_rows)
    assert base
    want = expected(name, base, module)
    assert candidate_answer(module, core, outputs, name) == want
    assert [tuple(r) for r in csv.reader(outputs[f"answer:{name}"].splitlines())][1:] == want


def test_p10_the_differences_are_the_ones_the_decisions_make(baseline, map_rows, process_rows):
    q20 = baseline_answer(baseline, "q20-roles-one-party", map_rows, process_rows)
    assert {r[0].rsplit("/", 1)[1] for r in q20} - set(ROLE_LABELS) == {"sub-jobber", "vendor"}
    assert set(ROLE_LABELS) - {r[0].rsplit("/", 1)[1] for r in q20} == {
        t["term"].rsplit("/", 1)[1] for t in read("new-terms.csv") if t["term"].startswith("party-role/")}
    q25 = baseline_answer(baseline, "q25-measure-binding", map_rows, process_rows)[0][0]
    assert decided("CustomerAccount", "scope_note") == q25.replace("the sold-to for", "the buyer for")


@pytest.mark.parametrize("name", b32.NEGATIVE)
def test_p10_the_must_be_empty_questions_return_nothing(module, core, outputs, name):
    assert list((module + core).query(outputs[f"negative:{name}"])) == []


def test_p10_the_must_be_empty_questions_fail_on_broken_copies(module, core, outputs):
    bad = copy(module)
    bad.add((new("party-role/ship-to"), SKOS.inScheme, new("party-role")))
    bad.add((new("party-role/ship-to"), SKOS.prefLabel, Literal("Ship-To", lang="en")))
    assert list((bad + core).query(outputs["negative:q21c-no-ship-to-role"]))
    bad = copy(module)
    bad.add((new("party-role/x"), SKOS.inScheme, new("party-role")))
    bad.add((new("party-role/x"), SKOS.prefLabel, Literal("Ship to", lang="en")))
    assert list((bad + core).query(outputs["negative:q21c-no-ship-to-role"]))
    assert module.value(new("party-role/throughput-holder"), SKOS.prefLabel) == Literal("Shipper", lang="en")
    bad = copy(module)
    bad.add((new("Customer"), RDFS.subClassOf, new("Party")))
    assert list((bad + core).query(outputs["negative:q24b-no-customer-class"]))


def test_p10_v9_passes_and_fails_on_a_copy_without_the_buyer(module, core, fresh):
    queries = fresh / "regression/queries"
    answers = fresh / "regression/answers"
    assert d.competency_questions(module + core, queries, answers, list(b32.QUERIES)) == []
    bad = copy(module)
    bad.remove((new("party-role/sold-to"), None, None))
    assert [f for f in d.competency_questions(bad + core, queries, answers, list(b32.QUERIES)) if "q20" in f]


# P-11: the module checks ------------------------------------------------------------------------------------------

def java_works() -> bool:
    if shutil.which("java") is None:
        return False
    try:
        return subprocess.run(["java", "-version"], capture_output=True, timeout=60).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def module_args() -> list[str]:
    return ["--module", "party", "--candidate", str(PARTY_DIR / "party.ttl"),
            "--map", str(MIGRATION / "core-process-map.csv"), "--term-map", str(MIGRATION / "party-term-map.csv"),
            "--approved", str(MIGRATION / "party-approved.txt"), "--shapes", str(PARTY_DIR / "party-shapes.ttl"),
            "--queries", str(DSBP_ROOT / "regression" / "queries"),
            "--answers", str(DSBP_ROOT / "regression" / "answers"),
            "--query-fixture", str(PARTY_DIR / "examples.ttl")]


def test_p11_the_module_passes_checks_v1_to_v9(capsys):
    skip = [] if java_works() and importlib.util.find_spec("owlready2") else ["--skip", "V8"]
    assert d.main(module_args() + skip) == 0
    out = capsys.readouterr().out
    for cid in ("V1", "V2", "V3", "V4", "V5", "V6", "V7", "V9"):
        assert f"{cid}: pass" in out


def test_party_module_cli_rejects_a_fixture_that_changes_the_reference(tmp_path, capsys):
    examples = rdflib.Graph().parse(PARTY_DIR / "examples.ttl")
    examples.add((URIRef("https://example.org/dsbp/party/extraRole"), SKOS.broader, new("party-role/carrier")))
    invalid = tmp_path / "invalid.ttl"
    examples.serialize(invalid, format="turtle")
    args = module_args()
    args[args.index("--query-fixture") + 1] = str(invalid)
    assert d.main(args + ["--skip", "V1", "V2", "V3", "V6", "V7", "V8"]) == 1
    output = capsys.readouterr().out
    assert "V4: FAIL" in output and "Fixture changes a governed concept scheme" in output


def taxonomy_failures(paths: list[Path]) -> list[str]:
    out = subprocess.run([sys.executable, str(TAXONOMY), f"--code-property={DCTERMS.identifier}", *map(str, paths)],
                         capture_output=True, text=True)
    return [line for line in out.stdout.splitlines() if line.startswith("FAIL ")]


def kept_taxonomy_failure(line: str) -> bool:
    """The two failures the module keeps from 1.2 by design. validFrom and validTo date roles, relationships,
    accounts and class assignments alike, so one rdfs:domain would be wrong. A PIDX family is a one-letter code typed
    xsd:string, not text in a language, so it takes no language tag."""
    if re.fullmatch(r"FAIL domain-range: dsbp:valid(From|To) has 0 rdfs:domain values; it needs exactly one", line):
        return True
    return bool(re.fullmatch(r'FAIL untagged: <[^>]+/product/[^>]+> dsbp:pidxProductFamily "[A-Z]" has no language tag',
                             line))


def test_p11_the_module_adds_only_the_kept_taxonomy_failures():
    core_only = taxonomy_failures([d.WORKING_CORE])
    assert len(core_only) == CORE_TAXONOMY_FAILS
    added = sorted(set(taxonomy_failures([d.WORKING_CORE, PARTY_DIR / "party.ttl"])) - set(core_only))
    assert [line for line in added if not kept_taxonomy_failure(line)] == []
    assert len([line for line in added if "domain-range" in line]) == 2
    old = set(taxonomy_failures([d.WORKING_CORE, b32.BASELINE])) - set(core_only)
    assert len(old) > len(added)  # 1.2's module adds more: its company and system terms fail too


def test_p11_the_kept_failures_rule_rejects_others():
    assert not kept_taxonomy_failure("FAIL untagged: <https://w3id.org/ds-bp/ontology/Party> skos:definition \"x\" has no language tag")
    assert not kept_taxonomy_failure("FAIL domain-range: dsbp:plays has 0 rdfs:domain values; it needs exactly one")


def test_the_approved_list_holds_only_items_with_a_reason(outputs, map_rows, module, baseline):
    """Each item V3 sees change is excluded, new, decided, cited anew, re-pointed or rewritten, or the header."""
    approved = set(outputs["approved"].split())
    excluded = {r["baseline_iri"] for r in map_rows if r["status"] == "excluded"}
    moved_excluded = {d.moved_iri(x) for x in excluded}
    news = {str(new(t["term"])) for t in read("new-terms.csv")}
    decided_terms = {str(new(r["term"])) for r in read("decisions.csv")}
    cited = {str(s) for s, o in module.subject_objects(DCTERMS.source)} | {str(o) for o in module.objects(None, DCTERMS.source)}
    linked = {str(new(f"lifecycle-stage/{s}")) for s in STAGES} | {str(new("lifecycle-stage"))}
    gone = {URIRef(x) for x in excluded}
    touched = {str(d._same_predicate(s)) for s, p, o in baseline if p in gone or o in gone}
    rewritten = {str(d._same_predicate(s)) for s, o in baseline.subject_objects() if str(o) in b32.CITATIONS}
    reasons = moved_excluded | news | decided_terms | cited | linked | touched | rewritten | {
        str(b32.ONTOLOGY), str(b32.OLD_ONTOLOGY)}
    assert approved - reasons == set()
    assert len(approved) == len(set(approved))


def test_v2_fails_an_excluded_term_carried_over_whole(module, baseline, map_rows, process_rows):
    """`feeds`, excluded, put back with all of 1.2's statements under the new namespace: V3 sees no change, so V2
    fails it (batch B32's quick check, finding 2)."""
    old = URIRef(str(OLD_NS) + "feeds")
    assert next(r for r in map_rows if r["baseline_iri"] == str(old))["status"] == "excluded"
    assert d.module_moved(baseline, map_rows, module, process_rows, OLD_NS) == []
    bad = copy(module)
    for p, o in baseline.predicate_objects(old):
        bad.add((d._same_predicate(old), d._same_predicate(p) if isinstance(p, URIRef) else p,
                 d._same_predicate(o) if isinstance(o, URIRef) else o))
    assert [f for f in d.module_moved(baseline, map_rows, bad, process_rows, OLD_NS) if "feeds" in f] == [
        f"V2: {old} is excluded, but its new IRI {d.DSBP}feeds is in the candidate"]


def test_no_excluded_term_is_on_the_approved_list_under_the_new_namespace(outputs, map_rows):
    """Decision pack 8, Part 8 (under DSBP-DEC-0104): an excluded 1.2 term, such as a flow named after a system, a
    property named after one company or party's `feeds`, is approved by its map row, never listed under the new
    namespace, where it would read as a reference term. V3 still passes on the module without them."""
    approved = set(outputs["approved"].split())
    excluded = {r["baseline_iri"] for r in map_rows if r["status"] == "excluded"}
    assert approved & {d.moved_iri(x) for x in excluded} == set()
    assert str(d.DSBP) + "feeds" not in approved
    assert not [x for x in approved if x.startswith(str(d.DSBP) + "flow/")]


def test_the_manifest_names_the_core_the_questions_and_hashes_its_files(outputs):
    m = json.loads(outputs["manifest"])
    assert m["ontology_iri"] == str(b32.ONTOLOGY) and m["release_candidate"] is True and m["approved_by"] is None
    assert m["requires"]["core"]["path"] == "ds_business_process/ontology/core/core.ttl"
    assert set(m["files"]) == {"party.ttl", "party-shapes.ttl"}
    assert m["decisions"] == [
        b32.DECISION, b32.REVIEW_DECISION, "DSBP-DEC-0162", "DSBP-DEC-0279", "DSBP-DEC-0282", "DSBP-DEC-0287", "DSBP-DEC-0289",
    ]
    assert m["questions"] == b32.QUESTIONS and m["ontology_iri_status"].startswith("provisional")
    assert m["baseline"] == {"module": "party", "version": "2.1.0",
                             "path": "business_architecture/ontology/releases/party/2.1.0/party.ttl"}


# The files map ------------------------------------------------------------------------------------------------------

DRAFT_COLUMNS = ["path", "disposition", "kind", "target_path", "reason", "basis", "company_terms", "env_names",
                 "old_ns_iris", "credential_like"]  # the header of the full files map's draft (wave 1)
QUESTION_FILES = ("q19", "q20", "q20b", "q21a", "q21b", "q21c", "q22", "q23", "q24a", "q24b", "q25", "q26")


def test_the_files_map_holds_every_party_file_of_the_baseline(outputs):
    assert outputs["files"].splitlines()[0].split(",") == DRAFT_COLUMNS
    rows = list(csv.DictReader(outputs["files"].splitlines()))
    for r in rows:
        assert (REPO / r["path"]).is_file(), r["path"]
        assert r["disposition"] in {"migrate-as-is", "migrate-generalized", "superseded", "exclude"}, r
        assert (r["kind"] == "excluded") == (r["disposition"] in {"superseded", "exclude"}), r
        if r["basis"].endswith("(built by batch B32)"):
            assert (REPO / r["target_path"]).is_file(), r["target_path"]
        history = "/previous/" in r["path"] or r["path"].endswith("releases/party/CHANGELOG.md")
        assert ("Exclude, note the predecessor" in r["basis"]) == history, r["path"]
        assert (r["disposition"] == "exclude" or history) == (r["target_path"] == ""), r["path"]
    on_disk = sorted(p.relative_to(REPO).as_posix() for p in (REPO / "business_architecture").rglob("*") if p.is_file()
                     and ("party" in p.relative_to(REPO).as_posix().lower()
                          or p.name.split("-")[0] in QUESTION_FILES and p.suffix == ".rq")
                     and not p.name.startswith("q51-"))  # q51 reads the logical-model module
    assert sorted(r["path"] for r in rows) == on_disk


# The record: every figure computed from the data ----------------------------------------------------------------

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
def counts(module, map_rows, baseline, outputs):
    files = list(csv.DictReader(outputs["files"].splitlines()))
    statuses = [r["status"] for r in map_rows]
    research = [r["status"] for r in read("research-dispositions.csv")]
    return {"rows": len(map_rows), "terms": len(d.module_terms(baseline, OLD_NS)),
            "sources": len(d.source_records(baseline)),
            "retained": statuses.count("retained"), "relabeled": statuses.count("relabeled"),
            "modified": statuses.count("modified"), "excluded": statuses.count("excluded"),
            "held": sum(r["note"].startswith("held: ") for r in map_rows),
            "research_held": research.count("held"), "decisions": len(read("decisions.csv")),
            "new": len(read("new-terms.csv")),
            "new_roles": sum(t["term"].startswith("party-role/") for t in read("new-terms.csv")),
            "new_classes": sum(t["term"].startswith("customer-class/") for t in read("new-terms.csv")),
            "quotes": len(read("quotes.csv")), "sources_cited": len(set(module.objects(None, DCTERMS.source))),
            "files": len(files), "triples": len(module),
            "generalized": sum(r["disposition"] == "migrate-generalized" for r in files),
            "superseded": sum(r["disposition"] == "superseded" for r in files),
            "exclude": sum(r["disposition"] == "exclude" for r in files),
            "built": sum(r["basis"].endswith("(built by batch B32)") for r in files),
            "changed": len(changed_terms(module, baseline)),
            "approved": len(outputs["approved"].split())}


def test_the_readme_states_the_figures(counts):
    text, c = flat(HERE / "README.md"), counts
    assert figures(r"its N terms and N source records", text) == [c["terms"], c["sources"]]
    assert figures(r"the map has N rows: N retained, N relabeled, N modified and N excluded, of which N are held",
                   text) == [c["rows"], c["retained"], c["relabeled"], c["modified"], c["excluded"], c["held"]]
    assert figures(r"`decisions.csv` holds N decisions", text) == [c["decisions"]]
    assert figures(r"N new terms: N party roles, N customer classes and", text) == [
        c["new"], c["new_roles"], c["new_classes"]]
    assert figures(r"N definitions or labels are new or changed", text) == [c["changed"]]
    assert figures(r"`quotes.csv` holds N passages from the N sources", text) == [c["quotes"], c["sources_cited"]]
    assert figures(r"holds the module's N rows: N migrate-generalized, N superseded and N exclude", text) == [
        c["files"], c["generalized"], c["superseded"], c["exclude"]]
    assert figures(r"N of them name what this batch built", text) == [c["built"]]
    assert figures(r"the approved list has N items", text) == [c["approved"]]
    for r in read("decisions.csv"):
        if r["status"] != "excluded" and r["term"].startswith("party-role/") and r["label"]:
            assert r["label"] in text
    assert "The research's statuses this batch changes" in text and "Owed" in text


def test_the_decision_row_holds_the_figures(counts):
    text, c = row(b32.DECISION), counts
    cells = text.split(" | ")
    assert cells[2].endswith(" Proposed (delegated under DSBP-DEC-0040), pending the independent review.") or \
        cells[2].endswith(" Decided (delegated under DSBP-DEC-0040).")
    assert figures(r"`migration/party-term-map.csv` has N rows: N retained, N relabeled, N modified and N excluded",
                   row("DSBP-DEC-0287")) == [c["rows"], c["retained"], c["relabeled"], c["modified"], c["excluded"]]
    assert figures(r"adds N new terms", cells[2]) == [c["new"]]
    assert figures(r"`migration/party-files.csv` holds the module's N rows", cells[2]) == [c["files"]]
    assert "decided by stand-in" in cells[3] and "decision pack 2" in cells[3]
    assert cells[3].endswith("Applying it: delegated under DSBP-DEC-0040.") or \
        ("Applying it: delegated under DSBP-DEC-0040. Independent reviewer (Claude Fable 5.2):" in cells[3]
         and (cells[3].endswith("only the status of this decision changed, here, in B32's README and in BUILD-STATUS.")
              or cells[3].endswith("A quick check of the follow-up commit follows.")
              or re.search(r"A quick check of the follow-up commit follows\. Rebased on B30 .* c558c95 is [0-9a-f]{7}\.$",
                           cells[3])
              or cells[3].endswith("After 09132fc, only the record of this review changed.")))
    if cells[3].endswith("After 09132fc, only the record of this review changed."):
        assert re.search(r"c558c95 is [0-9a-f]{7}\. Stack quick check of bcb0828", cells[3])
        assert ("I agree with DSBP-DEC-0105 and DSBP-DEC-0107 at bcb0828: the rebased commits carry the reviewed changes, V2 "
             "now fails an excluded term that comes back, the system approved list lost only excluded terms, and the "
             "rows and BUILD-STATUS agree apart from one sentence owed in the 0105 row.") in cells[3]
    if "A quick check of the follow-up commit follows." in cells[3]:
        assert "Part 8 check, decided by stand-in under DSBP-DEC-0104 (decision pack 8)" in cells[3]
        assert "6806013 (the reviewed commit) is " in cells[3]
        assert ("Quick check of ca027d3 (2026-12-02) approved it: \"I agree with DSBP-DEC-0107 at ca027d3: the five "
                "cherry-picks carry the reviewed changes, the approved list names no excluded term, and check V3 with "
                "B32's own tests still fails a wrongly removed term.\"") in cells[3]
    assert not re.search(r"\d held", text)


def test_build_status_records_the_batch(counts):
    status = flat(DSBP_ROOT / "BUILD-STATUS.md")
    assert "party started: B32 applied as a candidate (DSBP-DEC-0107, " in status
    assert figures(r"the module keeps N of 1.2's N terms", status) == [
        counts["retained"] + counts["relabeled"] + counts["modified"], counts["terms"]]
    assert "`migration/party-files.csv`" in status


def test_the_source_register_lists_the_modules_sources(module):
    with (DSBP_ROOT / "registers" / "sources.csv").open(newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    by_address = {r["address"]: r for r in rows}
    for src in set(module.objects(None, DCTERMS.source)):
        assert str(src) in by_address, src
    assert int(by_address["https://www.eia.gov/petroleum/marketing/monthly/pdf/glossary.pdf"]["cited_by"]) >= len(
        set(module.subjects(DCTERMS.source, URIRef("https://www.eia.gov/petroleum/marketing/monthly/pdf/glossary.pdf"))))


# The pinned historical builder output (DSBP-DEC-0050). Later batches check the patched files.

@pytest.fixture(scope="module")
def fresh(tmp_path_factory):
    out = tmp_path_factory.mktemp("fresh")
    subprocess.run([sys.executable, str(HERE / "build_candidate.py"), "--out-dir", str(out)], check=True, cwd=HERE)
    return out


HISTORICAL_OUTPUT_HASHES = {
    "answer:q22-loading-authorized-party": "d5a9224beee4a51c0e5f694048b641902e6f82e5536dff3d5ab4b3f5f4d440e4",
    "answer:q23-where-credit-sits": "5ae8940d53278b9208de3c3c4c01c7c2189755d225ecf3fe4d644dad842ef656",
    "answer:q21a-roles-are-dated": "d672e3e0a33f1458a6773e33c13d69df0d1b07a15215ebbd8f4f63b906688195",
    "shapes": "1b2afff0dff388ce5b9be676dfb721c95f60daf9cf8aec4208e15d1e2fecce9c",
    "answer:q20-roles-one-party": "3d75e0cf070a1378a5b91b4e7d64199cea5fba28928d23e50dbcb920b0e461fe",
    "approved": "987162e201c3c6f2a5a2388325738f283c75616165971ecc24c11c0c0d26e68c",
    "manifest": "ab3640a5be9f4be1a1e0142e56f83708e04acd72d8e732f4143a9992247abef1",
    "map": "5f4506fd48fc238ee4a1c1787d63a3ecb55cd793ab34380109f8a5da33416121",
    "module": "edc5aa1ef42be6a6fa6e66694390a7ab876f2274d276fa82d7efae1a7a4f944b",
}


@pytest.mark.parametrize("key", sorted(b32.OUT))
def test_the_written_file_is_what_the_script_writes(fresh, key):
    path = b32.OUT[key]
    rebuilt = (fresh / path.relative_to(DSBP_ROOT)).read_bytes()
    if key in HISTORICAL_OUTPUT_HASHES:
        assert hashlib.sha256(rebuilt).hexdigest() == HISTORICAL_OUTPUT_HASHES[key]
    else:
        assert path.read_bytes() == rebuilt
    assert b"\r" not in path.read_bytes()


def test_the_manifest_hashes_match_the_written_files():
    m = json.loads((PARTY_DIR / "manifest.json").read_text(encoding="utf-8"))
    for name, want in m["files"].items():
        assert hashlib.sha256((PARTY_DIR / name).read_bytes()).hexdigest() == want


def test_check_sh_runs_this_test():
    """check.sh runs the batches' tests from batch_suite.py's list (DSBP-DEC-0103)."""
    text = (REPO / "scripts" / "check.sh").read_text(encoding="utf-8")
    assert "ds_business_process/batches/batch_suite.py tests" in text
    out = subprocess.run([sys.executable, str(HERE.parent / "batch_suite.py"), "tests"], capture_output=True, check=True)
    assert "ds_business_process/batches/B32-party-module/test_b32_party_module.py" in out.stdout.decode().split()
