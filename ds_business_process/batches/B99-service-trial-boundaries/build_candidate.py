"""Bring the service trial wording into line with the recorded decision."""

import argparse
from pathlib import Path
import runpy

from rdflib import Graph, URIRef

HERE = Path(__file__).resolve().parent
PREVIOUS = HERE.parent / "B98-development-contributors" / "build_candidate.py"
SERVICE = URIRef("https://w3id.org/ds-bp/ontology/process/DSBP-P-000503")
TRACE = "relabeled Conduct Product and Service Development and recorded pilot evidence (DSBP-DEC-0222)"


def apply(graph):
    removed = Graph().parse(HERE / "remove.ttl")
    added = Graph().parse(HERE / "add.ttl")
    for subject, predicate, value in removed:
        if set(graph.objects(subject, predicate)) != {value}:
            raise ValueError(f"Unexpected preceding service development statement for {predicate}")
    if added & graph:
        raise ValueError("The service trial correction is already present.")
    for triple in removed:
        graph.remove(triple)
    for triple in added:
        graph.add(triple)


def build():
    graph, rows, approved, terms, sources, facts, removals, table = runpy.run_path(str(PREVIOUS))["build"]()
    traces = [row for row in rows if row["new_iri"] == str(SERVICE)]
    if len(traces) != 1 or traces[0]["status"] != "modified" or traces[0]["note"].count(TRACE) != 1:
        raise ValueError("Unexpected preceding service development trace.")
    apply(graph)
    traces[0]["note"] = traces[0]["note"].replace(
        TRACE,
        "relabeled from prior label Conduct Product Development to Conduct Product and Service Development "
        "and recorded service prototype and pilot evidence (DSBP-DEC-0222)",
    )
    return graph, rows, approved, terms, sources, facts, removals, table


if __name__ == "__main__":
    b97 = runpy.run_path(str(PREVIOUS.parent.parent / "B97-service-development-pilots" / "build_candidate.py"))
    writer = b97["load_batch"]("B87-nomination-information-flow")._previous_batch()
    parser = argparse.ArgumentParser(description=__doc__)
    writer.output_arguments(parser)
    writer.write_outputs(build(), parser.parse_args(), canonical_end=True)
