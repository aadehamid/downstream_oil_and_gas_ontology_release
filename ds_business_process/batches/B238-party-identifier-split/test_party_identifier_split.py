"""Check identifier migration, public evidence and the existing one-type rule."""

from collections import Counter
import csv
from pathlib import Path
import subprocess

from pyshacl import validate
from rdflib import Graph, Namespace, URIRef
from rdflib.compare import graph_diff, to_isomorphic
from rdflib.namespace import DCTERMS, SKOS

from ds_business_process.validation.dsbp_checks import answer_rows, read_answer, require_public_bibliography
from ds_business_process.validation.replay_structural_annotations import predecessor_outputs, replay


HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
PARTY = Path("ontology/party/party.ttl")
SHAPES = PARTY.with_name("party-shapes.ttl")
DS = Namespace("https://w3id.org/ds-bp/ontology/")
KIND = Namespace(str(DS["identifier-type/"]))
EX = Namespace("https://example.org/dsbp/financial-identifiers/")
LEGACY = KIND["public-company-identifier"]
LEI = KIND["legal-entity-identifier"]
FILER = KIND["securities-filer-identifier"]


def test_party_replay_preserves_compatibility_and_extends_only_the_allowed_type_list():
    inputs = predecessor_outputs("party")
    before = replay("party", *inputs, through="B237-party-lifecycle")
    after = replay("party", *inputs, through=HERE.name)
    for path, contents in after.items():
        expected = subprocess.check_output(
            ["git", "--no-replace-objects", "show", f"58269f2b2f1048db3ed71122a3ccd68305a1d92a:ds_business_process/{path.as_posix()}"],
            cwd=PROJECT,
        )
        assert expected == contents, path
    old = Graph().parse(data=before[PARTY], format="turtle")
    new = Graph().parse(data=after[PARTY], format="turtle")
    _, removed, added = graph_diff(to_isomorphic(old), to_isomorphic(new))
    assert set(removed) == {(LEGACY, SKOS.definition, old.value(LEGACY, SKOS.definition, any=False))}
    with (HERE / "sources.csv").open(newline="") as stream:
        sources = {URIRef(row["url"]) for row in csv.DictReader(stream)}
    assert len(sources) == 4
    assert set(added.subjects()) == {DS["identifier-type"], LEGACY, LEI, FILER, *sources}
    for source in sources:
        require_public_bibliography(new, source)
    assert set(added.objects(None, DCTERMS.source)) == sources
    assert set(new.objects(DS["identifier-type"], SKOS.hasTopConcept)) == (
        set(old.objects(DS["identifier-type"], SKOS.hasTopConcept)) | {LEI, FILER}
    )
    assert "Classify new records by the identifier scheme." in str(new.value(LEGACY, SKOS.scopeNote, any=False))
    old_list = f"<{LEGACY}> <{KIND['tax-identifier']}> )".encode()
    new_list = f"<{LEI}> <{LEGACY}> <{FILER}> <{KIND['tax-identifier']}> )".encode()
    assert before[SHAPES].count(old_list) == 1
    assert after[SHAPES] == before[SHAPES].replace(old_list, new_list)


def test_financial_identifier_records_conform_with_one_type_and_reject_two():
    graph = Graph().parse(PROJECT / PARTY).parse(PROJECT / "ontology/core/core.ttl").parse(HERE / "cases.ttl")
    shapes = Graph().parse(PROJECT / SHAPES)

    conforms, _, report = validate(graph, shacl_graph=shapes, inference="none")
    assert conforms, report
    assert set(graph.objects(EX.exampleCompany, DS.identifiedBy)) == {EX.companyLEI, EX.companyFiler}
    assert graph.value(EX.companyLEI, DS.identifierType) == LEI
    assert graph.value(EX.personFiler, DS.identifierType) == FILER
    assert graph.value(EX.compatibilityRecord, DS.identifierType) == LEGACY
    name = "q113-party-financial-identifiers"
    query = (PROJECT / "regression/queries" / f"{name}.rq").read_text()
    columns, expected = read_answer(PROJECT / "regression/answers" / f"{name}.csv")
    actual_columns, rows = answer_rows(graph, query)
    assert actual_columns == columns and len(rows) == 4
    assert Counter(rows) == Counter(expected)

    graph.add((EX.companyLEI, DS.identifierType, FILER))
    conforms, _, report = validate(graph, shacl_graph=shapes, inference="none")
    assert not conforms
    assert "MaxCountConstraintComponent" in report and "companyLEI" in report
