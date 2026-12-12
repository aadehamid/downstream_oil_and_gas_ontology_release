"""Apply reviewed deployment bindings to a scoped discovery graph."""

from dataclasses import dataclass
from hashlib import sha256
import json
from urllib.parse import quote, urlsplit

import pyoxigraph as ox
from rdflib import Dataset, Graph, Literal, Namespace, URIRef
from rdflib.namespace import DCAT, DCTERMS, OWL, RDF, RDFS, SKOS

from build_index import MODULE_NAMESPACE
from compare_deployment import qualified
from load_fuseki import release_dataset


DS = Namespace("https://w3id.org/ds-bp/ontology/")
KPI = URIRef(f"{MODULE_NAMESPACE}kpi")
DPROD = Namespace("https://www.omg.org/spec/DPROD/")
FIELDS = {
    "designs": {"asset", "design"},
    "product_memberships": {"asset", "product"},
    "measures": {"asset", "metric", "measure"},
    "builders": {"asset", "workspace", "kind", "id"},
    "replacements": {"asset", "previous"},
}
BUILDER_ID = ("workspace", "kind", "id")
DESIGN_BASE = "https://relative-design.invalid/"


@dataclass(frozen=True)
class Reference:
    commit: str
    digest: str
    graph: Dataset
    design_digest: str | None = None
    design_graph: Graph | None = None


def verified_reference(bundle, index, *, preview, design=None):
    selected, commit, rdfstore = release_dataset(bundle, index, preview=preview)
    digest = rdfstore.dataset_hash(selected)
    graph = Dataset(default_union=True).parse(
        data=ox.serialize(selected, format=ox.RdfFormat.N_QUADS), format="nquads",
    )
    design_digest = None
    overlay = None
    if design is not None:
        design_digest = sha256(design).hexdigest()
        overlay = Graph().parse(data=design, format="turtle", publicID=DESIGN_BASE)
        frozen_terms = {term for triple in graph for term in triple if isinstance(term, URIRef)}
        for subject, predicate, obj in overlay:
            if any(isinstance(term, URIRef) and str(term).startswith(DESIGN_BASE)
                   for term in (subject, predicate, obj)):
                raise ValueError("The reviewed design must use absolute IRIs.")
            if isinstance(subject, URIRef) and (str(subject).startswith(str(DS)) or subject in frozen_terms):
                raise ValueError("The reviewed design cannot define or amend a reference term.")
            if predicate in {DPROD.outputDataset, DPROD.outputPort} and obj in frozen_terms:
                raise ValueError("The reviewed design cannot assign an output already named by the reference.")
    return Reference(commit, digest, graph, design_digest, overlay)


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


def approved_design(value, selection):
    design = reference_iri(value, selection.graph)
    evidence = (selection.graph,)
    if selection.design_graph is not None and (design, None, None) in selection.design_graph:
        reference_iri(value, selection.design_graph)
        evidence += (selection.design_graph,)
    products = set()
    for source in evidence:
        if (design, RDF.type, DPROD.DataProduct) in source:
            products.add(design)
        products.update(source.objects(design, DCTERMS.isPartOf))
        for predicate, kind in ((DPROD.outputDataset, DCAT.Dataset), (DPROD.outputPort, DCAT.DataService)):
            if (design, RDF.type, kind) in source:
                products.update(source.subjects(predicate, design))
    if not any(any((product, RDF.type, DPROD.DataProduct) in source for source in evidence)
               and not any((product, OWL.deprecated, Literal(True)) in source for source in evidence)
               for product in products):
        raise ValueError(f"The selected reference contains no active product for design {design}.")
    return design


def string_rows(rows, fields, family):
    if not isinstance(rows, list) or any(
        not isinstance(row, dict) or set(row) != fields
        or any(not isinstance(value, str) or not value.strip() for value in row.values()) for row in rows
    ):
        raise ValueError(f"Reviewed {family} records require only these string fields: {', '.join(sorted(fields))}.")
    return rows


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


def selected_kpi_graph(reference):
    """Resolve the package header inside its own version graph."""
    matches = [version
               for _, _, version, context in reference.quads((KPI, OWL.versionIRI, None, None))
               if version == context and isinstance(version, URIRef)
               and str(version).startswith(f"{KPI}/")
               and (KPI, RDF.type, OWL.Ontology) in reference.graph(version)]
    if len(matches) != 1:
        raise ValueError("Select exactly one versioned KPI graph for reviewed measure bindings.")
    return reference.graph(matches[0])


def reviewed_measure(value, reference, kpi):
    measure = reference_iri(value, reference)
    if (measure, RDF.type, DS.MeasureDefinition) not in kpi:
        raise ValueError(f"The selected KPI package has no measure definition {measure}.")
    return measure


def add_product_memberships(rows, assets, reference, graph):
    for row in rows:
        asset = observed_asset(assets, row["asset"])
        product = reference_iri(row["product"], reference.graph)
        if (product, RDF.type, DPROD.DataProduct) not in reference.graph:
            if reference.design_graph is None or (product, RDF.type, DPROD.DataProduct) not in reference.design_graph:
                raise ValueError("A product membership requires an active Data Product in the verified selection.")
            reference_iri(row["product"], reference.design_graph)
        graph.add((asset, DCTERMS.isPartOf, product))


def add_measures(rows, assets, readings, reference, deployment, graph, capture):
    if not rows:
        return
    kpi = selected_kpi_graph(reference)
    aliases = set()
    for row in rows:
        asset = observed_asset(assets, row["asset"])
        name = qualified(row["asset"], 3)
        metric = row["metric"]
        reading = readings.get(name, {})
        if not isinstance(metric, str) or not metric.strip() or reading.get("status") != "interpreted":
            raise ValueError("A reviewed measure mapping requires an interpreted metric view and its metric name.")
        match = [field for field in reading["measures"] if isinstance(field.get("name"), str)
                 and field["name"].lower() == metric.lower()]
        identity = (asset, metric.lower())
        if len(match) != 1 or identity in aliases:
            raise ValueError(f"Expected one reviewed definition for metric {metric} in {name}.")
        aliases.add(identity)
        measure = reviewed_measure(row["measure"], reference, kpi)
        graph.add((asset, RDF.type, DS.MetricView))
        graph.add((asset, DS.implements, measure))
        relation = relate(graph, deployment, measure, asset, "implements-measure", capture, None,
                          details=(metric.lower(),))
        graph.add((relation, deployment["profile/reviewedMetricName"], Literal(match[0]["name"])))


def builder_identity(row):
    if not isinstance(row, dict) or any(not isinstance(row.get(key), str) for key in BUILDER_ID):
        raise ValueError("A builder record requires string workspace, kind and identifier fields.")
    return tuple(row[key] for key in BUILDER_ID)


class BuilderPlans:
    def __init__(self, report, deployment, graph):
        self.records = {}
        definitions = report.get("builders", [])
        if not isinstance(definitions, list):
            raise ValueError("Builder metadata must be a list of records.")
        for record in definitions:
            identity = builder_identity(record)
            if identity in self.records:
                raise ValueError("Builder metadata contains repeated identities.")
            self.records[identity] = record
        self.deployment = deployment
        self.graph = graph

    def plan(self, row, *, historical=False):
        identity = builder_identity(row)
        if not all(identity):
            raise ValueError("A reviewed builder requires a workspace, kind and identifier.")
        workspace, kind, identifier = identity
        kinds = {"JOB": DS.Job, "PIPELINE": DS.Pipeline}
        builder = self.records.get(identity, {})
        active = builder.get("status") == "observed" and builder.get("deleted_us") is None
        recorded = active or (historical and builder.get("status") == "deleted")
        if kind not in kinds or not recorded:
            raise ValueError("A reviewed builder designation requires an active, observed Job or Pipeline."
                             if not historical else "A recorded run requires an observed Job or Pipeline.")
        key = sha256(json.dumps(identity).encode()).hexdigest()
        node = self.deployment[f"builder/{key}"]
        self.graph.add((node, RDF.type, kinds[kind]))
        self.graph.add((node, DCTERMS.identifier, Literal(identifier)))
        self.graph.add((node, self.deployment["profile/reportedWorkspace"], Literal(workspace)))
        if builder.get("name"):
            self.graph.add((node, RDFS.label, Literal(builder["name"])))
        return node


def add_builders(rows, assets, plans, graph):
    for row in rows:
        asset = observed_asset(assets, row["asset"])
        graph.add((asset, DS.builtBy, plans.plan(row)))


def add_layers(profile, assets, reference, deployment, graph):
    if not isinstance(profile, dict) or set(profile) - {"concepts", "actual", "declared"}:
        raise ValueError("Use a reviewed layer scheme and explicit actual and declared assignments.")
    scheme = deployment["profile/layers"]
    graph.add((scheme, RDF.type, SKOS.ConceptScheme))
    layers = {}
    for record in string_rows(profile.get("concepts", []), {"id", "label"}, "layer concepts"):
        key, label = record["id"], record["label"]
        if key in layers:
            raise ValueError("A reviewed layer requires a unique ID.")
        layer = deployment[f"profile/layer/{quote(key, safe='')}"]
        layers[key] = layer
        graph.add((layer, RDF.type, SKOS.Concept))
        graph.add((layer, SKOS.inScheme, scheme))
        graph.add((layer, SKOS.prefLabel, Literal(label)))
    for family, predicate in (("actual", "actualLayer"), ("declared", "declaredLayer")):
        key = "asset" if family == "actual" else "design"
        for row in string_rows(profile.get(family, []), {key, "layer"}, f"{family} layers"):
            subject = (observed_asset(assets, row["asset"]) if family == "actual"
                       else approved_design(row["design"], reference))
            if row["layer"] not in layers:
                raise ValueError("A layer assignment must name a member of the reviewed scheme.")
            graph.add((subject, deployment[f"profile/{predicate}"], layers[row["layer"]]))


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
    if set(mapping) - {"discovery_sha256", "reference_commit", "reference_sha256", "design_sha256",
                       "layers", "runtime", *FIELDS}:
        raise ValueError("The reviewed mapping contains an unknown field.")
    for family, fields in FIELDS.items():
        string_rows(mapping.get(family, []), fields, family)
    graph.add((capture, deployment["profile/referenceCommit"], Literal(reference.commit)))
    graph.add((capture, deployment["profile/referenceSha256"], Literal(reference.digest)))
    if reference.design_digest is not None:
        graph.add((capture, deployment["profile/designSha256"], Literal(reference.design_digest)))
    add_designs(mapping.get("designs", []), assets, reference, deployment, graph, capture)
    add_product_memberships(mapping.get("product_memberships", []), assets, reference, graph)
    add_measures(mapping.get("measures", []), assets, readings, reference.graph, deployment, graph, capture)
    if "layers" in mapping:
        add_layers(mapping["layers"], assets, reference, deployment, graph)
    add_replacements(mapping.get("replacements", []), assets, graph)
    if mapping.get("builders") or "runtime" in mapping:
        plans = BuilderPlans(report, deployment, graph)
        add_builders(mapping.get("builders", []), assets, plans, graph)
        if "runtime" in mapping:
            from technical_execution_evidence import add_runtime

            add_runtime(mapping["runtime"], assets, plans, reference, deployment, graph)
