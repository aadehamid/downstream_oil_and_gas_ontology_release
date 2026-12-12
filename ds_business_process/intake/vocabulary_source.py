"""Bind vocabulary definitions to public evidence and prepare reviewed source files."""

from pathlib import Path

from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import DCTERMS, OWL, RDF, SKOS, XSD

from ds_business_process.intake import module_source
from ds_business_process.validation.dsbp_checks import DSBP


def evidence_for(source, selection, proposal, raw):
    """Resolve proof for the scheme and exactly the terms in this proposal."""
    targets = {"@scheme", *(term["key"] for term in proposal["terms"])}
    return module_source.bind_evidence(source, selection, raw, field="definitions", targets=targets)


def model(proposal):
    """Build the vocabulary from its checked definitions, links and source records."""
    module = URIRef(f"{DSBP}modules/{proposal['module']}")
    terms = Namespace(f"{module}/term/")
    scheme = URIRef(f"{module}/scheme")
    evidence = proposal["evidence"]["definitions"]
    graph = Graph()
    graph.add((module, RDF.type, OWL.Ontology))
    graph.add((module, DCTERMS.title, Literal(proposal["title"], lang="en")))
    graph.add((module, DCTERMS.description, Literal(proposal["description"], lang="en")))
    graph.add((scheme, RDF.type, SKOS.ConceptScheme))
    graph.add((scheme, SKOS.prefLabel, Literal(proposal["title"], lang="en")))
    graph.add((scheme, SKOS.definition, Literal(proposal["description"], lang="en")))
    graph.add((scheme, DCTERMS.source, URIRef(evidence["@scheme"]["source"])))
    for term in proposal["terms"]:
        key = term["key"]
        iri = terms[key]
        graph.add((iri, RDF.type, SKOS.Concept))
        graph.add((iri, SKOS.inScheme, scheme))
        graph.add((iri, SKOS.prefLabel, Literal(term["name"], lang="en")))
        graph.add((iri, SKOS.definition, Literal(term["definition"], lang="en")))
        graph.add((iri, SKOS.notation, Literal(key, datatype=XSD.string)))
        graph.add((iri, DCTERMS.source, URIRef(evidence[key]["source"])))
        for alias in term["aliases"]:
            graph.add((iri, SKOS.altLabel, Literal(alias, lang="en")))
        if term["broader"]:
            parent = terms[term["broader"]]
            graph.add((iri, SKOS.broader, parent))
            graph.add((parent, SKOS.narrower, iri))
        else:
            graph.add((iri, SKOS.topConceptOf, scheme))
            graph.add((scheme, SKOS.hasTopConcept, iri))
    return module, scheme, graph


def expected_rows(proposal, module):
    return sorted([f"{module}/term/{row['key']}", row["name"],
                   f"{module}/term/{row['broader']}" if row["broader"] else "", row["definition"]]
                  for row in proposal["terms"])


def source_archive(document, plan_bytes, approval_bytes, decision):
    """Rehearse the vocabulary shape and question before returning a source snapshot."""
    proposal = document["proposal"]
    if "evidence" not in proposal:
        raise ValueError("Rebuild and approve the vocabulary proposal with its definition evidence first.")
    module, scheme, graph = model(proposal)
    template = Path(__file__).with_name("vocabulary_source-shapes.ttl.in")
    shapes = template.read_text(encoding="utf-8").replace("{module}", str(module)).replace("{scheme}", str(scheme))
    # Use the same advanced SHACL configuration as the combined package check.
    from pyshacl import validate

    conforms, _, summary = validate(graph, shacl_graph=Graph().parse(data=shapes, format="turtle"), advanced=True)
    if not conforms:
        raise ValueError(f"Vocabulary shapes failed:\n{summary}")
    query = (
        f"PREFIX skos: <{SKOS}>\n"
        "SELECT ?term ?name ?broader ?definition WHERE {\n"
        f"  ?term skos:inScheme <{scheme}> ; skos:prefLabel ?name ; skos:definition ?definition .\n"
        "  OPTIONAL { ?term skos:broader ?broader }\n"
        "}\n"
    )
    expected = expected_rows(proposal, module)
    actual = sorted([str(value) if value is not None else "" for value in row] for row in graph.query(query))
    if actual != expected:
        raise ValueError("The vocabulary question answers differ from the reviewed definitions and hierarchy.")
    return module_source.archive_source(
        document, graph, shapes, query, ["term", "name", "broader", "definition"], actual,
        query_name="vocabulary.rq", requires=proposal["evidence"]["requires"],
        plan=plan_bytes, approval=approval_bytes, decision=decision,
    )
