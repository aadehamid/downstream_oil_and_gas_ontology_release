"""Check the first price table dispositions against the pinned predecessor."""

import csv
from hashlib import sha256
import json
from pathlib import Path
import re
import runpy

import pytest
from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import DCTERMS, OWL, RDF, SKOS

from ds_business_process.validation.dsbp_checks import module_moved, read_map

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
OLD = Namespace("https://w3id.org/mpc/ontology/modules/market-data/")
DS = Namespace("https://w3id.org/ds-bp/ontology/")
TABLE = "business_architecture/ontology/market-data/market-prices.csv"
ARCHIVE = "business_architecture/ontology/releases/market-data/1.1.0/market-data.ttl"
EIA = URIRef("https://www.eia.gov/dnav/pet/TblDefs/pet_pri_spt_tbldef2.asp")
EPA = URIRef("https://www.epa.gov/renewable-fuel-standard/overview-renewable-fuel-standard-program")
CFR = URIRef("https://www.ecfr.gov/current/title-40/chapter-I/subchapter-C/part-80/subpart-M/section-80.1425")
CORE_PRICE_FIELDS = {
    RDF.type, DCTERMS.source, SKOS.definition, SKOS.inScheme, SKOS.notation, SKOS.prefLabel, SKOS.topConceptOf,
}
MAPPING_FIELDS = {
    OWL.sameAs, OWL.equivalentClass, OWL.equivalentProperty, DCTERMS.replaces, DCTERMS.isReplacedBy,
    SKOS.mappingRelation, SKOS.exactMatch, SKOS.closeMatch, SKOS.broadMatch, SKOS.narrowMatch, SKOS.relatedMatch,
}
PUBLIC_NOTES = {
    "nyh-ulsd": "Replaces the owner-sourced cash and unnamed basis variants with the EIA spot scope for New York Harbor No. 2 ULSD. The inherited comparator has no confirmed public identity. DSBP-DEC-0246.",
    "usgc-jet": "Replaces the owner-sourced cash and unnamed basis variants with the EIA spot scope for kerosene-type jet fuel delivered to Texas and Louisiana coastal ports. The inherited comparator has no confirmed public identity. DSBP-DEC-0246.",
    "biodiesel-d4-rin": "Carries the generic market price definition for separated D4 credits for biomass-based diesel. The assessment publisher and vintage remain unspecified. Any identity with the prior assessment remains unverified. DSBP-DEC-0246.",
    "ethanol-d6-rin": "Carries the generic market price definition for separated D6 renewable fuel credits. The scope extends beyond ethanol and specifies neither an assessment publisher nor a vintage. Any identity with the prior assessment remains unverified. DSBP-DEC-0246.",
}
EXPECTED_DEFINITIONS = {
    "nyh-ulsd": "The spot price of ultra-low sulfur diesel, No. 2 diesel fuel with no more than 15 parts per million of sulfur, for delivery in New York Harbor.",
    "usgc-jet": "The spot price of kerosene-type jet fuel for delivery in any port city along the coastline of Texas and Louisiana.",
    "biodiesel-d4-rin": "The market price of a separated Renewable Identification Number (RIN) with the D code 4, which denotes fuel categorized as biomass-based diesel under the Renewable Fuel Standard.",
    "ethanol-d6-rin": "The market price of a separated Renewable Identification Number (RIN) with the D code 6, which denotes fuel categorized as renewable fuel under the Renewable Fuel Standard.",
}
SETTLEMENT_NOTE = "The private settlement binding remains at the pinned predecessor. The contract identity is unverified. DSBP-DEC-0246."
REUSED_NOTE = "Preserve the exact deployment price binding in the protected predecessor under DSBP-DEC-0245."
SPOT = {"nyh-ulsd": "new-york-harbor", "usgc-jet": "usgc"}
RIN = {"biodiesel-d4-rin": ("4", "biomass-based diesel"), "ethanol-d6-rin": ("6", "renewable fuel")}


@pytest.fixture(scope="module")
def frozen():
    verifier = runpy.run_path(str(HERE.parent / "B66-release-file-map/build_files_map.py"))
    repo, commit = verifier["REPO"], verifier["BASELINE"]
    table = verifier["committed_blob"](repo, commit, TABLE).decode("utf-8")
    archive = verifier["committed_blob"](repo, commit, ARCHIVE)
    return list(csv.DictReader(table.splitlines(keepends=True))), Graph().parse(data=archive, format="turtle")


@pytest.fixture()
def trace():
    with (HERE / "price-trace.csv").open(newline="", encoding="utf-8") as stream:
        reader = csv.DictReader(stream)
        assert reader.fieldnames == ["source_row", "row_sha256", "disposition", "target", "public_sources"]
        return list(reader)


def assert_price_table_trace(frozen_rows, rows):
    assert len(frozen_rows) == 44
    selected = [
        ordinal
        for ordinal, row in enumerate(frozen_rows, 1)
        if row["slug"].removeprefix("price-") in SPOT.keys() | RIN.keys()
        or (row["reported_as"] == "settlement" and row["mpr"])
    ]
    assert len(selected) == 9
    assert [int(row["source_row"]) for row in rows] == selected
    for ordinal, row in zip(selected, rows, strict=True):
        assert None not in row and None not in row.values()
        original = frozen_rows[ordinal - 1]
        payload = json.dumps(original, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
        assert row["row_sha256"] == sha256(payload).hexdigest()
        name = original["slug"].removeprefix("price-")
        if name in SPOT or name in RIN:
            assert row["disposition"] == "public-analogue"
            assert row["target"] == str(DS[f"price/{name}"])
            assert row["public_sources"].split() == ([str(EIA)] if name in SPOT else [str(EPA), str(CFR)])
        else:
            assert (row["disposition"], row["target"], row["public_sources"]) == ("company-layer", "", "")


def test_price_rows_trace_to_the_frozen_table(frozen, trace):
    assert_price_table_trace(frozen[0], trace)


@pytest.mark.parametrize("defect", (
    "wrong digest", "omission", "private public target", "omitted source", "wrong source",
    "wrong disposition", "duplicate row",
))
def test_broken_price_trace_is_refused(frozen, trace, defect):
    if defect == "wrong digest":
        trace[0]["row_sha256"] = "0" * 64
    elif defect == "omission":
        trace.pop()
    elif defect == "omitted source":
        trace[0]["public_sources"] = ""
    elif defect == "wrong source":
        trace[0]["public_sources"] = str(EPA)
    elif defect == "wrong disposition":
        trace[0]["disposition"] = "company-layer"
    elif defect == "duplicate row":
        trace.append(trace[0].copy())
    else:
        row = next(row for row in trace if row["disposition"] == "company-layer")
        row["target"] = str(DS["price/nyh-ulsd"])
    with pytest.raises(AssertionError):
        assert_price_table_trace(frozen[0], trace)


@pytest.fixture()
def model():
    module = PROJECT / "ontology/market-data"
    return (Graph().parse(module / "market-data.ttl"), Graph().parse(module / "market-data-shapes.ttl"))


@pytest.fixture()
def ledger():
    return read_map(PROJECT / "migration/market-data-term-map.csv")


def assert_price_boundaries(frozen, trace, model, ledger):
    frozen_rows, original = frozen
    graph, shapes = model
    source = Graph()
    rows = []
    protected = set()
    reused = set()
    by_iri = {row["baseline_iri"]: row for row in ledger}
    assert len(ledger) == len(by_iri)
    for entry in trace:
        record = frozen_rows[int(entry["source_row"]) - 1]
        name = record["slug"].removeprefix("price-")
        old = OLD[f"benchmark/{record['reuses']}"] if record["reuses"] else OLD[f"price/{name}"]
        row = by_iri[str(old)]
        rows.append(row)
        for triple in original.triples((old, None, None)):
            source.add(triple)
        if entry["disposition"] == "company-layer":
            assert row["status"] == "excluded" and not row["new_iri"]
            protected.add(old)
            if record["reuses"]:
                reused.add(old)
            assert row["note"] == (REUSED_NOTE if record["reuses"] else SETTLEMENT_NOTE)
        else:
            assert row["status"] == "modified"
            assert row["new_iri"] == entry["target"]
            assert row["note"] == PUBLIC_NOTES[name]
            binding = URIRef(entry["target"])
            assert set(graph.objects(binding, RDF.type)) == {SKOS.Concept, DS.MarketPrice}
            assert not list(graph.subjects(DS.profilePriceDefinition, binding)), "The public scope leaves the quotation profile unspecified"
            assert set(graph.objects(binding, SKOS.definition)) == {
                Literal(EXPECTED_DEFINITIONS[name], lang="en")
            }, "Public price definition must match its sourced scope"
            for field in MAPPING_FIELDS:
                assert (binding, field, None) not in graph
                assert (None, field, binding) not in graph
            assert {URIRef(url) for url in entry["public_sources"].split()} <= set(
                graph.objects(binding, DCTERMS.source)
            )

    assert len(protected) == 5
    assert len(reused) == 1
    assert len(rows) == len(protected) + len(PUBLIC_NOTES)
    ids = "|".join(sorted(str(iri).rsplit("-", 1)[-1] for iri in protected))
    pattern = re.compile(rf"(?i)(?<![a-z0-9])(?:price[\s_-]*master|owner[\s_-]*assets|(?:mpr[\s_-]*)?(?:{ids}))(?![a-z0-9])")
    for export in (graph, shapes):
        terms = {term for triple in export for term in triple if isinstance(term, (URIRef, Literal))}
        assert not any(pattern.search(str(term)) for term in terms), "Protected deployment binding leaked"
    assert module_moved(source, rows, graph, [], OLD) == []
    for name, location in SPOT.items():
        price = DS[f"price/{name}"]
        assert set(graph.predicates(price)) <= CORE_PRICE_FIELDS | {DS.region, DS.priceBasis, DS.priceOf}
        assert set(graph.objects(price, DS.region)) == {DS[f"region/{location}"]}
        assert set(graph.objects(price, DS.priceBasis)) == {DS["price-basis/spot"]}
        assert (price, DCTERMS.source, EIA) in graph

    for name, (code, category) in RIN.items():
        price = DS[f"price/{name}"]
        assert set(graph.predicates(price)) <= CORE_PRICE_FIELDS
        assert (price, DCTERMS.source, EPA) in graph
        assert (price, DCTERMS.source, CFR) in graph
        assert set(graph.objects(price, SKOS.prefLabel)) == {Literal(f"D{code} ({category}) RIN price", lang="en")}



def test_reviewed_price_terms_keep_their_public_and_protected_boundaries(frozen, trace, model, ledger):
    assert_price_boundaries(frozen, trace, model, ledger)


@pytest.mark.parametrize("defect", (
    "shape binding", "protected text", "incoming equivalence", "assumed RIN basis",
    "assumed spot marker", "implied quotation profile", "omitted statutory source", "narrowed RIN label",
    "duplicated map row", "false note", "unsupported vintage", "alternate private IRI", "private view name",
))
def test_refuses_price_binding_regressions(frozen, trace, model, ledger, defect):
    graph, shapes = model
    spot = DS["price/nyh-ulsd"]
    rin = DS["price/ethanol-d6-rin"]
    protected = next(row for row in ledger if row["note"] == SETTLEMENT_NOTE)
    message = None
    if defect == "shape binding":
        shapes.add((URIRef(protected["baseline_iri"]), RDF.type, DS.MarketPrice))
        message = "Protected deployment binding leaked"
    elif defect == "protected text":
        graph.add((DS["example-neutral"], SKOS.note, Literal("Use the protected PriceMaster binding")))
        message = "Protected deployment binding leaked"
    elif defect == "alternate private IRI":
        shapes.add((DS["quotation-profile/mpr_572"], RDF.type, DS.MarketQuotationProfile))
        message = "Protected deployment binding leaked"
    elif defect == "private view name":
        graph.add((DS["example-neutral"], SKOS.note, Literal("Uses OWNER-ASSETS")))
        message = "Protected deployment binding leaked"
    elif defect == "unsupported vintage":
        graph.set((rin, SKOS.definition, Literal(EXPECTED_DEFINITIONS["ethanol-d6-rin"] + " Uses 2026 credits.", lang="en")))
        message = "Public price definition must match its sourced scope"
    elif defect == "implied quotation profile":
        graph.add((DS["quotation-profile/assumed-cash"], DS.profilePriceDefinition, spot))
        message = "The public scope leaves the quotation profile unspecified"
    elif defect == "incoming equivalence":
        graph.add((DS["benchmark/wti"], SKOS.closeMatch, spot))
    elif defect == "assumed RIN basis":
        graph.add((rin, DS.priceBasis, DS["price-basis/spot"]))
    elif defect == "assumed spot marker":
        graph.add((spot, DS.differentialMarker, DS["benchmark/wti"]))
    elif defect == "omitted statutory source":
        graph.remove((rin, DCTERMS.source, CFR))
    elif defect == "narrowed RIN label":
        graph.set((rin, SKOS.prefLabel, Literal("Ethanol-only RIN price", lang="en")))
    elif defect == "duplicated map row":
        ledger.append(protected)
    else:
        protected["note"] = "Maps to an exchange futures contract."
    with pytest.raises(AssertionError, match=message):
        assert_price_boundaries(frozen, trace, model, ledger)
