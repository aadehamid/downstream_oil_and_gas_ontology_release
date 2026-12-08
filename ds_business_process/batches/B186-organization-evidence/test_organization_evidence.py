"""Verify the reviewed Organization annotations and preserve the underlying model."""

from pathlib import Path
import sys

from rdflib import Graph, Namespace
from rdflib.compare import isomorphic
from rdflib.namespace import DCTERMS, RDF, SKOS

PROJECT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT / "validation"))
from replay_structural_annotations import predecessor_outputs, replay  # noqa: E402

BUILDS_ON = ("B31-organization-module",)
DSBP = Namespace("https://w3id.org/ds-bp/ontology/")
STRUCTURAL_TERMS = (
    DSBP.ResponsibilityAssignment, DSBP.assignedRole, DSBP.forProcess, DSBP.raciLevel,
    DSBP.ControlRelationship, DSBP.controllingEntity, DSBP.controlledEntity,
    DSBP.asOf, DSBP.ownershipShare,
)


def test_organization_annotations_replay_and_preserve_model():
    outputs, paths = predecessor_outputs("organization")
    replayed = replay("organization", outputs, paths)
    assert all((PROJECT / path).read_bytes() == data for path, data in replayed.items())
    original = Graph().parse(data=outputs["module"], format="turtle")
    actual = Graph().parse(paths["module"])
    levels = {DSBP[f"raci-level/{level}"] for level in ("accountable", "consulted", "informed", "responsible")}
    assert set(actual.subjects(SKOS.inScheme, DSBP.RaciLevel)) == levels
    accountable = DSBP["raci-level/accountable"]
    assert str(actual.value(accountable, SKOS.definition, any=False)) == (
        "The responsibility category for the role answerable for the process outcome."
    )
    assert "formal sign-off" in str(actual.value(accountable, SKOS.scopeNote, any=False))
    assert "can include a reported ownership share" in str(actual.value(DSBP.ControlRelationship, SKOS.definition))
    for node in {*STRUCTURAL_TERMS, *levels, DSBP.RaciLevel}:
        refs = set(actual.objects(node, DCTERMS.source))
        assert refs
        for source in refs:
            assert (source, RDF.type, DCTERMS.BibliographicResource) in actual
            for field in (DCTERMS.title, DCTERMS.publisher, DCTERMS.hasVersion, DSBP.accessDate):
                assert str(actual.value(source, field, any=False)).strip()
            actual.remove((node, DCTERMS.source, source))
    for node in (*STRUCTURAL_TERMS, accountable):
        assert actual.value(node, SKOS.definition, any=False) != original.value(node, SKOS.definition, any=False)
        for predicate in (SKOS.definition, SKOS.scopeNote):
            actual.remove((node, predicate, None))
            original.remove((node, predicate, None))
    for source in set(actual.subjects(RDF.type, DCTERMS.BibliographicResource)) - set(
        original.subjects(RDF.type, DCTERMS.BibliographicResource)
    ):
        actual.remove((source, None, None))
    assert isomorphic(original, actual)
