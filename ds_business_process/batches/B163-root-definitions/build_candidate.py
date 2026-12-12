"""Apply the two approved scheme-root definitions without moving any concepts."""

import argparse
import csv
from pathlib import Path
import runpy

from rdflib import Literal
from rdflib.namespace import SKOS

HERE = Path(__file__).resolve().parent
PREVIOUS = runpy.run_path(str(HERE.parent / "B162-procurement-transactions/build_candidate.py"))
TERMS = PREVIOUS["TERMS"]
ROOTS = ("DSBP-P-000676", "DSBP-P-000677")
FIELDS = ("definition", "scopeNote")
NOTE = Literal("B163 revises the scheme-root wording under DSBP-DEC-0293.", lang="en")


def apply(graph, approved):
    with (HERE / "scope-transitions.csv").open(newline="", encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream, strict=True))
    if len(rows) != 4 or {(row["notation"], row["field"]) for row in rows} != {
        (notation, field) for notation in ROOTS for field in FIELDS
    }:
        raise ValueError("Expected one reviewed definition and scope transition for each root.")
    transitions = []
    for row in rows:
        notation = row["notation"]
        root = TERMS[notation]
        predicate = SKOS[row["field"]]
        before = Literal(row["before"], lang="en")
        after = Literal(row["after"], lang="en")
        if (notation not in approved or not any(graph.objects(root, SKOS.topConceptOf))
                or set(graph.objects(root, predicate)) != {before} or not str(after).strip() or before == after):
            raise ValueError(f"The reviewed prior root text has changed: {notation}, {predicate}.")
        transitions.append((root, predicate, after))
    for root, predicate, after in transitions:
        graph.set((root, predicate, after))
        graph.add((root, SKOS.changeNote, NOTE))
    return approved


def build():
    graph, rows, approved, terms, sources, facts, removals, table = PREVIOUS["build"]()
    return graph, rows, apply(graph, approved), terms, sources, facts, removals, table


if __name__ == "__main__":
    prior = PREVIOUS["PREVIOUS"]["PREVIOUS"]
    writer = runpy.run_path(str(prior["SHARED"]["PREVIOUS"]))
    output = runpy.run_path(str(writer["MARKET"]))["tools"]()._previous_batch()
    parser = argparse.ArgumentParser(description=__doc__)
    output.output_arguments(parser)
    output.write_outputs(build(), parser.parse_args(), canonical_end=True)
