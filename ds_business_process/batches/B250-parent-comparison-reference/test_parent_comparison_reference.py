"""Verify that the Party comparison adds only a documentary reference."""

from pathlib import Path

from rdflib import Graph, URIRef
from rdflib.compare import isomorphic
from rdflib.namespace import DCTERMS, RDF

from ds_business_process.validation.dsbp_checks import require_public_bibliography
from ds_business_process.validation.replay_structural_annotations import predecessor_outputs, replay

PROJECT = Path(__file__).resolve().parents[2]
PARTY = Path("ontology/party/party.ttl")
MANIFEST = PARTY.with_name("manifest.json")
PARENT_OF = URIRef("https://w3id.org/ds-bp/ontology/relationship-type/parent-of")
GLEIF = URIRef("https://www.gleif.org/en/lei-data/access-and-use-lei-data/level-2-data-relationship-record-rr-cdf-2-1-format")


def test_parent_of_references_the_organization_bibliography_without_changing_party_semantics():
    inputs = predecessor_outputs("party")
    before = replay("party", *inputs, through="B247-publisher-version-evidence")
    after = replay("party", *inputs)
    assert {path for path in before if before[path] != after[path]} == {PARTY, MANIFEST}
    assert all((PROJECT / path).read_bytes() == data for path, data in after.items())

    proposed = Graph().parse(data=before[PARTY], format="turtle")
    proposed.add((PARENT_OF, DCTERMS.references, GLEIF))
    current = Graph().parse(data=after[PARTY], format="turtle")
    assert isomorphic(current, proposed)
    assert (GLEIF, RDF.type, DCTERMS.BibliographicResource) not in current
    organization = Graph().parse(PROJECT / "ontology/organization/organization.ttl")
    require_public_bibliography(organization, GLEIF)
