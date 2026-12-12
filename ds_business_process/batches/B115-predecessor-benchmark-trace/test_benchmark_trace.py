"""Check predecessor coverage and the identities carried into public evidence."""

import csv
from decimal import Decimal
from hashlib import sha256
import io
from itertools import combinations
import json
from pathlib import Path
import runpy

import pytest
from rdflib import Graph, Namespace, URIRef
from rdflib.namespace import DCTERMS, OWL, RDF, SKOS, XSD

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
TABLE = "business_architecture/ontology/market-data/benchmarks.csv"
DS = Namespace("https://w3id.org/ds-bp/ontology/")
EX = Namespace("https://example.org/regional-crack-blend/")
REPORT = URIRef("https://www.sec.gov/Archives/edgar/data/1510295/000151029526000009/mpc-20251231.htm")
CME = "https://www.cmegroup.com/markets/energy/"
RECIPE_LEGS = {
    "wti": (EX.mid, DS.crudeLeg, EX["mid-crude-price"], "WTI crude", 3),
    "meh": (EX.gulf, DS.crudeLeg, EX["gulf-crude-price"], "MEH crude", 3),
    "ans": (EX.west, DS.crudeLeg, EX["west-crude-price"], "ANS crude", 3),
    "usgc-cbob": (EX.gulf, DS.productLeg, EX["gulf-gasoline-price"], "USGC CBOB gasoline", 2),
    "usgc-ulsd": (EX.gulf, DS.productLeg, EX["gulf-diesel-price"], "USGC ULSD", 1),
    "chicago-cbob": (EX.mid, DS.productLeg, EX["mid-gasoline-price"], "Chicago CBOB gasoline", 2),
    "chicago-ulsd": (EX.mid, DS.productLeg, EX["mid-diesel-price"], "Chicago ULSD", 1),
    "la-carbob": (EX.west, DS.productLeg, EX["west-gasoline-price"], "Los Angeles CARBOB", 2),
    "la-carb-diesel": (EX.west, DS.productLeg, EX["west-diesel-price"], "Los Angeles CARB diesel", 1),
}
CONTRACTS = {
    "nymex-wti": ("CL", URIRef(CME + "crude-oil/light-sweet-crude.contractSpecs.html")),
    "nymex-rbob": ("RB", URIRef(CME + "refined-products/rbob-gasoline.contractSpecs.html")),
    "nymex-ny-harbor-ulsd": ("HO", URIRef(CME + "refined-products/heating-oil.contractSpecs.html")),
}


@pytest.fixture(scope="module")
def predecessor():
    verifier = runpy.run_path(str(HERE.parent / "B66-release-file-map/build_files_map.py"))
    content = verifier["committed_blob"](verifier["REPO"], verifier["BASELINE"], TABLE)
    return list(csv.DictReader(io.StringIO(content.decode("utf-8"), newline="")))


@pytest.fixture()
def trace():
    with (HERE / "benchmark-trace.csv").open(newline="", encoding="utf-8") as stream:
        reader = csv.DictReader(stream)
        assert reader.fieldnames == ["source_row", "row_sha256", "disposition", "target", "public_source"]
        return list(reader)


def check_trace(predecessor, trace):
    assert len(predecessor) == 24
    assert [int(row["source_row"]) for row in trace] == list(range(1, 25))
    assert [row["slug"] for row in predecessor[:12]] == [*RECIPE_LEGS, *CONTRACTS]
    for index, (original, row) in enumerate(zip(predecessor, trace, strict=True)):
        assert None not in row and None not in row.values()
        payload = json.dumps(original, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
        assert row["row_sha256"] == sha256(payload).hexdigest()
        slug = original["slug"]
        if index < 9:
            assert original["source"] == "MPC-S01"
            expected = ("reporting-example", str(RECIPE_LEGS[slug][2]), str(REPORT))
        elif index < 12:
            assert original["source"] == "CME-FRESH"
            expected = ("reference", str(DS[f"benchmark/{slug}"]), str(CONTRACTS[slug][1]))
        else:
            assert original["source"] == "MPC-ECON"
            assert original["mpr"]
            expected = ("company-layer", "", "")
        assert (row["disposition"], row["target"], row["public_source"]) == expected


def test_trace_covers_the_frozen_table(predecessor, trace):
    check_trace(predecessor, trace)


@pytest.mark.parametrize("defect", ["missing", "duplicate", "bad digest", "wrong leg", "private mapping"])
def test_trace_rejects_invalid_rows(predecessor, trace, defect):
    if defect == "missing":
        trace.pop()
    elif defect == "duplicate":
        trace[-1] = trace[-2].copy()
    elif defect == "bad digest":
        trace[-1]["row_sha256"] = "0" * 64
    elif defect == "wrong leg":
        trace[0]["target"] = trace[1]["target"]
    else:
        trace[-1]["target"] = trace[9]["target"]
    with pytest.raises(AssertionError):
        check_trace(predecessor, trace)


def test_price_definitions_belong_to_the_filed_recipes():
    graph = Graph().parse(HERE.parent / "B111-weighted-crack-series/fixtures/regional-weights.ttl")
    for series, role, price, label, barrels in RECIPE_LEGS.values():
        assert (price, RDF.type, DS.MarketPriceDefinition) in graph
        assert (series, DCTERMS.source, REPORT) in graph
        legs = set(graph.subjects(DS.legPriceDefinition, price))
        assert len(legs) == 1
        assert legs <= set(graph.objects(series, role))
        assert set(map(str, graph.objects(price, SKOS.prefLabel))) == {label}
        leg, = legs
        quantity, = graph.objects(leg, DS.legBarrels)
        assert quantity.datatype == XSD.decimal
        assert quantity.toPython() == Decimal(barrels)


def test_exchange_futures_use_the_cme_sources_and_futures_basis(predecessor):
    graph = Graph().parse(PROJECT / "ontology/market-data/market-data.ttl")
    graph.parse(HERE.parent / "B111-weighted-crack-series/fixtures/regional-weights.ttl")
    settlement = DS["price-basis/futures-settlement"]
    filed_wti = RECIPE_LEGS["wti"][2]
    eia_wti = DS["benchmark/wti"]
    cme_wti = DS["benchmark/nymex-wti"]
    assert (eia_wti, DCTERMS.source, URIRef("https://www.eia.gov/dnav/pet/TblDefs/pet_pri_spt_tbldef2.asp")) in graph
    assert set(graph.objects(eia_wti, DS.priceBasis)) == {DS["price-basis/spot"]}
    for left, right in combinations((filed_wti, eia_wti, cme_wti), 2):
        for predicate in (OWL.sameAs, SKOS.exactMatch):
            assert (left, predicate, right) not in graph
            assert (right, predicate, left) not in graph
    kinds = {row["slug"]: row["kind"] for row in predecessor[9:12]}
    for slug, (ticker, source) in CONTRACTS.items():
        benchmark = DS[f"benchmark/{slug}"]
        assert (benchmark, RDF.type, DS.Benchmark) in graph
        assert (benchmark, DCTERMS.source, source) in graph
        assert set(graph.objects(benchmark, DS.priceBasis)) == {settlement}
        assert set(graph.objects(benchmark, DS.benchmarkKind)) == {DS[f"benchmark-kind/{kinds[slug]}"]}
        assert str(graph.value(benchmark, SKOS.prefLabel)).endswith(f"({ticker})")
        for predicate in (OWL.sameAs, SKOS.exactMatch):
            assert (benchmark, predicate, filed_wti) not in graph
            assert (filed_wti, predicate, benchmark) not in graph


def test_mixed_market_tables_enter_the_owner_exclusion_review(monkeypatch):
    verifier = runpy.run_path(str(HERE.parent / "B66-release-file-map/build_files_map.py"))
    ledgers = sorted((PROJECT / "migration").glob("*-files.csv"))
    source_rows = verifier["collect"](ledgers)
    excluded = {row["path"]: row for row in verifier["excluded_rows"](source_rows)}
    successors = {
        "benchmarks.csv": "batches/B115-predecessor-benchmark-trace/benchmark-trace.csv",
        "series.csv": "batches/B112-predecessor-series-trace/series-trace.csv",
        "regions.csv": "ontology/market-data/market-data.ttl",
    }
    selected = []
    for name, successor in successors.items():
        row = excluded[f"business_architecture/ontology/market-data/{name}"]
        assert (row["disposition"], row["kind"]) == ("superseded", "excluded")
        assert row["target_path"] == f"ds_business_process/{successor}"
        assert verifier["regular_target"](verifier["REPO"], row["target_path"]) == PROJECT / successor
        assert "awaits owner approval" in row["basis"]
        selected.append(row)
    enforce = verifier["verify_owner_exclusions"]
    with pytest.raises(ValueError, match="needs the owner's approved exclusion list"):
        enforce(selected, verifier["REPO"], "source-commit", set())

    approval = verifier["APPROVED_EXCLUSIONS"]
    for omitted in selected:
        incomplete = verifier["map_text"](verifier["excluded_rows"](
            [row for row in selected if row != omitted])).encode("utf-8")
        monkeypatch.setitem(enforce.__globals__, "committed_blob", lambda *_: incomplete)
        with pytest.raises(ValueError, match="approved exclusion list differs"):
            enforce(selected, verifier["REPO"], "source-commit", {approval})
