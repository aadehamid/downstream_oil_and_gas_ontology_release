"""Resolve the rows of a proposed reference table against the selected packages."""

from itertools import zip_longest
import re

from rdflib import Literal, URIRef
from rdflib.namespace import OWL, RDF, RDFS, XSD

from ds_business_process.intake import build_picklists, module_proposal, reference_choices, request_validation, rules

CALENDAR_TYPES = {XSD.gYear, XSD.gYearMonth, XSD.dateTimeStamp}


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


def valid_xsd_calendar(cell, datatype):
    """Check the XSD 1.1 calendar types without RDFLib converters."""
    year = r"-?(?:[1-9][0-9]{3,}|0[0-9]{3})"
    month = r"(?:0[1-9]|1[0-2])"
    zone = r"(?:Z|[+-](?:0[0-9]|1[0-3]):[0-5][0-9]|[+-]14:00)"
    if datatype == XSD.gYear:
        return re.fullmatch(year + zone + "?", cell) is not None
    if datatype == XSD.gYearMonth:
        return re.fullmatch(year + "-" + month + zone + "?", cell) is not None
    clock = r"(?:(?:[01][0-9]|2[0-3]):[0-5][0-9]:[0-5][0-9](?:\.[0-9]+)?|24:00:00(?:\.0+)?)"
    stamp = re.fullmatch(f"({year})-({month})-([0-9]{{2}})T{clock}{zone}", cell)
    if stamp is None:
        return False
    year_text, month_text, day_text = stamp.groups()
    year_mod = int(year_text[-4:])
    leap = year_mod % 4 == 0 and (year_mod % 100 != 0 or year_mod % 400 == 0)
    days_per_month = (31, 29 if leap else 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)
    return 1 <= int(day_text) <= days_per_month[int(month_text) - 1]


def typed_value(cell, datatype):
    """Check the lexical spelling as well as RDFLib's datatype conversion."""
    from ds_business_process.validation.dsbp_checks import INTEGER_TYPES

    iri = URIRef(datatype)
    if iri in CALENDAR_TYPES:
        if not valid_xsd_calendar(cell, iri):
            raise ValueError(f"N11 value {cell!r} is not valid for {datatype}.")
        return
    if iri in INTEGER_TYPES or iri in {XSD.negativeInteger, XSD.nonPositiveInteger}:
        pattern = r"[+-]?[0-9]+"
    elif iri == XSD.decimal:
        pattern = r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)"
    elif iri in {XSD.float, XSD.double}:
        pattern = r"(?:[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?|[+-]?INF|NaN)"
    elif iri == XSD.boolean:
        pattern = r"true|false|0|1"
    elif iri in {XSD.date, XSD.dateTime, XSD.time}:
        year = r"-?[0-9]{4,}"
        day = year + r"-[0-9]{2}-[0-9]{2}"
        clock = r"[0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]+)?"
        zone = r"(?:Z|[+-](?:0[0-9]|1[0-3]):[0-5][0-9]|[+-]14:00)"
        formats = {XSD.date: day, XSD.dateTime: day + "T" + clock, XSD.time: clock}
        pattern = formats[iri] + zone + "?"
    elif iri in {XSD.duration, XSD.yearMonthDuration, XSD.dayTimeDuration}:
        month = r"(?:[0-9]+Y)?(?:[0-9]+M)?"
        time = r"T(?=[0-9])(?:[0-9]+H)?(?:[0-9]+M)?(?:[0-9]+(?:\.[0-9]+)?S)?"
        day_time = r"(?:[0-9]+D)?(?:" + time + ")?"
        period = {XSD.duration: month + day_time, XSD.yearMonthDuration: month,
                  XSD.dayTimeDuration: day_time}[iri]
        pattern = r"-?P(?=[0-9T])" + period
    elif iri == XSD.string:
        pattern = None
    else:
        raise ValueError(f"Reference-table proposals need a lexical validator for {datatype}.")
    if pattern is not None and not re.fullmatch(pattern, cell):
        raise ValueError(f"N11 value {cell!r} is not valid for {datatype}.")
    valid = Literal(cell, datatype=iri, normalize=False).ill_typed
    if valid is None:
        raise ValueError(f"Reference-table proposals need a datatype converter for {datatype}.")
    if valid:
        raise ValueError(f"N11 value {cell!r} is not valid for {datatype}.")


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
                typed_value(cell, column["datatype"])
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
