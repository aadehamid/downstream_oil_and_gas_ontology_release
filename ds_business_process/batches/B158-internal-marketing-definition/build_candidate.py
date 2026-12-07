"""Apply the sourced definition of internal marketing communications strategy."""

import argparse
import csv
from pathlib import Path
import runpy

from rdflib import Literal, URIRef
from rdflib.namespace import DCTERMS, RDF, SKOS, XSD

HERE = Path(__file__).resolve().parent
PRECEDING = runpy.run_path(str(HERE.parent / "B157-risk-reciprocal-scopes/build_candidate.py"))
SHARED = PRECEDING["SHARED"]
NOTATION = "DSBP-P-000484"
PROCESS = SHARED["PROCESS"][NOTATION]
PARENT = SHARED["PROCESS"]["DSBP-P-000478"]
APQC_DECISION = SHARED["DS"].apqcMappingDecision
ADOPTED = SHARED["DS"]["apqc-mapping-decision/adopted"]
REVIEW_LINK = SHARED["DS"]["apqc-mapping-decision/review-link"]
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


def build():
    graph, rows, approved, terms, sources, facts, removals, table = PRECEDING["build"]()
    [row] = [row for row in rows if row["new_iri"] == str(PROCESS)]
    if (
        row["status"] != "retained"
        or set(graph.objects(PROCESS, SKOS.definition)) != {EARLIER}
        or set(graph.objects(PROCESS, SKOS.broader)) != {PARENT}
        or set(graph.objects(PROCESS, APQC_DECISION)) != {ADOPTED}
        or set(graph.objects(PROCESS, DCTERMS.source))
    ):
        raise ValueError("The preceding internal marketing definition, placement or evidence differs.")
    with (HERE / "sources.csv").open(newline="", encoding="utf-8") as stream:
        citations = {URIRef(row["url"]): row for row in csv.DictReader(stream, strict=True)}
    if len(citations) != 3 or citations.keys() & graph.all_nodes():
        raise ValueError("Expected three new bibliography records for the definition.")

    graph.set((PROCESS, SKOS.definition, DEFINITION))
    graph.set((PROCESS, APQC_DECISION, REVIEW_LINK))
    graph.add((PROCESS, SKOS.changeNote, Literal(f"{DECISION} sources the definition and retains the APQC comparison.",
                                               lang="en")))
    row["status"] = "modified"
    row["note"] += f". {DECISION} rewrites the definition and keeps the APQC element as a comparison."
    for iri, source in citations.items():
        graph.add((iri, RDF.type, DCTERMS.BibliographicResource))
        graph.add((iri, DCTERMS.title, Literal(source["title"], lang="en")))
        graph.add((iri, DCTERMS.publisher, Literal(source["publisher"], lang="en")))
        graph.add((iri, DCTERMS.hasVersion, Literal(source["version"], lang="en")))
        graph.add((iri, DCTERMS.issued, Literal(source["issued"], datatype=XSD.date)))
        graph.add((iri, SHARED["DS"].accessDate, Literal(source["access_date"], datatype=XSD.date)))
        graph.add((PROCESS, DCTERMS.source, iri))
    approved = approved | {NOTATION} | {str(iri) for iri in citations}
    return graph, rows, approved, terms, sources, facts, removals, table


if __name__ == "__main__":
    previous = runpy.run_path(str(SHARED["PREVIOUS"]))
    writer = runpy.run_path(str(previous["MARKET"]))["tools"]()._previous_batch()
    parser = argparse.ArgumentParser(description=__doc__)
    writer.output_arguments(parser)
    writer.write_outputs(build(), parser.parse_args(), canonical_end=True)
