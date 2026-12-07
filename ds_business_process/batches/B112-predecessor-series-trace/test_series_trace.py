"""Check coverage, fixity and public references for the predecessor series table."""

import csv
from decimal import Decimal
from hashlib import sha256
import io
import json
from pathlib import Path
import runpy

import pytest
from rdflib import Graph, Namespace, URIRef
from rdflib.namespace import DCTERMS, RDF, SKOS

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
VERIFIER = HERE.parent / "B66-release-file-map" / "build_files_map.py"
TABLE = "business_architecture/ontology/market-data/series.csv"
DS = Namespace("https://w3id.org/ds-bp/ontology/")
EX = Namespace("https://example.org/regional-crack-blend/")
REPORT = URIRef("https://www.sec.gov/Archives/edgar/data/1510295/000151029526000009/mpc-20251231.htm")
CME = URIRef("https://www.cmegroup.com/articles/2024/trading-crack-spreads.html")
SERIES = DS["series/crack-nymex-3-2-1"]
PUBLIC = [EX.gulf, EX.mid, EX.west, EX.blended, SERIES]


@pytest.fixture(scope="module")
def predecessor():
    tools = runpy.run_path(str(VERIFIER))
    content = tools["committed_blob"](tools["REPO"], tools["BASELINE"], TABLE)
    return list(csv.DictReader(io.StringIO(content.decode("utf-8"), newline="")))


@pytest.fixture()
def trace():
    with (HERE / "series-trace.csv").open(newline="", encoding="utf-8") as stream:
        return list(csv.DictReader(stream))


def check_trace(predecessor, trace):
    assert [int(row["source_row"]) for row in trace] == list(range(1, len(predecessor) + 1))
    assert len(predecessor) == 15
    for index, (original, row) in enumerate(zip(predecessor, trace, strict=True)):
        payload = json.dumps(original, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
        assert row["row_sha256"] == sha256(payload).hexdigest()
        if index < 5:
            assert row["disposition"] == ("reporting-example" if index < 4 else "reference")
            assert row["target"] == str(PUBLIC[index])
            assert row["public_source"] == str(REPORT if index < 4 else CME)
        else:
            assert original["source"] in {"MPC-ECON", "OWNER-ASSETS"}
            assert original["mpr"]
            assert row["disposition"] == "company-layer"
            assert row["target"] == row["public_source"] == ""


def test_trace_accounts_for_the_public_and_company_layer_rows(predecessor, trace):
    check_trace(predecessor, trace)


@pytest.mark.parametrize("defect", ["missing", "duplicate", "bad digest", "made public"])
def test_invalid_trace_fails(predecessor, trace, defect):
    if defect == "missing":
        trace.pop()
    elif defect == "duplicate":
        trace[-1] = trace[-2].copy()
    elif defect == "bad digest":
        trace[0]["row_sha256"] = "0" * 64
    else:
        trace[-1]["target"] = str(SERIES)
    with pytest.raises(AssertionError):
        check_trace(predecessor, trace)


def test_public_destinations_have_the_verified_sources():
    market = Graph().parse(PROJECT / "ontology/market-data/market-data.ttl")
    assert (SERIES, RDF.type, DS.BenchmarkSeries) in market
    assert (SERIES, DCTERMS.source, CME) in market
    fixture = Graph().parse(HERE.parent / "B111-weighted-crack-series/fixtures/regional-weights.ttl")
    assert (EX.blended, RDF.type, DS.CompositeCrackSpreadSeries) in fixture
    for series in (EX.gulf, EX.mid, EX.west, EX.blended):
        assert (series, DCTERMS.source, REPORT) in fixture


def test_public_regional_recipes_retain_the_published_barrels(predecessor):
    fixture = Graph().parse(HERE.parent / "B111-weighted-crack-series/fixtures/regional-weights.ttl")
    price_labels = {
        "meh": "MEH crude", "wti": "WTI crude", "ans": "ANS crude",
        "usgc-cbob": "USGC CBOB gasoline", "usgc-ulsd": "USGC ULSD",
        "chicago-cbob": "Chicago CBOB gasoline", "chicago-ulsd": "Chicago ULSD",
        "la-carbob": "Los Angeles CARBOB", "la-carb-diesel": "Los Angeles CARB diesel",
    }
    for index, series in enumerate(PUBLIC[:3]):
        crude, = fixture.objects(series, DS.crudeLeg)
        products = list(fixture.objects(series, DS.productLeg))
        assert len(products) == 2
        assert (series, RDF.type, DS.FractionalCrackSpreadSeries) in fixture
        actual = {
            str(fixture.value(fixture.value(leg, DS.legPriceDefinition), SKOS.prefLabel)):
            Decimal(str(fixture.value(leg, DS.legBarrels)))
            for leg in (crude, *products)
        }
        frozen_legs = (component.split(":") for component in predecessor[index]["legs"].split(";"))
        assert actual == {price_labels[slug]: Decimal(barrels) for slug, barrels in frozen_legs}
