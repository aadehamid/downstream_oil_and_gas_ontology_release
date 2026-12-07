"""Bind vocabulary definitions to public evidence and prepare reviewed source files."""

from collections import defaultdict
import csv
from hashlib import sha256
import io
import json
from pathlib import Path
from zipfile import ZipFile, ZipInfo

from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import DCTERMS, OWL, RDF, SKOS, XSD

from ds_business_process.intake import approval, build_picklists
from ds_business_process.validation.dsbp_checks import DSBP, require_public_bibliography


def evidence_for(source, selection, proposal, raw):
    """Resolve proof for the scheme and exactly the terms in this proposal."""
    author = json.loads(raw, object_pairs_hook=approval.unique_fields)
    if (not isinstance(author, dict) or set(author) != {"format", "definitions"}
            or type(author["format"]) is not int or author["format"] != 1
            or not isinstance(author["definitions"], dict)):
        raise ValueError("Use a format 1 vocabulary evidence record with a definitions object.")
    definitions = author["definitions"]
    targets = {"@scheme", *(term["key"] for term in proposal["terms"])}
    if definitions.keys() != targets:
        raise ValueError("Supply one evidence record for @scheme and every proposed term key.")
    for record in definitions.values():
        if (not isinstance(record, dict) or set(record) != {"source", "locator"}
                or any(not isinstance(value, str) or not value.strip() or value != value.strip()
                       for value in record.values())):
            raise ValueError("Every vocabulary definition needs a public source IRI and a source locator.")

    citations = {URIRef(record["source"]) for record in definitions.values()}
    owners = defaultdict(list)
    for package in selection["inputs"]:
        graph = build_picklists.read_graph(source, package)
        for citation in citations:
            if (citation, RDF.type, DCTERMS.BibliographicResource) in graph:
                owners[citation].append((package["module"], graph))
    bibliography = {}
    for citation in sorted(citations):
        if len(owners[citation]) != 1:
            raise ValueError(f"Choose one selected bibliography owner for {citation}.")
        (owner, graph), = owners[citation]
        require_public_bibliography(graph, citation)
        if (citation, OWL.deprecated, None) in graph:
            raise ValueError(f"Choose a current bibliography record for {citation}.")
        bibliography[str(citation)] = owner
    return {
        "sha256": sha256(raw).hexdigest(),
        "definitions": {key: {**record, "sourceOwner": bibliography[record["source"]]}
                        for key, record in definitions.items()},
        "requires": {owner: selection["versions"][owner] for owner in sorted(set(bibliography.values()))},
    }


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
    records = {
        "format": 1,
        "scope": "rehearsal" if document["selection"]["preview"] else "reference",
        "decision": decision,
        "selection": document["selection"],
        "requires": proposal["evidence"]["requires"],
    }
    def as_json(value):
        return json.dumps(value, sort_keys=True, indent=2, ensure_ascii=False) + "\n"

    answers = io.StringIO()
    writer = csv.writer(answers, lineterminator="\n")
    writer.writerow(["term", "name", "broader", "definition"])
    writer.writerows(actual)
    key = proposal["module"]
    # Sorted N-Triples is valid Turtle and has stable bytes for this graph, which has no blank nodes.
    triples = sorted(graph.serialize(format="nt").splitlines())
    files = {
        f"{key}.ttl": "\n".join(triples) + "\n",
        f"{key}-shapes.ttl": shapes,
        "vocabulary.rq": query,
        "expected.csv": answers.getvalue(),
        "source-selection.json": as_json(records),
        "proposal.json": plan_bytes,
        "approval.json": approval_bytes,
    }
    archive_bytes = io.BytesIO()
    with ZipFile(archive_bytes, "w") as archive:
        for name, content in sorted(files.items()):
            archive.writestr(ZipInfo(name), content)
    return archive_bytes.getvalue()
