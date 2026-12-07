"""Verify complete Market Data term and price-table migration coverage."""

import csv
from hashlib import sha256
import json
from pathlib import Path
import runpy

import pytest
from rdflib import Graph, Namespace, URIRef
from rdflib.namespace import DCTERMS, OWL, SKOS

from ds_business_process.validation.dsbp_checks import module_moved, module_terms, read_map

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
OLD = Namespace("https://w3id.org/mpc/ontology/modules/market-data/")
DS = Namespace("https://w3id.org/ds-bp/ontology/")
TABLE = "business_architecture/ontology/market-data/market-prices.csv"
ARCHIVE = "business_architecture/ontology/releases/market-data/1.1.0/market-data.ttl"
TRACE_PATHS = (
    "B120-market-price-evidence-trace/price-trace.csv",
    "B122-differential-price-trace/differential-trace.csv",
    "B123-chicago-biofuel-prices/chicago-price-trace.csv",
    "B124-biofuel-financial-price-definitions/financial-price-trace.csv",
    "B125-credit-and-ngl-price-scopes/credit-and-ngl-trace.csv",
    "B126-refined-price-trace/refined-price-trace.csv",
)
ANALOGUES = {
    1: ("price/opis-chicago-wolverine-cbob-cash",),
    2: ("price/opis-group-3-suboctane-cash",),
    8: ("price/argus-colonial-pasadena-cbob-a-cash", "price/argus-usgc-waterborne-cbob-a-cash"),
    9: ("price/opis-chicago-wolverine-ulsd-cash",),
    10: ("price/opis-group-3-ulsd-cash",),
    16: ("benchmark/usgc-ulsd",),
}


@pytest.fixture(scope="module")
def frozen():
    helper = runpy.run_path(str(HERE.parent / "B66-release-file-map/build_files_map.py"))
    repo, commit = helper["REPO"], helper["BASELINE"]
    table = helper["committed_blob"](repo, commit, TABLE).decode()
    archive = helper["committed_blob"](repo, commit, ARCHIVE)
    return list(csv.DictReader(table.splitlines(keepends=True))), Graph().parse(data=archive, format="turtle")


@pytest.fixture()
def ledger():
    return read_map(PROJECT / "migration/market-data-term-map.csv")


@pytest.fixture()
def trace():
    total = []
    for name in TRACE_PATHS:
        with (HERE.parent / name).open(encoding="utf-8", newline="") as handle:
            reader = csv.DictReader(handle)
            assert {"source_row", "row_sha256"} <= set(reader.fieldnames)
            for row in reader:
                assert None not in row and None not in row.values()
                total.append(row)
    return total


@pytest.fixture()
def market():
    return Graph().parse(PROJECT / "ontology/market-data/market-data.ttl")


def assert_complete_price_table(original, entries):
    assert len(original) == 44
    assert sorted(int(entry["source_row"]) for entry in entries) == list(range(1, len(original) + 1)), (
        "Every frozen row has one trace"
    )
    for entry in entries:
        row = original[int(entry["source_row"]) - 1]
        payload = json.dumps(row, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
        assert entry["row_sha256"] == sha256(payload).hexdigest(), "Trace digest agrees with pinned price table"


@pytest.mark.parametrize("defect", (None, "duplicate", "omission", "digest"))
def test_the_six_traces_cover_the_entire_price_table(frozen, trace, defect):
    table, _ = frozen
    if defect is None:
        assert_complete_price_table(table, trace)
        return
    if defect == "duplicate":
        trace.append(trace[0].copy())
    elif defect == "omission":
        trace.pop()
    else:
        trace[0]["row_sha256"] = "0" * 64
    with pytest.raises(AssertionError, match="Trace digest" if defect == "digest" else "Every frozen row"):
        assert_complete_price_table(table, trace)


def test_all_frozen_market_data_terms_have_exactly_one_disposition(frozen, ledger, market):
    _, original = frozen
    assert len(module_terms(original, OLD)) == len(ledger) == 152
    sources = read_map(PROJECT / "migration/market-data-source-map.csv")
    assert len(sources) == 5
    assert module_moved(original, ledger + sources, market, [], OLD) == []


def test_refined_price_trace_reuses_existing_benchmarks_and_cites_public_analogues(frozen, trace, ledger, market):
    table, _ = frozen
    selected = [entry for entry in trace if "term_disposition" in entry]
    assert [int(entry["source_row"]) for entry in selected] == [*range(1, 12), 13, 14, 15, 16]
    by_iri = {row["baseline_iri"]: row for row in ledger}
    with (PROJECT / "registers/sources.csv").open(encoding="utf-8", newline="") as handle:
        registered = {row["address"] for row in csv.DictReader(handle) if row["status"] == "read"}
    for row in selected:
        ordinal = int(row["source_row"])
        source_row = table[ordinal - 1]
        old = OLD[f"benchmark/{source_row['reuses']}"] if source_row["reuses"] else (
            OLD[f"price/{source_row['slug'].removeprefix('price-')}"]
        )
        disposition = by_iri[str(old)]
        assert row["term_disposition"] == disposition["status"] == ("modified" if ordinal == 16 else "excluded")
        assert row["binding_gap"].strip()
        urls = set(row["public_sources"].split())
        assert urls and urls <= registered
        analogues = row["public_analogues"].split()
        assert analogues == [str(DS[local]) for local in ANALOGUES.get(ordinal, ())]
        for uri in analogues:
            iri = URIRef(uri)
            assert set(market.objects(iri, DCTERMS.source)) & set(map(URIRef, urls))
            for predicate in (OWL.sameAs, SKOS.exactMatch, SKOS.closeMatch):
                assert (iri, predicate, None) not in market
                assert (None, predicate, iri) not in market
        if not source_row["reuses"]:
            assert not disposition["new_iri"]
            assert row["binding_gap"] in disposition["note"]
            assert "DSBP-DEC-0252" in disposition["note"]



def test_price_table_file_points_to_the_complete_trace_index():
    ledger = PROJECT / "migration/market-price-table-trace-files.csv"
    with ledger.open(encoding="utf-8", newline="") as handle:
        row, = list(csv.DictReader(handle))
    assert (row["path"], row["disposition"], row["kind"]) == (TABLE, "superseded", "excluded")
    assert row["target_path"] == "ds_business_process/batches/B126-refined-price-trace/README.md"
    assert "awaits owner approval" in row["basis"]
    index = (PROJECT.parent / row["target_path"]).read_text(encoding="utf-8")
    for relative in TRACE_PATHS:
        batch_name, file_name = relative.split("/")
        target = file_name if batch_name == HERE.name else "../" + relative
        assert f"]({target})" in index
