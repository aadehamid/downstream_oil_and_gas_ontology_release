"""Exercise the boundaries of the read-only deployment questions."""

from hashlib import sha256

import pyoxigraph as ox
import pytest
from rdflib import Graph, Literal
from rdflib.namespace import DCTERMS, PROV, RDF, SKOS

from ask_deployment_questions import DPROD, DS, ODRL, governance_evidence, selected_design
from test_export_technical_discovery import DEPLOY


def as_nquads(graph, name):
    triples = ox.parse(graph.serialize(format="nt"), format=ox.RdfFormat.N_TRIPLES)
    return ox.serialize(
        (ox.Quad(triple.subject, triple.predicate, triple.object, ox.NamedNode(str(name))) for triple in triples),
        format=ox.RdfFormat.N_QUADS,
    )


def test_only_governance_facts_about_selected_resources_join_lineage():
    technical = Graph()
    system = DEPLOY["systems/metering"]
    database = DEPLOY["runtime/source_databases/source"]
    snapshot = DEPLOY["runtime/versions/source-snapshot"]
    unknown = DEPLOY["runtime/versions/unknown"]
    statement = DEPLOY["policy/access"]
    policy = DEPLOY["policy/recording"]
    topic = DEPLOY["policy/recording-topic"]
    scheme = DEPLOY["profile/governanceReasons"]
    technical.add((database, DS.standsFor, system))
    technical.add((snapshot, DS.versionOf, database))
    recorded = Graph()
    for triple in (
        (system, DCTERMS.accessRights, statement),
        (statement, RDF.type, DCTERMS.RightsStatement),
        (statement, RDF.type, SKOS.Concept),
        (statement, SKOS.inScheme, scheme),
        (snapshot, ODRL.hasPolicy, policy),
        (policy, RDF.type, ODRL.Set),
        (policy, DCTERMS.subject, topic),
        (topic, RDF.type, SKOS.Concept),
        (topic, SKOS.inScheme, scheme),
        (unknown, ODRL.hasPolicy, policy),
        (unknown, DS.versionOf, database),
        (snapshot, PROV.wasDerivedFrom, unknown),
    ):
        recorded.add(triple)
    selected = governance_evidence(technical, DEPLOY, as_nquads(recorded, DEPLOY["governance/reviewed"]))
    assert (system, DCTERMS.accessRights, statement) in selected
    assert (snapshot, ODRL.hasPolicy, policy) in selected
    assert (policy, DCTERMS.subject, topic) in selected
    assert (policy, RDF.type, ODRL.Policy) in selected
    assert not list(selected.triples((unknown, None, None)))
    assert not list(selected.triples((None, PROV.wasDerivedFrom, None)))
    assert not list(selected.triples((None, DS.versionOf, None)))


def test_governance_refuses_a_different_deployment():
    data = b'<https://example.org/a> <https://example.org/p> <https://example.org/o> <https://elsewhere.example/governance/reviewed> .\n'
    with pytest.raises(ValueError, match="selected deployment's governance namespace"):
        governance_evidence(Graph(), DEPLOY, data)


def test_design_contributes_only_the_type_of_a_reviewed_product(tmp_path):
    graph = Graph()
    name = DEPLOY["observations/example"]
    mapping = DEPLOY["discovery/mapping/example"]
    asset = DEPLOY["asset/table"]
    product = DEPLOY["products/balance"]
    text = (f"<{product}> a <https://www.omg.org/spec/DPROD/DataProduct> .\n"
            f"<{asset}> <http://www.w3.org/ns/prov#wasDerivedFrom> <{product}> .\n")
    path = tmp_path / "design.ttl"
    path.write_text(text)
    digest = sha256(text.encode()).hexdigest()
    graph.add((name, DCTERMS.source, mapping))
    graph.add((mapping, DEPLOY["profile/designSha256"], Literal(digest)))
    graph.add((asset, DCTERMS.isPartOf, product))
    selected, observed_digest = selected_design(graph, DEPLOY, name, path)
    assert set(selected) == {(product, RDF.type, DPROD.DataProduct)}
    assert observed_digest == digest
    path.write_text(text + "# changed\n")
    with pytest.raises(ValueError, match="differs from its reviewed SHA-256"):
        selected_design(graph, DEPLOY, name, path)
