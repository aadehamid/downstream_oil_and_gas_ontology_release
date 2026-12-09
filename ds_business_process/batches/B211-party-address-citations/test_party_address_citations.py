"""Verify the address code citations and preserve the existing use semantics."""

import csv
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
ADDRESS = Namespace("https://w3id.org/ds-bp/ontology/address-usage/")
UBL = URIRef("https://docs.oasis-open.org/ubl/os-UBL-2.3/xsd/common/UBL-CommonAggregateComponents-2.3.xsd")


def test_party_address_citations_replay_without_changing_use_semantics():
    generated = predecessor_outputs("party")
    before = replay("party", *generated, through="B210-party-code-citations")
    after = replay("party", *generated, through=HERE.name)
    assert all((PROJECT / path).read_bytes() == data for path, data in after.items())

    module = Path("ontology/party/party.ttl")
    baseline = Graph().parse(data=before[module], format="turtle")
    current = Graph().parse(data=after[module], format="turtle")
    _, removed, added = graph_diff(to_isomorphic(baseline), to_isomorphic(current))
    assert not removed
    with (HERE / "sources.csv").open(newline="", encoding="utf-8") as stream:
        sources = {row["key"]: URIRef(row["url"]) for row in csv.DictReader(stream)}
    citations = {
        ADDRESS.billing: {sources["oracle-quoting-bill-to"]},
        ADDRESS.mailing: {UBL, sources["eia-820-mailing-address"]},
        ADDRESS["operating-location"]: {sources["epa-pretreatment-application-app-c"]},
        ADDRESS["registered-office"]: {UBL, sources["uk-companies-act-registered-office"]},
    }
    expected = {(code, DCTERMS.source, source) for code, records in citations.items() for source in records}
    assert {triple for triple in added if triple[0] not in sources.values()} == expected
    assert set(added.subjects(RDF.type, DCTERMS.BibliographicResource)) == set(sources.values())
    for _, _, source in expected:
        require_public_bibliography(current, source)
    manifest = json.loads(after[module.with_name("manifest.json")])
    assert manifest["files"][module.name] == sha256(after[module]).hexdigest()
    assert manifest["triples"] == len(current)
