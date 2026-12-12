"""Clarify the genus and role of canonical fact terms."""

import argparse
import csv
from pathlib import Path
import runpy
import sys

from rdflib import Literal, Namespace
from rdflib.namespace import OWL, RDF, SKOS

HERE = Path(__file__).resolve().parent
if __name__ == "__main__":
    sys.path.insert(0, str(HERE.parents[2]))

PREVIOUS = runpy.run_path(str(HERE.parent / "B260-forecourt-market-sensing/build_candidate.py"))
WRITER = PREVIOUS["WRITER"]
TERMS = Namespace("https://w3id.org/ds-bp/ontology/")
CHANGE = Literal("B261 clarifies the definition under DSBP-DEC-0400.", lang="en")


def definitions():
    with (HERE / "definitions.csv").open(newline="", encoding="utf-8") as stream:
        return list(csv.DictReader(stream))


def build():
    graph, rows, approved, terms, sources, facts, removals, table = PREVIOUS["build"]()
    for row in definitions():
        term = TERMS[row["term"]]
        old = Literal(row["old_definition"], lang="en")
        if (term, RDF.type, OWL[row["kind"]]) not in graph or set(graph.objects(term, SKOS.definition)) != {old}:
            raise ValueError(f"Expected the previous declaration and definition of {term}.")
        graph.set((term, SKOS.definition, Literal(row["new_definition"], lang="en")))
        graph.add((term, SKOS.changeNote, CHANGE))
        approved.add(str(term))
    return graph, rows, approved, terms, sources, facts, removals, table


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    WRITER["output_arguments"](parser)
    WRITER["write_outputs"](build(), parser.parse_args(), canonical_end=True)
