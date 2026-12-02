"""Batch B33: the market-data module, brought across through the ontology skill's `references/new-module.md`
(DSBP-DEC-0108).

It starts from 1.2's market-data release 1.1.0 (`business_architecture/ontology/releases/market-data/1.1.0/`, frozen and
guarded by check V1) and the wave-1 disposition of each of its terms (`wave1/market-vs/market-data-disposition.csv`, with
stand-in decision pack 2, MV-S-2 and its check of the held rows). It:

* moves each kept term to https://w3id.org/ds-bp/ontology/ with its local path, the module segment dropped
  (DSBP-DEC-0091), and keeps its types, so 1.2's identifiers live on (project rule 2);
* rewrites what a kept term said about one company: its definition, label and sources, each from a public source whose
  passage is in `quotes.csv`;
* excludes one company's internal price IDs, series, legs, regions, platform columns and views, and holds the prices,
  benchmarks and locations that fewer than three companies and no tier-1 source support (DSBP-DEC-0093, decision pack 1
  decision 5.2): a held term is excluded from 1.0 and returns as a new term on new evidence;
* gives the four kept prices whose local path names an internal price ID or a price reporter's product a new IRI, and
  says so in the old term's map row: a kept term must keep its local path (check V2), and these paths would carry the
  company's or the product's name into the reference (check V5);
* adds the terms the evidence asks for: the price spread and crude differential classes, the price basis and its code
  list, four pricing locations, and the market observation with the fields competency question 67 locks
  (DSBP-DEC-0057), whose records stay outside the ontology;
* leaves out every link to the kpi module's measures (`priceOf`, `seriesOf`), since that module is not built: the
  properties stay, without a range, and the links are owed.

It writes the module, its shapes and manifest, its change log and an example graph of market observations (test data,
never in the package, new-module.md rule 9) under `../../ontology/market-data/` and this folder, the module's map,
approved list and files map under `../../migration/`, and the queries and answers of competency questions 31, 34 and 67
under `../../regression/`. Its test fails when a written file differs by one byte from a fresh run (DSBP-DEC-0050).
"""
from __future__ import annotations

import csv
import hashlib
import io
import itertools
import json
import sys
from pathlib import Path

import rdflib
from rdflib import BNode, Literal, URIRef
from rdflib.collection import Collection
from rdflib.namespace import DCTERMS, OWL, RDF, RDFS, SKOS, XSD

HERE = Path(__file__).resolve().parent
DSBP_ROOT = HERE.parents[1]
REPO = HERE.parents[2]
sys.path.insert(0, str(DSBP_ROOT / "validation"))
import dsbp_checks as d  # noqa: E402

DECISION = "DSBP-DEC-0108"
MODULE = "market-data"
OLD_NS = d.module_namespace(MODULE)
BASELINE = d.MODULE_BASELINES[MODULE]
BASELINE_SHAPES = BASELINE.parent / "shapes.ttl"
OLD_ONTOLOGY = URIRef(str(OLD_NS).rstrip("/"))
ONTOLOGY = URIRef(f"{d.DSBP}modules/{MODULE}")
SH = rdflib.Namespace("http://www.w3.org/ns/shacl#")
SHP = rdflib.Namespace(f"{ONTOLOGY}/shapes/")
OLD_SHP = f"{OLD_NS}shapes/"
N = d.DSBP
QUERIES = {"31": ["q31c-spread-legs"], "34": ["q34c-spread-concepts"], "67": ["q67-observation-fields"]}
MAP_COLUMNS = ["baseline_iri", "new_iri", "status", "note"]
FILE_COLUMNS = ["path", "disposition", "kind", "target_path", "reason", "basis"]
COUNT_COLUMNS = ["company_terms", "env_names", "old_ns_iris", "credential_like"]  # the full-file builder's
MODULE_DIR = DSBP_ROOT / "ontology" / MODULE

OUT = {"module": MODULE_DIR / f"{MODULE}.ttl",
       "shapes": MODULE_DIR / f"{MODULE}-shapes.ttl",
       "manifest": MODULE_DIR / "manifest.json",
       "changelog": MODULE_DIR / "CHANGELOG.md",
       "example": HERE / "example-observations.ttl",
       "map": DSBP_ROOT / "migration" / f"{MODULE}-term-map.csv",
       "approved": DSBP_ROOT / "migration" / f"{MODULE}-approved.txt",
       "files": DSBP_ROOT / "migration" / f"{MODULE}-files.csv",
       **{f"query:{q}": DSBP_ROOT / "regression" / "queries" / f"{q}.rq" for qs in QUERIES.values() for q in qs},
       **{f"answer:{q}": DSBP_ROOT / "regression" / "answers" / f"{q}.csv" for qs in QUERIES.values() for q in qs}}

TITLE = "Downstream Oil and Gas Business Process Ontology: Market Data"
DESCRIPTION = ("The market prices, benchmark prices and price spreads downstream companies refer to, as definitions, "
               "never prices: what each price is of, where it is set and how, and what a crack spread or a crude "
               "differential is built from; and the fields a record of one observed price carries, whose records stay "
               "outside the ontology. Generalized from the market-data module of KPI Store 1.2, release 1.1.0, which "
               "this module's notes call \"1.2\"; the migration map pairs each of its terms with its new IRI or its "
               "reason for leaving.")
RIGHTS = ("Licensed under the Creative Commons Attribution 4.0 International licence (CC BY 4.0), "
          "https://creativecommons.org/licenses/by/4.0/.")


# Sources ---------------------------------------------------------------------------------------------------------
def read_csv(path: Path) -> list[dict]:
    with path.open(newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


# Sources already in the combined register that this module cites; their records repeat the register's fields.
REGISTER_KEYS = ("mpc-10k", "vlo-10k", "psx-10k", "pbf-10k", "dino-10k", "cvi-10k", "dk-10k", "carb-lcfs-about",
                 "src-epa-rfs-001")
# The day this batch, or the research thread it builds on, opened each register source for the passages it quotes.
REGISTER_ACCESS = {"src-epa-rfs-001": "2026-12-02"}


def sources() -> dict[str, dict]:
    """Every source the module cites, by key: this batch's list (`sources.csv`) and the register rows it reuses."""
    out = {r["key"]: r for r in read_csv(HERE / "sources.csv")}
    register = {r["key"]: r for r in read_csv(DSBP_ROOT / "registers" / "sources.csv")}
    for key in REGISTER_KEYS:
        r = register[key]
        access = REGISTER_ACCESS.get(key, "2026-12-01")
        out[key] = {"key": key, "url": r["address"], "title": r["title"], "publisher": r["publisher"],
                    "version": r["version"], "issued": r["issued"], "access_date": access, "tier": r["tier"],
                    "kind": r["kind"]}
    return out


def src(key: str) -> URIRef:
    return URIRef(sources()[key]["url"])


# What each kept or new term is ----------------------------------------------------------------------------------
def T(path: str) -> URIRef:
    return N[path]


def old(path: str) -> URIRef:
    return OLD_NS[path]


EN = "en"
FUTURES = T("price-basis/futures-settlement")
SPOT = T("price-basis/spot")
CRUDE_MARKER = T("benchmark-kind/crude-marker")
PRODUCT_BENCHMARK = T("benchmark-kind/product-benchmark")
USGC, NYH = T("region/usgc"), T("region/new-york-harbor")
CUSHING, MONT_BELVIEU = T("region/cushing"), T("region/mont-belvieu")

# Retained terms: the baseline's labels, definition, notation, scheme, top-concept link and range stay; their
# citations of 1.2's decisions leave, and each gains a public source.
RETAINED = {
    "Leg": ["cme-trading-crack-spreads-2024", "cvi-10k", "dk-10k", "mpc-10k"],
    "barrels": ["cme-trading-crack-spreads-2024", "cvi-10k", "mpc-10k"],
    "benchmark": ["cme-trading-crack-spreads-2024", "cvi-10k", "dk-10k", "mpc-10k"],
    "leg": ["cme-trading-crack-spreads-2024", "cvi-10k", "dk-10k", "mpc-10k"],
    "BenchmarkKind": ["eia-spot-definitions", "dk-10k"],
    "benchmark-kind/crude-marker": ["eia-spot-definitions", "dk-10k", "dino-10k"],
    "benchmark-kind/product-benchmark": ["dk-10k", "mpc-10k", "pbf-10k"],
    "benchmark/nymex-wti": ["cme-trading-crack-spreads-2024", "cme-cl-contract-specs", "eia-tie-2016-01-26"],
    "leg/crack-nymex-3-2-1--nymex-ny-harbor-ulsd": [],
    "leg/crack-nymex-3-2-1--nymex-rbob": [],
    "leg/crack-nymex-3-2-1--nymex-wti": [],
}

# Modified terms: what replaces the baseline's label, definition and sources, and what else each gains. A key absent
# from a spec keeps the baseline's value.
MODIFIED = {
    "MarketPrice": dict(
        label="market price", alt=["price assessment"],
        definition="A named price for a stated commodity at a stated location or on a stated contract, such as a spot "
                   "price, an exchange's settlement price for a futures contract, or the market price of a "
                   "compliance credit. A definition, never a price.",
        sources=["eia-spot-definitions", "ice-brent-futures", "src-epa-rfs-001"]),
    "Benchmark": dict(
        definition="A market price that the industry uses as a reference, or marker, for pricing other crude streams "
                   "or products, or as a leg of a price spread.",
        sources=["dino-10k", "dk-10k", "eia-spot-definitions"],
        extra=[(RDFS.subClassOf, T("MarketPrice"))]),
    "BenchmarkSeries": dict(
        label="crack spread", alt=["benchmark series"],
        definition="A price spread between a basket of refined-product prices and a crude price, in a stated ratio of "
                   "barrels, used across the industry as a market indicator of refining margin; it is not a realized "
                   "margin. Two crack spreads with the same name and different legs or ratios are different spreads.",
        sources=["cme-trading-crack-spreads-2024", "mpc-10k", "psx-10k", "dino-10k", "dk-10k", "cvi-10k", "pbf-10k"],
        extra=[(RDFS.subClassOf, T("PriceSpread"))],
        examples=[("cvi-10k", "The Group 3 2-1-1 crack spread is calculated using two barrels of WTI crude oil "
                              "producing one barrel of Group 3 sub-octane gasoline and one barrel of Group 3 ultra-low "
                              "sulfur diesel."),
                  ("mpc-10k", "The Gulf Coast crack spread uses three barrels of MEH crude producing two barrels of "
                              "USGC CBOB gasoline and one barrel of USGC ULSD;"),
                  ("dk-10k", "For our Big Spring refinery, we compare our per barrel refining margin to the Gulf Coast "
                             "3-2-1 crack spread consisting of (Argus pricing) WTI Cushing crude, U.S. Gulf Coast CBOB "
                             "gasoline and Gulf Coast ultra-low sulfur diesel.")]),
    "Series": dict(
        label="market prices and spreads",
        definition="The benchmark prices, market prices and price spreads the market-data module defines.",
        sources=["eia-spot-definitions", "cme-trading-crack-spreads-2024"]),
    "MarketRegions": dict(
        label="pricing locations", alt=["market regions"],
        definition="The delivery locations that spot prices are set for, each as the U.S. Energy Information "
                   "Administration defines it.",
        sources=["eia-spot-definitions"]),
    "benchmarkKind": dict(
        definition="Whether the benchmark is a crude marker or a refined-product benchmark.",
        sources=["dk-10k", "eia-spot-definitions"]),
    "priceOf": dict(
        definition="The measure of the kpi module that presents this market price.",
        sources=["pbf-10k"], drop=[RDFS.range],
        scope="Its range, the kpi module's measure class, and every link from a market price to a measure are owed: "
              "the kpi module is not built yet."),
    "seriesOf": dict(
        definition="The measure of the kpi module that this crack spread is one published form of.",
        sources=["mpc-10k", "psx-10k"], drop=[RDFS.range],
        scope="Its range, the kpi module's measure class, and every link from a crack spread to a measure are owed: "
              "the kpi module is not built yet."),
    "region": dict(
        label="pricing location", alt=["region"],
        definition="The location specified for delivery of the product or crude that a spot price is for.",
        sources=["eia-spot-definitions"], drop=[RDFS.range],
        scope="Only a spot price names a pricing location here. A futures price is identified by its contract, whose "
              "delivery terms the exchange sets; the delivery point of each contract is owed to a later batch."),
    "benchmark/nymex-rbob": dict(
        definition="The NYMEX RBOB Gasoline futures contract, the gasoline leg of the NYMEX 3:2:1 crack spread.",
        sources=["cme-trading-crack-spreads-2024", "cme-rb-contract-specs", "eia-financial-markets"]),
    "benchmark/nymex-ny-harbor-ulsd": dict(
        definition="The NYMEX NY Harbor ULSD futures contract (ticker HO), the diesel leg of the NYMEX 3:2:1 crack "
                   "spread, quoted in U.S. dollars and cents per gallon.",
        sources=["cme-trading-crack-spreads-2024", "cme-ho-contract-specs", "eia-financial-markets"]),
    "benchmark/wti": dict(
        label="WTI Cushing crude, spot",
        definition="The spot price of West Texas Intermediate crude oil at Cushing, Oklahoma, a crude stream that "
                   "serves as a marker for pricing a number of other crude streams.",
        sources=["dino-10k", "eia-spot-definitions"], basis=SPOT, region=CUSHING),
    "benchmark/usgc-cbob": dict(
        label="U.S. Gulf Coast CBOB",
        definition="The spot price of CBOB gasoline for delivery in any port city along the coastline of Texas and "
                   "Louisiana.",
        sources=["dk-10k", "eia-spot-definitions", "mpc-10k", "vlo-10k"], basis=SPOT, region=USGC),
    "benchmark/usgc-ulsd": dict(
        label="U.S. Gulf Coast ULSD",
        definition="The spot price of ultra-low sulfur diesel, No. 2 diesel fuel with no more than 15 parts per million "
                   "of sulfur, for delivery in any port city along the coastline of Texas and Louisiana.",
        sources=["dk-10k", "eia-spot-definitions", "mpc-10k", "vlo-10k"], basis=SPOT, region=USGC),
    "price/nyh-ulsd": dict(
        label="New York Harbor ULSD",
        definition="The spot price of ultra-low sulfur diesel, No. 2 diesel fuel with no more than 15 parts per million "
                   "of sulfur, for delivery in New York Harbor.",
        sources=["eia-spot-definitions", "pbf-10k"], basis=SPOT, region=NYH),
    "price/usgc-jet": dict(
        label="U.S. Gulf Coast jet fuel",
        definition="The spot price of kerosene-type jet fuel for delivery in any port city along the coastline of Texas "
                   "and Louisiana.",
        sources=["eia-spot-definitions"], basis=SPOT, region=USGC),
    "price/propane-mt-belvieu-non-tet": dict(
        label="Mont Belvieu propane",
        definition="The spot price of propane for delivery in Mont Belvieu, Texas.",
        sources=["eia-spot-definitions"], basis=SPOT, region=MONT_BELVIEU),
    "price/biodiesel-d4-rin": dict(
        label="D4 (biomass-based diesel) RIN price",
        definition="The market price of a separated Renewable Identification Number (RIN) with the D code 4, which "
                   "denotes fuel categorized as biomass-based diesel under the Renewable Fuel Standard.",
        sources=["ecfr-40-80-1425", "ecfr-40-80-2", "src-epa-rfs-001", "vlo-10k"]),
    "price/ethanol-d6-rin": dict(
        label="D6 (renewable fuel) RIN price",
        definition="The market price of a separated Renewable Identification Number (RIN) with the D code 6, which "
                   "denotes fuel categorized as renewable fuel under the Renewable Fuel Standard.",
        sources=["ecfr-40-80-2", "src-epa-rfs-001"]),
    "series/crack-nymex-3-2-1": dict(
        definition="The exchange-traded crack spread: three NYMEX WTI crude oil futures against two RBOB gasoline "
                   "futures and one NY Harbor ULSD futures.",
        sources=["cme-fresh-trading-room-2026-07-14", "cme-trading-crack-spreads-2024"],
        scope="Shares the name 3-2-1 with regional crack spreads that refiners publish, which use other legs, such as a "
              "Gulf Coast crude and Gulf Coast products; those are different spreads (competency question 31)."),
    "region/usgc": dict(
        label="U.S. Gulf Coast",
        definition="The location specified in either spot or futures contracts for delivery of a product in any port "
                   "city along the coastline of Texas and Louisiana.",
        sources=["eia-spot-definitions"]),
    "region/la": dict(
        label="Los Angeles",
        definition="The location specified in either spot or futures contracts for delivery of a product in any port "
                   "city in southern California.",
        sources=["eia-spot-definitions"]),
}
# The futures contracts: the exchange sets their price; the benchmark kind is the baseline's.
for key in ("benchmark/nymex-wti", "benchmark/nymex-rbob", "benchmark/nymex-ny-harbor-ulsd"):
    MODIFIED.get(key, {}).setdefault("basis", FUTURES)
FUTURES_RETAINED = {"benchmark/nymex-wti": FUTURES}

# What changed in each modified term, for its map row (review round 1, B4).
CHANGE_NOTES = {
    "MarketPrice": "the definition no longer ties a price to the kpi module or to one company's pricing views; it is "
                   "now the general class of named prices, with \"price assessment\" as another name, and the class "
                   "the kept benchmarks and prices belong to",
    "Benchmark": "the definition is the industry's marker or reference price, not a price a series is built from; a "
                 "compliance cost is no longer a benchmark (the compliance-cost kind is held); it becomes a kind of "
                 "market price, so the spot-location shape applies to it",
    "BenchmarkSeries": "narrowed from one published series of any market measure to a crack spread, the only kind of "
                       "series the module keeps; relabelled \"crack spread\" with the old label kept as another "
                       "name; it becomes a kind of the new price spread class; three companies' regional cracks are "
                       "quoted as examples on the class instead of being kept as instances",
    "Series": "relabelled \"market prices and spreads\"; the code list now holds the kept prices, benchmarks and "
              "the one kept spread",
    "benchmarkKind": "the compliance cost leaves its definition, since the compliance-cost kind is held",
    "MarketRegions": "relabelled \"pricing locations\"; it no longer lists one company's crack-series markets but "
                     "the delivery locations of spot prices, each with EIA's definition",
    "priceOf": "its range, the kpi module's measure class, is dropped and owed with every link from a price to a "
               "measure; the definition no longer names one company's pricing views",
    "seriesOf": "its range, the kpi module's measure class, is dropped and owed with every link from a crack spread "
                "to a measure",
    "region": "relabelled \"pricing location\"; it no longer names a refining region, only the delivery location "
              "of a spot price; its range, the core's concept class, is dropped, since its values are the pricing "
              "locations",
    "benchmark/nymex-rbob": "the sentence naming one company's use of the contract leaves; it gains the futures "
                            "settlement price basis",
    "benchmark/nymex-ny-harbor-ulsd": "the sentence naming one company's name for the leg leaves, and its unit is "
                                      "stated; it gains the futures settlement price basis",
    "benchmark/wti": "narrowed from \"the WTI crude price\" of one company's crack spread to the WTI spot price at "
                     "Cushing, the marker EIA defines; it gains the spot basis and the Cushing location",
    "benchmark/usgc-cbob": "relabelled with the place written out; defined as the Gulf Coast spot price, from three "
                           "companies and EIA's location, not as one company's marketing benchmark",
    "benchmark/usgc-ulsd": "relabelled with the place written out; defined from EIA's product and location "
                           "definitions and three companies, not as one company's marketing benchmark",
    "price/nyh-ulsd": "relabelled with the place written out; defined from EIA's product and location definitions, "
                      "not as one company's view; one company's cash-and-basis reporting leaves",
    "price/usgc-jet": "relabelled with the place written out; defined from EIA's product and location definitions, "
                      "not as one company's view",
    "price/propane-mt-belvieu-non-tet": "generalised from non-TET propane to the Mont Belvieu propane spot price EIA "
                                        "defines, since no source read separates the two; its local path and notation "
                                        "keep \"non-tet\" because a kept term keeps its name (DSBP-DEC-0091)",
    "price/biodiesel-d4-rin": "relabelled; defined from the eCFR's RIN and D-code rules and EPA, not as one "
                              "company's view",
    "price/ethanol-d6-rin": "relabelled; defined from the eCFR's separated-RIN definition and EPA, not as one "
                            "company's view",
    "series/crack-nymex-3-2-1": "the sentence comparing it with one company's benchmarks leaves, replaced by a scope "
                                "note on regional cracks with other legs; the label is the baseline's, though CME's "
                                "page names the RB, HO and CL contracts, not \"NYMEX 3:2:1\"",
    "region/usgc": "relabelled with the place written out; defined by EIA's U.S. Gulf Coast delivery location, not "
                   "one company's crack-series market",
    "region/la": "relabelled with the place written out; defined by EIA's Los Angeles delivery location, not one "
                 "company's crack-series market; no kept price uses it now that the Los Angeles prices are held",
}

# Kept prices whose local path names an internal price ID or a price reporter's product: excluded under the old IRI,
# their meaning carried by a new term (V2 keeps a kept term's local path; V5 refuses the name).
SUCCESSORS = {
    "price/mpr-572": "benchmark/ice-brent-futures",
    "price/mpr-750": "price/henry-hub-natural-gas",
    "price/opis-lcfs": "price/california-lcfs-credit",
    "price/opis-oregon-cfs": "price/oregon-cfp-credit",
}

# New terms. Each is (types, label, definition, sources, extra statements).
NEW_CLASSES = {
    "PriceSpread": ("price spread",
                    "The difference between two market prices, or between a basket of market prices in stated ratios, "
                    "used as a market indicator.",
                    ["cme-trading-crack-spreads-2024", "dino-10k", "dk-10k", "mpc-10k", "psx-10k"], []),
    "CrudeDifferential": ("crude differential",
                          "A price spread between a crude stream and a marker crude, each at a stated location; "
                          "refiners also call a stream's discount to the marker a sweet or sour differential.",
                          ["pbf-10k", "vlo-10k", "mpc-10k", "dk-10k"], [(RDFS.subClassOf, T("PriceSpread"))]),
    "MarketObservation": ("market observation",
                          "A record of one market price as set for one date and time, by a price reporting agency, an "
                          "exchange or a statistical agency. Its records are kept outside the ontology; this class "
                          "names the fields such a record carries.",
                          ["iosco-pra-principles-2012", "argus-us-products-2025-10", "opis-us-refined-2026-09",
                           "platts-ea-refined-2026-07", "platts-timing-2026-03"], []),
}
OBSERVATION_SOURCES = ["iosco-pra-principles-2012", "argus-us-products-2025-10", "opis-us-refined-2026-09",
                       "platts-ea-refined-2026-07", "platts-timing-2026-03"]
NEW_PROPERTIES = {
    "priceBasis": (OWL.ObjectProperty, "price basis",
                   "How the market price is set: by a one-time open-market transaction for immediate delivery, by an "
                   "exchange's daily settlement, or by a kind of wholesale sale.",
                   ["eia-spot-definitions", "eia-pmm-glossary", "ice-brent-futures"], T("MarketPrice"), SKOS.Concept),
    "observationOf": (OWL.ObjectProperty, "observation of",
                      "The market price or price spread the record is an observation of. Through it the record has "
                      "that price's location and price basis; the commodity and, for a differential, the marker are "
                      "stated only in the price's definition until properties for them are built.",
                      OBSERVATION_SOURCES, T("MarketObservation"), None),
    "assessedFor": (OWL.DatatypeProperty, "assessed for",
                    "The date and time the price is set for.", OBSERVATION_SOURCES, T("MarketObservation"),
                    XSD.dateTime),
    "deliveryPeriod": (OWL.DatatypeProperty, "delivery period",
                       "The period in which the commodity priced is to be delivered, such as a contract month or a "
                       "prompt delivery cycle.", OBSERVATION_SOURCES, T("MarketObservation"), XSD.string),
    "priceUnit": (OWL.DatatypeProperty, "price unit",
                  "The unit and currency the price is stated in, such as US dollars per barrel.",
                  OBSERVATION_SOURCES, T("MarketObservation"), XSD.string),
    "methodologyVersion": (OWL.DatatypeProperty, "methodology version",
                           "The version or dated edition of the methodology or contract specification under which the "
                           "price was set.", OBSERVATION_SOURCES, T("MarketObservation"), XSD.string),
}
FUTURES_SETTLEMENT_EXAMPLE = ("ICE Brent Crude futures: 'The weighted average price of trades during a two minute "
                              "settlement period from 19:28:00, London time.'")
PRICE_BASIS = {
    "spot": ("Spot",
             "The price for a one-time open market transaction for immediate delivery of a specific quantity of "
             "product at a specific location.", ["eia-spot-definitions"]),
    "futures-settlement": ("Futures settlement",
                           "The price at which a futures contract settles at the end of a trading day, as the "
                           "exchange that lists it determines it.", ["ice-brent-futures"]),
    "rack": ("Rack",
             "The price of a rack sale: a wholesale truckload sale or smaller of petroleum products where title "
             "transfers at a terminal.", ["eia-pmm-glossary"]),
    "dealer-tank-wagon": ("Dealer tank wagon",
                          "The price of a dealer tank wagon sale: a wholesale sale of petroleum products priced on a "
                          "delivered basis to a retail outlet.", ["eia-pmm-glossary"]),
    "bulk": ("Bulk",
             "The price of a bulk sale: a wholesale sale of petroleum products in an individual transaction that "
             "exceeds the size of a truckload.", ["eia-pmm-glossary"]),
}
NEW_LOCATIONS = {
    "new-york-harbor": ("New York Harbor",
                        "The location specified in either spot or futures contracts for delivery of a product in New "
                        "York Harbor."),
    "mont-belvieu": ("Mont Belvieu",
                     "The location specified in either spot or futures contracts for delivery of propane in Mont "
                     "Belvieu, Texas."),
    "cushing": ("Cushing",
                "Cushing, Oklahoma, the domestic spot market in which West Texas Intermediate crude oil is traded."),
    "henry-hub": ("Henry Hub",
                  "The natural gas pricing location of the spot price series the U.S. Energy Information "
                  "Administration publishes as the Henry Hub natural gas spot price."),
}
LOCATION_SOURCES = {"henry-hub": ["eia-henry-hub-spot"]}
NEW_PRICES = {
    "benchmark/ice-brent-futures": dict(
        types=[T("Benchmark"), SKOS.Concept], label="ICE Brent Crude futures",
        definition="The ICE Brent Crude futures contract, a deliverable contract based on exchange of futures for "
                   "physical with an option to cash settle, on Brent, a blended North Sea crude stream that serves as "
                   "a marker for pricing a number of other crude streams.",
        sources=["ice-brent-futures", "eia-spot-definitions", "dk-10k", "eia-tie-2016-01-26"], basis=FUTURES,
        kind=CRUDE_MARKER),
    "price/henry-hub-natural-gas": dict(
        types=[T("MarketPrice"), SKOS.Concept], label="Henry Hub natural gas spot price",
        definition="The spot price of natural gas at the Henry Hub, stated in dollars per million British thermal "
                   "units.",
        sources=["eia-henry-hub-spot"], basis=SPOT, region=T("region/henry-hub")),
    "price/california-lcfs-credit": dict(
        types=[T("MarketPrice"), SKOS.Concept], label="California LCFS credit price",
        definition="The market price of a credit under California's Low Carbon Fuel Standard, which a fuel below the "
                   "carbon-intensity benchmark generates and which is denominated in metric tons of greenhouse gas "
                   "emissions.",
        sources=["carb-lcfs-about", "vlo-10k"]),
    "price/oregon-cfp-credit": dict(
        types=[T("MarketPrice"), SKOS.Concept], label="Oregon Clean Fuels Program credit price",
        definition="The market price of a credit under Oregon's Clean Fuels Program, which a fuel cleaner than the "
                   "annual limit generates and which is measured in metric tons of greenhouse gas emissions.",
        sources=["oregon-deq-cfp-overview"]),
}
CRUDE_DIFFERENTIAL_EXAMPLE = ("dk-10k", "The WTI Cushing less WTI Midland spread represents the differential between "
                                        "the average per barrel price of WTI Cushing crude oil and the average per "
                                        "barrel price of WTI Midland crude oil.")

# Why each excluded term leaves, by group, from the wave-1 disposition and stand-in decision pack 2.
HELD = {
    "benchmark-kind/compliance-cost": "a compliance cost deducted from a spread",
    "blendOf": "a crack spread blended from other crack spreads",
    "benchmark/la-carb-diesel": "Los Angeles CARB diesel",
    "benchmark/la-carbob": "Los Angeles CARBOB",
    "price/nyh-cbob": "New York Harbor CBOB",
    "price/rvo": "the RVO compliance cost",
    "benchmark/ans": "Alaska North Slope crude",
    "benchmark/chicago-cbob": "Chicago CBOB",
    "benchmark/chicago-ulsd": "Chicago ULSD",
    "benchmark/meh": "MEH crude",
    "price/butane-mt-belvieu-non-tet": "Mont Belvieu butane",
    "price/cbot-sbo": "soybean oil futures",
    "price/chi-biodiesel": "Chicago biodiesel",
    "price/chi-cbob-wolvy": "Chicago CBOB",
    "price/chi-ethanol": "Chicago ethanol",
    "price/chi-ulsd-wolvy": "Chicago ULSD",
    "price/group-cbob": "Group 3 CBOB",
    "price/group-ulsd": "Group 3 ULSD",
    "price/hobo": "the heating oil less biodiesel spread",
    "price/pnw-suboctane": "Pacific Northwest sub-octane gasoline",
    "price/pnw-ulsd": "Pacific Northwest ULSD",
    "price/sf-carb-no-2": "San Francisco CARB diesel",
    "price/sf-carbob": "San Francisco CARBOB",
    "price/slc-cbob": "Salt Lake City CBOB",
    "price/slc-ulsd": "Salt Lake City ULSD",
    "region/chicago": "the Chicago location",
    "region/group-3": "the Group 3 location",
    "region/pnw": "the Pacific Northwest location",
    "region/slc": "the Salt Lake City location",
}
HELD_REASON = {
    "benchmark/ans": "the only tier-1 series found (EIA's monthly first purchase price) is a lease price, not the West "
                     "Coast spot marker that two companies (Marathon Petroleum, PBF) use, and no third company was "
                     "found",
    "benchmark/meh": "two current downstream filings name MEH (Marathon Petroleum defines it; Calumet only lists it), "
                     "the other two passages found are older upstream filings, and no tier-1 source was found",
    "benchmark/chicago-cbob": "two companies (Marathon Petroleum, PBF) name it, and no tier-1 definition could be read",
    "benchmark/chicago-ulsd": "two companies (Marathon Petroleum, PBF) name it, and no tier-1 definition could be read",
    "price/group-cbob": "one company (CVR) names it, and no tier-1 definition of the price could be read",
    "price/group-ulsd": "one company (CVR) names it, and no tier-1 definition of the price could be read",
    "benchmark-kind/compliance-cost": "no passage read says a spread deducts a compliance cost from its product legs, "
                                      "and no kept benchmark has this kind",
    "blendOf": "one company names a blended crack spread and its passage does not describe the blend; the only "
               "blended spread is excluded",
    "benchmark/la-carb-diesel": "two companies (Marathon Petroleum, PBF) name a Los Angeles CARB diesel price; Valero "
                                "reports CARB diesel under U.S. West Coast, not Los Angeles; EIA's definitions name no "
                                "CARB diesel",
    "benchmark/la-carbob": "two companies (Marathon Petroleum, PBF) name a Los Angeles CARBOB price; Valero reports "
                           "CARBOB 87 under U.S. West Coast, not Los Angeles; EIA's definitions name no CARBOB",
    "price/nyh-cbob": "no passage read names CBOB at New York Harbor: PBF names New York Harbor product values in "
                      "general, and Valero reports CBOB under North Atlantic",
    "price/rvo": "the RVO cost is one company's published measure (Valero); EPA defines the obligation, not a market "
                 "cost",
    "price/cbot-sbo": "no exchange page naming the soybean oil futures contract was read (the contract page did not "
                      "load its text), and fewer than three refiners report it",
    "price/butane-mt-belvieu-non-tet": "Mont Belvieu is in the module through propane, but no tier-1 source defines a "
                                       "butane price and fewer than three companies report one",
}
DIFFERENTIALS = ("alaska-north-slope-ans-vs-ice-brent", "bakken-patoka-vs-wti-cma",
                 "light-louisiana-sweet-lls-vs-wti-cushing", "mars-vs-wti-cushing", "platts-usgc-hsfo-vs-ice-brent",
                 "platts-usgc-lsfo-vs-ice-brent", "syn-vs-wti-cma", "wcs-vs-wti-cma",
                 "wti-magellan-e-houston-meh-vs-wti-cushing", "wti-midland-vs-wti-cushing")
PLATFORM_PROPERTIES = ("enumerates", "groupColumn", "idColumn", "nameColumn", "priceMasterId", "rowFilter",
                       "sourceView")


def exclusion_reason(path: str) -> str:
    """The reason in the map's note for an excluded term, by its local path."""
    if path == "price/mpr-750":
        return ("its local path names an internal price ID, which the reference may not carry; it was the natural gas "
                "futures settlement price, and no page defining that contract was read, so it is excluded; the module "
                f"defines instead the Henry Hub natural gas spot price, dsbp:{SUCCESSORS[path]}, a different price "
                f"(spot, not futures settlement), from EIA's published series ({DECISION})")
    if path in SUCCESSORS:
        return (f"its local path names {'an internal price ID' if 'mpr' in path else 'a price reporter'}, which the "
                f"reference may not carry; its meaning continues as the new term dsbp:{SUCCESSORS[path]}, defined "
                f"from public sources ({DECISION})")
    if path in HELD:
        why = HELD_REASON.get(path, "fewer than three companies' passages and no tier-1 source support "
                                    f"{HELD[path]}")
        return (f"held: {why}; it is excluded from 1.0 and returns as a new term when a tier-1 source or a third "
                f"company is found (DSBP-DEC-0093; stand-in decision pack 2, MV-S-2; {DECISION})")
    group, _, name = path.partition("/")
    if group == "benchmark":
        return f"one company's internal price ID; the generic grade-at-location benchmarks carry the meaning ({DECISION})"
    if group == "series":
        if name.startswith("crack-mpr-"):
            return f"one company's internal economics series, named by an internal ID ({DECISION})"
        if name == "crack-blended-3-2-1":
            return f"a blend weighted by one company's refining capacity ({DECISION})"
        return (f"no three companies publish the same legs for this regional crack; the crack spread class and its leg "
                f"pattern carry the meaning, with company cracks as quoted examples (MV-S-2; {DECISION})")
    if group == "leg":
        return f"a leg of an excluded spread ({DECISION})"
    if group == "enumeration":
        return f"where one company's platform lists its series: a company-layer record ({DECISION})"
    if group == "region":
        return f"groups one company's refineries; no kept spread tracks a region ({DECISION})"
    if group == "price":
        if name in DIFFERENTIALS:
            return (f"a differential is defined by its pair and its marker, and refiners use different markers; the "
                    f"crude differential class carries the meaning ({DECISION})")
        if name in ("la-carb-no-2", "mpr-752", "mpr-9471"):
            return f"the same price as a kept term, under another name or an internal ID ({DECISION})"
        if name == "sbo-pretreatment-margin":
            return f"one company's internal margin calculation, not a published market price ({DECISION})"
    if path in PLATFORM_PROPERTIES:
        return f"a column or identifier of one company's platform: company layer ({DECISION})"
    reasons = {
        "SeriesEnumeration": "describes where one company's platform lists its series: company layer",
        "RefiningRegions": "groups one company's refineries; no kept spread tracks a region",
        "excludesRINCost": "a true-or-false value cannot say which compliance cost a spread deducts, and its name ran "
                           "opposite to its labels; a link to the cost deducted is held, since two companies (Valero "
                           "and Marathon Petroleum) describe the treatment",
        "legsUnstated": "needed only by company series whose published definition omits its legs; every kept spread "
                        "states its legs",
        "reportedAs": "free text of one company's pricing views; replaced by the price-basis code list from EIA's "
                      "definitions",
    }
    return f"{reasons[path]} ({DECISION})"


# The module -----------------------------------------------------------------------------------------------------
KEEP_PREDICATES = {RDF.type, RDFS.label, SKOS.prefLabel, SKOS.definition, SKOS.notation, SKOS.inScheme,
                   SKOS.topConceptOf, SKOS.hasTopConcept, SKOS.altLabel, SKOS.scopeNote, RDFS.domain, RDFS.range,
                   OLD_NS.benchmarkKind, OLD_NS.leg, OLD_NS.barrels, OLD_NS.benchmark, OLD_NS.blendOf}


def load_baseline() -> rdflib.Graph:
    return d.load(BASELINE)


def kept_paths() -> list[str]:
    return sorted(set(RETAINED) | set(MODIFIED))


def status(path: str) -> str:
    return "retained" if path in RETAINED else "modified" if path in MODIFIED else "excluded"


# The fields of question 67 rest on DSBP-DEC-0057's decided record of the IOSCO principles and three agencies'
# methodologies (read 2026-11-29), not on passages in quotes.csv: the PDFs did not open again on 2026-12-02.
CARRIED_FROM_0057 = ("MarketObservation", "observationOf", "assessedFor", "deliveryPeriod", "priceUnit",
                     "methodologyVersion")


def quote_keys() -> dict[str, set[str]]:
    """The sources whose recorded passage supports each term, by the term's local path (quotes.csv, `terms`)."""
    out: dict[str, set[str]] = {}
    for r in read_csv(HERE / "quotes.csv"):
        for path in filter(None, r["terms"].split(";")):
            out.setdefault(path, set()).add(r["source"])
    return out


def check_cited_sources(g: rdflib.Graph) -> None:
    """Each defined term cites exactly the sources with a recorded passage keyed to it: no source without its passage,
    and no keyed passage left uncited (review round 1, B3)."""
    keyed, urls, bad = quote_keys(), {k: URIRef(r["url"]) for k, r in sources().items()}, []
    for s in sorted(set(g.subjects(SKOS.definition, None))):
        path = str(s)[len(str(N)):]
        if not str(s).startswith(str(N)) or path in CARRIED_FROM_0057:
            continue
        cited = set(g.objects(s, DCTERMS.source))
        want = {urls[k] for k in keyed.get(path, ())}
        if cited != want:
            bad.append(f"{path}: cites {sorted(map(str, cited - want))} without a passage; "
                       f"passages from {sorted(map(str, want - cited))} uncited")
    if bad:
        raise ValueError("\n".join(bad))


def add_source_records(g: rdflib.Graph) -> None:
    cited = {o for o in g.objects(None, DCTERMS.source)}
    for key, r in sorted(sources().items()):
        iri = URIRef(r["url"])
        if iri not in cited:
            continue
        g.add((iri, RDF.type, DCTERMS.BibliographicResource))
        g.add((iri, DCTERMS.title, Literal(r["title"], lang=EN)))
        g.add((iri, DCTERMS.publisher, Literal(r["publisher"], lang=EN)))
        if r["version"]:
            g.add((iri, DCTERMS.hasVersion, Literal(r["version"])))
        if r["issued"]:
            g.add((iri, DCTERMS.issued, Literal(r["issued"], datatype=XSD.date if len(r["issued"]) == 10
                                                else XSD.gYear)))
        g.add((iri, N.accessDate, Literal(r["access_date"], datatype=XSD.date)))


def concept(g: rdflib.Graph, s: URIRef, label: str, definition: str, scheme: URIRef, notation: str,
            source_keys: list[str]) -> None:
    g.add((s, RDF.type, SKOS.Concept))
    g.add((s, SKOS.prefLabel, Literal(label, lang=EN)))
    g.add((s, SKOS.definition, Literal(definition, lang=EN)))
    g.add((s, SKOS.notation, Literal(notation)))
    g.add((s, SKOS.inScheme, scheme))
    g.add((s, SKOS.topConceptOf, scheme))
    g.add((scheme, SKOS.hasTopConcept, s))
    for k in source_keys:
        g.add((s, DCTERMS.source, src(k)))


def build_module(baseline: rdflib.Graph, core: rdflib.Graph) -> rdflib.Graph:
    used = {x for t in core for x in t if isinstance(x, URIRef)}
    g = rdflib.Graph()
    g.bind("dsbp", N)
    g.bind("dcterms", DCTERMS)
    g.bind("skos", SKOS)
    kept = {old(p) for p in kept_paths()}
    for p in kept_paths():
        if d._same_predicate(old(p)) in used:
            raise ValueError(f"{p}: its new IRI is already used by the core")
    for s, p, o in baseline:
        if s not in kept or p not in KEEP_PREDICATES:
            continue
        if isinstance(o, URIRef) and str(o).startswith(str(OLD_NS)) and o not in kept and p != RDF.type \
                and not (p in (RDFS.domain, RDFS.range)):
            continue  # a link to an excluded term
        if p == SKOS.hasTopConcept and o not in kept:
            continue
        if isinstance(o, URIRef) and str(o).startswith(d.OLD_MODULES + "kpi/"):
            continue  # a link to the kpi module: owed
        g.add((d._same_predicate(s), d._same_predicate(p), d._same_predicate(o) if isinstance(o, URIRef) else o))
    for path, keys in RETAINED.items():
        for k in keys:
            g.add((T(path), DCTERMS.source, src(k)))
    for path, spec in MODIFIED.items():
        s = T(path)
        label_p = SKOS.prefLabel if (s, SKOS.prefLabel, None) in g else RDFS.label
        if "label" in spec:
            g.remove((s, label_p, None))
            g.add((s, label_p, Literal(spec["label"], lang=EN)))
        if "alt" in spec:
            for a in spec["alt"]:
                g.add((s, SKOS.altLabel, Literal(a, lang=EN)))
        g.remove((s, SKOS.definition, None))
        g.add((s, SKOS.definition, Literal(spec["definition"], lang=EN)))
        if "scope" in spec:
            g.remove((s, SKOS.scopeNote, None))
            g.add((s, SKOS.scopeNote, Literal(spec["scope"], lang=EN)))
        for p in spec.get("drop", []):
            g.remove((s, p, None))
        for p, o in spec.get("extra", []):
            g.add((s, p, o))
        for k in spec["sources"]:
            g.add((s, DCTERMS.source, src(k)))
        for k, text in spec.get("examples", []):
            g.add((s, SKOS.example, Literal(f"{text} ({sources()[k]['title']})", lang=EN)))
        if "basis" in spec:
            g.add((s, N.priceBasis, spec["basis"]))
        if "region" in spec:
            g.add((s, N.region, spec["region"]))
    for path, basis in FUTURES_RETAINED.items():
        g.add((T(path), N.priceBasis, basis))
    k, text = CRUDE_DIFFERENTIAL_EXAMPLE
    for name, (label, definition, keys, extra) in NEW_CLASSES.items():
        s = T(name)
        g.add((s, RDF.type, OWL.Class))
        g.add((s, RDFS.label, Literal(label, lang=EN)))
        g.add((s, SKOS.definition, Literal(definition, lang=EN)))
        for kk in keys:
            g.add((s, DCTERMS.source, src(kk)))
        for p, o in extra:
            g.add((s, p, o))
    g.add((T("CrudeDifferential"), SKOS.example, Literal(f"{text} ({sources()[k]['title']})", lang=EN)))
    g.add((T("MarketObservation"), SKOS.scopeNote, Literal(
        "Competency question 67 (DSBP-DEC-0057) locks what a record carries: the commodity and its specification, the "
        "location or delivery basis, for a differential the marker it is set against, the date and time the price is "
        "set for, the delivery period, the unit and currency, and the source with the version of its methodology. "
        "Here the record has its location and price basis through the price or spread it observes; the commodity "
        "and the marker are owed, stated only in each price's definition until properties for them are built. The price itself and its kind (low, high or average) are a known gap of that decision, and a "
        "correction status is left to the company layer.", lang=EN)))
    for name, (kind, label, definition, keys, domain, rng) in NEW_PROPERTIES.items():
        s = T(name)
        g.add((s, RDF.type, kind))
        g.add((s, RDFS.label, Literal(label, lang=EN)))
        g.add((s, SKOS.definition, Literal(definition, lang=EN)))
        g.add((s, RDFS.domain, domain))
        if rng is not None:
            g.add((s, RDFS.range, rng))
        for kk in keys:
            g.add((s, DCTERMS.source, src(kk)))
    scheme = T("PriceBasis")
    g.add((scheme, RDF.type, SKOS.ConceptScheme))
    g.add((scheme, RDFS.label, Literal("price basis", lang=EN)))
    g.add((scheme, SKOS.definition, Literal("The ways a market price is set: spot, by an exchange's settlement, or by "
                                            "a kind of wholesale sale.", lang=EN)))
    for kk in ("eia-spot-definitions", "eia-pmm-glossary", "ice-brent-futures"):
        g.add((scheme, DCTERMS.source, src(kk)))
    for slug, (label, definition, keys) in PRICE_BASIS.items():
        concept(g, T(f"price-basis/{slug}"), label, definition, scheme, slug, keys)
    # Decision pack 8, MD-2: one exchange's rule is an example of the basis, not its definition.
    g.add((FUTURES, SKOS.example, Literal(FUTURES_SETTLEMENT_EXAMPLE, lang=EN)))
    for slug, (label, definition) in NEW_LOCATIONS.items():
        concept(g, T(f"region/{slug}"), label, definition, T("MarketRegions"), slug,
                LOCATION_SOURCES.get(slug, ["eia-spot-definitions"]))
    for path, spec in NEW_PRICES.items():
        s = T(path)
        for t in spec["types"]:
            g.add((s, RDF.type, t))
        g.add((s, SKOS.prefLabel, Literal(spec["label"], lang=EN)))
        g.add((s, SKOS.definition, Literal(spec["definition"], lang=EN)))
        g.add((s, SKOS.notation, Literal(path.split("/")[1])))
        g.add((s, SKOS.inScheme, T("Series")))
        g.add((s, SKOS.topConceptOf, T("Series")))
        g.add((T("Series"), SKOS.hasTopConcept, s))
        for kk in spec["sources"]:
            g.add((s, DCTERMS.source, src(kk)))
        if "basis" in spec:
            g.add((s, N.priceBasis, spec["basis"]))
        if "kind" in spec:
            g.add((s, N.benchmarkKind, spec["kind"]))
        if "region" in spec:
            g.add((s, N.region, spec["region"]))
    g.add((ONTOLOGY, RDF.type, OWL.Ontology))
    g.add((ONTOLOGY, DCTERMS.title, Literal(TITLE, lang=EN)))
    g.add((ONTOLOGY, DCTERMS.description, Literal(DESCRIPTION, lang=EN)))
    g.add((ONTOLOGY, DCTERMS.rights, Literal(RIGHTS, lang=EN)))
    check_cited_sources(g)
    add_source_records(g)
    return g


# Shapes ---------------------------------------------------------------------------------------------------------
_BLANKS = iter(())


def nb() -> BNode:
    """A blank node named by its order of creation, so that the shapes serialize the same way on every run."""
    return BNode(f"b{next(_BLANKS):03d}")


def prop(g: rdflib.Graph, shape, path, **kw) -> BNode:
    b = nb()
    g.add((shape, SH.property, b))
    g.add((b, SH.path, path))
    for k, v in kw.items():
        if k == "in_":
            lst = nb()
            Collection(g, lst, list(v))
            g.add((b, SH["in"], lst))
        else:
            g.add((b, SH[k], v if not isinstance(v, int) or isinstance(v, bool) else Literal(v)))
    return b


def build_shapes() -> rdflib.Graph:
    """1.2's shapes on the kept terms, at their new IRIs, without the platform properties and the measure classes that
    are owed; the price-location and market-observation shapes are new."""
    global _BLANKS
    _BLANKS = itertools.count()
    g = rdflib.Graph()
    g.bind("dsbp", N)
    g.bind("shp", SHP)
    g.bind("sh", SH)
    targets = [T("Benchmark"), T("BenchmarkSeries"), T("MarketPrice")]

    s = SHP.Benchmark
    g.add((s, RDF.type, SH.NodeShape))
    g.add((s, SH.targetClass, T("Benchmark")))
    prop(g, s, N.benchmarkKind, minCount=1, maxCount=1, in_=[CRUDE_MARKER, PRODUCT_BENCHMARK])
    prop(g, s, N.priceBasis, minCount=1, maxCount=1)

    s = SHP.Defined
    g.add((s, RDF.type, SH.NodeShape))
    for t in targets:
        g.add((s, SH.targetClass, t))
    prop(g, s, SKOS.prefLabel, datatype=RDF.langString, minCount=1, maxCount=1)
    prop(g, s, DCTERMS.source, nodeKind=SH.IRI, minCount=1)
    prop(g, s, SKOS.topConceptOf, hasValue=T("Series"), minCount=1, maxCount=1)
    prop(g, s, SKOS.notation, datatype=XSD.string, minCount=1, maxCount=1)
    prop(g, s, SKOS.definition, datatype=RDF.langString, minCount=1, maxCount=1)
    prop(g, s, SKOS.altLabel, datatype=RDF.langString)
    prop(g, s, SKOS.scopeNote, datatype=RDF.langString, maxCount=1)
    prop(g, s, N.priceOf, nodeKind=SH.IRI)
    in_regions = nb()
    g.add((in_regions, SH.property, nb()))
    inner = next(g.objects(in_regions, SH.property))
    g.add((inner, SH.path, SKOS.inScheme))
    g.add((inner, SH.hasValue, T("MarketRegions")))
    prop(g, s, N.region, maxCount=1, node=in_regions)
    in_basis = nb()
    g.add((in_basis, SH.property, nb()))
    inner = next(g.objects(in_basis, SH.property))
    g.add((inner, SH.path, SKOS.inScheme))
    g.add((inner, SH.hasValue, T("PriceBasis")))
    prop(g, s, N.priceBasis, maxCount=1, node=in_basis)

    s = SHP.Leg
    g.add((s, RDF.type, SH.NodeShape))
    g.add((s, SH.targetClass, T("Leg")))
    g.add((s, SH.closed, Literal(True)))
    ignored = nb()
    Collection(g, ignored, [RDF.type, N.benchmark, N.barrels])
    g.add((s, SH.ignoredProperties, ignored))
    b = nb()
    inv = nb()
    g.add((s, SH.property, b))
    g.add((b, SH.path, inv))
    g.add((inv, SH.inversePath, N.leg))
    g.add((b, SH.minCount, Literal(1)))
    g.add((b, SH.maxCount, Literal(1)))
    prop(g, s, N.benchmark, **{"class": T("Benchmark")}, minCount=1, maxCount=1)
    prop(g, s, N.barrels, datatype=XSD.integer, minCount=1, maxCount=1, minInclusive=1)

    s = SHP.NoPrices
    g.add((s, RDF.type, SH.NodeShape))
    for t in targets + [T("PriceSpread")]:
        g.add((s, SH.targetClass, t))
    g.add((s, SH.closed, Literal(True)))
    g.add((s, SH.message, Literal("A series or benchmark carries its definition, never a price.")))
    ignored = nb()
    Collection(g, ignored, [RDF.type, SKOS.prefLabel, SKOS.notation, SKOS.definition, SKOS.altLabel, SKOS.scopeNote,
                            SKOS.inScheme, SKOS.topConceptOf, DCTERMS.source, N.region, N.seriesOf, N.leg,
                            N.benchmarkKind, N.priceOf, N.priceBasis])
    g.add((s, SH.ignoredProperties, ignored))

    s = SHP.Region
    g.add((s, RDF.type, SH.NodeShape))
    g.add((s, SH.targetSubjectsOf, SKOS.inScheme))
    g.add((s, SH.message, Literal("A pricing location or a price basis carries its definition, never a value.")))
    closed = nb()
    g.add((closed, SH.closed, Literal(True)))
    ign = nb()
    Collection(g, ign, [RDF.type, SKOS.prefLabel, SKOS.notation, SKOS.definition, SKOS.inScheme, SKOS.topConceptOf,
                        DCTERMS.source, SKOS.example])  # an attributed example, never a value (decision pack 8, MD-2)
    g.add((closed, SH.ignoredProperties, ign))
    in_lists = nb()
    a1, a2 = nb(), nb()
    for a, scheme in ((a1, T("MarketRegions")), (a2, T("PriceBasis"))):
        pb = nb()
        g.add((a, SH.property, pb))
        g.add((pb, SH.path, SKOS.inScheme))
        g.add((pb, SH.hasValue, scheme))
    either = nb()
    Collection(g, either, [a1, a2])
    g.add((in_lists, SH["or"], either))
    not_in = nb()
    g.add((not_in, SH["not"], in_lists))
    options = nb()
    Collection(g, options, [not_in, closed])
    g.add((s, SH["or"], options))

    s = SHP.Series
    g.add((s, RDF.type, SH.NodeShape))
    g.add((s, SH.targetClass, T("BenchmarkSeries")))
    g.add((s, SH.message, Literal("A crack spread states its legs.")))
    prop(g, s, N.seriesOf, nodeKind=SH.IRI, maxCount=1)
    prop(g, s, N.leg, **{"class": T("Leg")}, minCount=1, message=Literal("A crack spread states its legs."))

    s = SHP.SpotLocation
    g.add((s, RDF.type, SH.NodeShape))
    g.add((s, SH.targetClass, T("MarketPrice")))
    g.add((s, SH.message, Literal("A spot price names exactly one pricing location.")))
    not_spot = nb()
    has_spot = nb()
    pb = nb()
    g.add((has_spot, SH.property, pb))
    g.add((pb, SH.path, N.priceBasis))
    g.add((pb, SH.hasValue, SPOT))
    g.add((not_spot, SH["not"], has_spot))
    one_region = nb()
    pb = nb()
    g.add((one_region, SH.property, pb))
    g.add((pb, SH.path, N.region))
    g.add((pb, SH.minCount, Literal(1)))
    g.add((pb, SH.maxCount, Literal(1)))
    opts = nb()
    Collection(g, opts, [not_spot, one_region])
    g.add((s, SH["or"], opts))

    s = SHP.FuturesContract
    g.add((s, RDF.type, SH.NodeShape))
    g.add((s, SH.targetClass, T("MarketPrice")))
    g.add((s, SH.message, Literal("A futures price names its contract, not a pricing location.")))
    not_futures = nb()
    has_futures = nb()
    pb = nb()
    g.add((has_futures, SH.property, pb))
    g.add((pb, SH.path, N.priceBasis))
    g.add((pb, SH.hasValue, FUTURES))
    g.add((not_futures, SH["not"], has_futures))
    no_region = nb()
    pb = nb()
    g.add((no_region, SH.property, pb))
    g.add((pb, SH.path, N.region))
    g.add((pb, SH.maxCount, Literal(0)))
    opts = nb()
    Collection(g, opts, [not_futures, no_region])
    g.add((s, SH["or"], opts))

    s = SHP.MarketObservation
    g.add((s, RDF.type, SH.NodeShape))
    g.add((s, SH.targetClass, T("MarketObservation")))
    g.add((s, SH.closed, Literal(True)))
    g.add((s, SH.message, Literal("A market observation carries the fields of competency question 67, and no price "
                                  "value or status.")))
    ign = nb()
    Collection(g, ign, [RDF.type])
    g.add((s, SH.ignoredProperties, ign))
    of = prop(g, s, N.observationOf, minCount=1, maxCount=1)
    kinds = []
    for cls in (T("MarketPrice"), T("PriceSpread")):
        k = nb()
        g.add((k, SH["class"], cls))
        kinds.append(k)
    either = nb()
    Collection(g, either, kinds)
    g.add((of, SH["or"], either))
    prop(g, s, N.assessedFor, datatype=XSD.dateTime, minCount=1, maxCount=1)
    prop(g, s, N.deliveryPeriod, datatype=XSD.string, maxCount=1)
    prop(g, s, N.priceUnit, datatype=XSD.string, minCount=1, maxCount=1)
    prop(g, s, N.methodologyVersion, datatype=XSD.string, minCount=1, maxCount=1)
    prop(g, s, DCTERMS.source, nodeKind=SH.IRI, minCount=1, maxCount=1)
    return g


# 1.2's eight shapes and what became of each, for the README and the test.
SHAPE_DISPOSITIONS = {
    "Benchmark": ("modified", "the benchmark kind stays; the internal price ID leaves; a benchmark has one price basis"),
    "Defined": ("modified", "one or more public sources, not exactly one; the measure class and the free-text "
                            "reported-as values leave; a price names at most one pricing location and one price basis"),
    "Leg": ("retained", "the same shape, at the new IRIs"),
    "NoPrices": ("modified", "its message word for word; it also covers the new price spread class; the excluded "
                             "properties leave its ignored list and the price basis joins it"),
    "Region": ("modified", "the refining regions leave; the pricing locations and the price-basis list are closed"),
    "Series": ("modified", "a crack spread states its legs; blends are held, and the legs-unstated flag, the RIN flag "
                           "and the internal ID leave; the measure link is optional while it is owed"),
    "MarketPrice": ("excluded", "it checked the company's note on how each price's definition was built and the "
                                "reported-as values"),
    "SeriesEnumeration": ("excluded", "its class is excluded"),
}


# The example graph: test data for the market-observation shape (new-module.md rule 9) ---------------------------
EXAMPLE_NS = rdflib.Namespace("https://example.org/market-observation/")


def build_example() -> rdflib.Graph:
    """One record of the ICE Brent daily settlement, with every field of question 67 and no price: the shape's
    conforming case. It is test data, never in the package."""
    g = rdflib.Graph()
    g.bind("dsbp", N)
    g.bind("ex", EXAMPLE_NS)
    s = EXAMPLE_NS["ice-brent-2026-11-30"]
    g.add((s, RDF.type, T("MarketObservation")))
    g.add((s, N.observationOf, T("benchmark/ice-brent-futures")))
    g.add((s, N.assessedFor, Literal("2026-11-30T19:30:00Z", datatype=XSD.dateTime)))
    g.add((s, N.deliveryPeriod, Literal("March 2027 contract month")))
    g.add((s, N.priceUnit, Literal("US dollars and cents per barrel")))
    g.add((s, N.methodologyVersion, Literal("ICE Futures Europe, Brent Crude Futures specification, as read on "
                                            "2026-12-02")))
    g.add((s, DCTERMS.source, src("ice-brent-futures")))
    return g


# The map, the approved list and the files map --------------------------------------------------------------------
def term_rows(baseline: rdflib.Graph) -> list[dict]:
    out = []
    for term in sorted(d.module_terms(baseline, OLD_NS), key=str):
        path = str(term)[len(str(OLD_NS)):]
        st = status(path)
        if st == "excluded":
            out.append({"baseline_iri": str(term), "new_iri": "", "status": "excluded",
                        "note": exclusion_reason(path)})
            continue
        if st == "retained" and path.startswith("leg/"):
            note = (f"moved to the new namespace with its local path, the module segment dropped; unchanged, and, as "
                    f"before, citing no source itself: the spread it belongs to cites them ({DECISION})")
        elif st == "retained":
            note = (f"moved to the new namespace with its local path, the module segment dropped; its label, "
                    f"definition, notation and scheme are unchanged, and it cites a public source in place of 1.2's "
                    f"decisions ({DECISION})")
        else:
            note = (f"moved to the new namespace with its local path; {CHANGE_NOTES[path]}; its definition is "
                    f"rewritten from public sources ({DECISION})")
        out.append({"baseline_iri": str(term), "new_iri": str(d._same_predicate(term)), "status": st, "note": note})
    for s in sorted(d.source_records(baseline), key=str):
        local = str(s)[len(d.OLD_SOURCE):]
        if local.startswith("cme-trading-crack-spreads"):
            out.append({"baseline_iri": str(s), "new_iri": str(src("cme-trading-crack-spreads-2024")),
                        "status": "modified", "note": f"moved to its public web address, with a complete record "
                                                      f"({DECISION})"})
        elif local.startswith("cme-fresh-from-the-trading-room"):
            out.append({"baseline_iri": str(s), "new_iri": str(src("cme-fresh-trading-room-2026-07-14")),
                        "status": "modified", "note": f"moved to its public web address, with a complete record; tier "
                                                      f"4, market commentary hosted by CME Group ({DECISION})"})
        else:
            out.append({"baseline_iri": str(s), "new_iri": "", "status": "excluded",
                        "note": f"an internal or company-only source, not public evidence ({DECISION})"})
    return out


def approved(baseline: rdflib.Graph, module: rdflib.Graph) -> list[str]:
    """What check V3 may see change: the old and new header, the source records added and removed, every kept term
    except the three legs of the NYMEX 3:2:1, which carry over unchanged, and every new term."""
    unchanged = {T(p) for p in RETAINED if p.startswith("leg/")}
    items = {str(OLD_ONTOLOGY), str(ONTOLOGY)}
    items |= {str(s) for s in d.source_records(baseline)}
    items |= {str(T(str(t)[len(str(OLD_NS)):])) for t in d.module_terms(baseline, OLD_NS)}
    items -= {str(t) for t in unchanged}
    items |= {str(s) for s in module.subjects() if isinstance(s, URIRef) and s not in unchanged}
    return sorted(items)


def file_rows() -> list[dict]:
    """The market-data rows of the files map, in the columns of the full files map's draft (wave 1): each of 1.2's
    files about the market-data module, with what batch B33 built for it."""
    ba = "business_architecture"
    mod = f"ds_business_process/ontology/{MODULE}"
    batch = "ds_business_process/batches/B33-market-data-module"
    built = f"{DECISION} (built by batch B33)"
    later = f"{DECISION}; not built by batch B33: written with the module's first release (Step 10)"
    history = "HC-3 (owner, decision card of 2026-12-02): \"Exclude, note the predecessor\""
    hc2 = "HC-2 (owner, decision card of 2026-12-01): 1.2's decision history and build records are excluded"
    rows = [
        (f"{ba}/domain/market-data-and-commercial-risk-draft.md", "exclude", "excluded", "",
         "a draft the company's subject matter expert answered: decision history; the module is rebuilt from public "
         "evidence", hc2),
        (f"{ba}/ontology/{MODULE}/README.html", "migrate-generalized", "rebuilt", f"{mod}/README.html",
         "the module's guide, regenerated from the Markdown", later),
        (f"{ba}/ontology/{MODULE}/README.md", "migrate-generalized", "generalized", f"{mod}/README.md",
         "the module's guide", later),
        (f"{ba}/ontology/{MODULE}/benchmarks.csv", "superseded", "excluded", f"{mod}/{MODULE}.ttl",
         "its kept benchmarks are in the module, rewritten from public sources; the rest are excluded in the map", built),
        (f"{ba}/ontology/{MODULE}/build_market_data.py", "superseded", "excluded", f"{batch}/build_candidate.py",
         "the batch script builds the module from 1.2's release", built),
        (f"{ba}/ontology/{MODULE}/enumerations.csv", "superseded", "excluded", "",
         "one company's platform listings, excluded in the map with their class", DECISION),
        (f"{ba}/ontology/{MODULE}/market-data.ttl", "superseded", "excluded", f"{mod}/{MODULE}.ttl",
         "its kept terms are in the module", built),
        (f"{ba}/ontology/{MODULE}/market-prices.csv", "superseded", "excluded", f"{mod}/{MODULE}.ttl",
         "its kept prices are in the module, rewritten from public sources; the rest are excluded in the map", built),
        (f"{ba}/ontology/{MODULE}/regions.csv", "superseded", "excluded", f"{mod}/{MODULE}.ttl",
         "its two kept locations are in the module as pricing locations; the rest are excluded in the map", built),
        (f"{ba}/ontology/{MODULE}/series.csv", "superseded", "excluded", f"{mod}/{MODULE}.ttl",
         "its one kept spread is in the module; the rest are excluded in the map", built),
        (f"{ba}/ontology/{MODULE}/shapes.ttl", "superseded", "excluded", f"{mod}/{MODULE}-shapes.ttl",
         "the kept shapes, in the module's shapes file", built),
        (f"{ba}/ontology/{MODULE}/sources.csv", "superseded", "excluded", f"{batch}/sources.csv",
         "the public sources are in the batch's list and the combined register; the internal ones are excluded", built),
        (f"{ba}/ontology/{MODULE}/test_market_data.py", "superseded", "excluded",
         f"{batch}/test_b33_market_data_module.py", "the batch test checks the module, its shapes and its map", built),
        (f"{ba}/ontology/{MODULE}/vocabulary.ttl", "superseded", "excluded", f"{mod}/{MODULE}.ttl",
         "its kept terms are in the module", built),
        (f"{ba}/ontology/releases/{MODULE}/CHANGELOG.md", "superseded", "excluded", "",
         "1.2's cumulative change log of the module; release history; the new change log names it as the "
         "predecessor", history),
    ]
    for name, disposition, kind, target, reason, basis in (
            ("CHANGELOG.md", "migrate-generalized", "rebuilt", f"{mod}/CHANGELOG.md",
             "the module's change log, which opens with a line naming this release and the migration map", built),
            ("catalog.ttl", "migrate-generalized", "rebuilt", f"{mod}/catalog.ttl",
             "the package's catalog record, written by the module's first release", later),
            (f"{MODULE}.jsonld", "migrate-generalized", "rebuilt", f"{mod}/{MODULE}.jsonld",
             "the package's JSON-LD, written by the module's first release", later),
            (f"{MODULE}.ttl", "migrate-generalized", "rebuilt", f"{mod}/{MODULE}.ttl", "the baseline of the module",
             built),
            ("manifest.json", "migrate-generalized", "rebuilt", f"{mod}/manifest.json", "the candidate's manifest",
             built),
            ("shapes.ttl", "migrate-generalized", "rebuilt", f"{mod}/{MODULE}-shapes.ttl", "the kept shapes", built)):
        rows.append((f"{ba}/ontology/releases/{MODULE}/1.1.0/{name}", disposition, kind, target, reason, basis))
    for name in ("CHANGELOG.md", "catalog.ttl", "manifest.json", f"{MODULE}.jsonld", f"{MODULE}.ttl", "shapes.ttl"):
        rows.append((f"{ba}/ontology/releases/previous/{MODULE}/1.0.0/{name}", "superseded", "excluded", "",
                     "1.2's earlier market-data release, which release 1.1.0 superseded; release history", history))
    return [dict(zip(FILE_COLUMNS, r)) | {c: "" for c in COUNT_COLUMNS} for r in sorted(rows)]


# Queries and answers ---------------------------------------------------------------------------------------------
PREFIXES = ("PREFIX dsbp: <https://w3id.org/ds-bp/ontology/>\n"
            "PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>\n")
QUERY_TEXT = {
    "q31c-spread-legs": (
        "# Q31 When are two published spreads the same, and when different? A crack spread is set apart by its legs: "
        "the price each leg uses and its barrels.\n" + PREFIXES +
        "SELECT ?spread ?price ?barrels WHERE {\n"
        "  ?spread a dsbp:BenchmarkSeries ; dsbp:leg ?leg .\n"
        "  ?leg dsbp:benchmark ?price ; dsbp:barrels ?barrels .\n"
        "}\n"),
    "q34c-spread-concepts": (
        "# Q34 Which domain concepts does a spread quantify, without the formula's values? Each leg's benchmark price, "
        "with its benchmark kind and, where it has one, its pricing location.\n" + PREFIXES +
        "SELECT ?spread ?price ?kind ?location WHERE {\n"
        "  ?spread dsbp:leg/dsbp:benchmark ?price .\n"
        "  ?price dsbp:benchmarkKind ?kind .\n"
        "  OPTIONAL { ?price dsbp:region ?location }\n"
        "}\n"),
    "q67-observation-fields": (
        "# Q67 What must a market observation carry? The fields whose domain is the market observation; the location "
        "and price basis come through the price it observes. Two of the question's fields are owed: the commodity "
        "and its specification, and the marker of a differential, have no property yet.\n" + PREFIXES +
        "SELECT ?field WHERE {\n"
        "  ?field rdfs:domain dsbp:MarketObservation .\n"
        "}\n"),
}
# The answers each query must give, written from the evidence, not from the module (check V9 compares them).
NYMEX = T("series/crack-nymex-3-2-1")
ANSWERS = {
    "q31c-spread-legs": (["spread", "price", "barrels"],
                         [(NYMEX, T("benchmark/nymex-ny-harbor-ulsd"), "1"), (NYMEX, T("benchmark/nymex-rbob"), "2"),
                          (NYMEX, T("benchmark/nymex-wti"), "3")]),
    "q34c-spread-concepts": (["spread", "price", "kind", "location"],
                             [(NYMEX, T("benchmark/nymex-ny-harbor-ulsd"), PRODUCT_BENCHMARK, ""),
                              (NYMEX, T("benchmark/nymex-rbob"), PRODUCT_BENCHMARK, ""),
                              (NYMEX, T("benchmark/nymex-wti"), CRUDE_MARKER, "")]),
    "q67-observation-fields": (["field"], [(T(p),) for p in ("assessedFor", "deliveryPeriod", "methodologyVersion",
                                                             "observationOf", "priceUnit")]),
}


def answer_text(name: str) -> str:
    cols, rows = ANSWERS[name]
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(cols)
    w.writerows(sorted(tuple(str(x) for x in r) for r in rows))
    return buf.getvalue()


# The manifest and the change log ---------------------------------------------------------------------------------
def manifest(module_text: bytes, shapes_text: bytes, triples: int) -> str:
    data = {
        "module": MODULE,
        "version": "1.0.0",
        "release_candidate": True,
        "released": False,
        "ontology_iri": str(ONTOLOGY),
        "ontology_iri_status": "provisional: the release batch settles it with the core's own IRI, and changes the "
                               "module, the shapes prefix and the approved list together",
        "requires": {"core": {"path": "ds_business_process/ontology/core/core.ttl",
                              "version": "the working core; no release yet, so no version or checksum to pin"}},
        "owed": {"kpi": "the range of priceOf and seriesOf and every link from a market price or a crack spread to a "
                        "measure wait for the kpi module (batch B35), which 1.2's module required",
                 "question 67": "two of its fields, the commodity with its specification and the marker a differential "
                                "is set against, have no property yet; they are stated only in each price's "
                                "definition (the grade link goes in the integration module)",
                 "futures delivery points": "the delivery point of each futures contract; only spot prices name a "
                                            "pricing location in 1.0",
                 "futures contract terms": "the NYMEX WTI (CL) and RBOB (RB) contract specifications and the NYMEX "
                                           "settlement rules, for each NYMEX contract's own terms; the specification "
                                           "pages were read for unit and quotation only, and the rulebook chapters "
                                           "did not open (decision pack 8, MD-1)",
                 "futures settlement definition": "a tier-1 definition of a futures settlement price, such as the CFTC "
                                                  "glossary's entry, which refused automated reads on 2026-12-02; "
                                                  "ICE's rule is quoted only as an example (decision pack 8, MD-2)",
                 "held terms": "each held price, location and property returns as a new term when a tier-1 source or a "
                               "third company is found (see the map's notes)"},
        "baseline": {"module": MODULE, "version": "1.1.0",
                     "path": "business_architecture/ontology/releases/market-data/1.1.0/market-data.ttl"},
        "decisions": [DECISION],
        "questions": QUERIES,
        "example": "ds_business_process/batches/B33-market-data-module/example-observations.ttl: test data for the "
                   "market-observation shape, never in the package (new-module.md rule 9)",
        "quotations": "the passages the module's terms rest on are in batch B33's quotes.csv, which stays out of the "
                      "package: they are their publishers' text, quoted for citation, not CC BY 4.0",
        "triples": triples,
        "approved_by": None,
        "files": {f"{MODULE}-shapes.ttl": hashlib.sha256(shapes_text).hexdigest(),
                  f"{MODULE}.ttl": hashlib.sha256(module_text).hexdigest()},
    }
    return json.dumps(data, indent=2, sort_keys=False) + "\n"


CHANGELOG = f"""# Change log: Downstream Oil and Gas Business Process Ontology, Market Data

Predecessor: the market-data module of KPI Store 1.2, release 1.1.0; `ds_business_process/migration/market-data-term-map.csv` pairs each of its terms with its new IRI or its reason for leaving.

## 1.0.0 (candidate, not released)

The module's first version under the new namespace, built by batch B33 ({DECISION}). Its release waits for the owner's approval (`new-module.md`, rule 4). What changed from 1.2, term by term, is in the migration map and in batch B33's README.
"""


# Build ------------------------------------------------------------------------------------------------------------
def build() -> dict:
    """Every output, as the text written to its path."""
    baseline, core = load_baseline(), d.load(d.WORKING_CORE)
    module = build_module(baseline, core)
    shapes = build_shapes()
    module_text = module.serialize(format="turtle").encode("utf-8")
    shapes_text = shapes.serialize(format="turtle").encode("utf-8")
    out = {"module": module_text.decode("utf-8"), "shapes": shapes_text.decode("utf-8"),
           "manifest": manifest(module_text, shapes_text, len(module)), "changelog": CHANGELOG,
           "example": build_example().serialize(format="turtle")}
    for key, data, cols in (("map", term_rows(baseline), MAP_COLUMNS),
                            ("files", file_rows(), FILE_COLUMNS + COUNT_COLUMNS)):
        buf = io.StringIO()
        w = csv.DictWriter(buf, fieldnames=cols, lineterminator="\n")
        w.writeheader()
        w.writerows(data)
        out[key] = buf.getvalue()
    out["approved"] = "".join(f"{x}\n" for x in approved(baseline, module))
    for qs in QUERIES.values():
        for q in qs:
            out[f"query:{q}"] = QUERY_TEXT[q]
            out[f"answer:{q}"] = answer_text(q)
    return out


def write(outputs: dict, paths: dict) -> None:
    for key, text in outputs.items():
        paths[key].parent.mkdir(parents=True, exist_ok=True)
        paths[key].write_text(text, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out-dir", type=Path,
                    help="write every output under this folder, by its path under ds_business_process/, instead of "
                         "in place (the test's fresh run)")
    a = ap.parse_args()
    paths = OUT if a.out_dir is None else {k: a.out_dir / p.relative_to(DSBP_ROOT) for k, p in OUT.items()}
    write(build(), paths)
