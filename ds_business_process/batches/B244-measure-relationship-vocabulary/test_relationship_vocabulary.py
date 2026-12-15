"""Check the evidence, exact replay and contextual use of measure relationship codes."""

from collections import Counter
import csv
from pathlib import Path

from pyshacl import validate
from rdflib import Graph, Namespace
from rdflib.namespace import DCTERMS, RDF, SKOS

from ds_business_process.validation.dsbp_checks import answer_rows, read_answer, require_public_bibliography
from ds_business_process.validation.replay_structural_annotations import predecessor_outputs, replay

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
STREAM = Path("ontology/value-stream/value-stream.ttl")
SHAPES = STREAM.with_name("value-stream-shapes.ttl")
DS = Namespace("https://w3id.org/ds-bp/ontology/")
EX = Namespace("https://example.org/dsbp/measure-uses/")
KINDS = {
    DS["measure-relationship/informs"],
    DS["measure-relationship/measures-performance"],
    DS["measure-relationship/benchmarks"],
}


def test_replay_changes_code_annotations_without_changing_placements():
    inputs = predecessor_outputs("value-stream")
    original = replay("value-stream", *inputs, through="B241-value-stream-measure-placements")
    updated = replay("value-stream", *inputs, through=HERE.name)
    # Later batches change the module again (B269 under DSBP-DEC-0427): the whole replay gives the working files.
    for path, content in replay("value-stream", *inputs).items():
        assert (PROJECT / path).read_bytes() == content, path
    assert original[SHAPES] == updated[SHAPES]
    old = Graph().parse(data=original[STREAM], format="turtle")
    new = Graph().parse(data=updated[STREAM], format="turtle")
    assert set(new.objects(DS.MeasureRelationship, SKOS.hasTopConcept)) == KINDS
    removed = old - new
    assert set(removed.predicates()) == {SKOS.definition}
    assert set(removed.subjects()) == {DS["measure-relationship/measures-performance"]}
    additions = new - old
    assert set(additions.subjects()) == KINDS | (set(new.subjects(RDF.type, DCTERMS.BibliographicResource))
                                                - set(old.subjects(RDF.type, DCTERMS.BibliographicResource)))
    for kind in KINDS:
        assert new.value(kind, SKOS.notation, any=False) == old.value(kind, SKOS.notation, any=False)
        sources = set(new.objects(kind, DCTERMS.source))
        assert sources
        for source in sources:
            require_public_bibliography(new, source)

    with (PROJECT / "migration/value-stream-term-map.csv").open(newline="") as stream:
        rows = [row for row in csv.DictReader(stream) if row["new_iri"] in set(map(str, KINDS))]
    assert len(rows) == 3 and len({row["new_iri"] for row in rows}) == 3
    assert all(row["status"] == "modified" and "DSBP-DEC-0384" in row["note"] for row in rows)


def test_same_measure_can_have_different_uses_without_extra_reference_links():
    graph = (Graph().parse(PROJECT / STREAM)
             .parse(PROJECT / "ontology/core/core.ttl").parse(PROJECT / "ontology/kpi/kpi.ttl"))
    measure_count = len(set(graph.subjects(RDF.type, DS.MeasureLink)))
    assert measure_count == 3
    graph.parse(HERE / "cases.ttl")
    shapes = Graph().parse(PROJECT / SHAPES)
    conforms, _, report = validate(graph, shacl_graph=shapes, inference="none")
    assert conforms, report
    regression = PROJECT / "regression"
    name = "q119-value-stream-contextual-measure-use"
    query = (regression / "queries" / f"{name}.rq").read_text()
    columns, expected = read_answer(regression / "answers" / f"{name}.csv")
    actual_columns, rows = answer_rows(graph, query)
    assert actual_columns == columns and Counter(rows) == Counter(expected)
    graph.set((EX.calculationInput, DS.relationship, DS["measure-relationship/benchmarks"]))
    _, conflated = answer_rows(graph, query)
    assert len(conflated) == len(expected) and Counter(conflated) != Counter(expected)
