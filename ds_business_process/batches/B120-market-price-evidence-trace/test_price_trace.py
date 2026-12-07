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
    "biodiesel-d4-rin": "Carries the generic market price definition for separated D4 credits for biomass-based diesel. The assessment publisher and vintage remain unspecified. DSBP-DEC-0246.",
    "ethanol-d6-rin": "Carries the generic market price definition for separated D6 renewable fuel credits. The scope extends beyond ethanol and specifies neither an assessment publisher nor a vintage. DSBP-DEC-0246.",
}
SETTLEMENT_NOTE = "The private settlement binding remains at the pinned predecessor. The contract identity is unverified. DSBP-DEC-0246."
REUSED_NOTE = "Preserve the exact deployment price binding in the protected predecessor under DSBP-DEC-0245."
SPOT = {"nyh-ulsd": ("new-york-harbor", "ultra-low sulfur diesel"),
        "usgc-jet": ("usgc", "kerosene-type jet fuel")}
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


@pytest.mark.parametrize("defect", ["wrong digest", "omission", "private public target"])
def test_broken_price_trace_is_refused(frozen, trace, defect):
    if defect == "wrong digest":
        trace[0]["row_sha256"] = "0" * 64
    elif defect == "omission":
        trace.pop()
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
            assert not list(graph.subjects(DS.profilePriceDefinition, binding))
            for field in MAPPING_FIELDS:
                assert (binding, field, None) not in graph
                assert (None, field, binding) not in graph
            assert {URIRef(url) for url in entry["public_sources"].split()} <= set(
                graph.objects(binding, DCTERMS.source)
            )

    assert len(protected) == 5
    assert len(reused) == 1
    assert len(rows) == len(protected) + len(PUBLIC_NOTES)
    local_paths = {str(iri).removeprefix(str(OLD)) for iri in protected}
    forbidden = protected | {DS[path] for path in local_paths}
    ids = "|".join(sorted(path.split("-")[-1] for path in local_paths))
    pattern = re.compile(rf"(?i)\b(?:price master|{ids})\b")
    for export in (graph, shapes):
        assert not {term for triple in export for term in triple} & forbidden
        assert not any(pattern.search(str(value)) for value in export.objects() if isinstance(value, Literal))
    assert module_moved(source, rows, graph, [], OLD) == []
    for name, (location, product) in SPOT.items():
        price = DS[f"price/{name}"]
        assert set(graph.predicates(price)) <= CORE_PRICE_FIELDS | {DS.region, DS.priceBasis, DS.priceOf}
        assert set(graph.objects(price, DS.region)) == {DS[f"region/{location}"]}
        assert set(graph.objects(price, DS.priceBasis)) == {DS["price-basis/spot"]}
        assert product in str(graph.value(price, SKOS.definition, any=False))
        assert (price, DCTERMS.source, EIA) in graph

    for name, (code, category) in RIN.items():
        price = DS[f"price/{name}"]
        assert set(graph.predicates(price)) <= CORE_PRICE_FIELDS
        assert (price, DCTERMS.source, EPA) in graph
        assert (price, DCTERMS.source, CFR) in graph
        assert set(graph.objects(price, SKOS.prefLabel)) == {Literal(f"D{code} ({category}) RIN price", lang="en")}
        definition = str(graph.value(price, SKOS.definition, any=False))
        assert all(part in definition for part in ("separated Renewable Identification Number", f"D code {code}", category))
        assert "ethanol" not in definition.casefold()



def test_reviewed_price_terms_keep_their_public_and_protected_boundaries(frozen, trace, model, ledger):
    assert_price_boundaries(frozen, trace, model, ledger)


@pytest.mark.parametrize("defect", (
    "shape binding", "protected text", "incoming equivalence", "assumed RIN basis",
    "assumed spot marker", "omitted statutory source", "narrowed RIN label", "duplicated map row", "false note",
))
def test_refuses_price_binding_regressions(frozen, trace, model, ledger, defect):
    graph, shapes = model
    spot = DS["price/nyh-ulsd"]
    rin = DS["price/ethanol-d6-rin"]
    protected = next(row for row in ledger if row["note"] == SETTLEMENT_NOTE)
    if defect == "shape binding":
        shapes.add((URIRef(protected["baseline_iri"]), RDF.type, DS.MarketPrice))
    elif defect == "protected text":
        graph.add((spot, SKOS.note, Literal("Use the protected Price Master binding")))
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
    with pytest.raises(AssertionError):
        assert_price_boundaries(frozen, trace, model, ledger)
