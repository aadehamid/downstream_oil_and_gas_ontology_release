"""Verify the three reviewed placements, evidence and migration state."""
from collections import Counter
import csv
from hashlib import sha256
import json
from pathlib import Path
import subprocess

from pyshacl import validate
from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import DCTERMS, RDF, SH, XSD

from ds_business_process.validation.dsbp_checks import answer_rows, read_answer, require_public_bibliography
from ds_business_process.validation.replay_structural_annotations import predecessor_outputs, replay


HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
VALUE_STREAM = Path("ontology/value-stream/value-stream.ttl")
SHAPES = VALUE_STREAM.with_name("value-stream-shapes.ttl")
DS = Namespace("https://w3id.org/ds-bp/ontology/")
STEP = DS["value-stream-process/performance-tracking-analysis"]
CRACK = DS["measure-link/performance-tracking-analysis--crack-spreads"]
B241_REVIEWED_COMMIT = "0a8feccf45f1e3d1c242d0652981608f6947de48"


def test_replay_preserves_other_placements_and_registers_the_sources():
    inputs = predecessor_outputs("value-stream")
    before = replay("value-stream", *inputs, through="B225-party-role-definitions")
    after = replay("value-stream", *inputs, through=HERE.name)
    for path, content in after.items():
        recorded = subprocess.check_output(
            ["git", "--no-replace-objects", "show", f"{B241_REVIEWED_COMMIT}:ds_business_process/{path.as_posix()}"],
            cwd=PROJECT,
        )
        assert recorded == content, path
    recorded_shapes = json.loads(before[VALUE_STREAM.with_name("manifest.json")])["files"][SHAPES.name]
    assert sha256(before[SHAPES]).hexdigest() == recorded_shapes
    old = Graph().parse(data=before[VALUE_STREAM], format="turtle")
    graph = Graph().parse(data=after[VALUE_STREAM], format="turtle")
    assert not (old - graph)
    with (HERE / "sources.csv").open(newline="", encoding="utf-8") as stream:
        sources = {URIRef(row["url"]) for row in csv.DictReader(stream)}
    links = set(graph.subjects(RDF.type, DS.MeasureLink))
    assert len(links) == 3 and len(sources) == 3
    assert set((graph - old).subjects()) == {STEP, *links, *sources}
    for source in sources:
        require_public_bibliography(graph, source)
    for link in links:
        assert set(graph.subjects(DS.measureLink, link)) == {STEP}
        assert set(graph.objects(link, DCTERMS.source)) == sources


def test_issued_candidate_query_checks_measure_identity_and_use():
    graph = (Graph().parse(PROJECT / VALUE_STREAM)
             .parse(PROJECT / "ontology/kpi/kpi.ttl").parse(PROJECT / "ontology/core/core.ttl"))
    conforms, _, report = validate(graph, shacl_graph=Graph().parse(PROJECT / SHAPES), inference="none")
    assert conforms, report
    name = "q116-value-stream-measure-links"
    query = (PROJECT / "regression/queries" / f"{name}.rq").read_text()
    columns, expected = read_answer(PROJECT / "regression/answers" / f"{name}.csv")
    actual_columns, actual = answer_rows(graph, query)
    assert actual_columns == columns
    assert len(actual) == 3 and Counter(actual) == Counter(expected)

    original_kind = graph.value(CRACK, DS.relationship, any=False)
    graph.set((CRACK, DS.relationship, DS["measure-relationship/measures-performance"]))
    _, wrong_kind = answer_rows(graph, query)
    assert len(wrong_kind) == 3 and Counter(wrong_kind) != Counter(expected)
    graph.set((CRACK, DS.relationship, original_kind))
    graph.remove((DS["measure/DSBP-M-000032"], RDF.type, DS.MeasureDefinition))
    _, unverified_target = answer_rows(graph, query)
    assert len(unverified_target) == 2


def test_measure_link_basis_accepts_text_with_or_without_a_language_tag():
    graph = (Graph().parse(PROJECT / VALUE_STREAM)
             .parse(PROJECT / "ontology/kpi/kpi.ttl").parse(PROJECT / "ontology/core/core.ttl"))
    shapes = Graph().parse(PROJECT / SHAPES)
    citation = graph.value(CRACK, DCTERMS.bibliographicCitation, any=False)
    assert citation.language == "en"
    graph.set((CRACK, DCTERMS.bibliographicCitation, Literal(str(citation), datatype=XSD.string)))
    conforms, _, report = validate(graph, shacl_graph=shapes, inference="none")
    assert conforms, report

    graph.set((CRACK, DCTERMS.bibliographicCitation, URIRef("https://example.org/source")))
    conforms, results, report = validate(graph, shacl_graph=shapes, inference="none")
    assert not conforms, report
    assert any((result, SH.resultPath, DCTERMS.bibliographicCitation) in results
               for result in results.subjects(SH.focusNode, CRACK))
