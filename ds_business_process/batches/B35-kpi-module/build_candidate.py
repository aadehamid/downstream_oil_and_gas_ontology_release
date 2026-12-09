"""Batch B35: the kpi module, built from downstream industry evidence through the ontology skill's
`references/new-module.md` (DSBP-DEC-0110).

1.2's kpi module (release 1.3.0) held 41 measure definitions in 8 kinds, most from one planning team's list. The owner
asked for every downstream measure the evidence supports, each with one nature and one or more roles and a reason for
each (DSBP-DEC-0039; the owner's card of 2026-12-01, "Keep KPI a role"; his messages of 2026-12-02), and for each
measure to sit in its process. So this script does not move 1.2's measures one by one, as batch B29 moved the lanes.
It builds the module from the KPI research's tables (`inputs/`, copied from the research hand-back `wave1/kpi/` on
2026-12-02) and maps 1.2's terms onto it:

* every measure the research marks ready becomes a `dsbp:MeasureDefinition` at a neutral IRI, `dsbp:measure/DSBP-M-
  000123` (stand-in KPI-S-1, as DSBP-DEC-0031 set for processes), with its name, definition, unit, nature, roles (a
  reason for each), direction, construction kind, additivity, components, public formula and sources;
* each measure has one `dsbp:isMeasureOf` link to the process whose work it counts or to the provisional parent chosen
  in the original research. `dsbp:informsProcess` records the other processes that use it. A link awaiting its target
  carries an editorial note and a row in `pending-repoint.csv` (stand-in decision
  pack 4, K-1); no placeholder process is added;
* the nature, role, direction, construction-kind, additivity and component-role code lists come from the measure
  composition design approved on 2026-11-27 (DSBP-DEC-0040) and the category definitions of `wave1/kpi/CATEGORIES.md`,
  each value with its public anchor;
* 1.2's terms each get one row in the map: a measure that keeps its meaning moves to its new neutral IRI, the rest are
  excluded with a reason and, where there is one, the successor's notation.

Corrections the build makes to the research tables, each listed in the README: K-2's re-homed links (decision pack 4),
the nine measures that needed a quote from the current SASB text (decision pack 3, W1), and company names in reasons.

It writes the module, shapes, manifest and change log under `../../ontology/kpi/`, the map, approved list, files rows,
measure IDs and process links under `../../migration/`, the competency-question queries and answers under
`../../regression/`, and `pending-repoint.csv` here. Its test fails when a written file differs by one byte from a
fresh run (DSBP-DEC-0050).
"""
from __future__ import annotations

import csv
import functools
import hashlib
import io
import json
import re
import sys
from pathlib import Path

import rdflib
from rdflib import BNode, Literal, URIRef
from rdflib.namespace import DCTERMS, OWL, RDF, RDFS, SKOS, XSD

HERE = Path(__file__).resolve().parent
DSBP_ROOT = HERE.parents[1]
REPO = HERE.parents[2]
sys.path.insert(0, str(DSBP_ROOT / "validation"))
import dsbp_checks as d  # noqa: E402

DECISION = "DSBP-DEC-0110"
POPULATION_DECISION = "DSBP-DEC-0151"
VOLUME_DECISION = "DSBP-DEC-0199"
VOLUME_BOUNDARY_DECISION = "DSBP-DEC-0203"
PURCHASE_SCOPE_DECISION = "DSBP-DEC-0206"
PURCHASE_EVIDENCE_DECISION = "DSBP-DEC-0207"
FOREIGN_CRUDE_DECISION = "DSBP-DEC-0208"
FUEL_ETHANOL_DECISION = "DSBP-DEC-0212"
FUEL_ETHANOL_SHIPMENT_DECISION = "DSBP-DEC-0214"
DISPATCH_BOUNDARY_DECISION = "DSBP-DEC-0216"
WORKFORCE_LOADING_DECISION = "DSBP-DEC-0200"
MODULE = "kpi"
OLD_NS = d.module_namespace(MODULE)
BASELINE = d.MODULE_BASELINES[MODULE]
DS = d.DSBP
ONTOLOGY = URIRef(f"{DS}modules/{MODULE}")
SHAPES_NS = rdflib.Namespace(f"{ONTOLOGY}/shapes/")
SH = rdflib.Namespace("http://www.w3.org/ns/shacl#")
MEASURE = rdflib.Namespace(f"{DS}measure/")
PROCESS = rdflib.Namespace(d.NEW_PROC)
INPUTS = HERE / "inputs"
ACCESS = "2026-12-02"
MAP_COLUMNS = ["baseline_iri", "new_iri", "status", "note"]
FILE_COLUMNS = ["path", "disposition", "kind", "target_path", "reason", "basis"]
COUNT_COLUMNS = ["company_terms", "env_names", "old_ns_iris", "credential_like"]
QUOTED = {"verified", "corrected"}  # passages checked word for word on the opened page
EARLIER = "not re-checked by the KPI thread"  # quoted from the opened page by an earlier research sweep


def checked_passage(row: dict) -> bool:
    method = row["read_method"]
    return (row["verdict"] in QUOTED and d._is_date(row["access_date"]) and bool(row["passage"].strip())
            and (method in {"tinyfish-markdown", "chrome-fetch", "firecrawl-directQuote", "firecrawl-markdown",
                            "curl-pdftotext", "perplexity-context-markdown", "Publisher dataset metadata API"}
                 or method.startswith(("TinyFish fetch_content, ", "opened PDF, ", "opened XLSX, "))))


def opened_earlier(q: dict) -> bool:
    """A row an earlier research sweep quoted from the page it opened, which the KPI research did not check again."""
    return q["verdict"].startswith(EARLIER) and ("opened" in q["read_method"] or "word for word" in q["read_method"])
QUERIES = ("q13c-measure-natures", "q27b-typical-kpis", "q28-measure-population", "q32b-crack-is-not",
           "q33b-measure-of-process",
           "q33c-waiting-links", "q34b-measure-components")

OUT = {"module": DSBP_ROOT / "ontology" / MODULE / f"{MODULE}.ttl",
       "shapes": DSBP_ROOT / "ontology" / MODULE / f"{MODULE}-shapes.ttl",
       "manifest": DSBP_ROOT / "ontology" / MODULE / "manifest.json",
       "changelog": DSBP_ROOT / "ontology" / MODULE / "CHANGELOG.md",
       "map": DSBP_ROOT / "migration" / f"{MODULE}-term-map.csv",
       "approved": DSBP_ROOT / "migration" / f"{MODULE}-approved.txt",
       "files": DSBP_ROOT / "migration" / f"{MODULE}-files.csv",
       "ids": DSBP_ROOT / "migration" / f"{MODULE}-measure-ids.csv",
       "links": DSBP_ROOT / "migration" / f"{MODULE}-measure-process-links.csv",
       "pending": HERE / "pending-repoint.csv",
       **{f"query:{q}": DSBP_ROOT / "regression" / "queries" / f"{q}.rq" for q in QUERIES},
       **{f"answer:{q}": DSBP_ROOT / "regression" / "answers" / f"{q}.csv" for q in QUERIES}}

TITLE = "Downstream Oil and Gas Business Process Ontology: KPI"
DESCRIPTION = ("Definitions of the measures downstream oil and gas companies, regulators and standards use, never their "
               "values. Each measure has one nature (what kind of number it is) and one or more roles (what it is used "
               "for); being a typical KPI is a role, not a kind. Each measure names what it is built from and the "
               "process whose work it counts. A company designates its own KPIs, targets and owners in its company "
               "layer. Built from public evidence; the kpi module of KPI Store 1.2, which this module's notes call "
               "\"1.2\", was a lead, and the migration map pairs each of its terms with its successor.")
RIGHTS = "Pre-release working copy. On release this module is licensed under CC BY 4.0."

# ---------------------------------------------------------------------------------------------------------------------
# Sources. quotes.csv holds each evidence row a measure or code-list value cites (the research's rows, checked word for
# word, plus the rows this batch opened on 2026-12-02: the B35 rows, kimball and apqc-pcf8), and sources.csv holds one
# record for each source the module cites that the core and party module do not already describe; the module cites a
# source those describe by its address and adds nothing to its record, so that one source has one record.

# Rows this batch opened and adds to a measure's evidence (quotes.csv). Decision pack 3, W1: each measure whose only
# tier 1 evidence was an ISSB proposal needed one quote from the current SASB text (version 2023-12), else held; the
# batch opened the current standards (B35-S1 to S10). Review round 1: the refining margin measures needed rows from three
# companies, and the batch opened three refiners' releases (B35-R1 to R4, B35-U2). The current text asks for a fatality
# rate, not a count, so the fatality count rests on BLS's census instead (WC32).
ADDED_EVIDENCE = {
    "futures-open-interest": ["CFTC-D1", "CFTC-D2"],
    "advanced-biofuels-revenue": ["B35-S1", "B35-S10"],
    "advanced-biofuels-market-share": ["B35-S1", "B35-S10"],
    "work-related-fatalities": ["WC32"],
    "scope1-regulated-share": ["B35-S3"],
    "price-manipulation-legal-losses": ["B35-S4"],
    "scope1-methane-emissions": ["B35-S9"],
    "scope1-methane-share": ["B35-S9"],
    "rail-hazmat-releases": ["B35-S6"],
    "pipeline-regulatory-legal-losses": ["B35-S7"],
    "transport-work-by-mode": ["B35-S8", "B35-S8b"],
    "refining-margin": ["B35-R1a", "B35-R1d", "B35-R2c", "B35-R2d", "B35-R4a", "B35-R4d"],
    "refining-margin-per-barrel": ["B35-R1b", "B35-R1c", "B35-R2a", "B35-R2b", "B35-R4a", "B35-R4b"],
    "crude-unit-utilization": ["B35-U2a", "B35-U2b"],
    "underground-storage-tanks": ["WA36"],
    "employee-count": ["B35-H1"],
    "employees-covered-by-collective-bargaining": ["B35-H2", "B35-H3", "B35-H4"],
    "rack-vapor-emission-rate": ["B35-H5", "B35-H6", "B35-H7", "B35-H8", "B35-H9"],
}
# A role whose evidence falls below the rule leaves the measure (decision pack 2): crude unit utilization's typical-KPI
# role has two companies' headline reports quoted (one opened page failed, one company reports no rate).
# The fatality count's analysis role rested on the proposal's text alone, and proposal text alone never makes a role
# (decision pack 3, W1, rule 3).
ROLE_DROPS = {
    "crude-unit-utilization": {"typical KPI"},
    "work-related-fatalities": {"analysis"},
}
CONTRACT_PARAMETERS = {"minimum-volume-commitment"}
EVIDENCE_HELD = {"third-party-purchase-volume"}
# The construction kind and parts where the research's own definitions say otherwise: a price as revenue over volume is
# one ratio; a sum of different measures is derived, not an aggregate of one input; a volume-weighted average
# multiplies its parts; the complexity index weights each unit's capacity and divides by crude capacity.
CONSTRUCTION_FIXES = {"refiner-acquisition-cost": "ratio", "refiner-product-sales-price": "ratio",
                      "refinery-energy-use": "derived", "refinery-throughput": "derived"}
COMPONENT_FIXES = {
    "refinery-throughput": "addends: crude-unit-gross-input; other feedstock inputs (company scope)",
    "refinery-complexity-index": "addends: downstream-charge-capacity (each unit type weighted by its complexity "
                                 "factor); denominator: crude-unit-operable-capacity",
    "gasoline-sulfur-annual-average": "factor: fuel-sulfur-content; factor: batch volume",
    "gasoline-benzene-annual-average": "factor: fuel-benzene-content; factor: batch volume",
    "tier3-pse-rate": "numerator: Tier 3 event count (safe operating limit excursions, demands on safety systems and "
                      "others); denominator: total-work-hours",
    "water-consumed": "minuend: water-withdrawn; subtrahend: water discharged",
    "hazardous-waste-recycled-share": "numerator: hazardous-waste-recycled; denominator: waste-generated (hazardous "
                                      "waste only)",
    "fuel-gallons-per-store": "numerator: retail fuel gallons sold; denominator: retail-site-count (average over "
                              "the period)",
    "ghg-emissions-intensity": "numerator: scope1-ghg-emissions (Scope 1, with Scope 2 where the company includes "
                               "it); denominator: refinery activity (variant)",
    "crack-spread": "addend: product-spot-price (gasoline, coefficient 2); addend: product-spot-price (distillate, 1); "
                    "subtrahend: crude-oil-spot-price (crude oil, 3)",
}
# Scope notes the module adds: 1.2's not-to-be-confused-with pairs say in a scope note how the two differ.
SCOPE_NOTES = {"work-related-fatalities": "BLS counts fatal work injuries. The ISSB's July 2025 proposal for the SASB "
                                          "standard would ask for the count for employees and contract workers, "
                                          "illness included.",
               "employees-covered-by-collective-bargaining": (
                   "Record the employee population and reporting date. Distinguish an exact count from an "
                   "approximate count. A share needs a separate denominator with the same scope and date."
               ),
               "rack-vapor-emission-rate": (
                   "Record the applicable test and affected facility. Under 40 CFR Part 60 Subpart XX, "
                   "section 60.503(c) allows propane or butane calibration and section 60.502 sets the applicable "
                   "comparators. Under Subpart XXa, section 60.503a(c) uses propane for the specified mass limits. "
                   "Use the applicable test duration and include the racks served by the processing system under "
                   "test. The concentration option in section 60.502a uses parts per million by volume."
               ),
               "crack-spread": "Not a company's refining margin: a crack spread is computed from benchmark market "
                               "prices for a standard yield, while a refining margin is one company's own result from "
                               "the crude and products it actually bought and sold."}
# The evidence rule (DSBP-DEC-0062, KPI-S-7): a measure rests on a tier 1 row or on rows from three or more independent
# companies; a typical KPI on a standard or regulator that presents it as a performance indicator, or on three or
# more companies' headline reports. A partnership counts with its parent.
KPI_STANDARDS = re.compile(r"SASB|ISSB|IFRS|American Petroleum Institute|\bAPI\b|IOGP|Ipieca|CCPS|PHMSA|OSHA|"
                           r"Bureau of Labor")
PARENT = {"MPLX": "Marathon Petroleum", "Andeavor": "Marathon Petroleum", "Western Refining": "Marathon Petroleum",
          "Phillips 66 Partners": "Phillips 66", "Holly": "HF Sinclair", "Delek Logistics": "Delek",
          "Shell Midstream": "Shell", "A/S Dansk Shell": "Shell", "Sunoco Logistics": "Energy Transfer",
          "Sunoco LP": "Energy Transfer", "CVR Refining": "CVR", "Magellan Midstream": "ONEOK"}
# A third party's write-up of a company's call is a lead, not the company's own words (the owner's evidence rule of
# 2026-12-02), so it counts for no company.
THIRD_PARTY_REPORTS = ("Yahoo Finance", "The Motley Fool")


def company_of(publisher: str) -> str | None:
    """A publisher's company, so that two filings of one company, or of a partnership and its parent, or of a company
    and one it later merged into, count once. None for a third party's report of a company's words."""
    if publisher.startswith(THIRD_PARTY_REPORTS):
        return None
    for k, v in PARENT.items():
        if publisher.startswith(k):
            return v
    name = re.sub(r"\s*\(.*?\)", "", publisher).strip()
    name = re.split(r",| Inc\b| Corp| LP\b| L\.P\.| plc\b| Holdings| Energy\b| Partners| Logistics\b| US\b| /",
                    name)[0].strip()
    return {"Valero": "Valero", "Delek US": "Delek"}.get(name, name)


def companies(rows: list[dict]) -> set[str]:
    """The independent companies whose own words the rows quote: company-tier rows only."""
    return {c for q in rows if q["tier"] == "company" and (c := company_of(q["publisher"]))}


def evidence_rule(r: dict, rows: list[dict]) -> list[str]:
    tier1 = [q for q in rows if q["tier"] == "tier1"]
    n = len(companies(rows))
    out = []
    if not tier1 and n < 3:
        out.append(f"{r['key']} rests on no tier 1 row and on {n} companies")
    roles = {x.strip() for x in r["roles"].split(";")}
    if "typical KPI" in roles and n < 3 and not any(KPI_STANDARDS.search(q["publisher"]) for q in tier1):
        out.append(f"{r['key']}: its typical-KPI role rests on {n} companies and no standard")
    return out


def w1_problems(r: dict, rows: list[dict]) -> list[str]:
    """Decision pack 3, W1: a measure whose only tier 1 rows are the ISSB's proposal needs the current SASB text (a
    B35-S row) or a company row that quotes the current metric code; else it is held."""
    tier1 = [q for q in rows if q["tier"] == "tier1"]
    proposal = [q for q in tier1 if "ISSB" in q["publisher"] and "propos" in q["version"].lower()]
    if not tier1 or len(proposal) < len(tier1):
        return []
    confirmed = [q for q in rows if q["tier"] == "company" and re.search(r"EM-(?:RM|MD)-\d{3}a\.\d", q["passage"])]
    return [] if confirmed else [f"{r['key']} rests on the ISSB's proposal alone (decision pack 3, W1)"]


def check_text_fixes() -> None:
    """Each whole-phrase rewrite must match the research's text, so that a fix cannot silently do nothing."""
    text = "\n".join(v for r in ready_measures() for v in r.values() if v)  # after the definition fixes
    if dead := [old for old, _ in TEXT_FIXES if old not in text]:
        raise ValueError(f"TEXT_FIXES entries that match nothing: {dead}")


FORMULA_SOURCE = {
    "crude-unit-utilization": "A3", "refinery-net-production": "A9", "refinery-yield": "A5", "processing-gain": "A7",
    "tier1-pse-rate": "B3", "tier2-pse-rate": "B3", "total-recordable-incident-rate": "B6", "dart-rate": "B7",
    "crack-spread": "D2", "crude-quality-differential": "D11", "location-price-differential": "D7",
    "days-of-supply": "C7", "refiner-acquisition-cost": "WB5", "net-imports": "WB51",
    "refiner-product-sales-price": "WB45", "pipeline-transport-work": "WC11", "renewable-volume-obligation": "WC17",
    "advanced-biofuels-market-share": "B35-S1", "fatality-rate": "WC32", "fenceline-benzene-delta-c": "WC24",
    "water-consumed": "WA23", "water-recycled-rate": "WA27", "octane-rating": "WE23",
    "meter-factor": "WI31", "gdf-monthly-throughput": "WJ4",
    "gross-product-worth": "WJ14", "crude-days-forward-cover": "WJ15", "transport-work-by-mode": "B35-S8",
    "rack-vapor-emission-rate": "B35-H5",
}
# Formulas no quoted row states in full (review round 2): the regulation's equation is owed a quote, so the module
# writes no formula for them yet.
FORMULA_OWED = {"compliance-sulfur-value": "40 CFR 1090.700", "clean-fuel-production-credit": "26 U.S.C. 45Z"}
SASB_HELD = {"spill-volume-sensitive-locations": (
    "Held by batch B35 (decision pack 3, W1): the current SASB Midstream standard, version 2023-12, EM-MD-160a.4, asks "
    "for spill volume in the Arctic and at sites of high biodiversity significance, not in sensitive locations or water "
    "bodies, so its text does not support this definition.")}
# Decision pack 5, SRC-1: ISO text hosted by a distributor (iTeh's samples, ANSI's preview) may not be used, as ISO's
# licence forbids AI use, so its rows are not in quotes.csv; the research holds the five measures that rested on them.
# HC-6 (owner, 2026-12-02, "Link only, no quotes"): rows quoting iso.org pages keep a link and title only, so quotes.csv
# holds no passage for them and they back no measure. WG33 is an iso.org white paper quoting ISO 8000-2.
SRC1_EXCLUDED = {"WJ7", "WJ8", "WJ9", "WJ10", "WJ11", "WJ12", "WG24", "WG25", "WG26", "WG30", "B34", "B35"}
HC6_LINK_ONLY = {"B33", "WE29", "WE30", "WE32", "WG33"}
# Two SASB measures whose definitions said other than the current text: "federal" is not in EM-MD-520a.1, and
# EM-RM-520a.1 asks for monetary losses, price gouging included.
LOADING_MASS_FORMULA = "E = K * sum(V_esi * C_ei) / (L * 1000000)"
DEFINITION_FIXES = {
    "futures-open-interest": (
        "The number of outstanding contracts in a commodity futures market at the report date, by trader category. "
        "The CFTC publishes futures-only and futures-and-options combined figures. Its disaggregated reports use "
        "four categories: producer/merchant/processor/user, swap dealers, managed money, and other reportables."
    ),
    "crude-unit-operable-capacity": (
        "The processing capacity of atmospheric crude oil distillation units that qualifies as operating or idle "
        "at the start of the reporting period, expressed on a calendar-day basis. Scope: Include capacity in "
        "operation. Also include idle capacity outside active repair that can be placed in operation within "
        "30 days and idle capacity under active repair that can be completed within 90 days."
    ),
    "employees-covered-by-collective-bargaining": (
        "The number of people in a stated employee population who are covered by a collective bargaining "
        "agreement or a similar arrangement included in the reporting basis at the reporting date."
    ),
    "rack-vapor-emission-rate": (
        "The mass of total organic compounds emitted to air per liter of gasoline loaded at a bulk terminal's "
        "affected loading-rack facility during a specified performance test."
    ),
    "work-related-fatalities": "The number of workers who died from work-related injuries in a period.",
    "energy-intensity-index": "A refinery's actual energy use compared with a standard energy use for its "
                              "configuration. A proprietary benchmark: its method is not public.",
    "price-manipulation-legal-losses": (
    "Monetary losses in a period from legal proceedings about price gouging, price fixing or price manipulation."),
    "pipeline-regulatory-legal-losses": (
    "Monetary losses in a period from legal proceedings about pipeline and storage regulation related to competitive "
    "behaviour, such as rates, pipeline access, price gouging or price fixing.")}

# Decision pack 4, K-2: links re-homed to existing processes, each with K-2's reason, which replaces the research's.
# (measure, old process) -> (new process, match, gap, reason). Every entry must match a row of the research's links.
RETAIL = ("Retail is defined as running the fuel stations and convenience stores where the company sells fuel and "
          "goods to consumers; a child that operates retail sites would repeat its parent.")
K2 = {
    ("same-store-fuel-volume", "DSBP-P-000714"): ("DSBP-P-000714", "exact", "", RETAIL),
    ("merchandise-margin-percent", "DSBP-P-000714"): ("DSBP-P-000714", "exact", "", RETAIL),
    ("underground-storage-tanks", "DSBP-P-000714"): ("DSBP-P-000714", "exact", "", RETAIL),
    ("ust-releases", "DSBP-P-000714"): ("DSBP-P-000714", "exact", "", RETAIL),
    ("fuel-gallons-per-store", "DSBP-P-000714"): ("DSBP-P-000714", "exact", "", RETAIL),
    ("severe-vehicle-crash-rate", "DSBP-P-000678"): (
        "DSBP-P-000397", "exact", "", "Manage Fleet covers the safety and compliance of the road-delivery fleet."),
    ("transport-fatalities", "DSBP-P-000678"): (
        "DSBP-P-000678", "parent-rollup", "", "The measure sums fatalities across transport modes, so it stays on "
        "Environment, Health & Safety as a roll-up."),
    ("rail-hazmat-releases", "DSBP-P-000678"): (
        "DSBP-P-000678", "gap", "Rail Transportation Safety (no process proposed)",
        "Rail has no process in the core and none is proposed; it is a Midstream item for the thin-area research."),
    ("equipment-availability", "DSBP-P-000688"): (
        "DSBP-P-000688", "exact", "", "Refinery Asset Reliability and Turnaround Coordination coordinates refinery "
        "availability, asset condition, maintenance and turnaround windows."),
    ("refinery-downtime", "DSBP-P-000688"): (
        "DSBP-P-000688", "exact", "", "Refinery Asset Reliability and Turnaround Coordination coordinates refinery "
        "availability, asset condition, maintenance and turnaround windows."),
    ("safety-critical-inspection-completion", "DSBP-P-000688"): (
        "DSBP-P-000678", "gap",
        "Maintain Mechanical Integrity (proposed C1-PS-MI, 29 CFR 1910.119(j), under Manage Process Safety)",
        "On-time inspection of safety-critical equipment is mechanical integrity work in process safety management."),
    ("total-work-hours", "DSBP-P-000680"): (
        "DSBP-P-000678", "gap", "Manage occupational health and safety (L2 under Environment, Health & Safety)",
        "Hours worked are the base of the injury and illness rates, so the measure belongs to occupational health "
        "and safety; a human-resources process built for one input would be structure without a use."),
}
# A missing process K-2 names but proposes nobody to build: its waiting rows say so.
NO_PROPOSAL = {"Rail Transportation Safety"}
# K-2: the toxic releases measure moves to Regulatory Reporting, which becomes its primary link; its EHS gap link goes.
K2_PRIMARY = {"tri-releases": "DSBP-P-000715"}
K2_DROP = {("tri-releases", "DSBP-P-000678")}

# The research's reasons and definitions are written for its own readers: they name companies, cite its evidence IDs,
# decision-pack labels and working notes, and make promises about the build. The module states each reason in neutral
# words, and its sources say who and where (DSBP-DEC-0110, review round 1). Evidence rows whose research ID carries a
# company's ticker take a neutral ID here and in quotes.csv.
ID_ALIAS = {"EN-MPC-CBA": "EN-RF1-CBA"}
COMPANIES = [
    "Marathon Petroleum", "MPLX", "Andeavor Logistics", "Andeavor", "Tesoro", "Valero", "Phillips 66 Partners",
    "Phillips 66", "HF Sinclair", "Holly Energy Partners", "Sinclair", "PBF", "Delek Logistics", "Delek US", "Delek",
    "CVR", "Par Pacific", "Shell Midstream", "Dansk Shell", "Shell", "bp", "BP", "Bapco", "PKN Orlen", "Orlen", "ARKO",
    "Murphy USA", "Casey's", "Kinder Morgan", "Sunoco Logistics", "Sunoco", "Idemitsu", "TotalEnergies", "Ecopetrol",
    "ONEOK", "Energy Transfer", "Antero Midstream", "Neste", "Galp", "Buckeye", "Genesis Energy", "CrossAmerica",
    "Global Partners", "TransMontaigne", "Plains All American", "Plains", "Magellan", "Imperial Oil", "Imperial",
    "Alimentation Couche-Tard", "Couche-Tard", "Circle K", "Seaboard", "Petro Stopping Centers", "Overseas Shipholding",
    "International Seaways", "TORM", "Adams Resources", "Western Refining", "American Midstream", "Chevron",
    "ExxonMobil", "CITGO", "Citgo", "Motiva", "NuStar", "Calumet"]
BENCHMARK_FIRMS = ["Solomon Associates", "HSB Solomon", "Solomon"]
_NAME = (r"(?:" + "|".join(re.escape(n) for n in sorted(COMPANIES, key=len, reverse=True)) + r")(?: LP| Inc\.)?(?:'s)?"
         ).replace("|Shell|", "|Shell(?! (?:storage|capacity))|")  # a tank's shell capacity is not the company
_LIST = re.compile(rf"(?<![\w-]){_NAME}(?:(?:, and |, | and ){_NAME})*(?!\w)")
_FIRM = re.compile(r"(?<![\w-])(?:" + "|".join(BENCHMARK_FIRMS) + r")(?:'s|')?(?!\w)")
EVIDENCE_ID = re.compile(r"(?<![\w-])(?:(?!CO\d)[A-Z]{1,3}\d{1,3}[a-z]?(?: to [A-Z]{1,3}\d{1,3}[a-z]?)?|B35-[SRU]\d+[a-z]?"
                         r"|EN-[A-Z0-9-]+|E-\d[\d.()a-z]*|kpi\.md[^;),]*)(?![\w])")
LABEL = re.compile(r"(?:[Dd]ecision pack \d+(?: addendum)?(?:, (?:decision \d+|[A-Z]+-?[A-Z]*\d*[a-z]?(?:-[A-Z])?))?"
                   r"|stand-in(?: KPI-S(?:-\d+)?)?(?: decision)?|\bHC-\d+\b|\bH-\d+\b|\bSRC-1\b|\bKPI-S(?:-\d+)?\b"
                   r"|\bW\d(?:-[A-Z])?\b|\bTECH-Q-?\d\b|\bC\d-S-\d\b)")
WORKING = re.compile(r"not quoted here|before the build|before release|held if none|no longer cited|cited by name only"
                     r"|[Nn]eeds (?:one|the current)|could not be opened|snippets?\b|gap-fill|sweep|\bISO \d|scope note"
                     r" names|SASB text read from|settled by the owner|metric code is in|was dropped|\bverified\b|is shipped"
                     r"|[Dd]eprecated after|1\.2(?:'s)? (?:\w+ )?planners|Further properties", re.I)
VERSION_WORKING_NOTE = re.compile(
    r"\b(?:accessed|retrieved|consulted|viewed|as read|search date|in (?:a )?snippet|at build|to confirm)\b"
    r"|\bread (?:on )?\d{4}-\d{2}-\d{2}\b", re.I,
)
NUMBER = {1: "one", 2: "two", 3: "three", 4: "four", 5: "five", 6: "six", 7: "seven", 8: "eight", 9: "nine", 10: "ten"}
# Whole-phrase rewrites, applied before the general rules, where those would leave a sentence that misleads.
TEXT_FIXES = [
    ("The product ratio (3-2-1, 2-1-1, and so on), the location and the price basis are named variants.",
     "The product ratio, such as 3-2-1 or 2-1-1, the location and the price basis are named variants."),
    ("; the scope note names each company's variant.", "; each company states its own."),
    ("; the scope note names each.", "."),
    ("A ratio of times (ISO 22400-2 lists availability as a KPI, B34).", "A ratio of times: available time over "
     "calendar time."),
    ("Money (seven refiners define it as a non-GAAP measure: kpi.md section 3, gap-fill; A39).",
     "Money: refiners define it as a non-GAAP measure."),
    ("Money (A24 to A28).", "Money: a cost in the income statement."),
    ("Money (A32 to A34).", "Money: a cost in the income statement."),
]


# Reasons written by hand where the research's sentence, once its working notes and uncited counts leave, would say
# too little or more than the cited rows show (review round 2). (measure, nature or role) -> reason.
REASON_FIXES = {
    ("refining-margin-per-barrel", "typical-kpi"): "Five refiners publish it as a headline result.",
    ("refinery-energy-intensity", "analysis"): (
        "Ipieca, API and IOGP define energy intensity as energy use over a normalization factor such as production; "
        "one company reports energy per barrel."),
    ("near-miss-frequency-rate", "analysis"): (
        "SASB EM-RM-320a.1 asks for it, and Ipieca defines a near miss. ISSB proposes to drop the rate, since its "
        "criteria are set by each preparer, so it plays the analysis role only."),
    ("pipeline-reportable-accidents", "analysis"): "SASB EM-MD-540a.1 asks for it.",
    ("pipeline-significant-share", "analysis"): "SASB EM-MD-540a.1 asks for the percentage that is significant.",
    ("gasoline-sulfur-annual-average", "analysis"): "Compliance with the annual average sulfur standard.",
    ("refinery-downtime", "analysis"): (
        "Explains lost throughput and utilization; EIA separates scheduled downtime and planned turnarounds from "
        "unplanned outages."),
    ("demurrage", "analysis"): "Logistics cost and revenue; FERC sets an account for it.",
    ("employee-count", "analysis"): "Describes workforce size when material to understanding the business under Regulation S-K.",
    ("employees-covered-by-collective-bargaining", "operational"): "Counts covered employees in a stated workforce population.",
    ("employees-covered-by-collective-bargaining", "analysis"): "Shows the number of employees covered under the stated reporting scope.",
    ("rack-vapor-emission-rate", "observation"): "A measured mass per volume of gasoline loaded during a performance test.",
    ("rack-vapor-emission-rate", "analysis"): "Supports comparison of the measured result with the applicable mass emission limit.",
    ("work-related-fatalities", "operational"): (
        "A count of people: the fatal work injuries that are the numerator of the fatality rate (BLS)."),
    ("refinery-net-production", "analysis"): "Product volume by refinery, the supply that distribution moves.",
    ("product-inventory", "analysis"): (
        "Actual inventory compared with planned. Stock location (refinery, bulk terminal, pipeline, tank farm) is a "
        "dimension (EIA)."),
    ("equipment-availability", "benchmark"): (
        "A benchmarking firm's mechanical availability is the refining benchmark name, and refiners report it; "
        "operational availability is a named variant, which one company defines for its refineries and another "
        "targets."),
    ("equipment-availability", "typical-kpi"): (
        "Four refiners report or target it as a headline result: two report mechanical availability, one reports "
        "operational availability, and one targets it in pay."),
    ("crude-quality-differential", "decision-support"): (
        "Drives which crudes to buy; one company reports a light-heavy differential and another tracks "
        "differentials."),
    ("retail-fuel-margin-per-gallon", "typical-kpi"): (
        "Three companies report it as the headline fuel result each quarter."),
}
# A count of companies in a reason may not exceed the independent companies the measure cites.
_REASON_NUMBERS = {
    **{word: value for value, word in NUMBER.items()},
    **dict(zip("eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty".split(), range(11, 21))),
}
_REASON_COUNT = re.compile(
    rf"(?<!not )(?<![Nn]ot just )\b({'|'.join(_REASON_NUMBERS)}|\d+) "
    r"(?:(?:U\.S\.|independent|refining|mid-sized|large|major|integrated|separate|other|downstream|public) ){0,3}"
    r"(?:compan(?:y|ies)|refiners|operators|retailers)\b",
    re.I,
)


def count_problems(key: str, text: str, n: int) -> list[str]:
    problems = []
    for match in _REASON_COUNT.finditer(text):
        number = match.group(1).lower()
        count = int(number) if number.isdecimal() else _REASON_NUMBERS[number]
        if count > n:
            problems.append(f"{key}: {match.group(0)!r} is more than the {n} companies it cites")
    return problems


_COUNT = r"(one company|(?:two|three|four|five|six|seven|eight|nine|ten|\d+) companies)"
_TWO_COUNTS = re.compile(rf"{_COUNT}(?:, and |, | and ){_COUNT}(?![\w'])")


def _count(phrase: str) -> int:
    word = phrase.split()[0]
    return 1 if word == "one" else next((k for k, v in NUMBER.items() if v == word), None) or int(word)


def _companies(m: re.Match) -> str:
    parts = re.split(r", and |, | and ", m.group(0))
    possessive = parts[-1].endswith("'s") and parts[-1] != "Casey's"
    n = len(parts)
    word = "one company" if n == 1 else f"{NUMBER.get(n, n)} companies"
    return word + ("'s" if possessive and n == 1 else "'" if possessive else "")


def _firm(m: re.Match) -> str:
    return "a benchmarking firm's" if m.group(0).endswith(("'s", "'")) else "a benchmarking firm"


def _bracket(m: re.Match) -> str:
    """A bracketed note keeps only the items that are not evidence IDs, labels or working notes."""
    inner = _FIRM.sub(_firm, _LIST.sub(_companies, m.group(1)))
    items = re.split(r"; |, (?=[A-Z0-9]|kpi|and |to )", inner)
    keep = [x for x in items if x.strip() and not (EVIDENCE_ID.search(x) or LABEL.search(x) or WORKING.search(x)
                                                    or re.fullmatch(r"(?:and |to )?\S*\d\S*", x.strip()))]
    return f" ({', '.join(keep)})" if keep else ""


def neutral(text: str) -> str:
    """The research's text in the module's words: no company names, evidence IDs, decision labels or working notes."""
    for old, new in TEXT_FIXES:
        text = text.replace(old, new)
    text = re.sub(r"\s*\(((?:[^()]|\([^()]*\))*)\)", _bracket, text)
    sentences = re.split(r"(?<=[.])\s+(?=[A-Za-z0-9'])", text)
    kept = []
    for s in sentences:
        clauses = [c for c in s.split("; ") if not WORKING.search(c)]
        if clauses:
            s = "; ".join(clauses)
            kept.append(s if s.endswith((".", "?", ")")) or s is sentences[-1] else s + ".")
    text = " ".join(kept)
    text = _FIRM.sub(_firm, _LIST.sub(_companies, text))
    while m := _TWO_COUNTS.search(text):  # "one company, two companies" -> "three companies"
        n = _count(m.group(1)) + _count(m.group(2))
        text = text[:m.start()] + f"{NUMBER.get(n, n)} companies" + text[m.end():]
    text = re.sub(r"\s*\((?:one company|\w+ companies)\)", "", text)  # a bare count adds nothing to the sources
    text = LABEL.sub("", text)
    text = re.sub(r"\s+([.,;:])", r"\1", text)
    text = re.sub(r"\s{2,}", " ", text).strip()
    text = re.sub(r"[;,:]\s*(?=\.|$)", "", text)
    text = re.sub(r"\(\s*\)", "", text).strip()
    if text and not text.endswith((".", "?", ")")):
        text += "."
    text = re.sub(r"(^|[.!?] )([a-z])", lambda m: m.group(1) + m.group(2).upper(), text)
    return text


def text_problems(text: str) -> list[str]:
    """What the module's own text may not hold: a company name, an evidence ID, a decision label or a working note."""
    out = []
    if m := re.search(rf"(?<![\w-]){_NAME}(?!\w)", text):
        out.append(f"names {m.group(0)!r}")
    if m := _FIRM.search(text):
        out.append(f"names {m.group(0)!r}")
    if m := EVIDENCE_ID.search(text):
        out.append(f"cites evidence ID {m.group(0)!r}")
    if m := LABEL.search(text):
        out.append(f"cites label {m.group(0)!r}")
    if m := WORKING.search(text):
        out.append(f"holds a working note ({m.group(0)!r})")
    return out

# 1.2 measures whose successor keeps their meaning (same referents): they move to the successor's IRI. The others in
# legacy-map.csv with a successor changed what they count (a product or price merged into a dimension, a split, a
# per-barrel form replaced by a total), so they are excluded and the note names the successor (decision pack 1,
# decision 5, rule 3).
KEEPS_MEANING = {"crude-utilization", "interregional-volumes", "rm-margin-per-barrel", "margin-capture",
                 "refining-opex-per-barrel", "crack-spreads"}  # crude-prices also held futures and differentials
NO_ALT = {"rm-margin-per-barrel": "1.2's name uses one company's segment name"}

# ---------------------------------------------------------------------------------------------------------------------
# Code lists. Each value: (slug, label, definition, test, source key). A source key is an evidence ID in quotes.csv.
NATURES = [
    ("forecast", "Forecast", "A number about the future: an expected or projected value.",
     "Is the value about a period that has not happened yet? Tested first.", "WG17"),
    ("market", "Market", "A price, a price spread or another statistic formed by a market as a whole, such as open "
     "interest, not by one company's activity.",
     "Is it set or assessed from trades by many parties: an exchange, a price reporting agency or a government price "
     "survey?", "D26"),
    ("risk", "Risk", "A number that states possible loss, or how much of the business is exposed to a named risk "
     "condition.", "Does it express a potential loss, or a share or quantity of the business exposed to a risk "
     "condition such as price, regulation, population or water stress?", "WG13"),
    ("observation", "Observation", "A measured property of a material, stream, piece of equipment or the environment.",
     "Is the value an intensive property, one that does not add up across volumes, got by a measuring or testing "
     "procedure?", "WG21"),
    ("data-quality", "Data quality", "A number about the quality of data, not about the business.",
     "Does it score a dataset against a quality metric such as completeness, accuracy or timeliness?", "WG22"),
    ("financial", "Financial", "A money amount, or a ratio built from money amounts, that describes one company's "
     "results or position.", "Is it in currency, or currency per unit, and about the company's own results?", "WG10"),
    ("operational", "Operational metric", "A quantity of physical activity or capacity (volume, mass, count, hours, energy), "
     "or a ratio of such quantities.", "Is it an extensive quantity of what the business did or can do, or a ratio of "
     "such quantities? Tested last.", "WG9"),
]
ROLES = [
    ("input", "Input", "A number used to calculate other measures.",
     "Is it a component, numerator, denominator or normalizer of another measure?", "WG2"),
    ("analysis", "Analysis", "A number used to explain results: why something went up or down.",
     "Do companies or regulators use it to explain variances, trends or causes? No framework names this category; "
     "the nearest are leading indicators, which explain lagging results.", "WG20"),
    ("decision-support", "Decision support", "A number that directly sets a commercial or operational choice.",
     "Is it the basis for a specific decision, such as what crude to buy, where to ship or how many credits to buy?",
     "WG8"),
    ("benchmark", "Benchmark", "A number compared across companies on one shared definition.",
     "Does a standard or survey define it the same way for every company, so that peers can be compared?", "WG28"),
    ("typical-kpi", "Typical KPI", "A measure the industry commonly steers by, with a direction in which it is better. "
     "A company still designates its own KPIs, targets and owners.",
     "Does a standard present it as a performance indicator with one cross-company definition and a direction, or do "
     "3 or more companies report it as a headline result or target? A market measure never takes this role.", "WG6"),
]
ROLE_NAMES = {"input": "input", "analysis": "analysis", "decision support": "decision-support",
              "benchmark": "benchmark", "typical KPI": "typical-kpi"}
DIRECTIONS = [
    ("higher-is-better", "Higher is better", "A higher value means better performance."),
    ("lower-is-better", "Lower is better", "A lower value means better performance."),
    ("within-range", "Within a range", "A value inside a set range means better performance; a company sets the range."),
]
DIRECTION_OF = {"higher": "higher-is-better", "lower": "lower-is-better", "within range": "within-range"}
CONSTRUCTIONS = [
    ("base", "Base", "A measure counted or observed directly, not calculated from other measures; it has no components."),
    ("aggregate", "Aggregate", "A sum or average of one input over time or scope."),
    ("ratio", "Ratio", "One measure divided by another: exactly one numerator and one denominator. A ratio is "
     "recomputed from its aggregated parts, never summed or averaged."),
    ("derived", "Derived", "A measure calculated from two or more components by a formula other than one ratio."),
]
ADDITIVITY = [
    ("additive", "Additive", "Can be summed across every dimension, time included."),
    ("semi-additive", "Semi-additive", "Can be summed across some dimensions but not all, typically not across time, "
     "as a balance or an inventory."),
    ("non-additive", "Non-additive", "Cannot be summed across any dimension, as a ratio, a price or a property; it is "
     "recomputed from its additive components."),
]
COMPONENT_ROLES = [
    ("numerator", "Numerator", "The part divided by the denominator."),
    ("denominator", "Denominator", "The part the numerator is divided by."),
    ("minuend", "Minuend", "The part another part is subtracted from."),
    ("subtrahend", "Subtrahend", "The part subtracted from the minuend."),
    ("addend", "Addend", "A part added to the others, with a coefficient where the formula weights it."),
    ("factor", "Factor", "A part multiplied by the others, as in a volume-weighted average."),
    ("aggregated-input", "Aggregated input", "The one input an aggregate sums or averages."),
]
COMPONENT_ROLE_OF = {"numerator": "numerator", "denominator": "denominator", "minuend": "minuend",
                     "subtrahend": "subtrahend", "addend": "addend", "addends": "addend",
                     "aggregated input": "aggregated-input", "factor": "factor"}

CODE_LISTS = {"MeasureNature", "MeasureRole", "Direction", "ConstructionKind", "Additivity", "ComponentRole"}
# Properties and classes: (local name, kind, label, definition, source key, domain, range).
M = "MeasureDefinition"
TERMS = [
    ("measureNature", "object", "measure nature", "What kind of number the measure is: exactly one value from the "
     "measure-nature code list.", "WG9", M, "MeasureNature"),
    ("measureRole", "object", "measure role", "What the measure is used for: one or more values from the measure-role "
     "code list. Being a typical KPI is a role.", "WG6", M, "MeasureRole"),
    ("directionOfBetter", "object", "direction of better", "The direction in which the measure's value is better. "
     "Every measure with the typical-KPI role states one.", "WG6", M, "Direction"),
    ("constructionKind", "object", "construction kind", "How the measure is built from other measures: exactly one "
     "value from the construction-kind code list.", "WG3", M, "ConstructionKind"),
    ("additivity", "object", "additivity", "Whether the measure's values can be summed across its dimensions.",
     "kimball", M, "Additivity"),
    ("unitOfMeasure", "datatype", "unit of measure", "The unit the measure's values are stated in, in words, such as "
     "barrels per day.", "WG3", M, "string"),
    ("hasClassification", "object", "has classification", "Links a measure to the record of one of its "
     "classifications: one record for its nature and one for each of its roles, each with its reason.", "WG6", M,
     None),
    ("classificationValue", "object", "classification value", "The code-list value a classification record assigns.",
     "WG6", None, None),
    ("hasComponent", "object", "has component", "Links a measure to the record of one part it is calculated from, "
     "which names the part and its role in the calculation.", "WG3", M, None),
    ("componentMeasure", "object", "component measure", "The measure a component record names as the part.", "WG3",
     None, M),
    ("componentLabel", "datatype", "component label", "The part a component record names in words, when that part "
     "is not yet a measure of this module.", "WG3", None, "string"),
    ("componentRole", "object", "component role", "The role a part plays in the calculation.", "WG3", None,
     "ComponentRole"),
    ("coefficient", "datatype", "coefficient", "The weight the formula gives a part, such as 2 for gasoline in a 3-2-1 "
     "crack spread.", "WG3", None, "decimal"),
    ("hasComponentMeasure", "object", "has component measure", "A shortcut for a measure that a component record of "
     "this measure names; written from the records, and equal to them.", "WG3", M, M),
    ("publicFormula", "object", "public formula", "Links a measure to the formula a public source gives for it, where "
     "that formula is the same for every company.", "WG3", M, None),
    ("expression", "datatype", "expression", "A formula as the cited public source states it, in words and symbols.",
     "WG3", None, "string"),
    ("isMeasureOf", "object", "is measure of", "The process whose work the measure counts or evaluates, or the broader "
     "process that contains that work. Each measure has exactly one; a link to a broader process is true but coarse, "
     "and an editorial note on the measure says when it waits for a narrower process.", "apqc-pcf8", M,
     "skos:Concept"),
]
# 1.2's terms the module keeps, with what changes. classificationReason and classificationTest have no fixed domain
# (decision pack 2, TECH-Q-5).
MODIFIED_TERMS = {
    "MeasureDefinition": "What a measure is, before anyone computes it: its meaning, unit, nature, roles, construction "
                         "and the process whose work it counts. A definition, never a value: the systems that compute "
                         "the measure hold its values.",
    "Measures": "The measures the kpi module defines: those that a standard or regulator, or three or more independent "
                "companies, define or report.",
    "classificationReason": "Why the subject has the classification it has, in one or two sentences, with the evidence "
                            "it rests on.",
    "classificationTest": "The question that decides whether a subject takes a classification value, stated on the "
                          "value.",
}
KEPT_TERMS = {"informsProcess", "notToBeConfusedWith", "grain"}  # retained as they are, moved to the new namespace
EXCLUDED_TERMS = {
    "MeasureKind": "1.2's eight measure kinds; replaced by one nature and one or more roles (DSBP-DEC-0037 to 0039)",
    "measureKind": "replaced by measureNature and measureRole (DSBP-DEC-0039)",
    "basis": "replaced by the component records, the unit and the public formula (measure composition design, "
             "approved 2026-11-27)",
    "comparedAgainst": "its values were one team's plans and plan versions; a comparison with a forecast is the "
                       "forecast-error measure's job, and a variance takes the nature of what it compares (KPI-S-5)",
    "kpiCandidate": "replaced by the typical-KPI role, with its own evidence test (DSBP-DEC-0038, 0039; KPI-S-7)",
    "planHorizon": "a planning persona's horizon, tied to one team's tools; company layer (decision pack 2)",
    "planType": "a planning persona's plan, tied to one team's tools; company layer (decision pack 2)",
    "usedBy": "who uses a measure is the audience link in the integration module (decision pack 1, decision 4)",
    "publicCounterpart": "it pointed at one company's evidence file; each measure now cites its public sources",
}
PERSONA_NOTE = "a planning persona tied to one team's tools; company layer (decision pack 2, personas)"
KIND_NOTE = ("a measure kind of 1.2; the kinds are replaced by one nature and one or more roles (DSBP-DEC-0037 to "
             "0039, owner's card of 2026-12-01, \"Keep KPI a role\")")
SOURCE_NOTE = "an internal source of 1.2, not public; each measure now cites its public sources"


# ---------------------------------------------------------------------------------------------------------------------
def read(name: str) -> list[dict]:
    with (INPUTS / name).open(newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def read_quotes() -> dict[str, dict]:
    with (HERE / "quotes.csv").open(newline="", encoding="utf-8") as fh:
        quotes = {r["id"]: r for r in csv.DictReader(fh)}
    for row in quotes.values():
        if row["verdict"] in QUOTED and not checked_passage(row):
            raise ValueError(f"{row['id']}: verified evidence needs an opened passage and an access date")
    if SRC1_EXCLUDED & set(quotes):
        raise ValueError(f"quotes.csv holds ISO text SRC-1 excludes: {sorted(SRC1_EXCLUDED & set(quotes))}")
    for i in HC6_LINK_ONLY & set(quotes):
        if quotes[i]["passage"] or quotes[i]["verdict"] != "link only (HC-6)":
            raise ValueError(f"{i}: an iso.org row keeps a link and title only (HC-6)")
    return quotes


def evidence_ids(text: str) -> list[str]:
    return [ID_ALIAS.get(x.strip(), x.strip()) for x in re.split(r"[;,]", text) if x.strip()]


def adopted_measures(path: Path | None = None) -> list[dict]:
    with (path or HERE / "adopted-measures.csv").open(newline="", encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    for line, row in enumerate(rows, start=2):
        if None in row or None in row.values() or not row.get("key", "").strip():
            raise ValueError(f"Malformed adopted-measures.csv row on line {line}")
    return rows


def ready_input_rows(researched, adopted):
    ready = []
    seen = set()
    for row in [*researched, *adopted]:
        if row["status"] != "ready":
            continue
        key = row["key"]
        if not key.strip() or key in seen:
            raise ValueError(f"Blank or duplicate ready measure key: {key!r}")
        seen.add(key)
        ready.append(row)
    return ready


def ready_measures() -> list[dict]:
    rows = []
    for r in ready_input_rows(read("measures.csv"), adopted_measures()):
        if r["key"] in SASB_HELD or r["key"] in CONTRACT_PARAMETERS | EVIDENCE_HELD:
            continue
        r = dict(r)
        if r["key"] in ADDED_EVIDENCE:
            r["evidence"] = "; ".join([r["evidence"], *ADDED_EVIDENCE[r["key"]]])
        if r["key"] == "crude-unit-operable-capacity":
            r["evidence"] += "; A3"  # The utilization row identifies the units and calendar-day capacity basis.
        if r["key"] in CONSTRUCTION_FIXES:
            r["construction"] = CONSTRUCTION_FIXES[r["key"]]
        if r["key"] in COMPONENT_FIXES:
            r["components"] = COMPONENT_FIXES[r["key"]]
        if r["key"] in ROLE_DROPS:
            r["roles"] = "; ".join(x.strip() for x in r["roles"].split(";")
                                   if x.strip() and x.strip() not in ROLE_DROPS[r["key"]])
        if r["key"] in DEFINITION_FIXES:
            r["definition"] = DEFINITION_FIXES[r["key"]]
        if r["key"] == "rack-vapor-emission-rate":
            r["formula"] = LOADING_MASS_FORMULA
        rows.append(r)
    return rows


def measure_ids(path: Path | None = None) -> dict[str, str]:
    with (path or INPUTS / "measure-ids.csv").open(newline="", encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    ids = {r["key"]: r["notation"] for r in rows}
    if len(ids) != len(rows):
        raise ValueError("measure-ids.csv gives a measure more than one row")
    if len(set(ids.values())) != len(ids):
        raise ValueError("measure-ids.csv gives one notation to two measures")
    return ids


def m_iri(notation: str) -> URIRef:
    return MEASURE[notation]


def p_iri(notation: str) -> URIRef:
    return PROCESS[notation]


SMALL_WORDS = {"a", "against", "an", "and", "as", "at", "by", "for", "from", "in", "of", "on", "or", "the", "to", "with"}


def gap_name(label: str) -> str:
    """A missing process's name: the research's label up to its bracketed note."""
    return label.split(" (", 1)[0].strip()


def proposed_parent(label: str) -> tuple[str, str]:
    """Separate a proposed parent code from the process label."""
    match = re.fullmatch(r"(.*?) \(proposed ([^)]+)\)", label)
    return (match.group(1), match.group(2)) if match else (label, "")


def gap_table(labels: list[str], core: rdflib.Graph | None = None) -> dict[str, dict]:
    """Each missing process once, by its name case folded: its name in title case, as the core's labels are, and the
    proposed ID, level and parent that any of the research's labels for it gives. The research labels some missing
    processes in two ways (\"Operate refinery process units (L2 under Refining)\", \"Operate Refinery Process Units
    (proposed C2-UNITS, L2 under Refining)\"); one name keeps the re-pointing to one process. A resolved parent sets the child one level below it. Core levels take precedence over proposed levels."""
    table: dict[str, dict] = {}
    for label in sorted({x for x in labels if x}):
        name = gap_name(label)
        rest = label[len(name):].strip()[1:-1] if label[len(name):].strip() else ""
        e = table.setdefault(name.casefold(), {"name": " ".join(
            w if i and w.lower() in SMALL_WORDS else w[:1].upper() + w[1:] for i, w in enumerate(name.split(" "))),
            "id": "", "level": "", "parent": ""})
        if m := re.search(r"proposed ([^,;]+?)(?:,|;|$)", rest):
            e["id"] = e["id"] or m.group(1)
        if m := re.search(r"\bL(\d)\b", rest):
            e["level"] = e["level"] or f"L{m.group(1)}"
        if m := re.search(r"under (.+?)(?:;|$)", rest):
            e["parent"] = e["parent"] or re.sub(r"^([A-Z][A-Z0-9]*-[A-Z0-9-]+) (.+)$", r"\2 (proposed \1)",
                                                m.group(1).strip())
    levels = core_levels() if core is None else levels_in(core)

    resolved_levels: dict[str, str] = {}

    def resolve_level(name: str, trail: tuple[str, ...] = ()) -> str:
        if name in trail:
            raise ValueError(f"proposed process hierarchy has a cycle: {' -> '.join((*trail, name))}")
        if name in resolved_levels:
            return resolved_levels[name]
        entry = table[name]
        parent = proposed_parent(entry["parent"])[0].casefold()
        # Walk the proposed hierarchy even when core supplies the level.
        parent_level = resolve_level(parent, (*trail, name)) if parent in table else ""
        if parent in levels:
            # The current core takes precedence over a proposed level in a research label.
            parent_level = f"L{levels[parent]}"
        level = f"L{int(parent_level[1:]) + 1}" if parent_level else entry["level"]
        resolved_levels[name] = level
        return level

    for name, entry in table.items():
        entry["level"] = resolve_level(name)
        label, code = proposed_parent(entry["parent"])
        if parent := table.get(label.casefold()):
            entry["parent"] = parent["name"] + (f" (proposed {code})" if code else "")
    return table


@functools.lru_cache(maxsize=1)
def core_levels() -> dict[str, int]:
    """Each process of the working core by its label, case folded, with its level."""
    return levels_in(d.load(d.WORKING_CORE))


def levels_in(core: rdflib.Graph) -> dict[str, int]:
    return {str(core.value(p, SKOS.prefLabel)).casefold(): int(lv) for p, lv in core.subject_objects(DS.taxonomyLevel)}


def gap_labels() -> list[str]:
    """Every label the research and K-2 give a missing process."""
    return [r["gap_process"] for r in read("measure-process-links.csv")] + [x[2] for x in K2.values()]


def links(core: rdflib.Graph | None = None) -> list[dict]:
    """The research's links with decision pack 4's K-2 applied: each row a measure, a process, primary or not, the
    match (exact, parent-rollup or gap), the reason, and the missing process a gap waits for."""
    if core is None:
        core = d.load(d.WORKING_CORE)
    merged_policy = (p_iri("DSBP-P-000110"), SKOS.changeNote,
                     Literal("Revised by batch B42 under DSBP-DEC-0117.", lang="en")) in core
    out = []
    research = read("measure-process-links.csv")
    for row in adopted_measures():
        if row["status"] != "ready":
            continue
        if (not row["process"].strip() or not neutral(row["process_reason"]).strip()
                or row["gap_process"] or row["other_processes"]
                or row["process_match"] not in {"exact", "parent-rollup"}):
            raise ValueError(f"{row['key']}: adopted measure requires one resolved primary process")
        research.append({"measure_key": row["key"], "process_notation": row["process"], "primary": "yes",
                         "match_type": row["process_match"], "gap_process": "", "link_reason": row["process_reason"]})
    if malformed := [row["measure_key"] for row in research if None in row or None in row.values()]:
        raise ValueError(f"Malformed measure-process link rows: {', '.join(malformed)}")
    unmatched = sorted(set(K2) - {(r["measure_key"], r["process_notation"]) for r in research})
    if unmatched:
        raise ValueError(f"K-2 entries that match no link of the research: {unmatched}")
    for r in research:
        key, proc = r["measure_key"], r["process_notation"]
        if (key, proc) in K2_DROP:
            continue
        r = dict(r, link_reason=neutral(r["link_reason"]))
        if (key, proc) in K2:
            new, match, gap, why = K2[(key, proc)]
            r.update(process_notation=new, match_type=match, gap_process=gap, link_reason=f"{why} (decision pack 4, K-2)")
        if key in K2_PRIMARY:
            r["primary"] = "yes" if proc == K2_PRIMARY[key] else "no"
        if merged_policy and r["process_notation"] in {"DSBP-P-000115", "DSBP-P-000116"}:
            r.update(process_notation="DSBP-P-000110", process_label="Develop Inventory Policy",
                     link_reason=r["link_reason"] + " The inventory policy processes merged under DSBP-DEC-0117.")
        out.append(r)
    table = gap_table(gap_labels(), core)
    for x in out:
        x["gap_process"] = table[gap_name(x["gap_process"]).casefold()]["name"] if x["gap_process"] else ""
    # A secondary link that lands on the measure's own process (after K-2, or as a roll-up) is folded into the primary
    # link: it adds no triple. When it waits for a process the primary link does not, it stays as a waiting link with
    # no current process; otherwise it goes.
    prim = {x["measure_key"]: x for x in out if x["primary"] == "yes"}
    kept = []
    for x in out:
        p = prim.get(x["measure_key"])
        if x["primary"] != "yes" and p and x["process_notation"] == p["process_notation"]:
            if not x["gap_process"] or x["gap_process"] == p["gap_process"]:
                continue
            x = dict(x, process_notation="", match_type="gap")
        kept.append(x)
    return kept


def role_reasons(r: dict) -> dict[str, str]:
    """Each role's reason: the research's sentence for that role, or, where one sentence covers several roles, that
    sentence for each."""
    pat = re.compile(r"(?:^|(?<=\. )|(?<=\.\) )|(?<=; ))(typical KPI|analysis|input|benchmark|decision support): ",
                     re.I)
    parts = pat.split(r["role_reasons"])
    found = {ROLE_NAMES[k[:1].lower() + k[1:] if k != "typical KPI" else k]: v.strip()
             for k, v in zip(parts[1::2], parts[2::2]) if (k[:1].lower() + k[1:]) in ROLE_NAMES or k == "typical KPI"}
    prefix = re.compile(r"^(?:typical KPI|analysis|input|benchmark|decision support)(?: (?:and|or) (?:typical KPI|"
                        r"analysis|input|benchmark|decision support))*(?: only)?(?: \([^)]*\))?: ", re.I)
    out = {}
    for name in [x.strip() for x in r["roles"].split(";") if x.strip()]:
        role = ROLE_NAMES[name]
        text = neutral(prefix.sub("", found.get(role) or r["role_reasons"].strip()))
        out[role] = text[:1].upper() + text[1:]
    return out


def additivity(text: str) -> str:
    """The research's additivity in words, as one code-list value: non-additive; additive when it adds across every
    dimension it names, time included; otherwise semi-additive (it adds across some dimensions, not all)."""
    if text.startswith("non-additive"):
        return "non-additive"
    if text == "additive" or (text.startswith("additive across") and "time" in text and "not across" not in text):
        return "additive"
    return "semi-additive"


def components(r: dict, keys: dict[str, str]) -> list[dict]:
    """The research's components column as records: a role, a measure (when the part is a measure of this module) or
    a label, an optional coefficient and the qualifier the research wrote beside the part."""
    out, role = [], None
    for part in [x.strip() for x in r["components"].split(";") if x.strip()]:
        head, sep, rest = part.partition(":")
        if sep and head.strip() in COMPONENT_ROLE_OF:
            role, part = COMPONENT_ROLE_OF[head.strip()], rest.strip()
        if role is None:
            raise ValueError(f"{r['key']}: component {part!r} has no role")
        name, _, qual = part.partition(" (")
        qual = qual.rstrip(")")
        coef = None
        m = re.search(r"(?:coefficient )?(\d+)$", qual.split(",")[-1].strip()) if qual else None
        if m and r["key"] == "crack-spread":
            coef = int(m.group(1))
            qual = re.sub(r",?\s*(?:coefficient )?\d+$", "", qual).strip()  # the coefficient has its own property
        rec = {"role": role, "qualifier": qual, "coefficient": coef}
        if name.strip() in keys and name.strip() != r["key"]:
            rec["measure"] = keys[name.strip()]
        else:
            rec["label"] = part.strip()
        out.append(rec)
    return out


# ---------------------------------------------------------------------------------------------------------------------
def read_sources() -> dict[str, dict]:
    with (HERE / "sources.csv").open(newline="", encoding="utf-8") as fh:
        return {r["url"]: r for r in csv.DictReader(fh)}


def described(core: rdflib.Graph) -> set[str]:
    """The sources already described by the core or the party module."""
    party = d.load(DSBP_ROOT / "ontology" / "party" / "party.ttl")
    return {str(s) for g in (core, party)
            for s in g.subjects(RDF.type, DCTERMS.BibliographicResource) if isinstance(s, URIRef)}


def add_source(g: rdflib.Graph, url: str, s: dict) -> URIRef:
    u = URIRef(url)
    g.add((u, RDF.type, DCTERMS.BibliographicResource))
    g.add((u, DCTERMS.title, Literal(s["title"], lang="en")))
    g.add((u, DCTERMS.publisher, Literal(s["publisher"], lang="en")))
    g.add((u, DCTERMS.hasVersion, Literal(s["version"] or "Version not recorded", lang="en")))
    g.add((u, DS.accessDate, Literal(s["access_date"], datatype=XSD.date)))
    return u


def cited(r: dict, quotes: dict[str, dict]) -> list[dict]:
    """The evidence rows a measure cites: those checked word for word; for a measure with none, the rows an earlier
    sweep quoted from the opened page; for a measure with neither, its search snippets (allowed and marked, H-6).
    Failed rows and rows the research named in words only are never cited."""
    rows = [quotes[i] for i in evidence_ids(r["evidence"]) if i in quotes]
    return ([q for q in rows if q["verdict"] in QUOTED] or [q for q in rows if opened_earlier(q)]
            or [q for q in rows if q["verdict"] == "snippet"])


def build_module(quotes: dict[str, dict], core: rdflib.Graph) -> tuple[rdflib.Graph, list[dict]]:
    g = rdflib.Graph()
    for p, ns in (("dsbp", DS), ("dcterms", DCTERMS), ("skos", SKOS), ("owl", OWL), ("m", MEASURE),
                  ("process", PROCESS), ("xsd", XSD)):
        g.bind(p, ns)
    srcs, known = read_sources(), described(core)
    by_id = {q["id"]: q["url"] for q in quotes.values()}

    def src(key: str) -> URIRef:
        url = by_id[key]
        if url in known:
            return URIRef(url)
        if url not in srcs:
            raise ValueError(f"{key}: its source {url} has no row in sources.csv")
        return add_source(g, url, srcs[url])

    g.add((ONTOLOGY, RDF.type, OWL.Ontology))
    g.add((ONTOLOGY, DCTERMS.title, Literal(TITLE, lang="en")))
    g.add((ONTOLOGY, DCTERMS.description, Literal(DESCRIPTION, lang="en")))
    g.add((ONTOLOGY, DCTERMS.rights, Literal(RIGHTS, lang="en")))

    def term(local, label, definition, source, types):
        s = DS[local]
        for t in types:
            g.add((s, RDF.type, t))
        g.add((s, RDFS.label, Literal(label, lang="en")))
        g.add((s, SKOS.definition, Literal(definition, lang="en")))
        g.add((s, RDFS.isDefinedBy, ONTOLOGY))
        g.add((s, DCTERMS.source, src(source)))
        return s

    def code_list(scheme, label, definition, source, values, tested=False):
        sc = term(scheme, label, definition, source, [SKOS.ConceptScheme])
        for v in values:
            slug, lab, defn = v[0], v[1], v[2]
            c = DS[f"{scheme_path[scheme]}/{slug}"]
            g.add((c, RDF.type, SKOS.Concept))
            g.add((c, SKOS.prefLabel, Literal(lab, lang="en")))
            g.add((c, SKOS.definition, Literal(defn, lang="en")))
            g.add((c, SKOS.notation, Literal(f"{scheme_path[scheme]}/{slug}")))  # its local path (DSBP-DEC-0100)
            g.add((c, SKOS.inScheme, sc))
            g.add((c, SKOS.topConceptOf, sc))
            g.add((sc, SKOS.hasTopConcept, c))
            g.add((c, DCTERMS.source, src(v[4] if tested else source)))
            if tested:
                g.add((c, DS.classificationTest, Literal(v[3], lang="en")))
            if c == DS["measure-nature/market"]:
                g.add((c, DCTERMS.source, src("WH1")))
                g.add((c, SKOS.editorialNote, Literal(
                    "The CFTC defines open interest as the total of outstanding futures and option contracts.",
                    lang="en")))
        return sc

    scheme_path = {"MeasureNature": "measure-nature", "MeasureRole": "measure-role", "Direction": "direction",
                   "ConstructionKind": "construction-kind", "Additivity": "additivity",
                   "ComponentRole": "component-role"}
    code_list("MeasureNature", "measure natures", "The seven natures a measure can have, each with the test that "
              "assigns it. The tests are applied in order, and the first that fits decides.", "WG9", NATURES, True)
    code_list("MeasureRole", "measure roles", "The five roles a measure can play, each with the test that assigns it. "
              "A measure can have several.", "WG6", ROLES, True)
    code_list("Direction", "directions of better", "The directions in which a measure's value is better.", "WG6", DIRECTIONS)
    code_list("ConstructionKind", "construction kinds", "How a measure is built from other measures.", "WG3",
              CONSTRUCTIONS)
    code_list("Additivity", "additivity values", "Whether a measure's values can be summed across its dimensions: across "
              "all, some or none.", "kimball", ADDITIVITY)
    code_list("ComponentRole", "component roles", "The roles a part plays in a measure's calculation.", "WG3",
              COMPONENT_ROLES)
    for local, kind, label, definition, source, dom, rng in TERMS:
        s = term(local, label, definition, source,
                 [OWL.ObjectProperty if kind == "object" else OWL.DatatypeProperty])
        if dom:
            g.add((s, RDFS.domain, DS[dom]))
        if rng:
            # A code-list property ranges over skos:Concept; its scheme is enforced by the shapes, since a scheme is
            # not a class (review round 1).
            g.add((s, RDFS.range, XSD[rng] if kind == "datatype" else SKOS.Concept if rng in CODE_LISTS or rng ==
                   "skos:Concept" else DS[rng]))
    # 1.2's kept terms, moved; the four whose definition changes cite a public source.
    base = load_baseline()
    for local in sorted(set(MODIFIED_TERMS) | KEPT_TERMS):
        old = OLD_NS[local]
        for p, o in base.predicate_objects(old):
            if p in (DCTERMS.bibliographicCitation,) or (local in MODIFIED_TERMS and p in (SKOS.definition, RDFS.domain,
                                                                                            RDFS.range)):
                continue
            if p == SKOS.hasTopConcept or (local == "Measures" and p == SKOS.scopeNote):
                continue  # Replace the predecessor's scheme membership and identifier policy.
            g.add((DS[local], p, d._same_predicate(o) if isinstance(o, URIRef) else o))
        if local in MODIFIED_TERMS:
            g.add((DS[local], SKOS.definition, Literal(MODIFIED_TERMS[local], lang="en")))
            g.add((DS[local], DCTERMS.source, src("WG6" if local != "Measures" else "WG1")))
            if local in ("classificationTest", "classificationReason"):
                g.add((DS[local], RDFS.range, RDF.langString))
        else:
            g.add((DS[local], DCTERMS.bibliographicCitation,
                   Literal("1.2's kpi module, release 1.3.0, kept unchanged", lang="en")))
        g.add((DS[local], RDFS.isDefinedBy, ONTOLOGY))
    g.add((DS.Measures, SKOS.scopeNote, Literal(
        "Each measure has a stable SKOS notation in the form DSBP-M- followed by six digits. The notation stays "
        "the same when the measure's role changes.", lang="en")))
    term("measurePopulation", "measure population",
         "Connects a measure to a published statement about what it counts or leaves out.", "Q28-SIMS1", [OWL.ObjectProperty])
    for side, label, definition in (
        ("includes", "population includes",
         "What the measure counts in the scope described by this record's source."),
        ("excludes", "population excludes",
         "What the measure leaves out in the scope described by this record's source."),
    ):
        method = "Q28-SIMS1" if side == "includes" else "Q28-SIMS2"
        predicate = term(side, label, definition, method, [OWL.DatatypeProperty])
        g.add((predicate, RDFS.range, RDF.langString))
        g.add((predicate, SKOS.scopeNote, Literal(
            "This note records a stated boundary. It does not determine which individual records qualify.", lang="en")))
    g.add((DS.informsProcess, SKOS.scopeNote, Literal(
        "In this module, the processes other than the one the measure is a measure of (isMeasureOf) that use the "
        "measure.", lang="en")))

    # Measures.
    ids = measure_ids()
    rows = ready_measures()
    adopted_keys = {row["key"] for row in adopted_measures()}
    for row in rows:
        if row["key"] in adopted_keys:
            missing_evidence = set(evidence_ids(row["evidence"])) - quotes.keys()
            if missing_evidence:
                raise ValueError(f"{row['key']}: missing adopted measure evidence {sorted(missing_evidence)}")
    keys = {r["key"]: ids[r["key"]] for r in rows if r["key"] in ids}
    missing = [r["key"] for r in rows if r["key"] not in ids]
    if missing:
        raise ValueError(f"ready measures with no notation in measure-ids.csv: {missing}")
    legacy = {r["new_measure"]: r for r in read("legacy-map.csv") if r["old_measure"] in KEEPS_MEANING}
    old_labels = {str(s).rsplit("/", 1)[-1]: str(o) for s, o in base.subject_objects(SKOS.prefLabel)
                  if "/measure/" in str(s)}
    link_rows = [x for x in links(core) if x["measure_key"] in keys]
    pending = []
    used: set[tuple[str, str]] = set()
    problems: list[str] = []
    for r in rows:
        s = m_iri(keys[r["key"]])
        g.add((s, RDF.type, DS.MeasureDefinition))
        g.add((s, RDF.type, SKOS.Concept))
        g.add((s, SKOS.prefLabel, Literal(r["name"], lang="en")))
        definition, _, scope = r["definition"].partition(" Scope: ")
        g.add((s, SKOS.definition, Literal(neutral(definition), lang="en")))
        if neutral(scope):
            g.add((s, SKOS.scopeNote, Literal(neutral(scope), lang="en")))
        g.add((s, SKOS.notation, Literal(keys[r["key"]])))
        g.add((s, SKOS.inScheme, DS.Measures))
        g.add((s, SKOS.topConceptOf, DS.Measures))
        g.add((DS.Measures, SKOS.hasTopConcept, s))
        if r["key"] in legacy and legacy[r["key"]]["old_measure"] not in NO_ALT:
            alt = old_labels[legacy[r["key"]]["old_measure"]]
            if alt.casefold() != r["name"].casefold():
                g.add((s, SKOS.altLabel, Literal(alt, lang="en")))
        g.add((s, DS.unitOfMeasure, Literal(r["unit"])))
        if r["key"] in SCOPE_NOTES:
            g.add((s, SKOS.scopeNote, Literal(SCOPE_NOTES[r["key"]], lang="en")))
        if broken := evidence_rule(r, cited(r, quotes)) + w1_problems(r, cited(r, quotes)):
            raise ValueError("; ".join(broken))
        for q in cited(r, quotes):
            g.add((s, DCTERMS.source, src(q["id"])))
        if all(q["verdict"] == "snippet" for q in cited(r, quotes)):
            g.add((s, SKOS.editorialNote, Literal(
                f"Its evidence is search-result excerpts only, allowed and marked ({DECISION}); each passage is owed "
                "a word-for-word check on the opened page.", lang="en")))
        elif all(opened_earlier(q) for q in cited(r, quotes)):
            g.add((s, SKOS.editorialNote, Literal(
                "Its evidence was quoted from the opened page in an earlier research pass, and the KPI research has "
                "not checked it again.", lang="en")))
        # Nature and roles, each with its reason.
        nat = DS[f"measure-nature/{r['nature']}"]
        g.add((s, DS.measureNature, nat))
        a = BNode(f"{keys[r['key']]}-nature")  # named blank nodes, so the written file is the same on every run
        g.add((s, DS.hasClassification, a))
        g.add((a, DS.classificationValue, nat))
        reason = REASON_FIXES.get((r["key"], r["nature"])) or neutral(r["nature_reason"])
        used.add((r["key"], r["nature"]))
        problems += count_problems(r["key"], reason, len(companies(cited(r, quotes))))
        g.add((a, DS.classificationReason, Literal(reason, lang="en")))
        for role, reason in sorted(role_reasons(r).items()):
            reason = REASON_FIXES.get((r["key"], role)) or reason
            used.add((r["key"], role))
            problems += count_problems(r["key"], reason, len(companies(cited(r, quotes))))
            rv = DS[f"measure-role/{role}"]
            g.add((s, DS.measureRole, rv))
            a = BNode(f"{keys[r['key']]}-role-{role}")
            g.add((s, DS.hasClassification, a))
            g.add((a, DS.classificationValue, rv))
            g.add((a, DS.classificationReason, Literal(reason, lang="en")))
        if r["direction"]:
            g.add((s, DS.directionOfBetter, DS[f"direction/{DIRECTION_OF[r['direction']]}"]))
        g.add((s, DS.constructionKind, DS[f"construction-kind/{r['construction']}"]))
        g.add((s, DS.additivity, DS[f"additivity/{additivity(r['additivity'])}"]))
        if r["additivity"] not in ("additive", "non-additive", "semi-additive"):
            g.add((s, SKOS.scopeNote, Literal(f"Additivity: {r['additivity']}.", lang="en")))
        for i, c in enumerate(components(r, keys), 1):
            n = BNode(f"{keys[r['key']]}-part-{i:02d}")
            g.add((s, DS.hasComponent, n))
            g.add((n, DS.componentRole, DS[f"component-role/{c['role']}"]))
            if "measure" in c:
                g.add((n, DS.componentMeasure, m_iri(c["measure"])))
                g.add((s, DS.hasComponentMeasure, m_iri(c["measure"])))
                if c["qualifier"]:
                    g.add((n, RDFS.comment, Literal(c["qualifier"], lang="en")))
            else:
                g.add((n, DS.componentLabel, Literal(c["label"])))
            if c["coefficient"] is not None:
                g.add((n, DS.coefficient, Literal(c["coefficient"], datatype=XSD.decimal)))
        if r["key"] in FORMULA_OWED:
            g.add((s, SKOS.editorialNote, Literal(
                f"A formula is owed: no quoted row states the equation in {FORMULA_OWED[r['key']]} in full, so the "
                "module gives none yet.", lang="en")))
        elif r["formula"]:
            f = BNode(f"{keys[r['key']]}-formula")
            g.add((s, DS.publicFormula, f))
            g.add((f, DS.expression, Literal(r["formula"])))
            row = FORMULA_SOURCE.get(r["key"])
            if row not in {q["id"] for q in cited(r, quotes)}:
                raise ValueError(f"{r['key']}: its formula names no row it cites (FORMULA_SOURCE)")
            g.add((f, DCTERMS.source, src(row)))
        # Processes.
        mine = [x for x in link_rows if x["measure_key"] == r["key"]]
        prim = [x for x in mine if x["primary"] == "yes"]
        if len(prim) != 1:
            raise ValueError(f"{r['key']}: {len(prim)} primary process links; it needs one")
        for x in mine:
            if not x["process_notation"]:
                g.add((s, SKOS.editorialNote, Literal(
                    f"Waiting link: it will also inform \"{x['gap_process']}\" when the intended link is applied; until then "
                    f"the provisional process, {prim[0]['process_notation']}, remains its "
                    f"is-measure-of link ({DECISION}).", lang="en")))
                pending.append({"measure": keys[r["key"]], "measure_key": r["key"], "link": "informsProcess",
                                "current_process": "", "gap_process": x["gap_process"]})
                continue
            pr = p_iri(x["process_notation"])
            if (pr, SKOS.notation, None) not in core:
                raise ValueError(f"{r['key']}: {x['process_notation']} is not a process of the working core")
            g.add((s, DS.isMeasureOf if x["primary"] == "yes" else DS.informsProcess, pr))
            if x["gap_process"]:
                kind = "is a measure of" if x["primary"] == "yes" else "informs"
                g.add((s, SKOS.editorialNote, Literal(
                    f"Waiting link: the candidate records that it {kind} {x['process_notation']}, pending the link to "
                    f"\"{x['gap_process']}\" ({DECISION}).", lang="en")))
                pending.append({"measure": keys[r["key"]], "measure_key": r["key"],
                                "link": "isMeasureOf" if x["primary"] == "yes" else "informsProcess",
                                "current_process": x["process_notation"], "gap_process": x["gap_process"]})
    population_sources = set()
    quoted_by_measure = {row["key"]: {q["id"] for q in cited(row, quotes)} for row in rows}
    for population in read("populations.csv"):
        key, passages = population["measure"], evidence_ids(population["quote"])
        if (not passages or not set(passages) <= quoted_by_measure.get(key, set())
                or any(quotes[quote]["verdict"] not in QUOTED for quote in passages)):
            raise ValueError(f"{key}: a measure population needs a candidate measure and verified passages")
        measure = m_iri(keys[key])
        source = src(passages[0])
        if any(src(quote) != source for quote in passages):
            raise ValueError(f"{key}: the population passages must come from the same source")
        if (measure, DCTERMS.source, source) not in g or (measure, source) in population_sources:
            raise ValueError(f"{key}: a population source must be cited by the measure and used once")
        if not any(population[side].strip() for side in ("includes", "excludes")):
            raise ValueError(f"{key}: a population record needs at least one stated boundary")
        population_sources.add((measure, source))
        record = BNode(f"{keys[key]}-population-{passages[0].lower()}")
        g.add((measure, DS.measurePopulation, record))
        g.add((record, DCTERMS.source, source))
        for side in ("includes", "excludes"):
            if population[side].strip():
                g.add((record, DS[side], Literal(population[side].strip(), lang="en")))
    # Not to be confused with: 1.2's pairs whose two ends both keep their meaning here.
    for s, o in base.subject_objects(OLD_NS.notToBeConfusedWith):
        a, b = str(s).rsplit("/", 1)[-1], str(o).rsplit("/", 1)[-1]
        sa = next((x for x in rows if legacy.get(x["key"], {}).get("old_measure") == a), None)
        sb = next((x for x in rows if legacy.get(x["key"], {}).get("old_measure") == b), None)
        if sa and sb:
            g.add((m_iri(keys[sa["key"]]), DS.notToBeConfusedWith, m_iri(keys[sb["key"]])))
    if text_errors := module_text_problems(g):
        raise ValueError("the module's own text: " + "; ".join(text_errors[:20]))
    if unused := set(REASON_FIXES) - used:
        raise ValueError(f"REASON_FIXES entries that match no classification: {sorted(unused)}")
    if problems:
        raise ValueError("; ".join(problems))
    return g, pending


def module_text_problems(g: rdflib.Graph) -> list[str]:
    """Check working text separately from bibliographic metadata."""
    records = set(g.subjects(RDF.type, DCTERMS.BibliographicResource))
    errors = [f"{s} {p}: {x}" for s, p, o in g if isinstance(o, Literal) and s not in records
              and p != DCTERMS.bibliographicCitation for x in text_problems(str(o))]
    errors.extend(f"{source} {DCTERMS.hasVersion}: access or working note in the publication version"
                  for source in records for version in g.objects(source, DCTERMS.hasVersion)
                  if VERSION_WORKING_NOTE.search(str(version)))
    return errors


def load_baseline() -> rdflib.Graph:
    return d.load(BASELINE)


# ---------------------------------------------------------------------------------------------------------------------
def build_shapes() -> rdflib.Graph:
    g = rdflib.Graph()
    g.bind("sh", SH)
    g.bind("dsbp", DS)
    g.bind("shp", SHAPES_NS)
    ttl = f"""
@prefix sh: <{SH}> . @prefix dsbp: <{DS}> . @prefix shp: <{SHAPES_NS}> .
@prefix skos: <{SKOS}> . @prefix xsd: <{XSD}> . @prefix dcterms: <{DCTERMS}> .
shp:Measure a sh:NodeShape ; sh:targetClass dsbp:MeasureDefinition ;
  sh:targetSubjectsOf dsbp:isMeasureOf , dsbp:measureNature , dsbp:measureRole ;
  sh:property [ sh:path skos:prefLabel ; sh:minCount 1 ; sh:maxCount 1 ] ,
    [ sh:path skos:definition ; sh:minCount 1 ; sh:maxCount 1 ] ,
    [ sh:path skos:notation ; sh:minCount 1 ; sh:maxCount 1 ; sh:pattern "^DSBP-M-[0-9]{{6}}$" ] ,
    [ sh:path dcterms:source ; sh:minCount 1 ] ,
    [ sh:path dsbp:unitOfMeasure ; sh:minCount 1 ; sh:maxCount 1 ] ,
    [ sh:path dsbp:measureNature ; sh:minCount 1 ; sh:maxCount 1 ; sh:node shp:NatureValue ] ,
    [ sh:path dsbp:measureRole ; sh:minCount 1 ; sh:node shp:RoleValue ] ,
    [ sh:path dsbp:constructionKind ; sh:minCount 1 ; sh:maxCount 1 ;
      sh:in ( <{DS}construction-kind/base> <{DS}construction-kind/aggregate> <{DS}construction-kind/ratio>
              <{DS}construction-kind/derived> ) ] ,
    [ sh:path dsbp:additivity ; sh:minCount 1 ; sh:maxCount 1 ;
      sh:in ( <{DS}additivity/additive> <{DS}additivity/semi-additive> <{DS}additivity/non-additive> ) ] ,
    [ sh:path dsbp:directionOfBetter ; sh:maxCount 1 ;
      sh:in ( <{DS}direction/higher-is-better> <{DS}direction/lower-is-better> <{DS}direction/within-range> ) ] ,
    [ sh:path dsbp:isMeasureOf ; sh:minCount 1 ; sh:maxCount 1 ; sh:node shp:Process ] ,
    [ sh:path dsbp:informsProcess ; sh:minCount 0 ; sh:node shp:Process ] ,
    [ sh:path dsbp:hasComponent ; sh:minCount 0 ; sh:node shp:Component ] ,
    [ sh:path dsbp:publicFormula ; sh:maxCount 1 ; sh:node shp:Formula ] ,
    [ sh:path dsbp:hasClassification ; sh:minCount 0 ; sh:node shp:Classification ] ,
    [ sh:path dsbp:hasComponentMeasure ; sh:minCount 0 ] ,
    [ sh:path dsbp:measurePopulation ; sh:minCount 0 ] ,
    [ sh:path dsbp:notToBeConfusedWith ; sh:minCount 0 ] ;
  sh:sparql shp:typicalKpiDirection , shp:marketNotKpi , shp:classifiedWithReason , shp:baseNoComponents ,
    shp:ratioParts , shp:derivedNotOneRatio , shp:aggregateOneInput , shp:shortcutMatches , shp:noComponentLoop ,
    shp:oneLinkPerProcess .
shp:MeasureList a sh:NodeShape ; sh:targetNode dsbp:Measures ; sh:sparql shp:membersAreMeasures .
shp:membersAreMeasures a sh:SPARQLConstraint ; sh:message "Every member of the measure list is a measure definition" ;
  sh:select '''SELECT $this ?m WHERE {{ ?m <{SKOS}inScheme> $this .
    FILTER NOT EXISTS {{ ?m a <{DS}MeasureDefinition> }} }}''' .
shp:derivedNotOneRatio a sh:SPARQLConstraint ;
  sh:message "A derived measure is not one ratio: its parts are not just one numerator and one denominator" ;
  sh:select '''SELECT $this WHERE {{ $this <{DS}constructionKind> <{DS}construction-kind/derived> ;
    <{DS}hasComponent> ?n , ?d . ?n <{DS}componentRole> <{DS}component-role/numerator> .
    ?d <{DS}componentRole> <{DS}component-role/denominator> .
    FILTER NOT EXISTS {{ $this <{DS}hasComponent> ?o . FILTER (?o != ?n && ?o != ?d) }} }}''' .
shp:aggregateOneInput a sh:SPARQLConstraint ;
  sh:message "An aggregate with components sums or averages one input: one part, in the aggregated-input role" ;
  sh:select '''SELECT $this WHERE {{ $this <{DS}constructionKind> <{DS}construction-kind/aggregate> ;
    <{DS}hasComponent> ?a .
    FILTER (NOT EXISTS {{ ?a <{DS}componentRole> <{DS}component-role/aggregated-input> }}
      || EXISTS {{ $this <{DS}hasComponent> ?b . FILTER (?a != ?b) }}) }}''' .
shp:NatureValue a sh:NodeShape ; sh:property [ sh:path skos:inScheme ; sh:hasValue dsbp:MeasureNature ] .
shp:RoleValue a sh:NodeShape ; sh:property [ sh:path skos:inScheme ; sh:hasValue dsbp:MeasureRole ] .
shp:Process a sh:NodeShape ; sh:property [ sh:path dsbp:taxonomyLevel ; sh:minCount 1 ] .
shp:Component a sh:NodeShape ;
  sh:property [ sh:path dsbp:coefficient ; sh:minCount 0 ] ,
    [ sh:path dsbp:componentRole ; sh:minCount 1 ; sh:maxCount 1 ;
      sh:node [ sh:property [ sh:path skos:inScheme ; sh:hasValue dsbp:ComponentRole ] ] ] ;
  sh:xone ( [ sh:property [ sh:path dsbp:componentMeasure ; sh:minCount 1 ; sh:maxCount 1 ;
                            sh:class dsbp:MeasureDefinition ] ;
              sh:property [ sh:path dsbp:componentLabel ; sh:maxCount 0 ] ]
            [ sh:property [ sh:path dsbp:componentLabel ; sh:minCount 1 ; sh:maxCount 1 ] ;
              sh:property [ sh:path dsbp:componentMeasure ; sh:maxCount 0 ] ] ) .
shp:Formula a sh:NodeShape ;
  sh:property [ sh:path dsbp:expression ; sh:minCount 1 ; sh:maxCount 1 ] , [ sh:path dcterms:source ; sh:minCount 1 ] .
shp:Classification a sh:NodeShape ;
  sh:property [ sh:path dsbp:classificationTest ; sh:minCount 0 ] ,
    [ sh:path dsbp:classificationValue ; sh:minCount 1 ; sh:maxCount 1 ] ,
    [ sh:path dsbp:classificationReason ; sh:minCount 1 ; sh:maxCount 1 ; sh:minLength 10 ] .
shp:typicalKpiDirection a sh:SPARQLConstraint ; sh:message "A typical KPI states its direction of better" ;
  sh:select '''SELECT $this WHERE {{ $this <{DS}measureRole> <{DS}measure-role/typical-kpi> .
    FILTER NOT EXISTS {{ $this <{DS}directionOfBetter> ?d }} }}''' .
shp:marketNotKpi a sh:SPARQLConstraint ; sh:message "A market measure never has the typical-KPI role" ;
  sh:select '''SELECT $this WHERE {{ $this <{DS}measureNature> <{DS}measure-nature/market> ;
    <{DS}measureRole> <{DS}measure-role/typical-kpi> }}''' .
shp:classifiedWithReason a sh:SPARQLConstraint ;
  sh:message "Each nature and role has exactly one classification record, and each record is a nature or role" ;
  sh:select '''SELECT $this ?value WHERE {{
      {{ $this <{DS}measureNature>|<{DS}measureRole> ?value .
         FILTER NOT EXISTS {{ $this <{DS}hasClassification>/<{DS}classificationValue> ?value }} }}
      UNION {{ $this <{DS}hasClassification> ?a , ?b . ?a <{DS}classificationValue> ?value .
         ?b <{DS}classificationValue> ?value . FILTER (?a != ?b) }}
      UNION {{ $this <{DS}hasClassification>/<{DS}classificationValue> ?value .
         FILTER NOT EXISTS {{ $this <{DS}measureNature>|<{DS}measureRole> ?value }} }} }}''' .
shp:baseNoComponents a sh:SPARQLConstraint ; sh:message "A base measure has no components" ;
  sh:select '''SELECT $this WHERE {{ $this <{DS}constructionKind> <{DS}construction-kind/base> ;
    <{DS}hasComponent> ?c }}''' .
shp:ratioParts a sh:SPARQLConstraint ;
  sh:message "A ratio with components has exactly one numerator and one denominator, and is non-additive" ;
  sh:select '''SELECT $this WHERE {{ $this <{DS}constructionKind> <{DS}construction-kind/ratio> .
    {{ $this <{DS}hasComponent> ?any .
       FILTER NOT EXISTS {{ $this <{DS}hasComponent>/<{DS}componentRole> <{DS}component-role/numerator> }} }}
    UNION {{ $this <{DS}hasComponent> ?any .
       FILTER NOT EXISTS {{ $this <{DS}hasComponent>/<{DS}componentRole> <{DS}component-role/denominator> }} }}
    UNION {{ $this <{DS}hasComponent> ?a , ?b . ?a <{DS}componentRole> ?role . ?b <{DS}componentRole> ?role .
       FILTER (?a != ?b && ?role IN (<{DS}component-role/numerator>, <{DS}component-role/denominator>)) }}
    UNION {{ FILTER NOT EXISTS {{ $this <{DS}additivity> <{DS}additivity/non-additive> }} }} }}''' .
shp:shortcutMatches a sh:SPARQLConstraint ;
  sh:message "hasComponentMeasure names exactly the measures the component records name" ;
  sh:select '''SELECT $this ?m WHERE {{
      {{ $this <{DS}hasComponentMeasure> ?m .
         FILTER NOT EXISTS {{ $this <{DS}hasComponent>/<{DS}componentMeasure> ?m }} }}
      UNION {{ $this <{DS}hasComponent>/<{DS}componentMeasure> ?m .
         FILTER NOT EXISTS {{ $this <{DS}hasComponentMeasure> ?m }} }} }}''' .
shp:noComponentLoop a sh:SPARQLConstraint ; sh:message "Component links never loop back to the measure" ;
  sh:select '''SELECT $this WHERE {{ $this <{DS}hasComponentMeasure>+ $this }}''' .
shp:PopulationRecord a sh:NodeShape ;
  sh:targetObjectsOf dsbp:measurePopulation ;
  sh:targetSubjectsOf dsbp:includes, dsbp:excludes ;
  sh:nodeKind sh:BlankNodeOrIRI ;
  sh:property [ sh:path [ sh:inversePath dsbp:measurePopulation ] ;
                sh:minCount 1 ; sh:maxCount 1 ; sh:class dsbp:MeasureDefinition ] ,
              [ sh:path <{DCTERMS.source}> ; sh:nodeKind sh:IRI ; sh:minCount 1 ; sh:maxCount 1 ] ,
              [ sh:path dsbp:includes ; sh:datatype <{RDF.langString}> ; sh:languageIn ("en") ; sh:maxCount 1 ; sh:pattern "\\\\S" ] ,
              [ sh:path dsbp:excludes ; sh:datatype <{RDF.langString}> ; sh:languageIn ("en") ; sh:maxCount 1 ; sh:pattern "\\\\S" ] ;
  sh:or ( [ sh:property [ sh:path dsbp:includes ; sh:minCount 1 ] ]
          [ sh:property [ sh:path dsbp:excludes ; sh:minCount 1 ] ] ) ;
  sh:sparql [
    sh:message "A measure cites the population source and has only one population record per source" ;
    sh:select '''SELECT $this WHERE {{
      ?measure <{DS.measurePopulation}> $this .
      $this <{DCTERMS.source}> ?source .
      FILTER (NOT EXISTS {{ ?measure <{DCTERMS.source}> ?source }}
        || EXISTS {{
          ?measure <{DS.measurePopulation}> ?other .
          ?other <{DCTERMS.source}> ?source .
          FILTER (?other != $this)
        }})
    }}'''
  ] .
shp:oneLinkPerProcess a sh:SPARQLConstraint ;
  sh:message "A measure does not both measure and inform the same process" ;
  sh:select '''SELECT $this ?p WHERE {{ $this <{DS}isMeasureOf> ?p ; <{DS}informsProcess> ?p }}''' .
"""
    g.parse(data=ttl, format="turtle")
    return g


# ---------------------------------------------------------------------------------------------------------------------
def term_rows(base: rdflib.Graph) -> list[dict]:
    ids = measure_ids()
    ready = {r["key"] for r in ready_measures()}
    out = []
    legacy = {r["old_measure"]: r for r in read("legacy-map.csv")}
    for t in sorted(d.module_terms(base, OLD_NS), key=str):
        if str(t) in d.KPI_POPULATION_TERMS:
            owned = str(t).rsplit("/", 1)[-1] in {"includes", "excludes"}
            out.append({"baseline_iri": str(t), "new_iri": d.moved_iri(str(t)) if owned else "",
                        "status": "modified" if owned else "excluded",
                        "note": (f"The boundary moves from the measure to its published population record. The label and definition identify that scope. The text uses an English language tag, with ownership checked by SHACL ({POPULATION_DECISION})." if owned
                                 else f"The population record cites its published source with dcterms:source ({POPULATION_DECISION}).")})
            continue
        local = str(t)[len(str(OLD_NS)):]
        if local.startswith("measure/"):
            slug = local.split("/", 1)[1]
            r = legacy[slug]
            succ = r["new_measure"]
            succ_id = ids.get(succ) if succ in ready else None
            if slug in KEEPS_MEANING:
                status = "relabeled" if r["disposition"] == "relabeled" else "modified"
                out.append({"baseline_iri": str(t), "new_iri": str(m_iri(succ_id)), "status": status,
                            "note": f"measure; {r['reason']} Neutral ID {succ_id} (KPI-S-1; {DECISION})"})
            else:
                why = {"held": "held: it fails the evidence rule today and returns as a new measure when sourced",
                       "excluded": "excluded", "merged": "merged into its successor, which counts something wider",
                       "modified": "replaced: its successor counts something different"}[r["disposition"]]
                tail = f"; successor {succ_id} ({succ})" if succ_id else ""
                out.append({"baseline_iri": str(t), "new_iri": "", "status": "excluded",
                            "note": f"measure; {why}. {r['reason']}{tail} ({DECISION})"})
        elif local.startswith("measure-kind/"):
            out.append({"baseline_iri": str(t), "new_iri": "", "status": "excluded", "note": f"{KIND_NOTE} ({DECISION})"})
        elif local.startswith("persona/"):
            out.append({"baseline_iri": str(t), "new_iri": "", "status": "excluded",
                        "note": f"{PERSONA_NOTE} ({DECISION})"})
        elif local in MODIFIED_TERMS:
            note = ("The scheme uses neutral SKOS notations that stay stable when a role changes." if local == "Measures"
                    else "The definition changes for the nature-and-role model.")
            out.append({"baseline_iri": str(t), "new_iri": d.moved_iri(str(t)), "status": "modified",
                        "note": f"{note} ({DECISION}; decision pack 2, TECH-Q-5 for the two classification terms)"})
        elif local in KEPT_TERMS:
            out.append({"baseline_iri": str(t), "new_iri": d.moved_iri(str(t)), "status": "retained",
                        "note": f"moved to the new namespace with its local path; label, definition and range kept "
                                f"({DECISION})"})
        elif local in EXCLUDED_TERMS:
            out.append({"baseline_iri": str(t), "new_iri": "", "status": "excluded",
                        "note": f"{EXCLUDED_TERMS[local]} ({DECISION})"})
        else:
            raise ValueError(f"{t}: no disposition")
    for s in sorted(d.source_records(base), key=str):
        out.append({"baseline_iri": str(s), "new_iri": "", "status": "excluded", "note": f"{SOURCE_NOTE} ({DECISION})"})
    return out


def approved(module: rdflib.Graph) -> list[str]:
    """Approve candidate subjects. The term map accounts for removed comparison keys."""
    return sorted({str(s) for s in module.subjects() if isinstance(s, URIRef)})


def file_rows() -> list[dict]:
    """The kpi rows of the files map: 1.2's files about the kpi module and its population helper, with what batch
    B35 built for each, in the columns of the full files map's draft (wave 1). The count columns stay empty."""
    ba = "business_architecture/ontology"
    kpi = "ds_business_process/ontology/kpi"
    batch = "ds_business_process/batches/B35-kpi-module"
    built = f"{DECISION} (built by batch B35)"
    later = f"{DECISION}; not built by batch B35: written with the module's first release (Step 10)"
    guide = f"{DECISION}; module guide rendered by scripts/build_docs_html.py"
    population_basis = f"{POPULATION_DECISION}, owner approved"
    built_population = f"{POPULATION_DECISION}; implementation of the approved scope (built by batch B35)"
    population_guide = f"{POPULATION_DECISION}; implementation of the approved scope; module guide rendered by scripts/build_docs_html.py"
    history = "owner's card of 2026-12-02 (HC-3): \"Exclude, note the predecessor\""
    rows = [
        (f"{ba}/kpi/README.html", "migrate-generalized", "rebuilt", f"{kpi}/README.html", "the module's guide, "
         "regenerated from the Markdown", guide),
        (f"{ba}/kpi/README.md", "migrate-generalized", "generalized", f"{kpi}/README.md", "the module's guide", guide),
        (f"{ba}/kpi/build_measures.py", "superseded", "excluded", f"{batch}/build_candidate.py",
         "the batch script builds the module from the research tables", built),
        (f"{ba}/kpi/change-notes.csv", "superseded", "excluded", f"{kpi}/CHANGELOG.md",
         "1.2's notes on its own measures' changes; the new change log names 1.2 and the migration map", built),
        (f"{ba}/kpi/identifier-notes.csv", "superseded", "excluded", f"ds_business_process/migration/{MODULE}-measure-ids.csv",
         "1.2's notes on its company measure codes; measures now take neutral IDs", built),
        (f"{ba}/kpi/measure-classification.csv", "superseded", "excluded", f"{batch}/inputs/measures.csv",
         "1.2's kinds; nature, roles and reasons are in the research table the batch reads", built),
        (f"{ba}/kpi/measure-details.csv", "superseded", "excluded", f"{batch}/inputs/measures.csv",
         "1.2's measure details; the research table holds the new ones", built),
        (f"{ba}/kpi/measure-identifiers.csv", "superseded", "excluded", f"ds_business_process/migration/{MODULE}-measure-ids.csv",
         "1.2's company measure codes; the neutral IDs replace them", built),
        (f"{ba}/kpi/measure-sources.csv", "superseded", "excluded", f"{batch}/quotes.csv",
         "1.2's internal sources; the batch's quotes cite public ones", built),
        (f"{ba}/kpi/measures.ttl", "superseded", "excluded", f"{kpi}/kpi.ttl", "the measures are in the module", built),
        (f"{ba}/kpi/personas.csv", "exclude", "excluded", "", "four planning personas tied to one team's tools; "
         "company layer", "decision pack 2, personas"),
        (f"{ba}/kpi/shapes.ttl", "superseded", "excluded", f"{kpi}/kpi-shapes.ttl", "the module's shapes", built),
        (f"{ba}/kpi/test_measures.py", "superseded", "excluded", f"{batch}/test_b35_kpi_module.py",
         "the batch test checks the module", built),
        (f"{ba}/kpi/vocabulary.ttl", "superseded", "excluded", f"{kpi}/kpi.ttl", "its terms are in the module", built),
        (f"{ba}/population/README.md", "migrate-generalized", "generalized", f"{kpi}/README.md",
         "Read the public population guidance in the KPI guide.", population_guide),
        (f"{ba}/population/README.html", "migrate-generalized", "rebuilt", f"{kpi}/README.html",
         "Read the rendered KPI guide with population guidance.", population_guide),
        (f"{ba}/population/build_population.py", "superseded", "excluded", f"{batch}/build_candidate.py",
         "The KPI builder validates and emits source-scoped population records.", built_population),
        (f"{ba}/population/population.csv", "exclude", "excluded", "",
         "All eight rows describe company measures or their reviewed implementation boundaries. Keep them in the company layer.",
         population_basis),
        (f"{ba}/population/population.ttl", "exclude", "excluded", "",
         "The generated company population graph stays with those eight records.",
         population_basis),
        (f"{ba}/population/test_population.py", "superseded", "excluded", f"{batch}/test_b35_kpi_module.py",
         "The batch tests verify public boundaries, source pairing and the migration dispositions.", built_population),
        (f"{ba}/population/vocabulary.ttl", "superseded", "excluded", f"{kpi}/kpi.ttl",
         "The KPI module carries the published population terms. The term map records the old evidence string.", built_population),
        (f"{ba}/regression/queries/q28-population.rq", "superseded", "excluded",
         "ds_business_process/regression/queries/q28-measure-population.rq",
         "The query retrieves the included and excluded populations from the same published source record.", built_population),
        (f"{ba}/releases/kpi/CHANGELOG.md", "superseded", "excluded", "", "1.2's cumulative change log of the module; "
         "release history", history),
    ]
    for name, target, kind in (("CHANGELOG.md", f"{kpi}/CHANGELOG.md", built), ("catalog.ttl", f"{kpi}/catalog.ttl",
                               later), ("kpi.jsonld", f"{kpi}/kpi.jsonld", later), ("kpi.ttl", f"{kpi}/kpi.ttl", built),
                               ("manifest.json", f"{kpi}/manifest.json", built),
                               ("shapes.ttl", f"{kpi}/kpi-shapes.ttl", built)):
        rows.append((f"{ba}/releases/kpi/1.3.0/{name}", "migrate-generalized", "rebuilt", target,
                     "the package file, written again from evidence", kind))
    prev = REPO / "business_architecture" / "ontology" / "releases" / "previous" / "kpi"
    for p in sorted(prev.rglob("*")) if prev.exists() else []:
        if p.is_file():
            rows.append((p.relative_to(REPO).as_posix(), "superseded", "excluded", "",
                         "an earlier kpi release of 1.2; release history", history))
    for q in ("q13a-measure-vs-report", "q13b-only-measures-have-kinds", "q14a-may-become-a-number",
              "q27-measure-definitions", "q30-comparisons-are-views", "q32-crack-is-not", "q33-informs-process",
              "q36-the-crack"):
        succ = {"q13a-measure-vs-report": "q13c-measure-natures", "q13b-only-measures-have-kinds": "q13c-measure-natures",
                "q14a-may-become-a-number": "q34b-measure-components", "q27-measure-definitions": "q27b-typical-kpis",
                "q30-comparisons-are-views": "q13c-measure-natures", "q32-crack-is-not": "q32b-crack-is-not",
                "q33-informs-process": "q33b-measure-of-process", "q36-the-crack": "q32b-crack-is-not"}[q]
        rows.append((f"{ba}/regression/queries/{q}.rq", "superseded", "excluded",
                     f"ds_business_process/regression/queries/{succ}.rq",
                     "it reads 1.2's kinds, which nature and roles replace; the new query asks the question of the "
                     "new model", built))
    return [dict(zip(FILE_COLUMNS, r)) | {c: "" for c in COUNT_COLUMNS} for r in sorted(rows)]


# ---------------------------------------------------------------------------------------------------------------------
PREFIX = f"PREFIX dsbp: <{DS}>\nPREFIX skos: <{SKOS}>\n"
QUERY_TEXT = {
    "q13c-measure-natures": "# CQ 13 and 56: how many measures each nature holds; every measure has exactly one.\n"
        + PREFIX + "SELECT ?nature (COUNT(?m) AS ?measures) WHERE { ?m a dsbp:MeasureDefinition ; "
        "dsbp:measureNature ?nature } GROUP BY ?nature",
    "q27b-typical-kpis": "# CQ 27 and 56: the measures that play the typical-KPI role, with the direction in which "
        "each is better.\n" + PREFIX + "SELECT ?notation ?direction WHERE { ?m dsbp:measureRole "
        "<https://w3id.org/ds-bp/ontology/measure-role/typical-kpi> ; skos:notation ?notation ; dsbp:directionOfBetter "
        "?direction }",
    "q28-measure-population": "# CQ 28: what each cited boundary states the measure includes or excludes.\n"
        + PREFIX + f"PREFIX dcterms: <{DCTERMS}>\n" + """SELECT ?notation ?source ?includes ?excludes WHERE {
  ?measure a dsbp:MeasureDefinition ; skos:notation ?notation ; dsbp:measurePopulation ?record .
  ?record dcterms:source ?source .
  OPTIONAL { ?record dsbp:includes ?includes }
  OPTIONAL { ?record dsbp:excludes ?excludes }
}""",
    "q32b-crack-is-not": "# CQ 32 and 36: what the crack spread is not to be confused with.\n" + PREFIX
        + "SELECT ?other WHERE { ?crack skos:prefLabel \"Crack spread\"@en ; dsbp:notToBeConfusedWith ?other }",
    "q33b-measure-of-process": "# CQ 33 and the owner's ruling of 2026-12-02: the process each measure is a measure "
        "of.\n" + PREFIX + "SELECT ?notation ?process WHERE { ?m dsbp:isMeasureOf ?process ; skos:notation ?notation }",
    "q33c-waiting-links": "# Decision pack 4, K-1: measures with a process link that awaits re-pointing.\n" + PREFIX + "SELECT DISTINCT ?notation WHERE { ?m skos:notation ?notation ; "
        "skos:editorialNote ?n FILTER STRSTARTS(STR(?n), \"Waiting link\") }",
    "q34b-measure-components": "# CQ 14 and 34: each measure that is built from other measures, its parts and "
        "their roles.\n" + PREFIX + "SELECT DISTINCT ?notation ?part ?role WHERE { ?m skos:notation ?notation ; "
        "dsbp:hasComponent ?c . ?c dsbp:componentMeasure ?p ; dsbp:componentRole ?role . ?p skos:notation ?part }",
}


def expected_answers(pending: list[dict], core: rdflib.Graph) -> dict[str, list[tuple]]:
    """Each query's expected rows, computed from the research tables, not from the module, so that check V9 compares
    the module with its inputs."""
    ids = measure_ids()
    rows = ready_measures()
    keys = {r["key"]: ids[r["key"]] for r in rows}
    nat: dict[str, int] = {}
    for r in rows:
        nat[r["nature"]] = nat.get(r["nature"], 0) + 1
    out = {"q13c-measure-natures": [(f"{DS}measure-nature/{k}", str(v)) for k, v in sorted(nat.items())],
           "q27b-typical-kpis": sorted((keys[r["key"]], f"{DS}direction/{DIRECTION_OF[r['direction']]}")
                                       for r in rows if "typical KPI" in r["roles"])}
    crack = next(r for r in rows if r["name"] == "Crack spread")
    legacy = {r["old_measure"]: r["new_measure"] for r in read("legacy-map.csv") if r["old_measure"] in KEEPS_MEANING}
    base = load_baseline()
    others = set()
    for s, o in base.subject_objects(OLD_NS.notToBeConfusedWith):
        a, b = str(s).rsplit("/", 1)[-1], str(o).rsplit("/", 1)[-1]
        if legacy.get(a) == crack["key"] and b in legacy and legacy[b] in keys:
            others.add(str(m_iri(keys[legacy[b]])))
    quotes = read_quotes()
    out["q28-measure-population"] = sorted(
        (keys[row["measure"]], quotes[evidence_ids(row["quote"])[0]]["url"], row["includes"].strip(), row["excludes"].strip())
        for row in read("populations.csv")
    )
    out["q32b-crack-is-not"] = sorted((x,) for x in others)
    out["q33b-measure-of-process"] = sorted((keys[x["measure_key"]], str(p_iri(x["process_notation"])))
                                            for x in links(core) if x["primary"] == "yes" and x["measure_key"] in {r["key"] for r in rows})
    out["q33c-waiting-links"] = sorted({(p["measure"],) for p in pending})
    comp = set()
    for r in rows:
        for c in components(r, keys):
            if "measure" in c:
                comp.add((keys[r["key"]], c["measure"], f"{DS}component-role/{c['role']}"))
    out["q34b-measure-components"] = sorted(comp)
    return out


def pending_row(p: dict, table: dict[str, dict]) -> dict:
    """A waiting link as decision pack 4, K-1, lists it: the measure, its link and current process, and the proposed
    target by name, with the ID, level and parent the research proposes for it."""
    e = table[p["gap_process"].casefold()]
    if p["gap_process"] in NO_PROPOSAL:
        return {**p, "proposed_id": "", "proposed_level": "", "proposed_parent": "",
                "proposal": "none: decision pack 4, K-2, proposes no process"}
    if not e["level"] or not e["parent"]:
        raise ValueError(f"{p['measure_key']}: the target {p['gap_process']!r} has no proposed level or parent")
    return {**p, "proposed_id": e["id"], "proposed_level": e["level"], "proposed_parent": e["parent"], "proposal": ""}


def with_parent_status(rows: list[dict], core: rdflib.Graph) -> list[dict]:
    """Where each target's parent is: in the core, among the targets in this file, or proposed
    elsewhere in the research and in neither yet; a "(proposed ID)" in the parent's name moves to the status."""
    core_labels = {str(label).casefold(): str(label) for entity, _ in core.subject_objects(DS.taxonomyLevel)
                   for label in core.objects(entity, SKOS.prefLabel)}
    missing = {row["gap_process"].casefold(): row["gap_process"] for row in rows}
    out = []
    for row in rows:
        parent, proposed = proposed_parent(row["proposed_parent"])
        folded = parent.casefold()
        if folded in core_labels:
            parent, status = core_labels[folded], "core"
        elif folded in missing:
            parent, status = missing[folded], "target in this file"
        elif parent:
            status = "proposed elsewhere" + (f" ({proposed})" if proposed else "") + ", in neither the core nor this file"
        else:
            status = ""
        out.append({**row, "proposed_parent": parent, "parent_status": status})
    return out


HEADERS = {"q13c-measure-natures": ["nature", "measures"], "q27b-typical-kpis": ["notation", "direction"],
           "q28-measure-population": ["notation", "source", "includes", "excludes"],
           "q32b-crack-is-not": ["other"], "q33b-measure-of-process": ["notation", "process"],
           "q33c-waiting-links": ["notation"], "q34b-measure-components": ["notation", "part", "role"]}


def csv_text(columns: list[str], rows: list) -> str:
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(columns)
    w.writerows(rows)
    return buf.getvalue()


def dict_csv(columns: list[str], rows: list[dict]) -> str:
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=columns, lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return buf.getvalue()


EIA_PRODUCTION_KEYS = {"eia-819-fuel-ethanol-production-volume", "eia-819-operable-fuel-ethanol-production-capacity"}
EIA_SHIPMENT_KEY = "eia-819-fuel-ethanol-plant-shipments"


def eia_decisions(rows):
    keys = {row["key"] for row in rows}
    decisions = []
    if EIA_PRODUCTION_KEYS & keys:
        decisions.append(FUEL_ETHANOL_DECISION)
    if EIA_SHIPMENT_KEY in keys:
        decisions.extend((FUEL_ETHANOL_SHIPMENT_DECISION, DISPATCH_BOUNDARY_DECISION))
    return decisions


def manifest(module_text: bytes, shapes_text: bytes, triples: int, counts: dict, rows: list[dict]) -> str:
    data = {
        "module": MODULE, "version": "1.0.0", "release_candidate": True, "released": False,
        "ontology_iri": str(ONTOLOGY),
        "ontology_iri_status": "provisional: the release batch settles it with the core's own IRI, and changes the "
                               "module, the shapes prefix and the approved list together",
        "requires": {"core": {"path": "ds_business_process/ontology/core/core.ttl",
                              "version": "the working core; no release yet, so no version or checksum to pin"},
                     "party": {"path": "ds_business_process/ontology/party/party.ttl",
                               "version": "the working party module",
                               "purpose": "public source records"}},
        "baseline": {"module": MODULE, "version": "1.3.0",
                     "path": "business_architecture/ontology/releases/kpi/1.3.0/kpi.ttl"},
        "decisions": [DECISION, POPULATION_DECISION, VOLUME_DECISION, WORKFORCE_LOADING_DECISION,
                      VOLUME_BOUNDARY_DECISION, PURCHASE_SCOPE_DECISION, PURCHASE_EVIDENCE_DECISION, FOREIGN_CRUDE_DECISION,
                      *eia_decisions(rows)],
        "questions": {"13": ["q13c-measure-natures"], "27": ["q27b-typical-kpis"], "28": ["q28-measure-population"], "32": ["q32b-crack-is-not"],
                      "33": ["q33b-measure-of-process", "q33c-waiting-links"], "34": ["q34b-measure-components"]},
        "measures": counts,
        "release_gate": "the release fails while pending-repoint.csv in batch B35 holds a row, unless the owner "
                        "declined the process it waits for (decision pack 4, K-1).",
        "quotations": "B35's quotes.csv, opened-rows.csv, population-method.csv, rechecked-rows.csv, volume-evidence.csv, "
                      "volume-context.csv, eia-856-evidence.csv, eia-819-evidence.csv and workforce-and-loading-evidence.csv stay outside "
                      "the package. Publisher terms govern the quoted passages.",
        "triples": triples, "approved_by": None,
        "files": {f"{MODULE}-shapes.ttl": hashlib.sha256(shapes_text).hexdigest(),
                  f"{MODULE}.ttl": hashlib.sha256(module_text).hexdigest()},
    }
    return json.dumps(data, indent=2) + "\n"


def counts(rows: list[dict], pending: list[dict]) -> dict:
    c = {"ready": len(rows), "typical_kpi": sum("typical KPI" in r["roles"] for r in rows),
         "waiting_links": len(pending), "measures_waiting": len({p["measure"] for p in pending})}
    for r in rows:
        c[f"nature_{r['nature']}"] = c.get(f"nature_{r['nature']}", 0) + 1
    return dict(sorted(c.items()))


def changelog(c: dict, rows: list[dict]) -> str:
    notes = (
        "# Change log: kpi module\n\n"
        "Predecessor: the kpi module of KPI Store 1.2, release 1.3.0 "
        "(`business_architecture/ontology/releases/kpi/1.3.0/`); `ds_business_process/migration/kpi-term-map.csv` "
        "pairs each of its terms with its successor or the reason it left.\n\n"
        "## 1.0.0 (candidate, not released)\n\n"
        f"- {c['ready']} measure definitions built from downstream industry evidence, each with one nature, one or "
        f"more roles and a reason for each; {c['typical_kpi']} play the typical-KPI role ({DECISION}).\n"
        "- Each measure is a measure of one process of the core; "
        f"{c['measures_waiting']} measures have {c['waiting_links']} links that await re-pointing "
        "(decision pack 4, K-1).\n"
        "- 1.2's measure kinds, planning personas, KPI-candidate flag and company measure codes leave the module.\n"
        f"- The population profile records published inclusions and exclusions ({POPULATION_DECISION}).\n"
        f"- The catalogue reserves the draft contract commitment ID ({VOLUME_BOUNDARY_DECISION}). "
        f"The broad unrelated-seller purchase volume keeps its draft ID and stays outside the active catalogue "
        f"pending exact-scope evidence ({PURCHASE_EVIDENCE_DECISION}).\n"
        f"- The catalogue adds reported direct nonaffiliated foreign crude acquisitions for U.S. import ({FOREIGN_CRUDE_DECISION}).\n")
    decisions = eia_decisions(rows)
    if FUEL_ETHANOL_DECISION in decisions:
        notes += f"- The catalogue adds reported fuel ethanol production volume and operable production capacity ({FUEL_ETHANOL_DECISION}).\n"
    if FUEL_ETHANOL_SHIPMENT_DECISION in decisions:
        notes += (
            f"- The catalogue adds reported fuel ethanol plant shipment volume ({FUEL_ETHANOL_SHIPMENT_DECISION}).\n"
            f"- The shipments measure counts gross plant departures within the EIA reporting population ({DISPATCH_BOUNDARY_DECISION}).\n")
    return notes


def build(core: rdflib.Graph | None = None) -> dict:
    outputs, _ = build_with_graph(core)
    return outputs


def build_with_graph(core: rdflib.Graph | None = None) -> tuple[dict, rdflib.Graph]:
    """Return the B35 artifacts and the source graph with its stable blank-node identifiers."""
    check_text_fixes()
    quotes = read_quotes()
    if core is None:
        core = d.load(d.WORKING_CORE)
    base = load_baseline()
    module, pending = build_module(quotes, core)
    shapes = build_shapes()
    module_text = (module.serialize(format="turtle").rstrip() + "\n").encode("utf-8")
    shapes_text = (shapes.serialize(format="turtle").rstrip() + "\n").encode("utf-8")
    rows = ready_measures()
    c = counts(rows, pending)
    ids = measure_ids()
    gaps = gap_table(gap_labels(), core)
    out = {"module": module_text.decode("utf-8"), "shapes": shapes_text.decode("utf-8"),
           "manifest": manifest(module_text, shapes_text, len(module), c, rows), "changelog": changelog(c, rows),
           "map": dict_csv(MAP_COLUMNS, term_rows(base)),
           "approved": "".join(f"{x}\n" for x in approved(module)),
           "files": dict_csv(FILE_COLUMNS + COUNT_COLUMNS, file_rows()),
           "ids": csv_text(["key", "notation", "iri"], [(r["key"], ids[r["key"]], str(m_iri(ids[r["key"]])))
                                                         for r in rows]),
           "links": csv_text(["notation", "measure_key", "link", "process", "match", "reason", "waits_for"],
                             sorted((ids[x["measure_key"]], x["measure_key"],
                                     "isMeasureOf" if x["primary"] == "yes" else "informsProcess",
                                     x["process_notation"], x["match_type"],
                                     (f"Reason from the original research. {x['link_reason']}" if x["gap_process"] and not x["link_reason"].endswith("(decision pack 4, K-2)")
                                      else x["link_reason"]), x["gap_process"])
                                    for x in links(core) if x["measure_key"] in ids
                                    and x["measure_key"] in {r["key"] for r in rows})),
           "pending": dict_csv(["measure", "measure_key", "link", "current_process", "gap_process", "proposed_id",
                                "proposed_level", "proposed_parent", "parent_status", "proposal"],
                               with_parent_status(sorted(
                                   (pending_row(p, gaps) for p in pending),
                                   key=lambda p: (p["measure"], p["link"], p["current_process"], p["gap_process"])),
                                   core))}
    answers = expected_answers(pending, core)
    for q in QUERIES:
        out[f"query:{q}"] = QUERY_TEXT[q] + "\n"
        out[f"answer:{q}"] = csv_text(HEADERS[q], answers[q])
    return out, module


def write(outputs: dict, paths: dict) -> None:
    for key, text in outputs.items():
        paths[key].parent.mkdir(parents=True, exist_ok=True)
        paths[key].write_text(text, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out-dir", type=Path, help="write every output under this folder, by its path under "
                    "ds_business_process/, instead of in place (the test's fresh run)")
    a = ap.parse_args()
    paths = OUT if a.out_dir is None else {k: a.out_dir / p.relative_to(DSBP_ROOT) for k, p in OUT.items()}
    write(build(), paths)
