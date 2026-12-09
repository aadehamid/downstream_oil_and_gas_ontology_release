"""Check the approved wording and the separate local evidence order."""

from pathlib import Path

from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import DCTERMS, OWL, RDF, RDFS, SKOS, XSD

from ds_business_process.validation.dsbp_checks import require_public_bibliography

PROJECT = Path(__file__).resolve().parents[2]
DS = Namespace("https://w3id.org/ds-bp/ontology/")
SEMANTICS = URIRef("https://www.w3.org/TR/2012/REC-owl2-direct-semantics-20121211/")
SKOS_REFERENCE = URIRef("https://www.w3.org/TR/skos-reference/")


def test_evidence_review_rank_defines_the_property_and_preserves_its_values():
    graph = Graph().parse(PROJECT / "ontology/integration/integration.ttl")
    definition = Literal(
        "A datatype property that relates an evidence tier to an integer indicating its priority "
        "in the project's evidence review order.",
        lang="en",
    )
    assert graph.value(DS.rank, SKOS.definition, any=False) == definition
    assert (DS.rank, RDF.type, OWL.DatatypeProperty) in graph
    assert graph.value(DS.rank, RDFS.domain, any=False) == SKOS.Concept
    assert graph.value(DS.rank, RDFS.range, any=False) == XSD.integer
    assert set(graph.objects(DS.rank, DCTERMS.source)) == {SKOS_REFERENCE}
    assert set(graph.objects(DS.rank, DCTERMS.references)) == {SEMANTICS}
    require_public_bibliography(graph, SEMANTICS)
    assert {str(tier).rsplit("/", 1)[-1]: rank.toPython()
            for tier, rank in graph.subject_objects(DS.rank)} == {
        "standards": 1,
        "public-disclosures": 2,
        "sector-sources": 3,
        "generic-frameworks": 4,
    }
