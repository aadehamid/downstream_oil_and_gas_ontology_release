"""Build reviewed table source and check it against the selected reference."""

from hashlib import sha256

from rdflib import Graph, Literal, URIRef
from rdflib.collection import Collection
from rdflib.namespace import DCTERMS, OWL, RDF, RDFS, SH, SKOS

from ds_business_process.intake import build_picklists, module_source, reference_table_plan


def evidence_for(source, selection, proposal, raw):
    """Resolve one public bibliography record and locator for every proposed item."""
    return module_source.bind_evidence(source, selection, raw, field="items",
                                       targets={item["key"] for item in proposal["items"]})


def label_property(proposal, data, shapes):
    classes = set(data.transitive_objects(URIRef(proposal["class"]), RDFS.subClassOf))
    if any((rule, SH.path, RDFS.label) in shapes
           for cls in classes for node in shapes.subjects(SH.targetClass, cls)
           for rule in shapes.objects(node, SH.property)):
        return RDFS.label
    return SKOS.prefLabel


def literal_for(column, value):
    if column["kind"] == "item":
        return URIRef(value)
    if column["kind"] == "typed":
        reference_table_plan.typed_value(value, column["datatype"])
        datatype = URIRef(column["datatype"])
        if datatype in reference_table_plan.CALENDAR_TYPES:
            # Retype the validated lexical literal. An OWL-RL run can leave converters
            # installed that mark valid timezone-bearing XSD calendar strings ill-typed.
            return Literal(Literal(value), datatype=datatype, normalize=False)
        return Literal(value, datatype=datatype, normalize=False)
    return Literal(value, lang="en")


def approved_item_sources(proposal):
    evidence = proposal.get("evidence")
    items = evidence.get("items") if isinstance(evidence, dict) else None
    if not isinstance(items, dict) or set(items) != {row["key"] for row in proposal["items"]}:
        raise ValueError("Supply exactly one approved bibliography record per table row.")
    citations = {}
    for key, record in items.items():
        source = record.get("source") if isinstance(record, dict) else None
        if not isinstance(source, str) or not source.strip():
            raise ValueError(f"Item {key} needs an approved bibliography IRI.")
        citations[key] = URIRef(source)
    return citations


def build_table(proposal, label):
    citations = approved_item_sources(proposal)
    module = URIRef(f"{build_picklists.DS}modules/{proposal['module']}")
    cls = URIRef(proposal["class"])
    data = Graph()
    data.add((module, RDF.type, OWL.Ontology))
    data.add((module, DCTERMS.title, Literal(proposal["title"], lang="en")))
    data.add((module, DCTERMS.description, Literal(proposal["description"], lang="en")))
    shape = URIRef(f"{module}/shapes/Item")
    shapes = Graph()
    shapes.add((shape, RDF.type, SH.NodeShape))
    shapes.add((shape, SH["class"], cls))
    predicates = {
        label: {"kind": "text"},
        DCTERMS.source: {"kind": "item", "range": str(DCTERMS.BibliographicResource)},
    }
    for column in proposal["columns"]:
        predicates[URIRef(column["id"])] = column
    for offset, (predicate, column) in enumerate(predicates.items(), 1):
        # Named property shapes give stable Turtle bytes without a blank-node serializer.
        rule = URIRef(f"{module}/shapes/Column{offset}")
        shapes.add((shape, SH.property, rule))
        shapes.add((rule, SH.path, predicate))
        shapes.add((rule, SH.minCount, Literal(1)))
        shapes.add((rule, SH.maxCount, Literal(1)))
        if column["kind"] == "text":
            languages = URIRef(f"{rule}/languages")
            Collection(shapes, languages, [Literal("en")])
            shapes.add((rule, SH.languageIn, languages))
            shapes.add((rule, SH.datatype, RDF.langString))
        elif column["kind"] == "typed":
            shapes.add((rule, SH.datatype, URIRef(column["datatype"])))
        else:
            shapes.add((rule, SH.nodeKind, SH.IRI))
            if column["range"]:
                shapes.add((rule, SH["class"], URIRef(column["range"])))
    expected = []
    for item in proposal["items"]:
        key = item["key"]
        iri = URIRef(f"{module}/item/{key}")
        citation = citations[key]
        data.add((iri, RDF.type, cls))
        data.add((iri, label, Literal(item["name"], lang="en")))
        data.add((iri, DCTERMS.source, citation))
        shapes.add((shape, SH.targetNode, iri))
        for column, value in zip(proposal["columns"], item["values"], strict=True):
            predicate = URIRef(column["id"])
            term = literal_for(column, value)
            if predicate == DCTERMS.source and term != citation:
                raise ValueError(f"Item {key} names a source column that differs from its reviewed evidence.")
            data.add((iri, predicate, term))
        expected.append([str(iri), item["name"], *item["values"]])
    variables = [f"value{n}" for n, _ in enumerate(proposal["columns"], 1)]
    columns = ["item", "name", *variables]
    query = (
        f"SELECT {' '.join('?' + name for name in columns)} WHERE {{\n"
        f"  ?item a <{cls}> ; <{label}> ?name .\n"
        f'  FILTER(STRSTARTS(STR(?item), "{module}/item/"))\n'
        + "".join(f"  ?item <{column['id']}> ?{var} .\n"
                  for var, column in zip(variables, proposal["columns"], strict=True))
        + "}\n"
    )
    return data, shapes, query, columns, sorted(expected)


def verify_item_evidence(proposal, table, reference):
    """Check approved row citations even if the table has no definition column."""
    base = f"{build_picklists.DS}modules/{proposal['module']}/item/"
    for key, citation in approved_item_sources(proposal).items():
        item = URIRef(base + key)
        if set(table.objects(item, DCTERMS.source)) != {citation}:
            raise ValueError(f"Item {key} must cite exactly its approved bibliography record.")
        module_source.require_current_bibliography(reference, citation)


def selected_graphs(bundle, index, selection):
    verifier = build_picklists.package_index()
    content = verifier.read_operator_file(index)
    if sha256(content).hexdigest() != selection["packageIndexSha256"]:
        raise ValueError("The reviewed table identifies a different package index.")
    selected = verifier.verify_index_bytes(bundle, content, allow_preview=selection["preview"])
    if selected["commit"] != selection["commit"]:
        raise ValueError("The reviewed table identifies a different source commit.")
    data, shapes = Graph(), Graph()
    for record in selected["inputs"]:
        data += build_picklists.read_graph(bundle, record)
        package_shapes = selected["packageRecords"][record["module"]].get("shapes")
        if package_shapes is None:
            raise ValueError(f"The selected {record['module']} package needs its SHACL shapes.")
        shapes += build_picklists.read_graph(bundle, package_shapes)
    return data, shapes


def source_archive(bundle, index, document, plan_bytes, approval_bytes, decision):
    """Rehearse a table on the exact approved graph and shapes before archiving it."""
    from pyshacl import validate

    proposal = document["proposal"]
    if "evidence" not in proposal:
        raise ValueError("Rebuild and approve the reference-table proposal with sources for its items first.")
    baseline, existing_shapes = selected_graphs(bundle, index, document["selection"])
    label = label_property(proposal, baseline, existing_shapes)
    data, shapes, query, columns, expected = build_table(proposal, label)
    verify_item_evidence(proposal, data, baseline)
    conforms, _, summary = validate(baseline + data, shacl_graph=existing_shapes + shapes, advanced=True)
    if not conforms:
        raise ValueError(f"The reference table violates the selected shapes:\n{summary}")
    actual = sorted([str(value) for value in row] for row in data.query(query))
    if actual != expected:
        raise ValueError("The table question answers differ from the reviewed item names or values.")
    shape_text = "\n".join(sorted(shapes.serialize(format="nt").splitlines())) + "\n"
    return module_source.archive_source(
        document, data, shape_text, query, columns, actual,
        query_name="reference-table.rq", requires={**proposal["requires"], **proposal["evidence"]["requires"]},
        plan=plan_bytes, approval=approval_bytes, decision=decision,
    )
