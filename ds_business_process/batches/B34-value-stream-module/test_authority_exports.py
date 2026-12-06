"""Check the process-authority files against the candidate and the locked questions."""

import csv
import json
from pathlib import Path
import subprocess
import sys

from jsonschema import Draft202012Validator, FormatChecker
import pytest
from rdflib import Graph, Literal, URIRef
from rdflib.namespace import DCTERMS, OWL, RDF, SKOS

ROOT = Path(__file__).resolve().parents[2]
AUTHORITY = ROOT / "process-authority"
B66 = ROOT / "batches/B66-release-file-map"
sys.path[:0] = [str(AUTHORITY), str(B66)]
try:
    import build_value_streams as exporter
    from build_files_map import BASELINE, REPO, committed_blob
finally:
    del sys.path[:2]
DS = exporter.DS


@pytest.fixture(scope="module")
def graphs():
    return tuple(Graph().parse(ROOT / "ontology" / name / f"{name}.ttl")
                 for name in ("value-stream", "core", "data-product", "kpi"))


@pytest.fixture(scope="module")
def documents():
    return {name: json.loads((AUTHORITY / name).read_text(encoding="utf-8"))
            for name in exporter.STREAM_FILES.values()}


def test_real_exports_validate_and_the_cli_reproduces_them(documents, tmp_path):
    schema = json.loads((AUTHORITY / "schema/value_stream.schema.json").read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    validate = Draft202012Validator(schema, format_checker=FormatChecker())
    subprocess.run([sys.executable, str(AUTHORITY / "build_value_streams.py"), "--out-dir", str(tmp_path)], check=True)
    for name, doc in documents.items():
        validate.validate(doc)
        assert (tmp_path / name).read_bytes() == (AUTHORITY / name).read_bytes()
    changed = dict(next(iter(documents.values())), domain="Commercial")
    assert list(validate.iter_errors(changed))


def test_export_preserves_both_locked_competency_answers(documents):
    q10a, q10b = set(), set()
    for doc in documents.values():
        caps = {cap["id"]: cap["iri"] for cap in doc["capabilities"]}
        for stage in doc["stages"]:
            for step in stage["processes"]:
                for process in step["linkedProcessIds"]:
                    target = str(DS[f"process/{process}"])
                    q10a.add((caps[step["capabilityId"]], step["iri"], target))
                    q10b.add((doc["iri"], target))
    for name, actual, expected_rows in (
        ("q10a-capability-processes", q10a, 73), ("q10b-value-stream-processes", q10b, 64)
    ):
        with (ROOT / f"regression/answers/{name}.csv").open(encoding="utf-8", newline="") as file:
            rows = set(map(tuple, list(csv.reader(file))[1:]))
        assert actual == rows and len(actual) == expected_rows


def test_export_preserves_exact_graph_members_and_flows(graphs, documents):
    graph = graphs[0]
    core_map = json.loads((AUTHORITY / "downstream_process_map.json").read_text(encoding="utf-8"))

    def node_ids(rows):
        return {row["id"] for row in rows} | {
            child for row in rows for child in node_ids(row.get("children", []))
        }

    active_ids = node_ids(core_map)
    for stream, filename in exporter.STREAM_FILES.items():
        doc = documents[filename]
        stages = {URIRef(item["iri"]): item for item in doc["stages"]}
        assert set(stages) == set(graph.objects(stream, DS.hasStage))
        assert [stage["sequence"] for stage in doc["stages"]] == list(range(1, len(stages) + 1))
        for cap in doc["capabilities"]:
            targets = graph.objects(URIRef(cap["iri"]), DS.alignsToProcessGroup)
            assert set(cap["alignsToProcessGroups"]) == {str(target).rsplit("/", 1)[-1] for target in targets}
            assert set(cap["alignsToProcessGroups"]) <= active_ids
        ids = {}
        for uri, stage in stages.items():
            steps = {URIRef(step["iri"]): step["id"] for step in stage["processes"]}
            assert steps.keys() == set(graph.objects(uri, DS.hasProcess))
            ids.update(steps)
            for step in stage["processes"]:
                assert set(step["linkedProcessIds"]) <= active_ids
        expected = {(ids[start], ids[end], kind) for pred, kind in exporter.FLOWS.items()
                    for start, end in graph.subject_objects(pred) if start in ids and end in ids}
        assert {(row["from"], row["to"], row["kind"]) for row in doc["flows"]} == expected
    lifecycle = documents[exporter.STREAM_FILES[DS["stream/commercial-hydrocarbon-lifecycle"]]]
    assert lifecycle["flows"] == []


@pytest.mark.parametrize("change, message", [
    ("sequence", "not consecutive"),
    ("unresolved", "Unknown Core process"),
    ("external flow", "Flow crosses a stream boundary"),
    ("external capability", "must use a capability in"),
])
def test_export_rejects_unsupported_references(graphs, change, message):
    graph = Graph() + graphs[0]
    stream = DS["stage/execution-operations"]
    step = DS["value-stream-process/rack-price-setting"]
    otc = DS["value-stream-process/otc-capture-validate-order"]
    if change == "sequence":
        graph.set((stream, DS.sequence, Literal(1)))
    elif change == "unresolved":
        graph.add((step, DS.realizes, DS["process/DSBP-P-999999"]))
    elif change == "external flow":
        graph.add((step, DS.feeds, otc))
    elif change == "external capability":
        graph.set((step, DS.usesCapability, DS["capability/otc-order-management"]))
    with pytest.raises(ValueError, match=message):
        exporter.build_documents(graph, *graphs[1:])


def test_export_carries_approved_link_shapes_without_inventing_links(graphs):
    graph, core, products, kpi = graphs
    graph = Graph() + graph
    products = Graph() + products
    process = DS["value-stream-process/rack-price-setting"]
    product = DS["product/export-test"]
    products.add((product, RDF.type, URIRef("https://www.omg.org/spec/DPROD/DataProduct")))
    graph.add((process, DS.produces, product))
    graph.add((process, DS.consumes, product))
    link = DS["measure-link/export-test"]
    graph.add((process, DS.measureLink, link))
    for predicate, value in (
        (RDF.type, DS.MeasureLink), (DS.measure, DS["measure/DSBP-M-000001"]),
        (DS.relationship, DS["measure-relationship/informs"]), (DCTERMS.bibliographicCitation, Literal("Fixture"))
    ):
        graph.add((link, predicate, value))
    doc = exporter.build_documents(graph, core, products, kpi)["value_stream_commercial_lifecycle.json"]
    schema = json.loads((AUTHORITY / "schema/value_stream.schema.json").read_bytes())
    Draft202012Validator(schema, format_checker=FormatChecker()).validate(doc)
    step = next(p for stage in doc["stages"] for p in stage["processes"] if p["iri"] == str(process))
    assert step["produces"] == [str(product)] and step["consumes"] == [str(product)]
    assert step["measures"] == [{"measureId": "DSBP-M-000001", "relationship": "informs", "basis": "Fixture"}]


@pytest.mark.parametrize("predicate", [DS.produces, DS.consumes])
@pytest.mark.parametrize("resource_type", [
    None, URIRef("http://www.w3.org/ns/dcat#Dataset"), OWL.Ontology, exporter.DPROD_DATA_PRODUCT,
])
def test_export_rejects_non_products(graphs, predicate, resource_type):
    graph, core, products, kpi = graphs
    graph = Graph() + graph
    products = Graph() + products
    product = DS["product/export-test"]
    if resource_type is not None:
        products.add((product, RDF.type, resource_type))
    if resource_type == exporter.DPROD_DATA_PRODUCT:
        products.add((product, OWL.deprecated, Literal(True)))
    graph.add((DS["value-stream-process/rack-price-setting"], predicate, product))
    with pytest.raises(ValueError, match="unknown Data Product"):
        exporter.build_documents(graph, core, products, kpi)


@pytest.mark.parametrize("predicate", [DS.realizes, DS.alignsToProcessGroup])
@pytest.mark.parametrize(
    "defect", ["retired", "typed outside Core", "wrong scheme", "malformed ID", "aliased IRI"]
)
def test_export_rejects_inactive_or_invalid_core_targets(graphs, predicate, defect):
    graph, core, products, kpi = graphs
    graph = Graph() + graph
    core = Graph() + core
    subject, target = next(graph.subject_objects(predicate))
    if defect == "retired":
        flag = Literal("1", datatype=URIRef("http://www.w3.org/2001/XMLSchema#boolean"), normalize=False)
        core.add((target, OWL.deprecated, flag))
    elif defect == "typed outside Core":
        core.remove((target, RDF.type, SKOS.Concept))
    elif defect == "wrong scheme":
        core.set((target, SKOS.inScheme, DS.otherScheme))
    else:
        invalid_target = (
            DS["process/DSBP-P-invalid"] if defect == "malformed ID" else DS["process/alias"]
        )
        for key, value in list(core.predicate_objects(target)):
            core.add((invalid_target, key, value))
        if defect == "malformed ID":
            core.set((invalid_target, SKOS.notation, Literal("DSBP-P-invalid")))
        graph.set((subject, predicate, invalid_target))
    with pytest.raises(ValueError, match="Unknown Core process|Invalid Core concept identity"):
        exporter.build_documents(graph, core, products, kpi)


@pytest.mark.parametrize(("defect", "message"), [
    ("retired measure", "Unknown KPI measure"),
    ("unknown measure", "Unknown KPI measure"),
    ("wrong KPI scheme", "Unknown KPI measure"),
    ("wrong KPI type", "Unknown KPI measure"),
    ("not a measure definition", "Unknown KPI measure"),
    ("bad KPI notation", "Unrecognized or unsupported measure link"),
    ("wrong KPI IRI", "Unrecognized or unsupported measure link"),
    ("unrecognized relationship", "Unrecognized or unsupported measure link"),
    ("relationship alias", "Unrecognized or unsupported measure link"),
    ("wrong relationship type", "Unknown KPI measure or relationship"),
    ("multiple relationship schemes", "Unknown KPI measure or relationship"),
    ("retired relationship", "Unknown KPI measure or relationship"),
    ("retired link", "Unknown measure link type"),
    ("duplicate link", "Duplicate measure link"),
    ("retired step", "Unexpected Value Stream resource"),
])
def test_export_rejects_invalid_measure_links(graphs, defect, message):
    graph, core, products, kpi = graphs
    graph = Graph() + graph
    kpi = Graph() + kpi
    process = DS["value-stream-process/rack-price-setting"]
    link = DS["measure-link/export-test"]
    measure = DS["measure/DSBP-M-000001"]
    relationship = DS["measure-relationship/informs"]
    if defect == "retired measure":
        kpi.add((measure, OWL.deprecated, Literal(True)))
    elif defect == "unknown measure":
        measure = DS["measure/unknown"]
    elif defect == "wrong KPI scheme":
        kpi.set((measure, SKOS.inScheme, DS.foreignScheme))
    elif defect == "wrong KPI type":
        kpi.remove((measure, RDF.type, SKOS.Concept))
    elif defect == "not a measure definition":
        kpi.remove((measure, RDF.type, DS.MeasureDefinition))
    elif defect == "bad KPI notation":
        invalid = DS["measure/DSBP-M-X"]
        for predicate, value in list(kpi.predicate_objects(measure)):
            kpi.add((invalid, predicate, value))
        kpi.set((invalid, SKOS.notation, Literal("DSBP-M-X")))
        measure = invalid
    elif defect == "wrong KPI IRI":
        alias = DS["measure/alias"]
        for predicate, value in list(kpi.predicate_objects(measure)):
            kpi.add((alias, predicate, value))
        measure = alias
    elif defect == "unrecognized relationship":
        unknown = DS["measure-relationship/unknown"]
        for predicate, value in list(graph.predicate_objects(relationship)):
            graph.add((unknown, predicate, value))
        graph.set((unknown, SKOS.notation, Literal("unknown")))
        relationship = unknown
    elif defect == "relationship alias":
        alias = DS["measure-relationship/alias"]
        for predicate, value in list(graph.predicate_objects(relationship)):
            graph.add((alias, predicate, value))
        relationship = alias
    elif defect == "wrong relationship type":
        graph.remove((relationship, RDF.type, SKOS.Concept))
    elif defect == "multiple relationship schemes":
        graph.add((relationship, SKOS.inScheme, DS.foreignScheme))
    elif defect == "retired relationship":
        graph.add((relationship, OWL.deprecated, Literal(True)))
    elif defect == "retired link":
        graph.add((link, OWL.deprecated, Literal(True)))
    elif defect == "retired step":
        graph.add((process, OWL.deprecated, Literal(True)))
    graph.add((process, DS.measureLink, link))
    graph.add((link, RDF.type, DS.MeasureLink))
    graph.add((link, DS.measure, measure))
    graph.add((link, DS.relationship, relationship))
    graph.add((link, DCTERMS.bibliographicCitation, Literal("Fixture")))
    if defect == "duplicate link":
        second = DS["measure-link/another-fixture"]
        graph.add((process, DS.measureLink, second))
        for predicate, value in list(graph.predicate_objects(link)):
            graph.add((second, predicate, value))
    with pytest.raises(ValueError, match=message):
        exporter.build_documents(graph, core, products, kpi)


def test_predecessor_gap_ledger_traces_each_archived_entry():
    with (ROOT / "migration/value-stream-predecessor-gaps.csv").open(encoding="utf-8", newline="") as file:
        ledger = list(csv.DictReader(file))
    traced = {(row["predecessor_file"], row["predecessor_pointer"], row["predecessor_item"]) for row in ledger}
    expected = set()
    for name in exporter.STREAM_FILES.values():
        file = f"business_architecture/business_process/{name}"
        original = json.loads(committed_blob(REPO, BASELINE, file))
        expected.update((file, f"/gapAnalysis/{index}", gap["item"])
                        for index, gap in enumerate(original["gapAnalysis"]))
    assert expected == traced and len(ledger) == len(traced)
    assert all(row["current_record"].strip() for row in ledger)
