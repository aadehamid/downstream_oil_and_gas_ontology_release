"""Add verified aviation fuel examples to the existing production processes."""

import argparse
from pathlib import Path
import runpy
import sys

from rdflib import Literal, Namespace
from rdflib.namespace import DCTERMS, SKOS


HERE = Path(__file__).resolve().parent
if __name__ == "__main__":
    sys.path.insert(0, str(HERE.parents[2]))

PREVIOUS = runpy.run_path(str(HERE.parent / "B220-finance-domain-evidence/build_candidate.py"))
WRITER = PREVIOUS["WRITER"]
SOURCE_TOOLS = PREVIOUS["SOURCE_TOOLS"]
PROCESS = Namespace("https://w3id.org/ds-bp/ontology/process/")
EXAMPLES = {
    "DSBP-P-000733": (
        "An existing refinery process unit co-processes renewable feedstock with petroleum feedstock to produce "
        "an aviation fuel component.",
        ("repsol-refining-transformation-2021",),
    ),
    "DSBP-P-000863": (
        "A dedicated renewable fuel unit produces a renewable aviation fuel component.",
        ("repsol-cartagena-2024-report", "neste-singapore-rampup-2023"),
    ),
}


def apply_examples(graph):
    """Attach the two approved activity examples and their direct operator evidence."""
    records = SOURCE_TOOLS["READ_SOURCES"](HERE / "sources.csv")
    sources = {key: SOURCE_TOOLS["ADD_SOURCE"](graph, row) for key, row in records.items()}
    for identifier, (example, keys) in EXAMPLES.items():
        process = PROCESS[identifier]
        if graph.value(process, SKOS.definition, any=False) is None:
            raise ValueError(f"The process {identifier} needs an existing definition.")
        graph.add((process, SKOS.example, Literal(example, lang="en")))
        for key in keys:
            graph.add((process, DCTERMS.source, sources[key]))
    return {str(PROCESS[identifier]) for identifier in EXAMPLES} | set(map(str, sources.values()))


def build():
    graph, rows, approved, terms, sources, facts, removals, table = PREVIOUS["build"]()
    approved.update(apply_examples(graph))
    return graph, rows, approved, terms, sources, facts, removals, table


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    WRITER["output_arguments"](parser)
    WRITER["write_outputs"](build(), parser.parse_args(), canonical_end=True)
