"""Apply reviewed site, Procurement and covered-contractor safety boundaries."""

import argparse
from pathlib import Path
import runpy

from rdflib import Graph, URIRef

HERE = Path(__file__).resolve().parent
PREVIOUS = HERE.parent / "B106-market-sensing-boundaries/build_candidate.py"
MARKET_SENSING = HERE.parent / "B103-market-sensing-evidence/build_candidate.py"
SITE = URIRef("https://w3id.org/ds-bp/ontology/process/DSBP-P-000396")
DECISION = "DSBP-DEC-0231"


def apply(graph):
    removed = Graph().parse(HERE / "remove.ttl")
    added = Graph().parse(HERE / "add.ttl")
    for subject, predicate in removed.subject_predicates():
        if set(graph.objects(subject, predicate)) != set(removed.objects(subject, predicate)):
            raise ValueError(f"Unexpected preceding contractor safety scope on {subject}.")
    for triple in removed:
        graph.remove(triple)
    for triple in added:
        graph.add(triple)


def build():
    graph, rows, approved, terms, sources, facts, removals, table = runpy.run_path(str(PREVIOUS))["build"]()
    matches = [row for row in rows if row["new_iri"] == str(SITE)]
    if len(matches) != 1 or "DSBP-DEC-0228" not in matches[0]["note"] or DECISION in matches[0]["note"]:
        raise ValueError("Expected the preceding site safety trace.")
    apply(graph)
    matches[0]["note"] += f"; clarified the site, Procurement and covered contractor interfaces ({DECISION})"
    return graph, rows, approved, terms, sources, facts, removals, table


if __name__ == "__main__":
    writer = runpy.run_path(str(MARKET_SENSING))["tools"]()._previous_batch()
    parser = argparse.ArgumentParser(description=__doc__)
    writer.output_arguments(parser)
    writer.write_outputs(build(), parser.parse_args(), canonical_end=True)
