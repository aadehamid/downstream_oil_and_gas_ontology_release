"""Correct the external partnership note and the effects recorded in each trace."""

import argparse
from pathlib import Path
import runpy

from rdflib import Graph, Namespace

HERE = Path(__file__).resolve().parent
PREVIOUS = HERE.parent / "B108-regulatory-credit-evidence/build_candidate.py"
P = Namespace("https://w3id.org/ds-bp/ontology/process/")
ORIGINAL = "clarified innovation evidence and the limits of domain classification (DSBP-DEC-0229)"
EVIDENCE = "qualified innovation evidence (DSBP-DEC-0229)"
TRACES = {
    str(P["DSBP-P-000494"]): EVIDENCE,
    str(P["DSBP-P-000496"]): EVIDENCE,
    str(P["DSBP-P-000520"]): (
        "left the internal domain open (DSBP-DEC-0229); "
        "clarified the external counterparty and steward boundary (DSBP-DEC-0233)"
    ),
}


def build():
    graph, rows, approved, terms, sources, facts, removals, table = runpy.run_path(str(PREVIOUS))["build"]()
    old, = Graph().parse(HERE / "remove.ttl")
    new, = Graph().parse(HERE / "add.ttl")
    if set(graph.objects(*old[:2])) != {old[2]} or new[:2] != old[:2] or new == old:
        raise ValueError("Expected the preceding research partner note.")
    matches = [row for row in rows if row["new_iri"] in TRACES]
    if (len(matches) != len(TRACES) or {row["new_iri"] for row in matches} != TRACES.keys()
            or any(row["note"].count(ORIGINAL) != 1 for row in matches)):
        raise ValueError("Expected the three preceding innovation and research partner traces.")
    graph.remove(old)
    graph.add(new)
    for row in matches:
        row["note"] = row["note"].replace(ORIGINAL, TRACES[row["new_iri"]])
    return graph, rows, approved, terms, sources, facts, removals, table


if __name__ == "__main__":
    market = runpy.run_path(str(PREVIOUS))["MARKET_SENSING"]
    writer = runpy.run_path(str(market))["tools"]()._previous_batch()
    parser = argparse.ArgumentParser(description=__doc__)
    writer.output_arguments(parser)
    writer.write_outputs(build(), parser.parse_args(), canonical_end=True)
