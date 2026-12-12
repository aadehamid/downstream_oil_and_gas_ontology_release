"""Define the trading accounting business domain from the approved evidence."""

import argparse
from pathlib import Path
import runpy
import sys

from rdflib import Literal, URIRef
from rdflib.namespace import DCTERMS, RDF, SKOS


HERE = Path(__file__).resolve().parent
if __name__ == "__main__":
    sys.path.insert(0, str(HERE.parents[2]))

PREVIOUS = runpy.run_path(str(HERE.parent / "B212-grease-manufacturing/build_candidate.py"))
WRITER = PREVIOUS["WRITER"]
SOURCE_TOOLS = PREVIOUS["SOURCE_TOOLS"]
TERM = URIRef("https://w3id.org/ds-bp/ontology/business-domain/finance-enabled-supply-and-trading")
PRECEDING = Literal("Supply and trading work that Finance enables.", lang="en")
DEFINITION = Literal("A business domain for accounting and financial record control of commodity supply and trading activity.", lang="en")
FILINGS = (
    URIRef("https://www.sec.gov/Archives/edgar/data/34088/000003408826000045/xom-20251231.htm"),
    URIRef("https://www.sec.gov/Archives/edgar/data/1534701/000153470126000006/psx-20251231.htm"),
)


def apply_definition(graph):
    """Revise the existing definition and link its two filings and two role descriptions."""
    if graph.value(TERM, SKOS.definition, any=False) != PRECEDING:
        raise ValueError("The trading accounting domain has a different preceding definition.")
    for filing in FILINGS:
        if (filing, RDF.type, DCTERMS.BibliographicResource) not in graph:
            raise ValueError(f"The existing filing record is missing: {filing}.")
    graph.set((TERM, SKOS.definition, DEFINITION))
    records = SOURCE_TOOLS["READ_SOURCES"](HERE / "sources.csv")
    new_sources = {SOURCE_TOOLS["ADD_SOURCE"](graph, row) for row in records.values()}
    for source in (*FILINGS, *new_sources):
        graph.add((TERM, DCTERMS.source, source))
    return {str(TERM), *map(str, new_sources)}


def build():
    graph, rows, approved, terms, sources, facts, removals, table = PREVIOUS["build"]()
    approved.update(apply_definition(graph))
    return graph, rows, approved, terms, sources, facts, removals, table


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    WRITER["output_arguments"](parser)
    WRITER["write_outputs"](build(), parser.parse_args(), canonical_end=True)
