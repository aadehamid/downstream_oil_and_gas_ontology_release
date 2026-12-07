"""Apply reviewed deployment bindings to a scoped discovery graph."""

from dataclasses import dataclass
from hashlib import sha256
import json
from urllib.parse import urlsplit

import pyoxigraph as ox
from rdflib import Dataset, Graph, Literal, Namespace, URIRef
from rdflib.namespace import DCAT, DCTERMS, OWL, RDF, RDFS

from compare_deployment import qualified
from load_fuseki import release_dataset


DS = Namespace("https://w3id.org/ds-bp/ontology/")
DPROD = Namespace("https://www.omg.org/spec/DPROD/")
FAMILIES = ("designs", "measures", "builders", "replacements")


@dataclass(frozen=True)
class Reference:
    commit: str
    digest: str
    graph: Dataset
    design_digest: str | None = None


def verified_reference(bundle, index, *, preview, design=None):
    selected, commit, rdfstore = release_dataset(bundle, index, preview=preview)
    digest = rdfstore.dataset_hash(selected)
    graph = Dataset(default_union=True).parse(
        data=ox.serialize(selected, format=ox.RdfFormat.N_QUADS), format="nquads",
    )
    design_digest = None
    if design is not None:
        design_digest = sha256(design).hexdigest()
        overlay = Graph().parse(data=design, format="turtle")
        frozen_subjects = set(graph.subjects())
        if any(str(node).startswith(str(DS)) or node in frozen_subjects for node in overlay.subjects()
               if isinstance(node, URIRef)):
            raise ValueError("The reviewed design cannot define or amend a reference subject.")
        stored = graph.graph(URIRef(f"urn:sha256:{design_digest}"))
        stored += overlay
    return Reference(commit, digest, graph, design_digest)


def relate(graph, deployment, source, target, role, capture, authority, *, details=()):
    identity = sha256(json.dumps((capture, role, source, target, details)).encode()).hexdigest()
    relationship = deployment[f"relationship/{identity}"]
    role_iri = deployment[f"profile/{role}"]
    graph.add((role_iri, RDF.type, DCAT.Role))
    graph.add((target, DCAT.qualifiedRelation, relationship))
    graph.add((relationship, RDF.type, DCAT.Relationship))
    graph.add((relationship, DCAT.hadRole, role_iri))
    graph.add((relationship, DCTERMS.relation, source))
    graph.add((relationship, DCTERMS.source, capture))
    if authority is not None:
        graph.add((relationship, DCTERMS.references, authority))
    return relationship


def reference_iri(value, reference):
    if not isinstance(value, str):
        raise ValueError("A reviewed reference target must be an HTTPS IRI.")
    address = urlsplit(value)
    if address.scheme != "https" or not address.hostname:
        raise ValueError("A reviewed reference target must be an HTTPS IRI.")
    iri = URIRef(value)
    if (iri, OWL.deprecated, Literal(True)) in reference:
        raise ValueError(f"The selected reference target is deprecated: {iri}.")
    return iri


def approved_design(value, reference):
    design = reference_iri(value, reference)
    if (design, RDF.type, DPROD.DataProduct) in reference:
        return design
    products = set(reference.objects(design, DCTERMS.isPartOf))
    for predicate, kind in ((DPROD.outputDataset, DCAT.Dataset), (DPROD.outputPort, DCAT.DataService)):
        if (design, RDF.type, kind) in reference:
            products.update(reference.subjects(predicate, design))
    if not any((product, RDF.type, DPROD.DataProduct) in reference
               and (product, OWL.deprecated, Literal(True)) not in reference for product in products):
        raise ValueError(f"The selected reference contains no active product for design {design}.")
    return design


def observed_asset(assets, value):
    name = qualified(value, 3)
    if name not in assets:
        raise ValueError(f"The reviewed mapping names an asset outside the inventory: {name}.")
    return assets[name]


def add_designs(rows, assets, reference, deployment, graph, capture):
    for row in rows:
        asset = observed_asset(assets, row["asset"])
        design = approved_design(row["design"], reference)
        relate(graph, deployment, design, asset, "implements-design", capture, None)


def add_measures(rows, assets, readings, reference, graph):
    aliases = set()
    for row in rows:
        asset = observed_asset(assets, row["asset"])
        name = qualified(row["asset"], 3)
        metric = row["metric"]
        reading = readings.get(name, {})
        if not isinstance(metric, str) or not metric.strip() or reading.get("status") != "interpreted":
            raise ValueError("A reviewed measure mapping requires an interpreted metric view and its metric name.")
        match = [field for field in reading["measures"] if field["name"].lower() == metric.lower()]
        identity = (asset, metric.lower())
        if len(match) != 1 or identity in aliases:
            raise ValueError(f"Expected one reviewed definition for metric {metric} in {name}.")
        aliases.add(identity)
        measure = reference_iri(row["measure"], reference)
        if (measure, RDF.type, DS.MeasureDefinition) not in reference:
            raise ValueError(f"The selected reference has no measure definition {measure}.")
        graph.add((asset, RDF.type, DS.MetricView))
        graph.add((asset, DS.implements, measure))


def add_builders(rows, assets, report, deployment, graph):
    if not rows:
        return
    builders = {}
    kinds = {"JOB": DS.Job, "PIPELINE": DS.Pipeline}
    for record in report.get("builders", []):
        identity = tuple(record[key] for key in ("workspace", "kind", "id"))
        if identity in builders:
            raise ValueError("Builder metadata contains repeated identities.")
        builders[identity] = record
    for row in rows:
        asset = observed_asset(assets, row["asset"])
        identity = tuple(row[key] for key in ("workspace", "kind", "id"))
        workspace, kind, identifier = identity
        builder = builders.get(identity, {})
        if (not all(isinstance(value, str) and value for value in identity)
                or kind not in kinds or builder.get("status") != "observed"
                or builder.get("deleted_us") is not None):
            raise ValueError("A reviewed builder designation requires an active, observed Job or Pipeline.")
        key = sha256(json.dumps(identity).encode()).hexdigest()
        node = deployment[f"builder/{key}"]
        graph.add((node, RDF.type, kinds[kind]))
        graph.add((node, DCTERMS.identifier, Literal(identifier)))
        graph.add((node, deployment["profile/reportedWorkspace"], Literal(workspace)))
        if builder.get("name"):
            graph.add((node, RDFS.label, Literal(builder["name"])))
        graph.add((asset, DS.builtBy, node))


def add_replacements(rows, assets, graph):
    replacements = set()
    for row in rows:
        asset = observed_asset(assets, row["asset"])
        previous = observed_asset(assets, row["previous"])
        replacements.add((asset, previous))
        graph.add((asset, DCTERMS.replaces, previous))
    for asset, previous in replacements:
        if asset in graph.transitive_objects(previous, DCTERMS.replaces):
            raise ValueError("Reviewed replacement links contain a cycle.")


def apply_mapping(mapping, discovery_digest, reference, report, readings, assets, deployment, graph, capture):
    if mapping.get("discovery_sha256") != discovery_digest:
        raise ValueError("The reviewed mappings select a different discovery report.")
    if mapping.get("reference_commit") != reference.commit or mapping.get("reference_sha256") != reference.digest:
        raise ValueError("The reviewed mappings select a different reference release.")
    if mapping.get("design_sha256") != reference.design_digest:
        raise ValueError("The reviewed mappings select a different deployment design.")
    if set(mapping) - {"discovery_sha256", "reference_commit", "reference_sha256", "design_sha256", *FAMILIES}:
        raise ValueError("The reviewed mapping contains an unknown field.")
    for family in FAMILIES:
        rows = mapping.get(family, [])
        if not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows):
            raise ValueError(f"Reviewed {family} require a list of records.")
    graph.add((capture, deployment["profile/referenceCommit"], Literal(reference.commit)))
    graph.add((capture, deployment["profile/referenceSha256"], Literal(reference.digest)))
    if reference.design_digest is not None:
        graph.add((capture, deployment["profile/designSha256"], Literal(reference.design_digest)))
    add_designs(mapping.get("designs", []), assets, reference.graph, deployment, graph, capture)
    add_measures(mapping.get("measures", []), assets, readings, reference.graph, graph)
    add_builders(mapping.get("builders", []), assets, report, deployment, graph)
    add_replacements(mapping.get("replacements", []), assets, graph)
