"""Stage a reviewed system or declared replica in the operator's deployment graph."""

from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import quote, urlsplit

from rdflib import BNode, Graph, Literal, URIRef
from rdflib.compare import isomorphic
from rdflib.namespace import DCAT, DCTERMS, RDF, RDFS, SKOS

from ds_business_process.intake import build_picklists, request_validation, rules
from ds_business_process.intake.build_picklists import DS


def deployment_namespace(value):
    try:
        parts = urlsplit(value)
    except ValueError:
        raise ValueError("Use an absolute HTTP(S) deployment namespace ending in '/'.") from None
    if (parts.scheme not in {"http", "https"} or not parts.hostname or parts.username is not None
            or "?" in value or "#" in value or not parts.path.endswith("/") or any(c.isspace() for c in value)
            or value.startswith(str(DS))):
        raise ValueError("Use an absolute deployment namespace ending in '/' outside the reference ontology.")
    return value


def one(answers, key):
    result = rules.values(answers, key)
    if len(result) != 1:
        raise ValueError(f"The reference item needs one answer to {key}.")
    return result[0]


def require_type(graph, value, kind):
    term = URIRef(value)
    if (term, RDF.type, kind) not in graph:
        raise ValueError(f"The selected deployment does not describe {term} as {kind}.")
    return term


def held_names(graph, kinds, predicates):
    return {str(label).casefold() for kind in kinds for subject in graph.subjects(RDF.type, kind)
            for predicate in predicates for label in graph.objects(subject, predicate)}


def qualified_relation(graph, subject, target, role, document):
    relation = BNode()
    graph.add((role, RDF.type, DCAT.Role))
    graph.add((subject, DCAT.qualifiedRelation, relation))
    graph.add((relation, RDF.type, DCAT.Relationship))
    graph.add((relation, DCTERMS.relation, target))
    graph.add((relation, DCAT.hadRole, role))
    graph.add((relation, DCTERMS.source, document))


def proposal(reference, deployment, namespace, intake):
    if intake["form"] != "reference-item":
        raise ValueError("Staging a reference item needs the reference item form.")
    answers = intake["answers"]
    kind = one(answers, "R2")
    name = one(answers, "R1")
    combined = reference + deployment
    edited = Graph()
    if kind == "system":
        names = [name, *rules.values(answers, "R4")]
        held = held_names(combined, (DS.System,), (SKOS.prefLabel, SKOS.altLabel))
        if held.intersection(label.casefold() for label in names):
            raise ValueError("A deployment system already uses the proposed name or alias.")
        slug = request_validation.slug(name)
        if not slug:
            raise ValueError("The system needs a name with a stable short ID.")
        subject = URIRef(namespace + "system/" + slug)
        system_kind = URIRef(one(answers, "R5"))
        if (system_kind, SKOS.inScheme, DS.SystemKind) not in reference:
            raise ValueError("The selected system kind is absent from the reference scheme.")
        edited.add((subject, RDF.type, DS.System))
        edited.add((subject, SKOS.prefLabel, Literal(name, lang="en")))
        edited.add((subject, SKOS.definition, Literal(one(answers, "R3"), lang="en")))
        edited.add((subject, DS.systemKind, system_kind))
        for alias in rules.values(answers, "R4"):
            edited.add((subject, SKOS.altLabel, Literal(alias, lang="en")))
        name_source = require_type(combined, one(answers, "R6"), DCTERMS.BibliographicResource)
        edited.add((subject, DCTERMS.source, name_source))
        qualified_relation(edited, subject, name_source, URIRef(namespace + "roles/system-name-evidence"), name_source)
        for source in rules.values(answers, "R7"):
            edited.add((subject, DCTERMS.source, require_type(combined, source, DCTERMS.BibliographicResource)))
    elif kind == "table":
        if not request_validation.FULL_NAME.fullmatch(name):
            raise ValueError("The replica needs a catalog.schema.table name.")
        held = held_names(combined, (DS.Table, DS.View, DS.MetricView), (DCTERMS.title, SKOS.prefLabel, RDFS.label))
        if name.casefold() in held:
            raise ValueError("A deployment table or view already uses the proposed qualified name.")
        subject = URIRef(namespace + "table/" + quote(name, safe=""))
        system = require_type(combined, one(answers, "R8"), DS.System)
        source_table = require_type(deployment, one(answers, "R10"), DS.Table)
        linked_systems = set(combined.objects(source_table, DS.standsFor))
        if linked_systems and system not in linked_systems:
            raise ValueError("The replica source table supplies records for a different system.")
        document = require_type(combined, one(answers, "R9"), DCTERMS.BibliographicResource)
        edited.add((subject, RDF.type, DS.Table))
        edited.add((subject, DCTERMS.title, Literal(name)))
        edited.add((subject, DCTERMS.source, document))
        for target, role in ((system, "declared-replica-source-system"), (source_table, "declared-replica-source-table")):
            qualified_relation(edited, subject, target, URIRef(namespace + "roles/" + role), document)
    else:
        raise ValueError("Send this reference item to the specialist named by the form.")
    if (subject, None, None) in combined or (None, None, subject) in combined:
        raise ValueError(f"The deployment identifier already exists: {subject}.")
    return edited


def serialized_candidate(candidate, output_path):
    for format_name in ("turtle", "nt"):
        output = candidate.serialize(format=format_name, encoding="utf-8")
        rebuilt = build_picklists.parse_graph(output, output_path, output_path.name)
        if isomorphic(candidate, rebuilt):
            return output
    raise ValueError("The staged deployment graph differs after serialization.")


def stage(args, document, *, build_addition=proposal):
    verifier = build_picklists.package_index()
    namespace = deployment_namespace(args.item_namespace)
    content = verifier.read_operator_file(args.deployment)
    if sha256(content).hexdigest() != document["selection"].get("deploymentSha256"):
        raise ValueError("The deployment records changed after the request was checked.")
    index_bytes = verifier.read_operator_file(args.index)
    if sha256(index_bytes).hexdigest() != document["selection"]["packageIndexSha256"]:
        raise ValueError("The package index changed after the request was checked.")
    selection = verifier.verify_index_bytes(args.source, index_bytes, allow_preview=args.preview)
    graphs = {row["module"]: build_picklists.read_graph(args.source, row) for row in selection["inputs"]}
    reference = Graph()
    for graph in graphs.values():
        reference += graph
    overlay = build_picklists.parse_graph(content, args.deployment.resolve(), args.deployment.name)
    candidate = overlay + build_addition(reference, overlay, namespace, document["request"])
    with TemporaryDirectory(prefix="deployment-intake-") as scratch:
        staged = Path(scratch).resolve() / "deployment.ttl"
        output = serialized_candidate(candidate, staged)
        staged.write_bytes(output)
        lists = build_picklists.source_lists(graphs)
        lists.update(build_picklists.deployment_lists(graphs, lists["sources"]))
        build_picklists.deployment_options(staged, args.source, selection, graphs, lists)
    return output
