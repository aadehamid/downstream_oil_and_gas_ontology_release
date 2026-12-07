"""Check compiled benchmark terms, independent of the predecessor table migration."""

import csv
from pathlib import Path
import runpy

import pytest
from rdflib import Graph, Namespace, URIRef
from rdflib.namespace import DCTERMS, OWL, RDF, SKOS

from ds_business_process.validation.dsbp_checks import module_moved, module_terms, read_map

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
OLD = Namespace("https://w3id.org/mpc/ontology/modules/market-data/")
DS = Namespace("https://w3id.org/ds-bp/ontology/")
MARKET = PROJECT / "ontology/market-data"
PREFIX = str(OLD["benchmark/"])
ARCHIVE = "business_architecture/ontology/releases/market-data/1.1.0/market-data.ttl"
PREDECESSOR = "business_architecture/ontology/market-data/benchmarks.csv"
PRIMARY = URIRef("https://www.sec.gov/Archives/edgar/data/1510295/000151029526000009/mpc-20251231.htm")
EIA = URIRef("https://www.eia.gov/dnav/pet/TblDefs/pet_pri_spt_tbldef2.asp")
CME = {"nymex-wti", "nymex-rbob", "nymex-ny-harbor-ulsd"}
SPOT_REGIONS = {"wti": DS["region/cushing"], "usgc-ulsd": DS["region/usgc"]}
IDENTITY = (OWL.sameAs, OWL.equivalentClass, OWL.equivalentProperty, SKOS.exactMatch, SKOS.closeMatch)
EXAMPLE_NOTE = "Qualification example {}. DSBP-DEC-0245."
PRIVATE_NOTE = "Preserve the exact deployment price binding in the protected predecessor under DSBP-DEC-0245."


@pytest.fixture(scope="module")
def evidence():
    verifier = runpy.run_path(str(HERE.parent / "B66-release-file-map/build_files_map.py"))
    archive = verifier["committed_blob"](verifier["REPO"], verifier["BASELINE"], ARCHIVE)
    table = verifier["committed_blob"](verifier["REPO"], verifier["BASELINE"], PREDECESSOR)
    original = list(csv.DictReader(table.decode("utf-8").splitlines(keepends=True)))
    with (HERE.parent / "B115-predecessor-benchmark-trace/benchmark-trace.csv").open(newline="", encoding="utf-8") as stream:
        traces = list(csv.DictReader(stream))
    by_slug = {row["slug"]: trace for row, trace in zip(original, traces, strict=True)}
    assert list(by_slug) == [row["slug"] for row in original]
    return (
        Graph().parse(data=archive, format="turtle"),
        Graph().parse(MARKET / "market-data.ttl"),
        Graph().parse(HERE.parent / "B111-weighted-crack-series/fixtures/regional-weights.ttl"),
        by_slug,
    )


@pytest.fixture()
def rows():
    return [row for row in read_map(PROJECT / "migration/market-data-term-map.csv")
            if row["baseline_iri"].startswith(PREFIX)]


def assert_benchmark_terms(evidence, rows):
    original, reference, replay, traces = evidence
    subjects = {term for term in module_terms(original, OLD) if str(term).startswith(PREFIX)}
    assert len(subjects) == 24
    subset = Graph()
    for subject in subjects:
        for statement in original.triples((subject, None, None)):
            subset.add(statement)
    assert module_moved(subset, rows, reference, [], OLD) == []
    shapes = Graph().parse(MARKET / "market-data-shapes.ttl")
    used = {node for statement in (reference + replay + shapes) for node in statement}
    for row in rows:
        slug = row["baseline_iri"].removeprefix(PREFIX)
        trace = traces[slug]
        current = DS[f"benchmark/{slug}"]
        if slug in CME:
            assert row["status"] == "modified" and row["new_iri"] == str(current)
            assert trace["disposition"] == "reference"
            continue

        assert "DSBP-DEC-0245" in row["note"]
        if trace["disposition"] == "company-layer":
            assert row["status"] == "excluded" and current not in used
            assert row["note"] == PRIVATE_NOTE
            continue

        assert trace["disposition"] == "reporting-example"
        assert trace["public_source"] == str(PRIMARY)
        example = URIRef(trace["target"])
        assert (example, RDF.type, DS.MarketPriceDefinition) in replay
        leg, = replay.subjects(DS.legPriceDefinition, example)
        recipe, = {term for role in (DS.crudeLeg, DS.productLeg) for term in replay.subjects(role, leg)}
        assert set(replay.objects(recipe, DCTERMS.source)) == {PRIMARY}
        for relation in IDENTITY:
            for graph in (reference, replay):
                assert (example, relation, None) not in graph
                assert (None, relation, example) not in graph
        if slug in SPOT_REGIONS:
            assert row["status"] == "modified" and row["new_iri"] == str(current)
            assert (current, DCTERMS.source, EIA) in reference
            assert set(reference.objects(current, DS.region)) == {SPOT_REGIONS[slug]}
            assert set(reference.objects(current, DS.priceBasis)) == {DS["price-basis/spot"]}
            assert row["note"].endswith(EXAMPLE_NOTE.format(example))
        else:
            assert row["status"] == "excluded" and current not in used
            assert row["note"] == EXAMPLE_NOTE.format(example)


def test_all_frozen_benchmarks_have_term_dispositions(evidence, rows):
    assert_benchmark_terms(evidence, rows)


@pytest.mark.parametrize("defect", ["missing term", "wrong spot location", "example equivalence", "protected target"])
def test_benchmark_term_errors_are_refused(evidence, rows, defect):
    original, reference, replay, traces = evidence
    working = Graph() + reference
    fixture = Graph() + replay
    if defect == "missing term":
        rows.pop()
    elif defect == "wrong spot location":
        working.set((DS["benchmark/wti"], DS.region, DS["region/usgc"]))
    elif defect == "example equivalence":
        example = URIRef(traces["wti"]["target"])
        fixture.add((example, OWL.sameAs, DS["benchmark/wti"]))
    else:
        row = next(row for row in rows if row["note"] == PRIVATE_NOTE)
        row["note"] = EXAMPLE_NOTE.format(traces["wti"]["target"])
    with pytest.raises(AssertionError):
        assert_benchmark_terms((original, working, fixture, traces), rows)
