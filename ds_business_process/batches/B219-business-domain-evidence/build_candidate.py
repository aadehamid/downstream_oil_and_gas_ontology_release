"""Apply the reviewed business-domain evidence to Core."""

import argparse
from pathlib import Path
import runpy
import sys

from rdflib import Literal, URIRef
from rdflib.namespace import DCTERMS, SKOS


HERE = Path(__file__).resolve().parent
if __name__ == "__main__":
    sys.path.insert(0, str(HERE.parents[2]))

PREVIOUS = runpy.run_path(str(HERE.parent / "B218-trading-accounting-domain/build_candidate.py"))
WRITER = PREVIOUS["WRITER"]
SOURCE_TOOLS = PREVIOUS["SOURCE_TOOLS"]
REFINING = URIRef("https://w3id.org/ds-bp/ontology/business-domain/refining")
REFINING_PRECEDING = Literal("The refining domain.", lang="en")
REFINING_DEFINITION = Literal(
    "A business domain for operating and managing petroleum refineries that convert crude oil and other feedstocks "
    "into refinery products.", lang="en",
)


def apply_definitions(graph):
    """Link Refining to the published industry classifications."""
    if graph.value(REFINING, SKOS.definition, any=False) != REFINING_PRECEDING:
        raise ValueError(f"Unexpected preceding definition for {REFINING}.")
    graph.set((REFINING, SKOS.definition, REFINING_DEFINITION))
    records = SOURCE_TOOLS["READ_SOURCES"](HERE / "sources.csv")
    sources = {SOURCE_TOOLS["ADD_SOURCE"](graph, row) for row in records.values()}
    for source in sources:
        graph.add((REFINING, DCTERMS.source, source))
    return {str(REFINING), *map(str, sources)}


def build():
    graph, rows, approved, terms, sources, facts, removals, table = PREVIOUS["build"]()
    approved.update(apply_definitions(graph))
    return graph, rows, approved, terms, sources, facts, removals, table


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    WRITER["output_arguments"](parser)
    WRITER["write_outputs"](build(), parser.parse_args(), canonical_end=True)
