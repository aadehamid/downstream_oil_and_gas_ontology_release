"""Replay the reviewed Party roles and the loading-permission competency question."""

import csv
from pathlib import Path

from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.compare import graph_diff, to_isomorphic
from rdflib.namespace import DCTERMS, SKOS

from ds_business_process.validation.dsbp_checks import require_public_bibliography
from ds_business_process.validation.replay_structural_annotations import predecessor_outputs, replay


HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
PARTY = Path("ontology/party/party.ttl")
APPROVED = Path("migration/party-approved.txt")
ROLE = Namespace("https://w3id.org/ds-bp/ontology/party-role/")
VALERO_FILING = URIRef("https://www.sec.gov/Archives/edgar/data/1035002/000162828026011499/vlo-20251231.htm")
VALERO_ACCESS = URIRef("https://www.valero.com/sites/default/files/valero-documents/CAA-VMSC-6-21-2022.pdf")
US_OIL_TERMS = URIRef("https://www.parpacific.com/sites/par-pacific-corp-v2/files/2021-01/general-terms-light-pet-producs.pdf")


def test_replay_preserves_role_identity_and_adds_only_reviewed_evidence():
    predecessor = predecessor_outputs("party")
    prior = replay("party", *predecessor, through="B216-party-agreement-definitions")
    current = replay("party", *predecessor, through=HERE.name)
    for path, content in current.items():
        assert (PROJECT / path).read_bytes() == content, path
    assert current[PARTY.with_name("party-shapes.ttl")] == prior[PARTY.with_name("party-shapes.ttl")]
    before = Graph().parse(data=prior[PARTY], format="turtle")
    after = Graph().parse(data=current[PARTY], format="turtle")
    _, removed, added = graph_diff(to_isomorphic(before), to_isomorphic(after))

    with (HERE / "sources.csv").open(newline="", encoding="utf-8") as stream:
        publications = {URIRef(row["url"]) for row in csv.DictReader(stream)}
    roles = {
        ROLE["exchange-counterparty"]: {VALERO_FILING, US_OIL_TERMS},
        ROLE["loading-authorized-party"]: {VALERO_ACCESS, *publications},
    }
    assert set(removed) == {
        (term, SKOS.definition, before.value(term, SKOS.definition, any=False)) for term in roles
    }
    official = Graph().parse(PROJECT / "ontology/core/core.ttl")
    for role, sources in roles.items():
        assert set(after.objects(role, DCTERMS.source)) == sources
        for source in sources:
            require_public_bibliography(official if source == VALERO_FILING else after, source)
        assert after.value(role, SKOS.scopeNote, any=False)
        for predicate in (SKOS.prefLabel, SKOS.notation, SKOS.inScheme, SKOS.topConceptOf):
            assert set(after.objects(role, predicate)) == set(before.objects(role, predicate))
    assert set(added.subjects()) == set(roles) | publications | {VALERO_ACCESS}
    assert set(current[APPROVED].decode().splitlines()) - set(prior[APPROVED].decode().splitlines()) == {
        str(iri) for iri in {*roles, *publications, VALERO_ACCESS}
    }


def test_loading_role_answers_the_existing_permission_question():
    regression = PROJECT / "regression"
    query = (regression / "queries/q22-loading-authorized-party.rq").read_text()
    rows = list(Graph().parse(PROJECT / PARTY).query(query))
    with (regression / "answers/q22-loading-authorized-party.csv").open(newline="") as stream:
        approved, = csv.DictReader(stream)
    assert rows == [(Literal(approved["definition"], lang="en"),)]
