"""Consolidate the supplier, site and covered contractor safety scope notes."""

import argparse
from pathlib import Path
import runpy

from rdflib import Graph, URIRef
from rdflib.namespace import SKOS

HERE = Path(__file__).resolve().parent
PREVIOUS = HERE.parent / "B103-market-sensing-evidence" / "build_candidate.py"
SITE = URIRef("https://w3id.org/ds-bp/ontology/process/DSBP-P-000396")
DECISION = "DSBP-DEC-0228"


def apply(graph):
    removed = Graph().parse(HERE / "remove.ttl")
    added = Graph().parse(HERE / "add.ttl")
    for subject in set(removed.subjects()):
        if set(graph.objects(subject, SKOS.scopeNote)) != set(removed.objects(subject, SKOS.scopeNote)):
            raise ValueError(f"Unexpected preceding safety scopes on {subject}.")
    if added & graph:
        raise ValueError("Unexpected preceding safety scopes or change notes.")
    for triple in removed:
        graph.remove(triple)
    for triple in added:
        graph.add(triple)


def build():
    graph, rows, approved, terms, sources, facts, removals, table = runpy.run_path(str(PREVIOUS))["build"]()
    traces = [row for row in rows if row["new_iri"] == str(SITE)]
    if (len(traces) != 1 or "DSBP-DEC-0224" not in traces[0]["note"]
            or DECISION in traces[0]["note"] or traces[0]["status"] != "modified"):
        raise ValueError("Expected the reviewed predecessor site safety trace.")
    apply(graph)
    traces[0]["note"] += f"; consolidated the site safety scope and contractor interfaces ({DECISION})"
    return graph, rows, approved, terms, sources, facts, removals, table


if __name__ == "__main__":
    writer = runpy.run_path(str(PREVIOUS))["tools"]()._previous_batch()
    parser = argparse.ArgumentParser(description=__doc__)
    writer.output_arguments(parser)
    writer.write_outputs(build(), parser.parse_args(), canonical_end=True)
