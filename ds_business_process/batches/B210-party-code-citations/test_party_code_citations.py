"""Verify the documentary citations added to the five Party codes."""

from hashlib import sha256
import json
from pathlib import Path

from rdflib import Graph, Namespace, URIRef
from rdflib.compare import graph_diff, to_isomorphic
from rdflib.namespace import DCTERMS, RDF

from ds_business_process.validation.dsbp_checks import require_public_bibliography
from ds_business_process.validation.replay_structural_annotations import predecessor_outputs, replay


HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
DSBP = Namespace("https://w3id.org/ds-bp/ontology/")
RFC = URIRef("https://www.rfc-editor.org/rfc/rfc6350.html")
UBL = URIRef("https://docs.oasis-open.org/ubl/os-UBL-2.3/xsd/common/UBL-CommonAggregateComponents-2.3.xsd")
PERSON = URIRef("https://semiceu.github.io/Core-Person-Vocabulary/releases/2.1.0/")
CITATIONS = {
    DSBP["contact-type/email"]: {RFC, UBL},
    DSBP["contact-type/fax"]: {RFC, UBL},
    DSBP["contact-type/telephone"]: {RFC, UBL},
    DSBP["party-type/organization"]: {RFC},
    DSBP["party-type/person"]: {PERSON},
}


def test_party_codes_gain_only_reviewed_citations():
    generated = predecessor_outputs("party")
    before = replay("party", *generated, through="B192-party-commercial-evidence")
    after = replay("party", *generated, through=HERE.name)
    assert all((PROJECT / path).read_bytes() == data for path, data in after.items())
    module = Path("ontology/party/party.ttl")
    baseline = Graph().parse(data=before[module], format="turtle")
    current = Graph().parse(data=after[module], format="turtle")
    _, removed, added = graph_diff(to_isomorphic(baseline), to_isomorphic(current))
    assert not removed
    assert (PERSON, RDF.type, DCTERMS.BibliographicResource) in added
    expected = {(code, DCTERMS.source, source) for code, sources in CITATIONS.items() for source in sources}
    assert {triple for triple in added if triple[0] != PERSON} == expected
    for _, _, source in expected:
        require_public_bibliography(current, source)
    manifest = json.loads(after[module.with_name("manifest.json")])
    assert manifest["files"][module.name] == sha256(after[module]).hexdigest()
    assert manifest["triples"] == len(current)
