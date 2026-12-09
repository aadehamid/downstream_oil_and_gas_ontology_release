"""Define the Finance business domain using reviewed financial-resource evidence."""

import argparse
from pathlib import Path
import runpy
import sys

from rdflib import Literal, URIRef
from rdflib.namespace import DCTERMS, SKOS


HERE = Path(__file__).resolve().parent
if __name__ == "__main__":
    sys.path.insert(0, str(HERE.parents[2]))

PREVIOUS = runpy.run_path(str(HERE.parent / "B219-business-domain-evidence/build_candidate.py"))
WRITER = PREVIOUS["WRITER"]
SOURCE_TOOLS = PREVIOUS["SOURCE_TOOLS"]
FINANCE = URIRef("https://w3id.org/ds-bp/ontology/business-domain/finance")
PRECEDING = Literal("The finance domain.", lang="en")
DEFINITION = Literal(
    "A business domain for managing financial resources and records through activities such as billing, receivables, "
    "accounting, financial planning, treasury, taxation, reporting and financial controls.", lang="en",
)


def apply_definition(graph):
    """Add the approved scope and its APQC descriptive source."""
    if graph.value(FINANCE, SKOS.definition, any=False) != PRECEDING:
        raise ValueError("The Finance domain has a different preceding definition.")
    graph.set((FINANCE, SKOS.definition, DEFINITION))
    records = SOURCE_TOOLS["READ_SOURCES"](HERE / "sources.csv")
    record, = records.values()
    source = SOURCE_TOOLS["ADD_SOURCE"](graph, record)
    graph.add((FINANCE, DCTERMS.source, source))
    return {str(FINANCE), str(source)}


def build():
    graph, rows, approved, terms, sources, facts, removals, table = PREVIOUS["build"]()
    approved.update(apply_definition(graph))
    return graph, rows, approved, terms, sources, facts, removals, table


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    WRITER["output_arguments"](parser)
    WRITER["write_outputs"](build(), parser.parse_args(), canonical_end=True)
