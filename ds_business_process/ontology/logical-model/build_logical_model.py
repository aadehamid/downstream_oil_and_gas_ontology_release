"""Build deployment annotations alongside byte-preserved ER Studio Turtle exports."""

import argparse
import csv
from functools import cache
from hashlib import sha256
import importlib.util
import io
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit

from pyshacl import validate
from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.exceptions import ParserError
from rdflib.namespace import DCTERMS, OWL, RDF, RDFS, SH, SKOS
from rdflib.plugins.parsers.notation3 import BadSyntax

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
ER = Namespace("https://www.erstudio.com/semanticmodel/")
DS = Namespace("https://w3id.org/ds-bp/ontology/")
DPROD = Namespace("https://www.omg.org/spec/DPROD/")
HEADER = ER.Ontology
SHARED = {ER[name] for name in (
    "Attribute", "PrimaryKey", "AlternateKey", "hasPhysicalName", "hasRoleName", "hasNotes",
    "sourceAttribute", "hasDiscriminator", "businessTerm", "externalTermLinkMissing", "keyType",
)}
LINK_COLUMNS = ("model", "erstudio_id", "source_system", "describes", "implemented_by", "status", "evidence")
ORDER_COLUMNS = ("model", "key_shape", "position", "attribute")
SLUG = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
REQUIRED = {"core", "party", "system", "data-product", "logical-model"}


@cache
def index_builder():
    path = PROJECT / "batches/B72-release-package-inputs/build_index.py"
    spec = importlib.util.spec_from_file_location("logical_model_package_index", path)
    builder = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(builder)
    return builder


def package_inputs(source, index, *, preview):
    builder = index_builder()
    selection = builder.verify_index_bytes(source, builder.read_operator_file(index), allow_preview=preview)
    if bool(selection.get("preview")) != preview:
        raise ValueError("Use --preview with a marked preview index.")
    if missing := REQUIRED - set(selection["packageRecords"]):
        raise ValueError("Missing selected modules: " + ", ".join(sorted(missing)))

    def graph(record):
        raw = builder.read_package_file(source, record["path"])
        if sha256(raw).hexdigest() != record["sha256"]:
            raise ValueError(f"Artifact changed after verification: {record['path']}")
        return Graph().parse(data=raw.decode("utf-8-sig"), format="turtle")

    graphs = {row["module"]: graph(row) for row in selection["inputs"]}
    records = selection["packageRecords"]
    shapes = graph(records["logical-model"]["shapes"])
    shapes += graph(records["system"]["shapes"])
    return graphs, shapes


def read_table(path, columns):
    content = index_builder().read_operator_file(path).decode("utf-8-sig")
    reader = csv.DictReader(io.StringIO(content, newline=""))
    if reader.fieldnames != list(columns):
        raise ValueError(f"{path}: expected columns {', '.join(columns)}")
    rows = list(reader)
    if any(None in row or None in row.values() for row in rows):
        raise ValueError(f"{path}: a row has the wrong number of columns")
    return rows


def entity_ids(export):
    if extra := set(export.subjects(RDF.type, OWL.Ontology)) - {HEADER}:
        raise ValueError(f"Unexpected ontology header: {min(map(str, extra))}")
    found = {}
    for entity in set(export.subjects(RDF.type, OWL.Class)):
        identifiers = set(export.objects(entity, DCTERMS.identifier))
        if not identifiers:
            continue
        if len(identifiers) != 1 or not isinstance(entity, URIRef):
            raise ValueError(f"Expected one identifier on a named entity: {entity}")
        identifier, = identifiers
        if not isinstance(identifier, Literal) or not str(identifier).strip() or str(identifier) in found:
            raise ValueError(f"Invalid or duplicate entity identifier: {identifier}")
        found[str(identifier)] = entity
    if not found:
        raise ValueError("The export declares no identified entities.")
    return found


def assert_links(layer, row, entity, graphs):
    columns = (
        ("source_system", DS.sourceSystem, ("system", "party", "deployment"), (DS.System, DS.SystemCapability)),
        ("describes", DS.describes, ("party",), (OWL.Class, SKOS.Concept)),
        ("implemented_by", DS.implementedBy, ("data-product", "technical-graph", "deployment"), (DS.Table, DPROD.DataProduct)),
    )
    if not row["source_system"]:
        raise ValueError(f"{entity}: give a source system or enter 'none'.")
    for name, property_iri, modules, kinds in columns:
        value = row[name]
        if not value or (name == "source_system" and value == "none"):
            continue
        target = URIRef(value)
        if not any((target, RDF.type, kind) in graphs[module] for module in modules if module in graphs for kind in kinds):
            raise ValueError(f"{entity}: {name} target has no matching type in the selected modules: {value}")
        if any((target, OWL.deprecated, Literal(True)) in graphs[module] for module in modules if module in graphs):
            raise ValueError(f"{entity}: {name} target is deprecated: {value}")
        layer.add((entity, property_iri, target))


def explicit_orders(rows):
    orders = {}
    for row in rows:
        key = (row["model"], URIRef(row["key_shape"]))
        group = orders.setdefault(key, {})
        if not re.fullmatch(r"[1-9][0-9]*", row["position"]):
            raise ValueError(f"{key[1]}: key order positions must be positive integers.")
        position = int(row["position"])
        if position in group:
            raise ValueError(f"{key[1]}: duplicate key order position {position}.")
        group[position] = URIRef(row["attribute"])
    result = {}
    for key, positions in orders.items():
        if sorted(positions) != list(range(1, len(positions) + 1)):
            raise ValueError(f"{key[1]}: key order positions must be consecutive starting at 1.")
        result[key] = [positions[i] for i in sorted(positions)]
    return result


def identity(parent, kind, source):
    return URIRef(f"{parent}/{kind}/{sha256(str(source).encode()).hexdigest()}")


def add_keys(layer, model, slug, export, entities, orders):
    kinds = {ER.PrimaryKey: DS["logical-key/primary"], ER.AlternateKey: DS["logical-key/alternate"]}
    for shape in set(export.subjects(ER.keyType, None)):
        key_kinds = set(export.objects(shape, ER.keyType))
        targets = set(export.objects(shape, SH.targetClass))
        if (not isinstance(shape, URIRef) or len(key_kinds) != 1 or not key_kinds <= kinds.keys()
                or len(targets) != 1 or not targets <= entities):
            raise ValueError(f"{shape}: expected a named key, one key kind and one identified entity.")
        entity, = targets
        attributes = []
        for prop in export.objects(shape, SH.property):
            paths = set(export.objects(prop, SH.path))
            if len(paths) != 1:
                raise ValueError(f"{shape}: each property shape must declare one attribute path.")
            attribute, = paths
            if (not isinstance(attribute, URIRef) or (attribute, RDF.type, OWL.DatatypeProperty) not in export
                    or set(export.objects(attribute, RDFS.domain)) != {entity} or attribute in attributes):
                raise ValueError(f"{shape}: invalid or duplicate key attribute {attribute}.")
            attributes.append(attribute)
        order = orders.pop((slug, shape), None)
        if not attributes or (len(attributes) > 1 and order is None):
            raise ValueError(f"{shape}: declare its attributes and supply an order for a compound key.")
        if order is not None and (len(order) != len(attributes) or set(order) != set(attributes)):
            raise ValueError(f"{shape}: the supplied order must list the same attributes once each.")
        key = identity(model, "key", shape)
        layer.add((entity, DS.logicalKey, key))
        layer.add((key, DS.logicalKeyKind, kinds[next(iter(key_kinds))]))
        head = URIRef(f"{key}/1")
        layer.add((key, DS.keyAttributes, head))
        ordered = order or attributes
        for number, attribute in enumerate(ordered, 1):
            cell = URIRef(f"{key}/{number}")
            tail = RDF.nil if number == len(ordered) else URIRef(f"{key}/{number + 1}")
            layer.add((cell, RDF.first, attribute))
            layer.add((cell, RDF.rest, tail))


def add_attribute_terms(layer, model, export, entities):
    for attribute in export.subjects(RDF.type, OWL.DatatypeProperty):
        terms = {term for source in export.objects(attribute, ER.sourceAttribute)
                 for term in export.objects(source, ER.businessTerm)}
        if not terms:
            continue
        owners = set(export.objects(attribute, RDFS.domain))
        if (len(owners) != 1 or not owners <= entities
                or not all(isinstance(term, URIRef) and (term, RDF.type, SKOS.Concept) in export for term in terms)):
            raise ValueError(f"{attribute}: unresolved business term or entity.")
        entity, = owners
        container = identity(model, "entity-shape", entity)
        field = identity(model, "attribute-shape", attribute)
        layer.add((container, SH.targetClass, entity))
        layer.add((container, SH.property, field))
        layer.add((field, SH.path, attribute))
        for term in terms:
            layer.add((field, DCTERMS.subject, term))


def defined(export):
    """The IRIs an export defines: its subjects, less the shared vocabulary and the per-model header."""
    return {s for s in export.subjects() if isinstance(s, URIRef)} - SHARED - {HEADER}


def collisions(exports, errors):
    """An IRI two models both define, other than ER Studio's vocabulary and a term both describe identically, such as a
    glossary node or a reused attribute. An entity is never exempt: two models' entities of one IRI would merge."""
    slugs = sorted(exports)
    for i, a in enumerate(slugs):
        for b in slugs[i + 1:]:
            for iri in sorted(defined(exports[a]) & defined(exports[b])):
                entity = any((iri, DCTERMS.identifier, None) in g and (iri, RDF.type, OWL.Class) in g
                             for g in (exports[a], exports[b]))
                if not entity and set(exports[a].predicate_objects(iri)) == set(exports[b].predicate_objects(iri)):
                    continue  # the same term, described the same way in both: the skill's logical-model.md, rule 6
                errors.append(f"models {a} and {b} both define {iri}")


def named_graph_bytes(model_graphs):
    """Keep each validated export and annotation graph in a distinct named graph."""
    try:
        import pyoxigraph as ox
    except ImportError as error:
        raise ValueError("Install pyoxigraph to emit a named-graph model dataset.") from error
    dataset = ox.Dataset()
    for model, export, layer in model_graphs:
        for suffix, graph in (("export", export), ("annotations", layer)):
            graph_name = ox.NamedNode(f"{model}/{suffix}")
            content = graph.serialize(format="nt", encoding="utf-8")
            for triple in ox.parse(content, format=ox.RdfFormat.N_TRIPLES, rename_blank_nodes=True):
                dataset.add(ox.Quad(triple.subject, triple.predicate, triple.object, graph_name))
    dataset.canonicalize(ox.CanonicalizationAlgorithm.RDFC_1_0)
    return "".join(sorted(f"{quad} .\n" for quad in dataset)).encode("utf-8")


def build(models, model_base, graphs, shapes, order_rows=(), *, named_graphs=False):
    """Validate each deployment graph against the selected reference profile."""
    slugs = [slug for _, _, slug, _ in models]
    if not slugs or len(set(slugs)) != len(slugs) or any(not SLUG.fullmatch(slug) for slug in slugs):
        raise ValueError("Use a distinct lower-case word or hyphenated slug for each model.")
    base = urlsplit(model_base)
    if base.scheme not in {"http", "https"} or not base.netloc or base.query or base.fragment or not model_base.endswith("/"):
        raise ValueError("Use an HTTP(S) model base IRI that ends in '/'.")
    if model_base.startswith(str(DS)):
        raise ValueError("Use a deployment model base outside the reference ontology namespace.")

    orders = explicit_orders(order_rows)
    outputs, reports, exports = {}, {}, {}
    generated = set()
    model_graphs = []
    for export_path, link_path, slug, title in models:
        raw = index_builder().read_operator_file(export_path)
        export = Graph().parse(data=raw.decode("utf-8-sig"), format="turtle")
        exports[slug] = export
        entities = entity_ids(export)
        rows = {}
        for row in read_table(link_path, LINK_COLUMNS):
            if row["model"] != slug:
                continue
            identifier = row["erstudio_id"]
            if identifier in rows or row["status"] not in {"asserted", "doubtful"}:
                raise ValueError(f"{slug}: duplicate link row or invalid status for identifier {identifier}.")
            rows[identifier] = row
        if rows.keys() != entities.keys():
            missing = sorted(entities.keys() - rows.keys())
            unknown = sorted(rows.keys() - entities.keys())
            raise ValueError(f"{slug}: identifiers without a row: {missing}. Rows without an entity: {unknown}.")

        model = URIRef(model_base + slug)
        layer = Graph()
        layer.add((model, RDF.type, DS.LogicalModel))
        layer.add((model, RDFS.label, Literal(title, lang="en")))
        layer.add((model, DCTERMS.identifier, Literal(slug)))
        for created in export.objects(HEADER, DCTERMS.created):
            layer.add((model, DCTERMS.created, created))
        doubts = []
        for identifier, entity in sorted(entities.items()):
            layer.add((entity, DS.inModel, model))
            row = rows[identifier]
            if row["status"] == "asserted":
                assert_links(layer, row, entity, graphs)
            else:
                doubts.append(f"{identifier}: {row['evidence']}")
        add_keys(layer, model, slug, export, set(entities.values()), orders)
        add_attribute_terms(layer, model, export, set(entities.values()))
        model_nodes = {node for node in layer.subjects() if node == model or str(node).startswith(f"{model}/")}
        if model_nodes.intersection(generated):
            raise ValueError(f"{slug}: generated identities collide with another model.")
        generated.update(model_nodes)

        merged = export + layer
        for graph in graphs.values():
            merged += graph
        conforms, _, report = validate(merged, shacl_graph=shapes, inference="none")
        if not conforms:
            raise ValueError(f"{slug}: Logical Model or System SHACL did not conform:\n{report}")
        outputs[f"{slug}.erstudio.ttl"] = raw
        lines = sorted(layer.serialize(format="nt").splitlines())
        outputs[f"{slug}.layer.ttl"] = ("\n".join(lines) + "\n").encode("utf-8")
        reports[slug] = doubts
        if named_graphs:
            model_graphs.append((model, export, layer))
    if orders:
        raise ValueError(f"Key order has no matching export declaration: {sorted(orders)}")
    for graph in (*graphs.values(), *exports.values()):
        if collision := next((node for node in generated if (node, None, None) in graph), None):
            raise ValueError(f"An input already defines a generated annotation IRI: {collision}")
    errors = []
    collisions(exports, errors)
    if errors:
        raise ValueError("\n".join(errors))
    if named_graphs:
        outputs["model-dataset.nq"] = named_graph_bytes(model_graphs)
    return outputs, reports


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--export", action="append", required=True)
    parser.add_argument("--links", action="append", required=True)
    parser.add_argument("--model", action="append", required=True)
    parser.add_argument("--title", action="append", required=True)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--index", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--key-order", type=Path)
    parser.add_argument("--model-base", required=True)
    parser.add_argument("--preview", action="store_true")
    parser.add_argument("--deployment-graph", type=Path)
    parser.add_argument("--named-graphs", action="store_true", help="emit the validated deployment dataset as N-Quads")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--write", action="store_true")
    modes.add_argument("--verify", action="store_true")
    args = parser.parse_args(argv)
    if not len(args.export) == len(args.links) == len(args.model) == len(args.title):
        parser.error("Give --export, --links, --model and --title for each model.")

    try:
        builder = index_builder()
        source = builder.operator_directory(args.source)
        out = builder.operator_directory(args.out.absolute().parent) / args.out.name
        protected_files = [Path(path).resolve() for path in (*args.export, *args.links, args.index)]
        for optional_input in (args.key_order, args.deployment_graph):
            if optional_input:
                protected_files.append(optional_input.resolve())
        builder.protect_output_paths([out], protected_files, source / "releases")
        graphs, shapes = package_inputs(source, args.index, preview=args.preview)
        if args.deployment_graph:
            raw = builder.read_operator_file(args.deployment_graph)
            deployment = Graph().parse(data=raw.decode("utf-8-sig"), format="turtle")
            if any(str(node).startswith(str(DS)) and not isinstance(node, Literal) for node in deployment.subjects()):
                raise ValueError("A deployment graph cannot define terms in the reference namespace.")
            graphs["deployment"] = deployment
        rows = read_table(args.key_order, ORDER_COLUMNS) if args.key_order else ()
        models = list(zip(args.export, args.links, args.model, args.title, strict=True))
        outputs, reports = build(models, args.model_base, graphs, shapes, rows, named_graphs=args.named_graphs)
        if args.verify:
            if out.is_symlink() or not out.is_dir() or set(outputs) != {path.name for path in out.iterdir()}:
                raise ValueError("The existing export folder differs from the build inventory.")
            for filename, content in outputs.items():
                if builder.read_regular(out / filename) != content:
                    raise ValueError(f"The model artifact differs from a fresh build: {filename}")
        if args.write:
            if out.exists() or out.is_symlink():
                raise ValueError("Use a new destination to write the model artifacts.")
            with TemporaryDirectory(prefix="logical-model-", dir=out.parent) as temporary:
                stage = Path(temporary) / "build"
                stage.mkdir()
                for filename, content in outputs.items():
                    (stage / filename).write_bytes(content)
                if out.exists() or out.is_symlink():
                    raise ValueError("The model destination already exists.")
                stage.rename(out)
    except (BadSyntax, OSError, ParserError, ValueError) as error:
        parser.exit(1, f"{error}\n")
    for model, doubts in reports.items():
        print(f"{model}: validated")
        for doubt in doubts:
            print(f"  doubtful, no mapped links: {doubt}")


if __name__ == "__main__":
    main()
