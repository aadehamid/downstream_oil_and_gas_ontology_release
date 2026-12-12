"""Verify published citations and directional Party examples."""
from collections import Counter
from pathlib import Path
import subprocess

from pyshacl import validate
from rdflib import Graph, Namespace
from rdflib.namespace import DCTERMS, SKOS

from ds_business_process.validation.dsbp_checks import answer_rows, read_answer, require_public_bibliography
from ds_business_process.validation.replay_structural_annotations import predecessor_outputs, replay

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
PARTY = Path("ontology/party/party.ttl")
SHAPES = PARTY.with_name("party-shapes.ttl")
DS = Namespace("https://w3id.org/ds-bp/ontology/")
REL = Namespace(str(DS["relationship-type/"]))
KINDS = {REL[kind] for kind in ("parent-of", "guarantor-of", "contact-for", "supplies")}
B239_REVIEWED_COMMIT = "8447c0e022b424db158e670af15e4b864d9d1101"


def test_replay_preserves_the_allowed_relationship_kinds_and_cites_the_publications():
    inputs = predecessor_outputs("party")
    before = replay("party", *inputs, through="B238-party-identifier-split")
    after = replay("party", *inputs, through=HERE.name)
    for path, content in after.items():
        recorded = subprocess.check_output(
            ["git", "--no-replace-objects", "show", f"{B239_REVIEWED_COMMIT}:ds_business_process/{path.as_posix()}"],
            cwd=PROJECT,
        )
        assert recorded == content, path
    assert after[SHAPES] == before[SHAPES]
    old = Graph().parse(data=before[PARTY], format="turtle")
    graph = Graph().parse(data=after[PARTY], format="turtle")
    assert set(graph.objects(DS["relationship-type"], SKOS.hasTopConcept)) == KINDS
    for kind in KINDS:
        note = str(graph.value(kind, SKOS.scopeNote, any=False))
        if kind == REL["parent-of"]:
            assert graph.value(kind, SKOS.definition) == old.value(kind, SKOS.definition)
            assert "parent in the originating role to the child in the destination role" in note
        else:
            source = graph.value(kind, DCTERMS.source, any=False)
            assert source is not None
            require_public_bibliography(graph, source)
            assert "originating role" in str(graph.value(kind, SKOS.definition, any=False))
            assert "destination role" in str(graph.value(kind, SKOS.definition, any=False))


def test_directional_cases_conform_and_return_four_distinct_relationships():
    graph = Graph().parse(PROJECT / PARTY).parse(PROJECT / "ontology/core/core.ttl").parse(HERE / "cases.ttl")
    conforms, _, report = validate(graph, shacl_graph=Graph().parse(PROJECT / SHAPES), inference="none")
    assert conforms, report
    name = "q114-party-relationship-directions"
    query = (PROJECT / "regression/queries" / f"{name}.rq").read_text()
    columns, expected = read_answer(PROJECT / "regression/answers" / f"{name}.csv")
    actual_columns, actual = answer_rows(graph, query)
    assert actual_columns == columns
    assert len(actual) == 4
    assert Counter(actual) == Counter(expected)

    example = Namespace("https://example.org/dsbp/party-relationships/")
    graph.set((example["supply-record"], DS.fromRole, example["seller-role"]))
    _, substituted = answer_rows(graph, query)
    assert len(substituted) == 4 and Counter(substituted) != Counter(expected)
