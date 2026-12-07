"""Resolve the rows of a proposed reference table against the selected packages."""

from itertools import zip_longest

from rdflib import Literal, URIRef
from rdflib.namespace import OWL, RDF, RDFS

from ds_business_process.intake import build_picklists, module_proposal, reference_choices, request_validation, rules


def object_value(schema, column, cell):
    """Resolve an IRI, name or local key within the property's declared range."""
    by_module = {}
    range_iri = column["range"]
    classes = set(schema.union.transitive_subjects(RDFS.subClassOf, URIRef(range_iri))) if range_iri else set()
    for module, graph in schema.graphs.items():
        if classes:
            candidates = {item for cls in classes for item in graph.subjects(RDF.type, cls)}
        else:
            candidates = set(graph.subjects())
        by_module[module] = {item for item in candidates if isinstance(item, URIRef) and not schema.deprecated(item)}
    available = set().union(*by_module.values())
    exact = URIRef(cell)
    if exact in available:
        matches = {exact}
    elif "://" in cell:
        matches = set()
    else:
        folded = cell.casefold()
        matches = {item for item in available
                   if folded in {schema.label(item).casefold(), str(item).rstrip("/").rsplit("/", 1)[-1].casefold(),
                                 str(item).rsplit("#", 1)[-1].casefold()}}
    if len(matches) != 1:
        raise ValueError(f"N11 value {cell!r} needs exactly one current item in the range of {column['id']}.")
    (iri,) = matches
    return str(iri), {module for module, items in by_module.items() if iri in items}


def selected_columns(answers, choices, schema, cls):
    selected = rules.values(answers, "N9")
    by_iri = {row["id"]: row for row in choices}
    if len(selected) != len(set(selected)) or set(selected) - by_iri.keys():
        raise ValueError("N9 needs different properties from the selected ontology.")
    columns = [by_iri[iri] for iri in selected]
    supers = schema.supers(cls)
    for column in columns:
        if column["domain"] and column["domain"] not in supers:
            raise ValueError(f"N9 property {column['id']} does not apply to the selected class.")
    return columns


def table_rows(answers, columns, schema):
    items = []
    dependencies = set()
    keys = set()
    for name, values in zip_longest(rules.positions(answers, "N10"), rules.positions(answers, "N11"), fillvalue=""):
        if not name:
            if values:
                raise ValueError("Each N11 answer needs a corresponding item in N10.")
            continue
        key = request_validation.slug(name)
        if not key or key in keys:
            raise ValueError(f"N10 item {name!r} needs a distinct short key.")
        keys.add(key)
        cells = [cell.strip() for cell in values.split("|")] if values else []
        if len(cells) != len(columns) or any(not cell for cell in cells):
            raise ValueError(f"N11 item {name!r} needs one value per selected property.")
        for offset, (column, cell) in enumerate(zip(columns, cells, strict=True)):
            if column["kind"] == "item":
                cells[offset], owners = object_value(schema, column, cell)
                dependencies |= owners
            elif column["kind"] == "typed":
                literal = Literal(cell, datatype=URIRef(column["datatype"]), normalize=False)
                if literal.ill_typed:
                    raise ValueError(f"N11 value {cell!r} is not valid for {column['datatype']}.")
        items.append({"key": key, "name": name, "values": cells})
    if not items:
        raise ValueError("N10 needs at least one item.")
    return items, dependencies


def build(source, cat, selection, intake):
    """Bind a signed table and the class, properties and values used to construct it."""
    answers = intake.answers
    if intake.form != "new-module" or rules.values(answers, "N3") != [request_validation.REFERENCE_TABLE]:
        raise ValueError("A reference-table proposal needs a new-module form with the reference-table pattern.")
    proposal = module_proposal.common_fields(cat, selection, intake, kind="new-reference-table")
    classes = {row["id"]: row for row in selection["lists"]["classes"]}
    choices = rules.values(answers, "N8")
    if len(choices) != 1 or choices[0] not in classes:
        raise ValueError("N8 needs one reference-table class from the selected ontology.")
    (cls,) = choices
    graphs = {row["module"]: build_picklists.read_graph(source, row) for row in selection["inputs"]}
    schema = reference_choices.ReferenceSchema(graphs, str(build_picklists.DS))
    columns = selected_columns(answers, selection["lists"]["properties"], schema, cls)
    rows, dependencies = table_rows(answers, columns, schema)
    dependencies.add(classes[cls]["module"])
    for column in columns:
        if column["id"] not in reference_choices.STANDARD:
            prop = URIRef(column["id"])
            dependencies.update(name for name, graph in graphs.items()
                                if any((prop, RDF.type, rdf_type) in graph
                                       for rdf_type in (OWL.ObjectProperty, OWL.DatatypeProperty, RDF.Property))
                                or (prop, RDFS.domain, None) in graph)
    return {
        **proposal, "class": cls, "columns": columns, "items": rows,
        "requires": {module: selection["versions"][module] for module in sorted(dependencies)},
    }
