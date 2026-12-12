"""Verify excluded price bindings and the scope of their public analogues."""

import csv
from hashlib import sha256
import json
from pathlib import Path
import runpy

import pytest
from rdflib import Graph, Namespace, URIRef
from rdflib.namespace import DCTERMS, OWL, RDF, SKOS

from ds_business_process.validation.dsbp_checks import module_moved, read_map

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
OLD = Namespace("https://w3id.org/mpc/ontology/modules/market-data/")
DS = Namespace("https://w3id.org/ds-bp/ontology/")
TABLE = "business_architecture/ontology/market-data/market-prices.csv"
ARCHIVE = "business_architecture/ontology/releases/market-data/1.1.0/market-data.ttl"
ARGUS = "https://www.argusmedia.com/-/media/project/argusmedia/mainsite/english/documents-and-files/methodology/argus-americas-crude.ashx"
PLATTS = "https://www.spglobal.com/content/dam/spglobal/ci/en/documents/platts/en/our-methodology/methodology-specifications/Americas-refined-oil-products-methodology.pdf"
ICE = {
    26: "https://www.ice.com/products/6753290/Fuel-Oil-Crack-USGC-3-Fuel-Oil-vs-Brent-1st-Line-Future",
    27: "https://www.ice.com/products/71544058/Fuel-Oil-Crack-Marine-Fuel-05-FOB-USGC-Barges-Platts-vs-Brent-Crude-1st-Line-Futures",
}
MAPPINGS = (OWL.sameAs, OWL.equivalentClass, OWL.equivalentProperty, SKOS.mappingRelation,
            SKOS.exactMatch, SKOS.closeMatch, SKOS.broadMatch, SKOS.narrowMatch, SKOS.relatedMatch,
            DCTERMS.replaces, DCTERMS.isReplacedBy)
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
            "source_row", "row_sha256", "public_sources", "public_analogues", "binding_gap",
        ]
        rows = list(reader)
    assert all(None not in row and None not in row.values() for row in rows)
    return rows


@pytest.fixture()
def reference():
    return Graph().parse(PROJECT / "ontology/market-data/market-data.ttl")


@pytest.fixture()
def ledger():
    return read_map(PROJECT / "migration/market-data-term-map.csv")


@pytest.fixture()
def shapes():
    return Graph().parse(PROJECT / "ontology/market-data/market-data-shapes.ttl")


@pytest.fixture()
def source_register():
    with (PROJECT / "registers/sources.csv").open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def assert_trace(frozen, trace, reference, shapes, ledger, source_register):
    frozen_rows, original = frozen
    by_iri = {row["baseline_iri"]: row for row in ledger}
    assert len(by_iri) == len(ledger), "A term has more than one disposition"
    registered = {
        row["address"] for row in source_register
        if row["status"] == "read" and not row["flag"].strip()
    }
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
        assert trace_row["binding_gap"].strip(), "Each row records the missing binding details"
        urls = trace_row["public_sources"].split()
        assert urls == ([PLATTS, ICE[ordinal]] if ordinal in ICE else [ARGUS])
        assert set(urls) <= registered, "Each source must have a read and unflagged register entry"
        old = OLD[f"price/{row['slug'].removeprefix('price-')}"]
        candidate_iri = DS[str(old).removeprefix(str(OLD))]
        for iri in (old, candidate_iri):
            assert not any(shapes.triples((iri, None, None)))
            assert not any(shapes.triples((None, iri, None)))
            assert not any(shapes.triples((None, None, iri)))
        disposition = by_iri[str(old)]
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
            assert (URIRef(iri), DCTERMS.source, URIRef(urls[0])) in reference
            for predicate in MAPPINGS:
                assert (URIRef(iri), predicate, None) not in reference
                assert (None, predicate, URIRef(iri)) not in reference
    failures = module_moved(source, dispositions, reference, [], OLD)
    assert not failures, f"Excluded differential bindings must stay out of the graph: {failures}"


def test_the_ten_frozen_bindings_have_distinct_evidence_and_dispositions(
    frozen, trace, reference, shapes, ledger, source_register,
):
    assert_trace(frozen, trace, reference, shapes, ledger, source_register)


@pytest.mark.parametrize("defect", (
    "digest", "omission", "wrong analogue", "false mapping", "wrong named source",
    "unsupported named mapping", "shape binding", "analogue identity", "duplicate disposition",
))
def test_trace_refuses_invalid_bindings(frozen, trace, reference, shapes, ledger, source_register, defect):
    ordinal = int(trace[-1]["source_row"])
    legacy = frozen[0][ordinal - 1]["slug"].removeprefix("price-")
    term = OLD[f"price/{legacy}"]
    entry = next(row for row in ledger if row["baseline_iri"] == str(term))
    if defect == "digest":
        trace[0]["row_sha256"] = "0" * 64
    elif defect == "omission":
        trace.pop()
    elif defect == "wrong analogue":
        trace[0]["public_analogues"] = str(DS["price/argus-wti-midland-differential"])
    elif defect == "wrong named source":
        trace[-1]["public_sources"] = ARGUS
    elif defect == "unsupported named mapping":
        entry["status"] = "modified"
        entry["new_iri"] = str(DS["price/argus-wti-midland-differential"])
    elif defect == "shape binding":
        shapes.add((term, RDF.type, DS.MarketPrice))
    elif defect == "analogue identity":
        reference.add((DS["price/argus-bakken-patoka-differential"], OWL.sameAs, DS["benchmark/wti"]))
    elif defect == "duplicate disposition":
        ledger.append(entry)
    else:
        record = frozen[0][int(trace[0]["source_row"]) - 1]
        old = OLD[f"price/{record['slug'].removeprefix('price-')}"]
        row = next(row for row in ledger if row["baseline_iri"] == str(old))
        row["new_iri"] = trace[0]["public_analogues"]
    with pytest.raises(AssertionError):
        assert_trace(frozen, trace, reference, shapes, ledger, source_register)


def test_trace_refuses_whitespace_gap_even_when_the_ledger_note_matches(
    frozen, trace, reference, shapes, ledger, source_register,
):
    ordinal = int(trace[-1]["source_row"])
    slug = frozen[0][ordinal - 1]["slug"].removeprefix("price-")
    entry = next(row for row in ledger if row["baseline_iri"] == str(OLD[f"price/{slug}"]))
    gap = " "
    entry["note"] = entry["note"].replace(trace[-1]["binding_gap"], gap)
    trace[-1]["binding_gap"] = gap
    with pytest.raises(AssertionError, match="Each row records the missing binding details"):
        assert_trace(frozen, trace, reference, shapes, ledger, source_register)


@pytest.mark.parametrize(("field", "value"), (("status", "surveyed"), ("flag", "partial")))
def test_trace_refuses_a_source_without_qualified_evidence(
    frozen, trace, reference, shapes, ledger, source_register, field, value,
):
    source = ICE[27]
    for row in source_register:
        if row["address"] == source:
            row[field] = value
    with pytest.raises(AssertionError, match="Each source must have a read and unflagged register entry"):
        assert_trace(frozen, trace, reference, shapes, ledger, source_register)


@pytest.mark.parametrize("namespace", (OLD, DS))
def test_trace_refuses_an_excluded_binding_in_the_reference_graph(
    frozen, trace, reference, shapes, ledger, source_register, namespace,
):
    ordinal = int(trace[-1]["source_row"])
    slug = frozen[0][ordinal - 1]["slug"].removeprefix("price-")
    reference.add((namespace[f"price/{slug}"], RDF.type, DS.MarketPrice))
    with pytest.raises(AssertionError, match="Excluded differential bindings must stay out of the graph"):
        assert_trace(frozen, trace, reference, shapes, ledger, source_register)
