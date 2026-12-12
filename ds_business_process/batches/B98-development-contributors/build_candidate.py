"""Apply the approved development scope and contributor clarifications."""

import argparse
from pathlib import Path
import runpy

from rdflib import Graph, URIRef
from rdflib.namespace import SKOS

HERE = Path(__file__).resolve().parent
PREVIOUS = HERE.parent / "B97-service-development-pilots" / "build_candidate.py"
DECISION = "DSBP-DEC-0223"


def apply(graph):
    removed = Graph().parse(HERE / "remove.ttl")
    added = Graph().parse(HERE / "add.ttl")
    for subject, predicate, value in removed:
        if set(graph.objects(subject, predicate)) != {value}:
            raise ValueError(f"Unexpected preceding scope on {subject}")
    for subject in added.subjects(SKOS.note):
        if (subject, None, None) not in graph or (subject, SKOS.note, None) in graph:
            raise ValueError(f"Unexpected preceding contributor note on {subject}")
    for triple in removed:
        graph.remove(triple)
    for triple in added:
        graph.add(triple)
    return set(removed.subjects()), set(added.subjects(SKOS.note))


def build():
    graph, rows, approved, terms, sources, facts, removals, table = runpy.run_path(str(PREVIOUS))["build"]()
    clarifications, contributors = apply(graph)
    for row in rows:
        current = URIRef(row["new_iri"])
        if current in clarifications:
            if row["status"] == "retained":
                row["status"] = "modified"
            row["note"] += f"; corrected the scope wording ({DECISION})"
        if current in contributors:
            row["note"] += f"; named participating functions ({DECISION})"
    return graph, rows, approved, terms, sources, facts, removals, table


if __name__ == "__main__":
    previous = runpy.run_path(str(PREVIOUS))
    writer = previous["load_batch"]("B87-nomination-information-flow")._previous_batch()
    parser = argparse.ArgumentParser(description=__doc__)
    writer.output_arguments(parser)
    writer.write_outputs(build(), parser.parse_args(), canonical_end=True)
