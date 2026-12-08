"""Verify Technical Graph identity, SHACL and RDF row round trips before a store operation."""

from hashlib import sha256
import json
from pathlib import Path

import pyoxigraph as ox
import pytest
from rdflib import Literal, URIRef
from rdflib.namespace import DCTERMS, OWL, RDF, SKOS

from export_technical_discovery import DS, export
from technical_rdf_stores import MODULE_NAMESPACE, read_technical_dataset, rehearse_rows
from test_load_fuseki import rdfstore
from test_technical_execution_evidence import recorded
from test_technical_deployment_mapping import KPI_GRAPH, MEASURE, OTHER_GRAPH, approved
from test_export_technical_discovery import DEPLOY, observation_graph
from technical_deployment_mapping import Reference

TECH = Path(__file__).resolve().parents[2] / "ontology/technical-graph"
SHAPES = ox.NamedNode(f"{MODULE_NAMESPACE}technical-graph/1.0.0-rc.2/shapes")


@pytest.fixture
def selection(recorded, rdfstore, tmp_path):
    raw, reviewed, reference = recorded
    dataset = ox.Dataset(ox.parse(reference.graph.serialize(format="nquads"), format=ox.RdfFormat.N_QUADS))
    for triple in ox.parse(path=TECH / "technical-graph-shapes.ttl", format=ox.RdfFormat.TURTLE):
        dataset.add(ox.Quad(triple.subject, triple.predicate, triple.object, SHAPES))
    digest = rdfstore.dataset_hash(dataset)
    reviewed["reference_sha256"] = digest
    selected = Reference(reference.commit, digest, reference.graph, reference.design_digest)
    content = export(raw, str(DEPLOY), mapping_raw=json.dumps(reviewed).encode(), reference=selected)
    path = tmp_path / "technical.nq"
    path.write_bytes(content)
    return path, digest, dataset, reference.commit, rdfstore


def checked(path, dataset, commit, rdfstore):
    return read_technical_dataset(path, sha256(path.read_bytes()).hexdigest(), dataset, commit, rdfstore)


def rewrite(path, graph):
    context = ox.NamedNode(graph.identifier)
    triples = ox.parse(graph.serialize(format="nt"), format=ox.RdfFormat.N_TRIPLES)
    quads = (ox.Quad(row.subject, row.predicate, row.object, context) for row in triples)
    path.write_bytes(b"".join(sorted(ox.serialize(quads, format=ox.RdfFormat.N_QUADS).splitlines(keepends=True))))


def test_technical_graph_round_trips_with_exact_shacl_profile(selection):
    path, _, dataset, commit, rdfstore = selection
    overlay = checked(path, dataset, commit, rdfstore)
    result = rehearse_rows(overlay, rdfstore)
    assert result["passed"] and result["row_count"] == len(overlay) > 90


def test_rejects_valid_hash_for_the_wrong_reference_selection(selection):
    path, _, dataset, _, rdfstore = selection
    with pytest.raises(ValueError, match="bound to a different reference"):
        checked(path, dataset, "wrong source commit", rdfstore)


def test_rejects_content_that_breaks_selected_shapes_even_when_hash_is_current(selection):
    path, _, dataset, commit, rdfstore = selection
    graph = observation_graph(path.read_bytes())
    graph.remove((DEPLOY["runtime/runs/run-1"], URIRef("http://www.w3.org/ns/prov#endedAtTime"), None))
    rewrite(path, graph)
    with pytest.raises(ValueError, match="does not conform"):
        checked(path, dataset, commit, rdfstore)


def test_rejects_outside_namespace_assertions_even_with_current_hash(selection):
    path, _, dataset, commit, rdfstore = selection
    graph = observation_graph(path.read_bytes())
    graph.add((URIRef("https://example.org/outside"), DCTERMS.replaces, URIRef("https://example.org/target")))
    rewrite(path, graph)
    with pytest.raises(ValueError, match="outside the deployment namespace"):
        checked(path, dataset, commit, rdfstore)


def test_validation_uses_the_selected_reference_scheme_memberships(selection):
    path, _, dataset, commit, library = selection
    concept = ox.NamedNode("https://w3id.org/ds-bp/ontology/run-status/completed")
    predicate = ox.NamedNode(SKOS.inScheme)
    changed = ox.Dataset(quad for quad in dataset if not (quad.subject == concept and quad.predicate == predicate))
    assert len(changed) < len(dataset)
    graph = observation_graph(path.read_bytes())
    capture, = graph.subjects(DEPLOY["profile/referenceSha256"], None)
    graph.set((capture, DEPLOY["profile/referenceSha256"], Literal(library.dataset_hash(changed))))
    rewrite(path, graph)
    with pytest.raises(ValueError, match="does not conform"):
        checked(path, changed, commit, library)


@pytest.mark.parametrize("action", ["load", "reset"])
def test_refuses_a_fuseki_dataset_with_an_unselected_named_graph(selection, action):
    from load_fuseki import operate_overlay_graphs, with_named_overlay

    path, _, reference, commit, library = selection
    overlay = checked(path, reference, commit, library)
    actual = ox.Dataset(reference) if action == "load" else with_named_overlay(reference, overlay, library, label="technical")
    actual.add(ox.Quad(ox.NamedNode("urn:unexpected:subject"), ox.NamedNode("urn:unexpected:predicate"),
                       ox.Literal("local"), ox.NamedNode("urn:unexpected:graph")))

    class Store:
        def export(self):
            return actual

        def _request(self, *args, **kwargs):
            pytest.fail("Wrote to a dataset holding an unselected graph")

    result, report = operate_overlay_graphs(Store(), reference, overlay, "check", library, label="technical")
    assert not result and report["published"] is False
    assert report["graph_counts"]["urn:unexpected:graph"] == [0, 1]
    with pytest.raises(ValueError, match="differs from the verified starting selection"):
        operate_overlay_graphs(Store(), reference, overlay, action, library, label="technical")


@pytest.mark.parametrize("predicate", [DS.implements, DS.reportsMeasure])
def test_saved_measure_links_use_only_the_selected_kpi_graph(selection, predicate):
    path, _, reference, commit, rdfstore = selection
    graph = observation_graph(path.read_bytes())
    used = set(graph.subjects(predicate, MEASURE))
    assert used
    other_predicate = DS.reportsMeasure if predicate == DS.implements else DS.implements
    for subject in graph.subjects(other_predicate, MEASURE):
        graph.remove((subject, other_predicate, MEASURE))
        if other_predicate == DS.implements:
            graph.remove((subject, RDF.type, DS.MetricView))
        else:
            graph.remove((subject, RDF.type, DS.ReportedMeasure))
    subject, = used
    assert (subject, predicate, MEASURE) in graph

    measure = ox.NamedNode(MEASURE)
    assertion = ox.Quad(measure, ox.NamedNode(RDF.type), ox.NamedNode(DS.MeasureDefinition), ox.NamedNode(KPI_GRAPH))
    assert assertion in reference
    reference.remove(assertion)
    reference.add(ox.Quad(assertion.subject, assertion.predicate, assertion.object, ox.NamedNode(OTHER_GRAPH)))
    capture, = graph.subjects(DEPLOY["profile/referenceSha256"], None)
    graph.set((capture, DEPLOY["profile/referenceSha256"], Literal(rdfstore.dataset_hash(reference))))
    rewrite(path, graph)

    with pytest.raises(ValueError, match="selected KPI package has no measure definition"):
        checked(path, reference, commit, rdfstore)


def test_saved_measure_links_refuse_a_deprecated_definition(selection):
    path, _, reference, commit, rdfstore = selection
    reference.add(ox.Quad(ox.NamedNode(MEASURE), ox.NamedNode(OWL.deprecated), ox.Literal(True),
                          ox.NamedNode(KPI_GRAPH)))
    graph = observation_graph(path.read_bytes())
    capture, = graph.subjects(DEPLOY["profile/referenceSha256"], None)
    graph.set((capture, DEPLOY["profile/referenceSha256"], Literal(rdfstore.dataset_hash(reference))))
    rewrite(path, graph)

    with pytest.raises(ValueError, match="selected reference target is deprecated"):
        checked(path, reference, commit, rdfstore)
