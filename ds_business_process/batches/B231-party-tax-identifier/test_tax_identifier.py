"""Replay the jurisdiction-neutral tax identifier and its two source records."""

import hashlib
import json
from pathlib import Path
import subprocess

from rdflib import Graph, Literal, URIRef
from rdflib.compare import graph_diff, to_isomorphic
from rdflib.namespace import DCTERMS, SKOS

from ds_business_process.validation.dsbp_checks import require_public_bibliography
from ds_business_process.validation.replay_structural_annotations import predecessor_outputs, replay


HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
PARTY = Path("ontology/party/party.ttl")
IDENTIFIER = URIRef("https://w3id.org/ds-bp/ontology/identifier-type/tax-identifier")
SOURCES = {
    URIRef("https://www.irs.gov/tin/taxpayer-identification-numbers-tin"),
    URIRef("https://www.gov.uk/find-utr-number"),
}


def test_tax_identifier_replay_preserves_membership_and_shape():
    inputs = predecessor_outputs("party")
    before = replay("party", *inputs, through="B225-party-role-definitions")
    after = replay("party", *inputs, through=HERE.name)
    for path, content in after.items():
        historical = subprocess.check_output(
            ["git", "--no-replace-objects", "show", f"22a8023b:ds_business_process/{path.as_posix()}"], cwd=PROJECT
        )
        assert historical == content, path

    shapes = PARTY.with_name("party-shapes.ttl")
    assert before[shapes] == after[shapes]
    earlier = Graph().parse(data=before[PARTY], format="turtle")
    current = Graph().parse(data=after[PARTY], format="turtle")
    _, removed, added = graph_diff(to_isomorphic(earlier), to_isomorphic(current))
    assert set(removed) == {(IDENTIFIER, SKOS.definition, earlier.value(IDENTIFIER, SKOS.definition))}
    assert set(added.subjects()) == {IDENTIFIER, *SOURCES}
    assert set(added.predicates(IDENTIFIER)) == {DCTERMS.source, SKOS.definition, SKOS.example}
    assert list(current.objects(IDENTIFIER, SKOS.definition)) == [
        Literal("An identifier used to identify a party for tax administration.", lang="en")
    ]
    assert set(current.objects(IDENTIFIER, SKOS.example)) == {
        Literal("United States Employer Identification Number (EIN).", lang="en"),
        Literal("United Kingdom Unique Taxpayer Reference (UTR).", lang="en"),
    }
    assert set(current.objects(IDENTIFIER, DCTERMS.source)) == SOURCES
    for source in SOURCES:
        require_public_bibliography(current, source)

    manifest = json.loads(after[PARTY.with_name("manifest.json")])
    assert manifest["triples"] == len(current)
    assert manifest["files"][PARTY.name] == hashlib.sha256(after[PARTY]).hexdigest()
