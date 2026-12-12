"""Verify the reviewed Party definition changes against the historical builder."""

import csv
import io
import sys
from pathlib import Path

from rdflib import Graph, Namespace, URIRef
from rdflib.compare import isomorphic
from rdflib.namespace import DCTERMS, SKOS

PROJECT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT / "validation"))
from replay_structural_annotations import predecessor_outputs, replay  # noqa: E402

DSBP = Namespace("https://w3id.org/ds-bp/ontology/")
UBL = URIRef("https://docs.oasis-open.org/ubl/os-UBL-2.3/xsd/common/UBL-CommonAggregateComponents-2.3.xsd")
VCARD = URIRef("https://www.rfc-editor.org/rfc/rfc6350.html")
DEFINITIONS = {
    DSBP.ExternalIdentifier: "An identifier assigned to a party or site by an authority, an industry body or a source system.",
    DSBP.Address: "A record of a party's physical or postal address, such as a registered office, mailing address, billing address or operating address.",
}


def test_reviewed_party_annotation_replay():
    outputs, paths = predecessor_outputs("party")
    rebuilt = replay("party", outputs, paths, through="B180-party-identity-details")
    baseline = Graph().parse(data=outputs["module"], format="turtle")
    actual = Graph().parse(data=rebuilt[paths["module"].relative_to(PROJECT)], format="turtle")
    terms = {*DEFINITIONS, DSBP.ContactPoint, DSBP.issuer, DSBP.legalName}
    for term, definition in DEFINITIONS.items():
        assert str(actual.value(term, SKOS.definition, any=False)) == definition
    for term in terms - DEFINITIONS.keys():
        assert actual.value(term, SKOS.definition, any=False) == baseline.value(term, SKOS.definition, any=False)
    for term in terms - {DSBP.issuer}:
        assert set(actual.objects(term, DCTERMS.source)) == (
            {UBL, VCARD} if term in {DSBP.Address, DSBP.ContactPoint} else {UBL}
        )
    assert not list(actual.objects(DSBP.issuer, DCTERMS.source))

    for term in terms:
        for predicate in (DCTERMS.source, SKOS.definition, SKOS.scopeNote):
            actual.remove((term, predicate, None))
            baseline.remove((term, predicate, None))
    for source in (UBL, VCARD):
        actual.remove((source, None, None))
    assert isomorphic(actual, baseline)

    stream = io.StringIO(rebuilt[paths["map"].relative_to(PROJECT)].decode("utf-8"))
    current = {r["new_iri"]: r for r in csv.DictReader(stream) if r["new_iri"]}
    for term in terms:
        row = current[str(term)]
        assert row["status"] == ("modified" if term in DEFINITIONS else "retained")
        assert "DSBP-DEC-0312" in row["note"]


def test_new_party_citations_have_quoted_passages():
    batch = Path(__file__).parent
    with (batch / "sources.csv").open(newline="") as stream:
        urls = {row["key"]: URIRef(row["url"]) for row in csv.DictReader(stream)}
    with (batch / "quotes.csv").open(newline="") as stream:
        quotes = list(csv.DictReader(stream))
    assert all(row["section"].strip() and row["quote"].strip() for row in quotes)

    party = Graph().parse(PROJECT / "ontology/party/party.ttl")
    terms = {*DEFINITIONS, DSBP.ContactPoint, DSBP.legalName}
    cited = {(term, source) for term in terms for source in party.objects(term, DCTERMS.source)}
    assert {(DSBP[row["term"]], urls[row["source"]]) for row in quotes} == cited
