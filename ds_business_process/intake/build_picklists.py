"""Build the intake's process and measure pick lists from the verified candidate packages."""

import argparse
import hashlib
from collections import Counter
from functools import cache
import importlib.util
import json
from pathlib import Path
import re
import sys

from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.exceptions import ParserError
from rdflib.namespace import DCAT, DCTERMS, ORG, OWL, RDF, RDFS, SH, SKOS, XSD
from rdflib.plugins.parsers.notation3 import BadSyntax, RDFSink, SinkParser

HERE = Path(__file__).resolve().parent
INDEX = HERE.parent / "batches" / "B72-release-package-inputs" / "build_index.py"
DS = Namespace("https://w3id.org/ds-bp/ontology/")
DPROD = Namespace("https://www.omg.org/spec/DPROD/")
ANCHOR = DS["concept-kind/structural-anchor"]
MARKET = DS["measure-nature/market"]
TYPICAL_KPI = DS["measure-role/typical-kpi"]

if __package__ != "ds_business_process.intake":
    sys.path.insert(0, str(HERE.parents[1]))


def text(graph: Graph, term: URIRef, predicate: URIRef) -> str:
    values = list(graph.objects(term, predicate))
    if len(values) != 1 or not isinstance(values[0], Literal) or not str(values[0]).strip():
        raise ValueError(f"{term} needs one literal for {predicate}")
    return str(values[0])


DEPRECATED_MARK = " (deprecated)"


def choices(graph: Graph, terms) -> dict:
    if any(not isinstance(term, URIRef) for term in terms):
        raise ValueError("Pick list entries must have IRIs")
    labels = {}
    for term in sorted(terms):
        label = text(graph, term, SKOS.prefLabel)
        if (term, OWL.deprecated, Literal(True)) in graph:
            label += DEPRECATED_MARK
        labels[str(term)] = label
    return labels


def items(labels: dict) -> list[dict]:
    return [{"id": iri, "label": label}
            for iri, label in sorted(labels.items(), key=lambda entry: (entry[1].casefold(), entry[0]))]


def display_label(row: dict, suffix: str = "", limit: int | None = None) -> str:
    label = row["label"]
    retired = DEPRECATED_MARK if label.endswith(DEPRECATED_MARK) else ""
    base = label.removesuffix(retired) if retired else label
    available = limit - len(suffix) - len(retired) if limit is not None else len(base)
    if len(base) > available:
        base = base[:available - 3].rstrip() + "..."
    return base + suffix + retired


def unique_items(rows: list[dict], limit: int | None = None) -> list[dict]:
    """Give each workbook choice an unambiguous display label."""
    first_labels = {row["id"]: display_label(row, limit=limit) for row in rows}
    label_counts = Counter(label.casefold() for label in first_labels.values())
    used = set(label_counts)
    serials = Counter()
    for row in sorted(rows, key=lambda item: item["id"]):
        label = first_labels[row["id"]]
        key = label.casefold()
        if label_counts[key] == 1:
            row["label"] = label
            continue
        while True:
            serials[key] += 1
            candidate = display_label(row, f" [{serials[key]}]", limit)
            if candidate.casefold() not in used:
                row.setdefault("preferred_name", row["label"].removesuffix(DEPRECATED_MARK))
                row["label"] = candidate
                used.add(candidate.casefold())
                break
    return sorted(rows, key=lambda row: (row["label"].casefold(), row["id"]))


def iris(graph: Graph, term: URIRef, predicate: URIRef) -> list[URIRef]:
    values = list(graph.objects(term, predicate))
    if any(not isinstance(value, URIRef) for value in values):
        raise ValueError(f"{term} needs IRI values for {predicate}")
    return sorted(values)


def linked_iri(graph: Graph, term: URIRef, predicate: URIRef, *, required=False) -> URIRef | None:
    values = iris(graph, term, predicate)
    if len(values) > 1 or required and not values:
        raise ValueError(f"{term} needs {'one' if required else 'at most one'} IRI for {predicate}")
    return values[0] if values else None


def process_level(graph: Graph, term: URIRef) -> int:
    values = list(graph.objects(term, DS.taxonomyLevel))
    value = values[0] if len(values) == 1 else None
    if (not isinstance(value, Literal) or value.datatype != XSD.integer
            or value.ill_typed or not re.fullmatch(r"[+-]?[0-9]+", str(value)) or int(value) < 0):
        raise ValueError(f"{term} needs a nonnegative integer taxonomy level")
    return int(value)


def process_areas(processes: list[dict]) -> set[str]:
    """Find the nearest stated domain and the areas covered by each subtree."""
    by_id = {row["id"]: row for row in processes}
    ordered = sorted(processes, key=lambda row: row["level"])
    active_areas = {}
    for row in ordered:
        inherited = active_areas.get(row["parent"], "")
        row["area"] = row["business_domain"] or inherited
        active = not row["label"].endswith(DEPRECATED_MARK)
        active_areas[row["id"]] = row["area"] if active else inherited
        row["areas"] = {row["area"]} if active and row["area"] else set()
    for row in reversed(ordered):
        if row["parent"] is not None:
            by_id[row["parent"]]["areas"].update(row["areas"])
    for row in processes:
        row["areas"] = sorted(row["areas"])
    return {row["area"] for row in processes if row["area"] and not row["label"].endswith(DEPRECATED_MARK)}


def pick_lists(core: Graph, kpi: Graph) -> dict:
    processes = choices(core, set(core.subjects(DS.taxonomyLevel, None)))
    if not processes:
        raise ValueError("The selected Core has no classified processes")
    domains = choices(core, set(core.subjects(SKOS.inScheme, DS.BusinessDomain)))
    natures = choices(kpi, set(kpi.subjects(SKOS.inScheme, DS.MeasureNature)))
    roles = choices(kpi, set(kpi.subjects(SKOS.inScheme, DS.MeasureRole)))
    anchors = set(core.subjects(DS.conceptKind, ANCHOR))
    measures = []
    measure_terms = choices(kpi, set(kpi.subjects(RDF.type, DS.MeasureDefinition)))
    for identifier, label in measure_terms.items():
        term = URIRef(identifier)
        process = linked_iri(kpi, term, DS.isMeasureOf, required=True)
        nature = linked_iri(kpi, term, DS.measureNature, required=True)
        measure_roles = iris(kpi, term, DS.measureRole)
        informs = iris(kpi, term, DS.informsProcess)
        if str(process) not in processes or any(str(target) not in processes for target in informs):
            raise ValueError(f"{term} has a link to a process absent from the selected Core")
        if process in informs or anchors.intersection([process, *informs]):
            raise ValueError(f"{term} repeats the measured process or links to a structural anchor")
        if str(nature) not in natures or not measure_roles or any(str(value) not in roles for value in measure_roles):
            raise ValueError(f"{term} has an unknown nature or role")
        if nature == MARKET and TYPICAL_KPI in measure_roles:
            raise ValueError(f"{term} assigns the typical KPI role to a market measure")
        measures.append({
            "id": identifier,
            "label": label,
            "preferred_name": text(kpi, term, SKOS.prefLabel),
            "notation": text(kpi, term, SKOS.notation),
            "definition": text(kpi, term, SKOS.definition),
            "other_names": sorted({str(value) for value in kpi.objects(term, SKOS.altLabel)}),
            "nature": str(nature),
            "roles": [str(value) for value in measure_roles],
            "process": str(process),
            "informs": [str(value) for value in informs],
        })
    if not measures:
        raise ValueError("The selected KPI package has no measure definitions")
    process_rows = items(processes)
    for item in process_rows:
        term = URIRef(item["id"])
        parent = linked_iri(core, term, SKOS.broader)
        area = linked_iri(core, term, DS.businessDomain)
        level = process_level(core, term)
        if parent is not None and str(parent) not in processes:
            raise ValueError(f"{term} has a parent absent from the selected Core")
        if (level == 0 and parent is not None) or (
            level > 0 and (parent is None or process_level(core, parent) != level - 1)
        ):
            raise ValueError(f"{term} has an invalid parent for taxonomy level {level}")
        item.update(
            notation=text(core, term, SKOS.notation),
            level=level,
            parent=str(parent) if parent else None,
            business_domain=str(area) if area else None,
            structural_anchor=term in anchors,
        )
        if area is not None and str(area) not in domains:
            raise ValueError(f"{term} has an unknown business domain")
        item["label"] = f'{item["notation"]} {item["label"]}'
    in_use = process_areas(process_rows)
    area_rows = items(domains)
    for item in area_rows:
        item["in_use"] = item["id"] in in_use
    return {
        "business-areas": unique_items(area_rows),
        "processes": unique_items(process_rows),
        "measure-natures": unique_items(items(natures)),
        "measure-roles": unique_items(items(roles)),
        "measures": unique_items(measures),
    }


def module_lists(organization: Graph, kpi: Graph, system: Graph, stream: Graph) -> dict:
    roles = items(choices(organization, set(organization.subjects(RDF.type, ORG.Role))))
    register_names = {item["label"].removesuffix(DEPRECATED_MARK).casefold() for item in roles}
    for item in roles:
        item["group"] = "Role register"
    for item in items(choices(kpi, set(kpi.subjects(RDF.type, ORG.Role)))):
        item["group"] = "Planning persona"
        name = item["label"].removesuffix(DEPRECATED_MARK)
        if name.casefold() in register_names:
            item["preferred_name"] = name
            item["label"] = display_label(item, " (planning persona)")
        roles.append(item)
    steps = items(choices(stream, set(stream.subjects(RDF.type, DS.ValueStreamProcess))))
    for step in steps:
        stage = stream.value(predicate=DS.hasProcess, object=URIRef(step["id"]), any=False)
        if stage is None:
            raise ValueError(f'{step["id"]} has no value stream stage')
        value_stream = stream.value(predicate=DS.hasStage, object=stage, any=False)
        if value_stream is None:
            raise ValueError(f"{stage} has no value stream")
        step["stage"] = text(stream, stage, SKOS.prefLabel)
        step["group"] = text(stream, value_stream, SKOS.prefLabel)
    relationships = items(choices(stream, set(stream.subjects(SKOS.inScheme, DS.MeasureRelationship))))
    for item in relationships:
        definition = text(stream, URIRef(item["id"]), SKOS.definition)
        item["preferred_name"] = item["label"].removesuffix(DEPRECATED_MARK)
        item["label"] = display_label(item, f": {definition}")
    return {name: unique_items(rows) for name, rows in {
        "roles": roles,
        "value-stream-steps": steps,
        "measure-relationships": relationships,
        "systems": system_choices(system),
        "system-kinds": items(choices(system, set(system.subjects(SKOS.inScheme, DS.SystemKind)))),
    }.items()}


def system_choices(graph):
    systems = items(choices(graph, set(graph.subjects(RDF.type, DS.System))))
    for item in systems:
        term = URIRef(item["id"])
        item["names"] = sorted({text(graph, term, SKOS.prefLabel)}
                               | {str(value) for value in graph.objects(term, SKOS.altLabel)})
    return systems


def source_lists(graphs: dict[str, Graph]) -> dict:
    """Join the integration policy to the one package owning each cited source."""
    authorities = graphs["integration"]
    tiers = set(authorities.subjects(SKOS.inScheme, DS.EvidencePriorityTiers))
    assignments = set(authorities.subjects(DS.evidenceTier, None))
    owners = {}
    for module, graph in graphs.items():
        for source in assignments.intersection(graph.subjects(RDF.type, DCTERMS.BibliographicResource)):
            if source in owners:
                raise ValueError(f"{source} has bibliographic owners in {owners[source]} and {module}")
            owners[source] = module
    rows = []
    for source in sorted(assignments):
        if source not in owners:
            raise ValueError(f"{source} has an evidence tier but no selected bibliographic record")
        tier = authorities.value(source, DS.evidenceTier, any=False)
        if not isinstance(source, URIRef) or tier not in tiers:
            raise ValueError(f"{source} has an invalid evidence assignment")
        owner = owners[source]
        owner_graph = graphs[owner]
        title = text(owner_graph, source, DCTERMS.title)
        if (source, OWL.deprecated, Literal(True)) in owner_graph:
            title += DEPRECATED_MARK
        rows.append({
            "id": str(source),
            "label": title,
            "owner": owner,
            "tier": str(tier).rsplit("/", 1)[-1],
        })
    rows = unique_items(rows, limit=200)

    system = graphs["system"]
    system_documents = set(system.objects(None, DS.namedBy))
    system_documents.update(system.objects(None, DCTERMS.source))
    return {
        "sources": rows,
        "system-sources": [row.copy() for row in rows if URIRef(row["id"]) in system_documents],
    }


def reference_table_lists(graphs: dict[str, Graph]) -> dict:
    """Offer the types and fields that the reference-table workflow accepts."""
    from ds_business_process.intake import reference_choices

    held = reference_choices.ReferenceSchema(graphs, namespace=str(DS))
    classes = reference_choices.offered_classes(held)
    return {
        "classes": unique_items(classes, limit=200),
        "properties": unique_items(reference_choices.offered_properties(held, classes), limit=200),
    }


def deployment_lists(graphs: dict[str, Graph], evidence: list[dict]) -> dict:
    """Offer published instances when a selected package holds them."""
    product = graphs.get("data-product", Graph())
    technical = graphs.get("technical-graph", Graph())

    def labels(graph, kinds):
        result = []
        for term in sorted({subject for kind in kinds for subject in graph.subjects(RDF.type, kind)
                            if isinstance(subject, URIRef)}):
            predicate = next((prop for prop in (SKOS.prefLabel, DCTERMS.title, RDFS.label)
                              if (term, prop, None) in graph), None)
            if predicate is not None:
                result.append({"id": str(term), "label": text(graph, term, predicate)})
        return unique_items(result, limit=200)

    held_tables = {iri for kind in (DS.Table, DS.View, DS.MetricView) for iri in technical.subjects(RDF.type, kind)}
    table_sources = {str(source) for table in held_tables for source in technical.objects(table, DCTERMS.source)}
    return {
        "data-products": labels(product, (DPROD.DataProduct,)),
        "platform-tables": labels(technical, (DS.Table, DS.View, DS.MetricView)),
        "replica-source-tables": labels(technical, (DS.Table,)),
        "table-sources": [row.copy() for row in evidence if row["id"] in table_sources],
    }


def term_index(graphs: dict[str, Graph], measure_ids: set[str]) -> list[dict]:
    terms = []
    excluded = {term for graph in graphs.values() for kind in (DCTERMS.BibliographicResource, OWL.Ontology)
                for term in graph.subjects(RDF.type, kind)}
    for module, graph in sorted(graphs.items()):
        names = {}
        for predicate in (SKOS.prefLabel, SKOS.altLabel, RDFS.label):
            for term, label in graph.subject_objects(predicate):
                if isinstance(term, URIRef) and str(term) not in measure_ids and term not in excluded:
                    names.setdefault(term, set()).add(str(label))
        for term, labels in sorted(names.items()):
            definitions = sorted({str(value) for value in graph.objects(term, SKOS.definition)})
            terms.append({
                "id": str(term),
                "module": module,
                "names": sorted(labels),
                "definition": definitions[0] if definitions else "",
            })
    return terms


@cache
def package_index():
    spec = importlib.util.spec_from_file_location("intake_package_index", INDEX)
    index_builder = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(index_builder)
    return index_builder


def read_graph(source: Path, record: dict) -> Graph:
    path = source.resolve() / record["path"]
    data = package_index().read_package_file(source, record["path"])
    if hashlib.sha256(data).hexdigest() != record["sha256"]:
        raise ValueError(f"The selected graph changed after verification: {record['path']}")
    return parse_graph(data, path, record["path"])


def parse_graph(data, path, label):
    # Preserve typed literals as written so integer validation can see invalid lexical forms.
    graph = Graph()
    parser = SinkParser(LexicalTurtleSink(graph), baseURI=path.as_uri(), turtle=True)
    try:
        parser.loadBuf(data.decode("utf-8-sig"))
    except (BadSyntax, ParserError) as error:
        raise ValueError(f"Invalid Turtle in {label}: {error}") from error
    for prefix, namespace in parser._bindings.items():
        graph.bind(prefix, namespace)
    return graph


class LexicalTurtleSink(RDFSink):
    """Read typed Turtle literals without changing their lexical spelling."""

    def newLiteral(self, value, datatype, language):
        return Literal(value, datatype=datatype, lang=language, normalize=False)


def deployment_options(path, source, verified, graphs, lists):
    """Validate operator records against the indexed schemas and add their intake choices."""
    try:
        from pyshacl import validate
    except ModuleNotFoundError as error:
        if error.name != "pyshacl":
            raise
        raise ValueError("Install pyshacl to validate the deployment intake records.") from error

    path = Path(path)
    data = package_index().read_operator_file(path)
    overlay = parse_graph(data, path.resolve(), path.name)
    shared_subjects = {subject for graph in graphs.values() for subject in graph.subjects()}
    schema_namespaces = (str(OWL), str(SH))
    schema_properties = {RDFS.subClassOf, RDFS.subPropertyOf, RDFS.domain, RDFS.range}
    schema_classes = {RDFS.Class, RDFS.Datatype, RDF.Property}
    if (any(predicate in schema_properties or (predicate != OWL.deprecated and str(predicate).startswith(schema_namespaces))
            for predicate in overlay.predicates())
            or any(kind in schema_classes or str(kind).startswith(schema_namespaces)
                   for kind in overlay.objects(None, RDF.type))):
        raise ValueError("Use deployment instance records without schema or import statements.")
    reserved = tuple(map(str, (DS, DPROD, DCAT, DCTERMS, ORG, OWL, RDF, RDFS, SH, SKOS, XSD)))
    for subject in set(overlay.subjects()):
        if subject in shared_subjects or (isinstance(subject, URIRef) and str(subject).startswith(reserved)):
            raise ValueError(f"Deployment intake must not redefine a reference identifier: {subject}")
    schema_modules = {
        "system": (DS.System,),
        "organization": (ORG.Role, DS.ResponsibilityAssignment),
        "technical-graph": (DS.Table, DS.View, DS.MetricView),
        "data-product": (DPROD.DataProduct,),
    }
    selected = {}
    for name, types in schema_modules.items():
        records = {subject for kind in types for subject in overlay.subjects(RDF.type, kind)}
        if not records:
            continue
        if name not in graphs:
            raise ValueError(f"The selected packages do not define the deployment {name} records")
        if any(not isinstance(term, URIRef) or str(term).lower().startswith("file:") for term in records):
            raise ValueError(f"Deployment {name} choices need stable IRI identifiers")
        if name in {"technical-graph", "data-product"}:
            for term in sorted(records):
                if not any((term, predicate, None) in overlay for predicate in (SKOS.prefLabel, DCTERMS.title, RDFS.label)):
                    raise ValueError(f"Deployment {name} choice needs a label or title: {term}")
        selected[name] = records
    if not selected:
        bibliography = list(overlay.subjects(RDF.type, DCTERMS.BibliographicResource))
        if (not bibliography or any(not isinstance(doc, URIRef) or str(doc).lower().startswith("file:") for doc in bibliography)
                or any(kind != DCTERMS.BibliographicResource for kind in overlay.objects(None, RDF.type))):
            raise ValueError("The deployment file has no recognized intake records or stable bibliography records.")

    reference = Graph()
    for graph in graphs.values():
        reference += graph
    combined = reference + overlay
    for name in selected:
        shapes = read_graph(source, verified["packageRecords"][name]["shapes"])
        valid, _, report = validate(combined, shacl_graph=shapes, inference="none")
        if not valid:
            raise ValueError(f"Deployment intake fails {name} SHACL:\n{report}")

    def sources_for(records, predicates):
        return {document for term in records for predicate in predicates
                for document in iris(overlay, term, predicate)}

    documents = {
        "system-sources": sources_for(selected.get("system", ()), (DS.namedBy, DCTERMS.source)),
        "table-sources": sources_for(selected.get("technical-graph", ()), (DCTERMS.source,)),
    }
    for name, iris_ in documents.items():
        existing = {row["id"]: row for row in lists[name]}
        for document in sorted(iris_):
            if str(document).lower().startswith("file:"):
                raise ValueError("Use a stable IRI for each deployment source document.")
            if (document, RDF.type, DCTERMS.BibliographicResource) not in combined:
                raise ValueError(f"No bibliographic record for deployment source {document}")
            if str(document) not in existing:
                label = text(combined, document, DCTERMS.title)
                if (document, OWL.deprecated, Literal(True)) in combined:
                    label += DEPRECATED_MARK
                existing[str(document)] = {"id": str(document), "label": label}
        lists[name] = unique_items(list(existing.values()), limit=200)

    if organization := selected.get("organization"):
        for document in sources_for(organization, (DCTERMS.source,)):
            if str(document).lower().startswith("file:") or (document, RDF.type, DCTERMS.BibliographicResource) not in combined:
                raise ValueError(f"No stable bibliographic record for deployment organization source {document}")
        roles = items(choices(overlay, set(overlay.subjects(RDF.type, ORG.Role))))
        for row in roles:
            row["group"] = "Deployment roles"
        if "roles" in lists:
            lists["roles"] = unique_items(lists["roles"] + roles)
    lists["systems"] = unique_items(system_choices(graphs["system"]) + system_choices(overlay), limit=200)
    assets = deployment_lists({"data-product": overlay, "technical-graph": overlay}, [])
    for name in ("data-products", "platform-tables"):
        lists[name] = unique_items(lists[name] + assets[name], limit=200)
    lists["replica-source-tables"] = assets["replica-source-tables"]
    return hashlib.sha256(data).hexdigest()


def build(source: Path, reviewed_index: Path, *, preview: bool = False, deployment: Path | None = None) -> dict:
    builder = package_index()
    if deployment is not None:
        if any(builder.selector.path_uses_root(deployment, root) for root in (source, HERE.parents[1])):
            raise ValueError("Keep the deployment records outside the reference bundle and source checkout.")
    index_bytes = builder.read_operator_file(reviewed_index)
    verified = builder.verify_index_bytes(source, index_bytes, allow_preview=preview)
    if preview and not verified.get("preview"):
        raise ValueError("--preview needs a marked preview index")
    inputs = {row["module"]: row for row in verified["inputs"]}
    required = {"core", "kpi", "organization", "system", "value-stream", "integration"}
    if missing := sorted(required - inputs.keys()):
        raise ValueError(f"Intake needs these packages: {', '.join(missing)}")
    graphs = {name: read_graph(source, row) for name, row in inputs.items()}
    lists = pick_lists(graphs["core"], graphs["kpi"])
    lists.update(module_lists(graphs["organization"], graphs["kpi"], graphs["system"], graphs["value-stream"]))
    lists.update(source_lists(graphs))
    lists.update(deployment_lists(graphs, lists["sources"]))
    lists.update(reference_table_lists(graphs))
    lists["replica-source-tables"] = []
    lists["modules"] = [{"id": name, "label": name} for name in sorted(inputs)]
    lists["areas-and-modules"] = [
        {"id": row["id"], "label": f'Business area: {row["label"]}'}
        for row in lists["business-areas"]
    ] + [{"id": f"module:{name}", "label": f"Module: {name}"} for name in sorted(inputs)]
    local_hash = deployment_options(deployment, source, verified, graphs, lists) if deployment is not None else None
    return {
        **({"preview": True} if preview else {}),
        **({"deploymentSha256": local_hash} if local_hash is not None else {}),
        "release": verified["release"],
        "commit": verified["commit"],
        "packageIndexSha256": hashlib.sha256(index_bytes).hexdigest(),
        "inputs": verified["inputs"],
        "versions": {name: inputs[name]["version"] for name in sorted(inputs)},
        "lists": lists,
        "terms": term_index(graphs, {row["id"] for row in lists["measures"]}),
    }


def main():
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--index", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--preview", action="store_true", help="use a marked, file-only preview index")
    parser.add_argument("--deployment", type=Path, help="Turtle file of deployment intake choices.")
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    try:
        index = package_index()
        protected = [args.index] + ([args.deployment] if args.deployment else [])
        index.protect_output_paths([args.out], protected, args.source)
        index.protect_output_paths([args.out], protected, HERE.parents[1])
        document = build(args.source, args.index, preview=args.preview, deployment=args.deployment)
        index.write_outputs([(args.out, document)], args.verify, ensure_ascii=False)
    except (OSError, ValueError) as exc:
        parser.exit(1, f"{exc}\n")


if __name__ == "__main__":
    main()
