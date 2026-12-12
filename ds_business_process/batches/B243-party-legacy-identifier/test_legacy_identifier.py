"""Check the supported legacy identifier wording and Party's closed identifier list."""

from collections import Counter
import csv
from pathlib import Path

from pyshacl import validate
from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import DCTERMS, RDF, SH, SKOS

from ds_business_process.validation.dsbp_checks import answer_rows, read_answer, require_public_bibliography
from ds_business_process.validation.replay_structural_annotations import predecessor_outputs, replay


HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
PARTY = Path("ontology/party/party.ttl")
SHAPES = PARTY.with_name("party-shapes.ttl")
DS = Namespace("https://w3id.org/ds-bp/ontology/")
EX = Namespace("https://example.org/dsbp/legacy-identifiers/")
LEGACY = DS["identifier-type/legacy-identifier"]
LEI = DS["identifier-type/legal-entity-identifier"]


def test_legacy_identifier_keeps_its_identity_and_records_evidence():
    inputs = predecessor_outputs("party")
    before = replay("party", *inputs, through="B239-party-relationship-scope")
    after = replay("party", *inputs, through=HERE.name)
    for path, data in replay("party", *inputs).items():
        assert (PROJECT / path).read_bytes() == data, path
    assert before[SHAPES] == after[SHAPES]
    old = Graph().parse(data=before[PARTY], format="turtle")
    new = Graph().parse(data=after[PARTY], format="turtle")
    assert set(old - new) == {(LEGACY, SKOS.definition, old.value(LEGACY, SKOS.definition))}
    assert new.value(LEGACY, SKOS.notation, any=False) == Literal("legacy-identifier")
    assert set(new.subjects(RDF.type, DS.ExternalIdentifier)) == set(old.subjects(RDF.type, DS.ExternalIdentifier))
    with (HERE / "sources.csv").open(encoding="utf-8", newline="") as stream:
        sources = {URIRef(row["url"]) for row in csv.DictReader(stream)}
    assert len(sources) == 3 and set(new.objects(LEGACY, DCTERMS.source)) == sources
    assert set((new - old).subjects()) == {LEGACY, *sources}
    for source in sources:
        require_public_bibliography(new, source)

    with (PROJECT / "migration/party-term-map.csv").open(encoding="utf-8", newline="") as stream:
        matching = [row for row in csv.DictReader(stream) if row["new_iri"] == str(LEGACY)]
    row, = matching
    assert row["status"] == "modified" and "DSBP-DEC-0383" in row["note"]
    decision = (PROJECT / "registers/decision-register.md").read_text(encoding="utf-8")
    record, = (line for line in decision.splitlines() if line.startswith("| DSBP-DEC-0383 |"))
    assert "Current UEIs and DUNS numbers" in record and "held for a separate decision" in record


def test_legacy_and_current_records_follow_the_one_type_rule():
    graph = Graph().parse(PROJECT / PARTY).parse(PROJECT / "ontology/core/core.ttl").parse(HERE / "cases.ttl")
    shapes = Graph().parse(PROJECT / SHAPES)
    conforms, _, report = validate(graph, shacl_graph=shapes, inference="none")
    assert conforms, report
    name = "q118-party-legacy-identifier"
    query = (PROJECT / "regression/queries" / f"{name}.rq").read_text()
    columns, expected = read_answer(PROJECT / "regression/answers" / f"{name}.csv")
    actual_columns, rows = answer_rows(graph, query)
    assert actual_columns == columns and Counter(rows) == Counter(expected)

    graph.add((EX.historicalRecord, DS.identifierType, LEI))
    conforms, results, report = validate(graph, shacl_graph=shapes, inference="none")
    assert not conforms, report
    assert any((result, SH.sourceConstraintComponent, SH.MaxCountConstraintComponent) in results
               for result in results.subjects(SH.focusNode, EX.historicalRecord))
    graph.set((EX.historicalRecord, DS.identifierType, EX.entityRegistrationIdentifier))
    conforms, results, report = validate(graph, shacl_graph=shapes, inference="none")
    assert not conforms, report
    assert any((result, SH.resultPath, DS.identifierType) in results
               for result in results.subjects(SH.focusNode, EX.historicalRecord))
