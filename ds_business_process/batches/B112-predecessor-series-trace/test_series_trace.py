"""Check coverage, fixity and public references for the predecessor series table."""

import csv
from decimal import Decimal
from hashlib import sha256
import io
import json
from pathlib import Path
import re
import runpy

import pytest
from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import DCTERMS, RDF, SKOS

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
VERIFIER = HERE.parent / "B66-release-file-map" / "build_files_map.py"
TABLE = "business_architecture/ontology/market-data/series.csv"
DS = Namespace("https://w3id.org/ds-bp/ontology/")
EX = Namespace("https://example.org/regional-crack-blend/")
REPORT = URIRef("https://www.sec.gov/Archives/edgar/data/1510295/000151029526000009/mpc-20251231.htm")
QUARTER = URIRef("https://www.sec.gov/Archives/edgar/data/1510295/000151029526000061/mpc-20260630.htm")
CME = URIRef("https://www.cmegroup.com/articles/2024/trading-crack-spreads.html")
SERIES = DS["series/crack-nymex-3-2-1"]
PUBLIC = [EX.gulf, EX.mid, EX.west, EX.blended, SERIES]
PUBLIC_SLUGS = [
    "crack-gulf-coast-3-2-1", "crack-mid-continent-3-2-1", "crack-west-coast-3-2-1",
    "crack-blended-3-2-1", "crack-nymex-3-2-1",
]
FIXTURE = HERE.parent / "B111-weighted-crack-series/fixtures/regional-weights.ttl"


@pytest.fixture(scope="module")
def predecessor():
    tools = runpy.run_path(str(VERIFIER))
    content = tools["committed_blob"](tools["REPO"], tools["BASELINE"], TABLE)
    return list(csv.DictReader(io.StringIO(content.decode("utf-8"), newline="")))


@pytest.fixture()
def trace():
    with (HERE / "series-trace.csv").open(newline="", encoding="utf-8") as stream:
        reader = csv.DictReader(stream)
        assert reader.fieldnames == ["source_row", "row_sha256", "disposition", "target", "public_source"]
        return list(reader)


def check_trace(predecessor, trace):
    assert [int(row["source_row"]) for row in trace] == list(range(1, len(predecessor) + 1))
    assert len(predecessor) == 15
    assert [row["slug"] for row in predecessor[:5]] == PUBLIC_SLUGS
    assert [row["source"] for row in predecessor[:5]] == ["MPC-S01"] * 4 + ["CME-CRACK"]
    for index, (original, row) in enumerate(zip(predecessor, trace, strict=True)):
        assert None not in row and None not in row.values()
        payload = json.dumps(original, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
        assert row["row_sha256"] == sha256(payload).hexdigest()
        if index < 5:
            assert row["disposition"] == ("reporting-example" if index < 4 else "reference")
            assert row["target"] == str(PUBLIC[index])
            expected_sources = (REPORT, QUARTER) if index == 3 else (REPORT if index < 4 else CME,)
            assert row["public_source"].split(" | ") == list(map(str, expected_sources))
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
    fixture = Graph().parse(FIXTURE)
    assert (EX.blended, RDF.type, DS.CompositeCrackSpreadSeries) in fixture
    for series in (EX.gulf, EX.mid, EX.west, EX.blended):
        assert set(fixture.objects(series, DCTERMS.source)) == {REPORT}


def test_public_regional_recipes_retain_the_published_barrels(predecessor):
    fixture = Graph().parse(FIXTURE)
    price_labels = {
        "meh": "MEH crude", "wti": "WTI crude", "ans": "ANS crude",
        "usgc-cbob": "USGC CBOB gasoline", "usgc-ulsd": "USGC ULSD",
        "chicago-cbob": "Chicago CBOB gasoline", "chicago-ulsd": "Chicago ULSD",
        "la-carbob": "Los Angeles CARBOB", "la-carb-diesel": "Los Angeles CARB diesel",
    }
    names = ("USGC MEH 3-2-1", "Mid-Continent WTI 3-2-1", "West Coast ANS 3-2-1")
    for index, (series, name) in enumerate(zip(PUBLIC[:3], names, strict=True)):
        assert (series, RDF.type, DS.FractionalCrackSpreadSeries) in fixture
        assert set(map(str, fixture.objects(series, DS.publishedRecipeName))) == {name}
        crude, *products = [component.split(":") for component in predecessor[index]["legs"].split(";")]
        for role, expected in ((DS.crudeLeg, [crude]), (DS.productLeg, products)):
            legs = set(fixture.objects(series, role))
            assert len(legs) == len(expected)
            actual = set()
            for leg in legs:
                price, = fixture.objects(leg, DS.legPriceDefinition)
                label, = fixture.objects(price, SKOS.prefLabel)
                barrels, = fixture.objects(leg, DS.legBarrels)
                actual.add((str(label), Decimal(str(barrels))))
            assert actual == {(price_labels[slug], Decimal(barrels)) for slug, barrels in expected}


def test_filed_and_exchange_leg_roles(predecessor):
    fixture = Graph().parse(FIXTURE)
    for series, crude_slug in zip(PUBLIC[:3], ("gulf", "mid", "west"), strict=True):
        assert set(fixture.objects(series, DS.crudeLeg)) == {EX[f"{crude_slug}-crude"]}
        assert set(fixture.objects(series, DS.productLeg)) == {
            EX[f"{crude_slug}-gasoline"], EX[f"{crude_slug}-diesel"]
        }
    regions = dict(zip(PUBLIC_SLUGS[:3], PUBLIC[:3], strict=True))
    constituents = {regions[name] for name in predecessor[3]["blend_of"].split(";")}
    sources = {EX.prior: REPORT, EX.subsequent: REPORT, EX["first-half-2026"]: QUARTER}
    assert set(fixture.objects(EX.blended, DS.blendProfile)) == sources.keys()
    for profile, source in sources.items():
        assert set(fixture.objects(profile, DCTERMS.source)) == {source}
        components = list(fixture.objects(profile, DS.blendComponent))
        assert len(components) == len(constituents)
        assert {fixture.value(component, DS.constituentSeries) for component in components} == constituents

    market = Graph().parse(PROJECT / "ontology/market-data/market-data.ttl")
    expected = [entry.split(":") for entry in predecessor[4]["legs"].split(";")]
    actual = [
        (int(market.value(leg, DS.recipeLegPosition)),
         str(market.value(leg, DS.benchmark)).removeprefix(str(DS["benchmark/"])),
         int(market.value(leg, DS.barrels)))
        for leg in market.objects(SERIES, DS.leg)
    ]
    assert sorted(actual) == [(position, slug, int(barrels))
                              for position, (slug, barrels) in enumerate(expected, 1)]


def assert_no_private_series_evidence(graph, predecessor):
    private = predecessor[5:]
    private_slugs = {row["slug"] for row in private}
    private_ids = {row["mpr"] for row in predecessor[4:] if row["mpr"]}
    for row in private:
        for leg in row["legs"].split(";"):
            marker = leg.partition(":")[0]
            if marker.startswith("mpr-"):
                private_slugs.add(marker)
                private_ids.add(marker.removeprefix("mpr-"))

    def phrases(records):
        return {
            value.casefold().strip()
            for row in records
            for value in (*(row[key] for key in ("label", "note", "definition")), *row["aliases"].split(";"))
            if value.strip()
        }

    unique_phrases = phrases(private) - phrases(predecessor[:5])
    content = sorted(private_slugs | private_ids | unique_phrases)
    protected = re.compile(
        r"(?<![a-z0-9])(?:" + "|".join(map(re.escape, content)) + r")(?![a-z0-9])", re.I
    )
    internal_ref = re.compile(r"\bprice\s+master\s+(?:ID\s+)?[0-9]+\b", re.I)
    for node in {value for statement in graph for value in statement}:
        assert not protected.search(str(node)) and not internal_ref.search(str(node)), "Private series content"


@pytest.mark.parametrize("path", [FIXTURE, PROJECT / "ontology/market-data/market-data.ttl"])
def test_company_only_series_stay_outside_the_replay(predecessor, path):
    graph = Graph().parse(path)
    check = runpy.run_path(str(PROJECT / "validation/dsbp_checks.py"))
    assert check["company_neutral"](graph) == []
    assert_no_private_series_evidence(graph, predecessor)


@pytest.mark.parametrize("field", ["label", "aliases", "note", "leg", "leg number"])
def test_private_series_text_and_identifier_are_refused(predecessor, field):
    private = predecessor[5:]
    if field in {"leg", "leg number"}:
        data = next(row["legs"].split(":", 1)[0] for row in private if row["legs"].startswith("mpr-"))
        if field == "leg number":
            data = data.removeprefix("mpr-")
    else:
        data = next(row[field] for row in private if row[field])
        if field == "aliases":
            data = data.split(";", 1)[0]
    fixture = Graph().parse(FIXTURE)
    fixture.add((EX.gulf, SKOS.note, Literal(f"Prior system used {data}.", lang="en")))
    with pytest.raises(AssertionError, match="Private series content"):
        assert_no_private_series_evidence(fixture, predecessor)
