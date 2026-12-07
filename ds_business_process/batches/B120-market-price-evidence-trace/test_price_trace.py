"""Check the first price table dispositions against the pinned predecessor."""

import csv
from hashlib import sha256
import json
from pathlib import Path
import runpy

import pytest
from rdflib import Graph, Namespace, URIRef
from rdflib.namespace import DCTERMS, RDF, SKOS

from ds_business_process.validation.dsbp_checks import module_moved, read_map

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
OLD = Namespace("https://w3id.org/mpc/ontology/modules/market-data/")
DS = Namespace("https://w3id.org/ds-bp/ontology/")
TABLE = "business_architecture/ontology/market-data/market-prices.csv"
ARCHIVE = "business_architecture/ontology/releases/market-data/1.1.0/market-data.ttl"
EIA = URIRef("https://www.eia.gov/dnav/pet/TblDefs/pet_pri_spt_tbldef2.asp")
EPA = URIRef("https://www.epa.gov/renewable-fuel-standard/overview-renewable-fuel-standard-program")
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
        assert reader.fieldnames == ["source_row", "row_sha256", "disposition", "target", "public_source"]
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
            assert row["public_source"] == str(EIA if name in SPOT else EPA)
        else:
            assert (row["disposition"], row["target"], row["public_source"]) == ("company-layer", "", "")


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


def test_reviewed_price_terms_keep_their_public_and_protected_boundaries(frozen, trace):
    frozen_rows, original = frozen
    graph = Graph().parse(PROJECT / "ontology/market-data/market-data.ttl")
    ledger = {row["baseline_iri"]: row for row in read_map(PROJECT / "migration/market-data-term-map.csv")}
    source = Graph()
    rows = []
    for entry in trace:
        record = frozen_rows[int(entry["source_row"]) - 1]
        name = record["slug"].removeprefix("price-")
        old = OLD[f"benchmark/{record['reuses']}"] if record["reuses"] else OLD[f"price/{name}"]
        row = ledger[str(old)]
        rows.append(row)
        for triple in original.triples((old, None, None)):
            source.add(triple)
        if entry["disposition"] == "company-layer":
            assert row["status"] == "excluded" and not row["new_iri"]
        else:
            assert row["status"] == "modified"
            assert row["new_iri"] == entry["target"]

    assert module_moved(source, rows, graph, [], OLD) == []
    for name, (location, product) in SPOT.items():
        price = DS[f"price/{name}"]
        assert set(graph.objects(price, DS.region)) == {DS[f"region/{location}"]}
        assert set(graph.objects(price, DS.priceBasis)) == {DS["price-basis/spot"]}
        assert product in str(graph.value(price, SKOS.definition, any=False))
        assert (price, DCTERMS.source, EIA) in graph

    for name, (code, category) in RIN.items():
        price = DS[f"price/{name}"]
        assert (price, RDF.type, DS.MarketPrice) in graph
        assert (price, DCTERMS.source, EPA) in graph
        definition = str(graph.value(price, SKOS.definition, any=False))
        assert all(part in definition for part in ("separated Renewable Identification Number", f"D code {code}", category))
        assert "ethanol" not in definition.casefold()
