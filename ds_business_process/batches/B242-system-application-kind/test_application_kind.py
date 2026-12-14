"""Verify the application definition and the boundary of the reference graph."""
import csv
from hashlib import sha256
import json
from pathlib import Path

from pyshacl import validate
from rdflib import Graph, Namespace, URIRef
from rdflib.namespace import DCTERMS, RDF, SKOS

from ds_business_process.validation.dsbp_checks import answer_rows, read_answer, require_public_bibliography
from ds_business_process.validation.replay_structural_annotations import predecessor_outputs, replay


HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
SYSTEM = Path("ontology/system/system.ttl")
SHAPES = SYSTEM.with_name("system-shapes.ttl")
DS = Namespace("https://w3id.org/ds-bp/ontology/")
EX = Namespace("https://example.org/dsbp/application-kind/")
APPLICATION = DS["system-kind/application"]
OFFICE = DS["system-kind/office-tool"]


def test_replay_only_changes_application_and_public_source_records():
    inputs = predecessor_outputs("system")
    before = replay("system", *inputs, through="B179-office-tool-evidence")
    after = replay("system", *inputs, through=HERE.name)
    # Later batches change the module again (B269 under DSBP-DEC-0427): the whole replay gives the working files.
    for path, content in replay("system", *inputs).items():
        assert (PROJECT / path).read_bytes() == content, path
    manifest = json.loads(before[SYSTEM.with_name("manifest.json")])
    # This batch leaves the shapes alone; B269 changes them later.
    assert after[SHAPES] == before[SHAPES]
    assert sha256(before[SHAPES]).hexdigest() == manifest["files"][SHAPES.name]
    old = Graph().parse(data=before[SYSTEM], format="turtle")
    graph = Graph().parse(data=after[SYSTEM], format="turtle")
    assert set(old - graph) == {(APPLICATION, SKOS.definition, old.value(APPLICATION, SKOS.definition, any=False))}
    assert set(graph.objects(DS.SystemKind, SKOS.hasTopConcept)) == {APPLICATION, OFFICE}
    with (HERE / "sources.csv").open(newline="", encoding="utf-8") as stream:
        expected_sources = {URIRef(row["url"]) for row in csv.DictReader(stream)}
    assert set((graph - old).subjects()) == {APPLICATION, *expected_sources}
    assert set(graph.objects(APPLICATION, DCTERMS.source)) == expected_sources
    for source in expected_sources:
        require_public_bibliography(graph, source)


def test_reference_has_no_deployments_and_examples_validate_one_kind():
    graph = Graph().parse(PROJECT / SYSTEM).parse(PROJECT / "ontology/core/core.ttl")
    assert set(graph.subjects(RDF.type, DS.System)) == set()
    name = "q117-reference-system-kind-assignments"
    query = (PROJECT / "regression/queries" / f"{name}.rq").read_text()
    columns, expected = read_answer(PROJECT / "regression/answers" / f"{name}.csv")
    assert not expected
    assert answer_rows(graph, query) == (columns, expected)

    graph.parse(HERE / "cases.ttl")
    shapes = Graph().parse(PROJECT / SHAPES)
    conforms, _, report = validate(graph, shacl_graph=shapes, inference="none")
    assert conforms, report
    assert set(answer_rows(graph, query)[1]) == {
        (str(EX.hostedWorkflow), str(APPLICATION)),
        (str(EX.integrationService), str(APPLICATION)),
        (str(EX.officeSuite), str(OFFICE)),
    }

    graph.add((EX.hostedWorkflow, DS.systemKind, OFFICE))
    conforms, _, report = validate(graph, shacl_graph=shapes, inference="none")
    assert not conforms and "MaxCountConstraintComponent" in report and "hostedWorkflow" in report
