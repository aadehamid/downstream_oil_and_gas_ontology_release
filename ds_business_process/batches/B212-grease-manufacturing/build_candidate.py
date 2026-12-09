"""Add verified grease manufacturing scope to the finished-lubricant process."""

import argparse
from pathlib import Path
import runpy
import sys

from rdflib import Literal
from rdflib.namespace import DCTERMS, SKOS


HERE = Path(__file__).resolve().parent
if __name__ == "__main__":
    sys.path.insert(0, str(HERE.parents[2]))

PREVIOUS = runpy.run_path(str(HERE.parent / "B208-mandatory-oil-stockholding/build_candidate.py"))
WRITER = PREVIOUS["WRITER"]
SOURCE_TOOLS = PREVIOUS["SOURCE_TOOLS"]
TERM = PREVIOUS["PROCESS"]["DSBP-P-000896"]
START = "Use purchased or internally produced base oils. "
GREASE_SCOPE = (
    "Include liquid lubricant blending and grease manufacture. "
    "For the applicable grease formulation, include forming a thickener and finishing the grease to its specified consistency. "
)


def apply_scope(graph):
    """Insert the approved text into the existing English scope note."""
    existing = graph.value(TERM, SKOS.scopeNote, any=False)
    if existing is None or existing.language != "en" or not existing.startswith(START):
        raise ValueError("The finished-lubricant scope no longer starts with the approved text.")
    scope = START + GREASE_SCOPE + existing[len(START):]
    graph.set((TERM, SKOS.scopeNote, Literal(scope, lang="en")))
    graph.add((TERM, SKOS.changeNote, Literal("B212 records grease manufacture under DSBP-DEC-0352.", lang="en")))
    records = SOURCE_TOOLS["READ_SOURCES"](HERE / "sources.csv")
    sources = {SOURCE_TOOLS["ADD_SOURCE"](graph, row) for row in records.values()}
    for source in sources:
        graph.add((TERM, DCTERMS.source, source))
    return set(map(str, sources))


def build():
    graph, rows, approved, terms, sources, facts, removals, table = PREVIOUS["build"]()
    approved.update(apply_scope(graph))
    return graph, rows, approved, terms, sources, facts, removals, table


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    WRITER["output_arguments"](parser)
    WRITER["write_outputs"](build(), parser.parse_args(), canonical_end=True)
