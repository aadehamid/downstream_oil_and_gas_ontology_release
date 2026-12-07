"""Verify excluded price bindings and the scope of their public analogues."""

import csv
from hashlib import sha256
import json
from pathlib import Path
import runpy

import pytest
from rdflib import Graph, Namespace, URIRef
from rdflib.namespace import DCTERMS, RDF

from ds_business_process.validation.dsbp_checks import module_moved, read_map

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
OLD = Namespace("https://w3id.org/mpc/ontology/modules/market-data/")
DS = Namespace("https://w3id.org/ds-bp/ontology/")
TABLE = "business_architecture/ontology/market-data/market-prices.csv"
ARCHIVE = "business_architecture/ontology/releases/market-data/1.1.0/market-data.ttl"
ANALOGUES = {
    18: ("bakken-patoka",),
    19: ("lls-month-one", "lls-month-two"),
    20: ("mars-month-one", "mars-month-two"),
    23: ("wti-houston-meh",),
    24: ("wti-midland",),
}


@pytest.fixture(scope="module")
def frozen():
    verifier = runpy.run_path(str(HERE.parent / "B66-release-file-map/build_files_map.py"))
    repo, commit = verifier["REPO"], verifier["BASELINE"]
    rows = verifier["committed_blob"](repo, commit, TABLE).decode()
    archive = verifier["committed_blob"](repo, commit, ARCHIVE)
    return list(csv.DictReader(rows.splitlines(keepends=True))), Graph().parse(data=archive, format="turtle")


@pytest.fixture()
def trace():
    with (HERE / "differential-trace.csv").open(newline="", encoding="utf-8") as stream:
        reader = csv.DictReader(stream)
        assert reader.fieldnames == [
            "source_row", "row_sha256", "public_source", "public_analogues", "binding_gap",
        ]
        rows = list(reader)
    assert all(None not in row and None not in row.values() for row in rows)
    return rows


@pytest.fixture()
def reference():
    return Graph().parse(PROJECT / "ontology/market-data/market-data.ttl")


@pytest.fixture()
def ledger():
    return {row["baseline_iri"]: row for row in read_map(PROJECT / "migration/market-data-term-map.csv")}


def assert_trace(frozen, trace, reference, ledger):
    frozen_rows, original = frozen
    selected = [
        (ordinal, row) for ordinal, row in enumerate(frozen_rows, 1)
        if row["reported_as"] == "differential"
    ]
    assert len(selected) == 10
    assert [int(trace_row["source_row"]) for trace_row in trace] == [ordinal for ordinal, _ in selected]
    source = Graph()
    dispositions = []
    for (ordinal, row), trace_row in zip(selected, trace, strict=True):
        payload = json.dumps(row, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
        assert trace_row["row_sha256"] == sha256(payload).hexdigest()
        assert trace_row["binding_gap"]
        old = OLD[f"price/{row['slug'].removeprefix('price-')}"]
        disposition = ledger[str(old)]
        assert disposition["status"] == "excluded" and not disposition["new_iri"]
        expected_note = (
            "Retains the exact company report binding in the protected predecessor. "
            f"{trace_row['binding_gap']} See B122 under DSBP-DEC-0248."
        )
        assert disposition["note"] == expected_note
        dispositions.append(disposition)
        for triple in original.triples((old, None, None)):
            source.add(triple)
        actual = trace_row["public_analogues"].split()
        assert actual == [str(DS[f"price/argus-{slug}-differential"]) for slug in ANALOGUES.get(ordinal, ())]
        for iri in actual:
            assert (URIRef(iri), RDF.type, DS.CrudeDifferential) in reference
            assert (URIRef(iri), DCTERMS.source, URIRef(trace_row["public_source"])) in reference
    assert module_moved(source, dispositions, reference, [], OLD) == []


def test_the_ten_frozen_bindings_have_distinct_evidence_and_dispositions(frozen, trace, reference, ledger):
    assert_trace(frozen, trace, reference, ledger)


@pytest.mark.parametrize("defect", ("digest", "omission", "wrong analogue", "false mapping"))
def test_trace_refuses_invalid_bindings(frozen, trace, reference, ledger, defect):
    if defect == "digest":
        trace[0]["row_sha256"] = "0" * 64
    elif defect == "omission":
        trace.pop()
    elif defect == "wrong analogue":
        trace[0]["public_analogues"] = str(DS["price/argus-wti-midland-differential"])
    else:
        record = frozen[0][int(trace[0]["source_row"]) - 1]
        row = ledger[str(OLD[f"price/{record['slug'].removeprefix('price-')}"])]
        row["new_iri"] = trace[0]["public_analogues"]
    with pytest.raises(AssertionError):
        assert_trace(frozen, trace, reference, ledger)
