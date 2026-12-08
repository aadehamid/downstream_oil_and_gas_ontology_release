"""Apply the approved refinery scheduling definition, scope and citations."""

import argparse
from pathlib import Path
import runpy

from rdflib import Literal, URIRef
from rdflib.namespace import DCTERMS, RDF, SKOS

HERE = Path(__file__).resolve().parent
PREVIOUS = runpy.run_path(str(HERE.parent / "B168-human-resources-definition/build_candidate.py"))
SOURCE_READER = runpy.run_path(str(HERE.parent / "B48-refining-depth/build_candidate.py"))["read_sources"]
ADD_SOURCE = runpy.run_path(str(HERE.parent / "B46-transport-lanes/build_candidate.py"))["add_source"]
IDENTIFIER = "DSBP-P-000213"
TERM = PREVIOUS["PREVIOUS"]["PROCESS"][IDENTIFIER]
JOLY = URIRef("https://www.scielo.br/j/bjce/a/GMRKZJGQ5HPqWRPfwKxnWTq/")
BEFORE = Literal(
    "Refinery scheduling covering daily execution planning, production scheduling, and energy & utility management.",
    lang="en",
)
AFTER = Literal(
    "Translate refinery production targets and operating constraints into feasible site schedules. Sequence production "
    "activities and reconcile scheduled production requirements with available resources, including utilities, "
    "within operating limits.",
    lang="en",
)
SCOPE = Literal(
    "Compare feasible schedule options within site constraints. Production Scheduling develops the dated sequence. "
    "Regional supply and commercial portfolio targets remain with the regional and commercial planning processes. "
    "Energy & Utility Management supplies relevant constraints and analysis. Operating permits, changes to "
    "operating limits and physical control follow assigned operations and engineering authority.",
    lang="en",
)
NOTE = Literal("B169 revises the refinery scheduling definition under DSBP-DEC-0299.", lang="en")


def build():
    graph, rows, approved, terms, sources, facts, removals, table = PREVIOUS["build"]()
    if (
        IDENTIFIER not in approved or set(graph.objects(TERM, SKOS.definition)) != {BEFORE}
        or any(graph.objects(TERM, DCTERMS.source))
        or (JOLY, RDF.type, DCTERMS.BibliographicResource) not in graph
    ):
        raise ValueError("The prior refinery scheduling definition or citations have changed.")

    records = SOURCE_READER(HERE / "sources.csv")
    urls = {row["url"] for row in records.values()}
    if len(urls) != 3 or urls & approved or graph.all_nodes() & {URIRef(url) for url in urls}:
        raise ValueError("Expected three new refinery scheduling sources.")
    for record in records.values():
        graph.add((TERM, DCTERMS.source, ADD_SOURCE(graph, record)))
    graph.add((TERM, DCTERMS.source, JOLY))
    graph.set((TERM, SKOS.definition, AFTER))
    graph.add((TERM, SKOS.scopeNote, SCOPE))
    graph.add((TERM, SKOS.changeNote, NOTE))
    return graph, rows, approved | urls, terms, sources, facts, removals, table


if __name__ == "__main__":
    writer = runpy.run_path(str(HERE.parent / "B42-logistics-operations/build_candidate.py"))
    parser = argparse.ArgumentParser(description=__doc__)
    writer["output_arguments"](parser)
    writer["write_outputs"](build(), parser.parse_args(), canonical_end=True)
