"""Build Core with the four reviewed vocabulary definitions."""

import argparse
from pathlib import Path
import runpy

from rdflib import Graph, URIRef
from rdflib.namespace import SKOS

HERE = Path(__file__).resolve().parent
PREVIOUS = runpy.run_path(str(HERE.parent / "B189-core-definition-evidence/build_candidate.py"))
WRITER = PREVIOUS["WRITER"]
DECISION = "DSBP-DEC-0323"


def build():
    graph, rows, approved, terms, sources, facts, removals, table = PREVIOUS["build"]()
    patch = Graph().parse(HERE / "core-reviewed-evidence.ttl")
    reviewed = set(patch.subjects(SKOS.definition))
    mapped = set()
    for row in terms:
        term = URIRef(row["new_iri"])
        if term not in reviewed:
            continue
        if graph.value(term, SKOS.definition, any=False) is None:
            raise ValueError(f"Missing predecessor definition for {term}.")
        graph.remove((term, SKOS.definition, None))
        row["status"] = "modified"
        row["note"] += f"; {DECISION} records the reviewed wording and source scope"
        mapped.add(term)
    if mapped != reviewed:
        raise ValueError("The reviewed definitions do not match the Core term map.")
    graph += patch
    approved |= {str(term) for term in patch.subjects()}
    return graph, rows, approved, terms, sources, facts, removals, table


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    WRITER["output_arguments"](parser)
    WRITER["write_outputs"](build(), parser.parse_args(), canonical_end=True)
