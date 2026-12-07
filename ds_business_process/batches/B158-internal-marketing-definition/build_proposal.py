"""Build the proposed definition in memory for evidence review."""

import csv
from datetime import date
from pathlib import Path

from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import DCTERMS, RDF, SKOS, XSD

HERE = Path(__file__).resolve().parent
DS = Namespace("https://w3id.org/ds-bp/ontology/")
NOTATION = "DSBP-P-000484"
PROCESS = DS[f"process/{NOTATION}"]
PARENT = DS["process/DSBP-P-000478"]
APQC_ELEMENT = DS["source/apqc-pcf-7.2.2/element/16852"]
APQC_DECISION = DS.apqcMappingDecision
ADOPTED = DS["apqc-mapping-decision/adopted"]
REVIEW_LINK = DS["apqc-mapping-decision/review-link"]
EARLIER = Literal(
    "Developing a program to promote the objectives, values, products and services of the company to its employees "
    "by treating them as potential customers, in order to extend company client base, increase employee engagement "
    "or to foster brand advocacy.", lang="en",
)
DEFINITION = Literal(
    "Set the objectives, employee audiences, key messages and channel priorities for communications about the "
    "organization’s brands, products and services.", lang="en",
)
DECISION = "DSBP-DEC-0278"


CHANGE_NOTE = Literal(f"{DECISION} sources the definition and retains the APQC comparison.", lang="en")


def read_sources():
    with (HERE / "sources.csv").open(newline="", encoding="utf-8") as stream:
        return list(csv.DictReader(stream, strict=True))


def check_held(graph, rows, citations):
    statuses = [row["status"] for row in rows if row["new_iri"] == str(PROCESS)]
    if (
        statuses != ["retained"]
        or set(graph.objects(PROCESS, SKOS.definition)) != {EARLIER}
        or set(graph.objects(PROCESS, SKOS.broader)) != {PARENT}
        or set(graph.objects(PROCESS, APQC_DECISION)) != {ADOPTED}
        or set(graph.objects(PROCESS, DCTERMS.references)) != {APQC_ELEMENT}
        or any(graph.objects(PROCESS, DCTERMS.source))
        or any(DECISION in str(note) for note in graph.objects(PROCESS, SKOS.changeNote))
        or set(citations).intersection(graph.all_nodes())
    ):
        raise ValueError("The held definition, placement, APQC mapping or evidence differs.")


def dated_literal(value, field):
    try:
        if date.fromisoformat(value).isoformat() == value:
            return Literal(value, datatype=XSD.date)
    except (TypeError, ValueError):
        pass
    raise ValueError(f"Expected an ISO calendar date in {field}.")


def build(baseline, rows, source_rows=None):
    """Apply the proposal to a copy of the selected working graph."""
    source_rows = read_sources() if source_rows is None else source_rows
    citations = {URIRef(row["url"]): row for row in source_rows}
    if len(source_rows) != 3 or len(citations) != 3:
        raise ValueError("Expected three distinct bibliography records for the definition.")
    check_held(baseline, rows, citations)
    graph = Graph() + baseline
    graph.set((PROCESS, SKOS.definition, DEFINITION))
    graph.set((PROCESS, APQC_DECISION, REVIEW_LINK))
    graph.add((PROCESS, SKOS.changeNote, CHANGE_NOTE))
    for iri, source in citations.items():
        graph.add((iri, RDF.type, DCTERMS.BibliographicResource))
        graph.add((iri, DCTERMS.title, Literal(source["title"], lang="en")))
        graph.add((iri, DCTERMS.publisher, Literal(source["publisher"], lang="en")))
        graph.add((iri, DCTERMS.hasVersion, Literal(source["version"], lang="en")))
        graph.add((iri, DCTERMS.issued, dated_literal(source["issued"], "issued")))
        graph.add((iri, DS.accessDate, dated_literal(source["access_date"], "access date")))
        graph.add((PROCESS, DCTERMS.source, iri))
    return graph
