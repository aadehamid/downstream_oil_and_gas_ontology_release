"""Verify reviewed deployment assertions against the exact evidence selection."""

from dataclasses import replace
from hashlib import sha256
import json

import pyoxigraph as ox
import pytest
from rdflib import Dataset, Graph, Literal, URIRef
from rdflib.namespace import DCAT, DCTERMS, OWL, PROV, RDF

import technical_deployment_mapping as mapping
from export_technical_discovery import DS, export
from test_export_technical_discovery import DEPLOY, SOURCE, TARGET, discovery, observation_graph

PRODUCT = URIRef("https://example.org/design/product")
DESIGN = URIRef("https://example.org/design/dataset")
MEASURE = URIRef("https://w3id.org/ds-bp/ontology/measure/test")
KPI = URIRef("https://w3id.org/ds-bp/ontology/modules/kpi")
KPI_GRAPH = URIRef(f"{KPI}/1.0.0-rc.2")
OTHER_GRAPH = URIRef("https://w3id.org/ds-bp/ontology/modules/data-product/1.0.0-rc.2")
SOURCE_NAME = "example.sales.orders"
TARGET_NAME = "example.sales.sales_view"


@pytest.fixture
def approved():
    inventory = discovery()
    inventory["builders"] = [{"workspace": "fixture", "id": "observed-id", "kind": "JOB",
                              "status": "observed", "name": "Example job", "deleted_us": None}]
    raw = json.dumps(inventory).encode()
    reference = Dataset(default_union=True)
    reference.add((PRODUCT, RDF.type, mapping.DPROD.DataProduct))
    reference.add((PRODUCT, mapping.DPROD.outputDataset, DESIGN))
    reference.add((DESIGN, RDF.type, DCAT.Dataset))
    kpi = reference.graph(KPI_GRAPH)
    kpi.add((KPI, RDF.type, OWL.Ontology))
    kpi.add((KPI, OWL.versionIRI, KPI_GRAPH))
    kpi.add((MEASURE, RDF.type, DS.MeasureDefinition))
    selection = mapping.Reference("verified-commit", "reference-digest", reference, "design-digest")
    approved_data = {
        "discovery_sha256": sha256(raw).hexdigest(),
        "reference_commit": selection.commit,
        "reference_sha256": selection.digest,
        "design_sha256": selection.design_digest,
        "designs": [{"asset": TARGET_NAME, "design": str(DESIGN)}],
        "measures": [{"asset": TARGET_NAME, "metric": "Revenue", "measure": str(MEASURE)}],
        "builders": [{"asset": TARGET_NAME, "workspace": "fixture", "id": "observed-id", "kind": "JOB"}],
        "replacements": [{"asset": TARGET_NAME, "previous": SOURCE_NAME}],
    }
    return raw, approved_data, selection


def test_export_resolves_explicit_membership_in_reviewed_design(approved):
    raw, reviewed, reference = approved
    local_product = DEPLOY["design/local-product"]
    design = Graph()
    design.add((local_product, RDF.type, mapping.DPROD.DataProduct))
    reference = replace(reference, design_graph=design)
    reviewed["product_memberships"] = [{"asset": TARGET_NAME, "product": str(local_product)}]
    graph = observation_graph(export(raw, str(DEPLOY), mapping_raw=json.dumps(reviewed).encode(),
                                     reference=reference))
    assert (TARGET, DCTERMS.isPartOf, local_product) in graph
    assert (local_product, RDF.type, mapping.DPROD.DataProduct) not in graph


@pytest.mark.parametrize(("asset", "product", "deprecated", "message"), [
    (TARGET_NAME, DESIGN, False, "requires an active Data Product"),
    ("other.restricted.table", PRODUCT, False, "outside the inventory"),
    (TARGET_NAME, PRODUCT, True, "deprecated"),
])
def test_product_membership_refuses_unverified_scope(approved, asset, product, deprecated, message):
    raw, reviewed, reference = approved
    reviewed["product_memberships"] = [{"asset": asset, "product": str(product)}]
    reviewed.pop("designs")
    if deprecated:
        reference.graph.add((product, OWL.deprecated, Literal(True)))
    with pytest.raises(ValueError, match=message):
        export(raw, str(DEPLOY), mapping_raw=json.dumps(reviewed).encode(), reference=reference)


def test_export_adds_only_the_reviewed_bindings(approved):
    raw, reviewed, reference = approved
    discovery_graph = observation_graph(export(raw, str(DEPLOY)))
    reviewed_bytes = json.dumps(reviewed).encode()
    data = export(raw, str(DEPLOY), mapping_raw=reviewed_bytes, reference=reference)
    assert data == export(raw, str(DEPLOY), mapping_raw=reviewed_bytes, reference=reference)
    graph = observation_graph(data)
    assert graph.identifier != discovery_graph.identifier
    assert (TARGET, DS.implements, MEASURE) in graph
    assert (TARGET, RDF.type, DS.MetricView) in graph
    assert (TARGET, DCTERMS.replaces, SOURCE) in graph
    node, = graph.objects(TARGET, DS.builtBy)
    assert (node, RDF.type, DS.Job) in graph
    assert (node, DCTERMS.identifier, Literal("observed-id")) in graph
    assert not list(graph.subjects(RDF.type, PROV.Activity))
    assert not list(discovery_graph.triples((None, DS.builtBy, None)))
    assert not list(discovery_graph.triples((None, DS.implements, None)))
    assert not list(discovery_graph.triples((None, DCTERMS.replaces, None)))
    link, = graph.subjects(DCAT.hadRole, DEPLOY["profile/implements-design"])
    assert (TARGET, DCAT.qualifiedRelation, link) in graph
    assert (link, DCTERMS.relation, DESIGN) in graph
    capture, = graph.objects(link, DCTERMS.source)
    assert (graph.identifier, DCTERMS.source, capture) in graph
    assert (capture, DEPLOY["profile/referenceSha256"], Literal("reference-digest")) in graph


@pytest.mark.parametrize("identity", ("discovery_sha256", "reference_commit", "reference_sha256", "design_sha256"))
def test_mapping_is_bound_to_the_exact_input_reports(approved, identity):
    raw, reviewed, reference = approved
    reviewed[identity] = "wrong input"
    with pytest.raises(ValueError, match="reviewed mappings select a different"):
        export(raw, str(DEPLOY), mapping_raw=json.dumps(reviewed).encode(), reference=reference)


@pytest.mark.parametrize(("family", "field", "value", "error"), [
    ("designs", "design", "https://example.org/missing", "no active product"),
    ("designs", "asset", "example.sales.missing", "outside the inventory"),
    ("measures", "metric", "Unobserved metric", "one reviewed definition"),
    ("measures", "measure", str(DESIGN), "no measure definition"),
    ("builders", "workspace", "another workspace", "active, observed Job or Pipeline"),
    ("replacements", "previous", TARGET_NAME, "contain a cycle"),
])
def test_unverified_design_metric_builder_or_replacement_is_refused(approved, family, field, value, error):
    raw, reviewed, reference = approved
    reviewed[family][0][field] = value
    with pytest.raises(ValueError, match=error):
        export(raw, str(DEPLOY), mapping_raw=json.dumps(reviewed).encode(), reference=reference)


def test_observed_builder_and_reference_measure_must_still_be_active(approved):
    raw, reviewed, reference = approved
    reference.graph.add((MEASURE, OWL.deprecated, Literal(True)))
    with pytest.raises(ValueError, match="is deprecated"):
        export(raw, str(DEPLOY), mapping_raw=json.dumps(reviewed).encode(), reference=reference)


def test_design_graph_cannot_override_a_nonlocal_reference_subject(monkeypatch):
    frozen = ox.Dataset(ox.parse(b"<https://example.org/reference> <https://example.org/p> <https://example.org/o> .",
                                 format=ox.RdfFormat.N_QUADS))
    rdfstore = type("RdfStore", (), {"dataset_hash": staticmethod(lambda data: "digest")})
    monkeypatch.setattr(mapping, "release_dataset", lambda *args, **kw: (frozen, "commit", rdfstore))
    overlay = b"<https://example.org/reference> a <https://www.omg.org/spec/DPROD/DataProduct> ."
    with pytest.raises(ValueError, match="cannot define or amend"):
        mapping.verified_reference(None, None, preview=True, design=overlay)



def test_another_reference_graph_cannot_supply_the_typed_measure(approved):
    raw, reviewed, reference = approved
    asserted_type = (MEASURE, RDF.type, DS.MeasureDefinition)
    reference.graph.graph(KPI_GRAPH).remove(asserted_type)
    reference.graph.graph(OTHER_GRAPH).add(asserted_type)
    assert asserted_type in reference.graph

    with pytest.raises(ValueError, match="selected KPI package has no measure definition"):
        export(raw, str(DEPLOY), mapping_raw=json.dumps(reviewed).encode(), reference=reference)


def test_deployment_design_cannot_supply_a_measure_definition(approved):
    raw, reviewed, selection = approved
    external = URIRef("https://example.org/design/external-measure")
    overlay = Graph()
    overlay.add((external, RDF.type, DS.MeasureDefinition))
    reference = mapping.Reference(selection.commit, selection.digest, selection.graph, "design-digest", overlay)
    reviewed["measures"][0]["measure"] = str(external)
    with pytest.raises(ValueError, match="no measure definition"):
        export(raw, str(DEPLOY), mapping_raw=json.dumps(reviewed).encode(), reference=reference)


@pytest.mark.parametrize("triple", [
    '<https://example.org/reference-only> a <https://www.omg.org/spec/DPROD/DataProduct> .',
    '<https://example.org/local> <https://www.omg.org/spec/DPROD/outputDataset> <https://example.org/reference-only> .',
])
def test_design_graph_cannot_redefine_an_object_only_reference_iri(monkeypatch, triple):
    identity = "https://example.org/reference-only"
    frozen = ox.Dataset(ox.parse(
        f"<https://example.org/active> <https://example.org/p> <{identity}> <https://example.org/graph> .".encode(),
        format=ox.RdfFormat.N_QUADS,
    ))
    rdfstore = type("RdfStore", (), {"dataset_hash": staticmethod(lambda data: "digest")})
    monkeypatch.setattr(mapping, "release_dataset", lambda *args, **kw: (frozen, "commit", rdfstore))
    with pytest.raises(ValueError, match="reference"):
        mapping.verified_reference(None, None, preview=True, design=triple.encode())


@pytest.mark.parametrize("malformed", [
    {"asset": TARGET_NAME},
    {"asset": TARGET_NAME, "design": [str(DESIGN)]},
    {"asset": TARGET_NAME, "design": str(DESIGN), "typo": "unexpected"},
])
def test_mapping_rejects_wrong_row_fields(approved, malformed):
    raw, reviewed, reference = approved
    reviewed["designs"] = [malformed]
    with pytest.raises(ValueError, match="designs records require only these string fields"):
        export(raw, str(DEPLOY), mapping_raw=json.dumps(reviewed).encode(), reference=reference)


def test_deployment_member_can_resolve_to_a_reference_product(approved):
    raw, reviewed, selection = approved
    reference_graph = Dataset(default_union=True)
    reference_graph.graph(URIRef("https://example.org/reference/graph")).add((PRODUCT, RDF.type, mapping.DPROD.DataProduct))
    kpi = reference_graph.graph(KPI_GRAPH)
    kpi += selection.graph.graph(KPI_GRAPH)
    local_graph = Graph()
    local_graph.add((DESIGN, DCTERMS.isPartOf, PRODUCT))
    reference = mapping.Reference(selection.commit, selection.digest, reference_graph, "design-digest", local_graph)
    output = observation_graph(export(raw, str(DEPLOY), mapping_raw=json.dumps(reviewed).encode(), reference=reference))
    relation, = output.subjects(DCAT.hadRole, DEPLOY["profile/implements-design"])
    assert (relation, DCTERMS.relation, DESIGN) in output
    assert (DESIGN, DCTERMS.isPartOf, PRODUCT) not in output
