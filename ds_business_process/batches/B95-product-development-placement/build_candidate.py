"""Move the product and service development subtree after B94."""

import argparse
import importlib.util
from pathlib import Path

from rdflib import Graph, Namespace
from rdflib.namespace import SKOS

HERE = Path(__file__).resolve().parent
PREVIOUS = "B94-supplier-performance"
PROCESS = Namespace("https://w3id.org/ds-bp/ontology/process/")
DEVELOPMENT = "DSBP-P-000492"
MARKETING = "DSBP-P-000399"
OPERATIONS = "DSBP-P-000676"
DECISION = "DSBP-DEC-0221"


def previous_batch():
    path = HERE.parent / PREVIOUS / "build_candidate.py"
    spec = importlib.util.spec_from_file_location("b95_previous_core", path)
    batch = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(batch)
    return batch


def verify_predecessor(graph, rows):
    subtree = set(graph.transitive_subjects(SKOS.broader, PROCESS[DEVELOPMENT]))
    expected = {PROCESS[f"DSBP-P-{number:06}"] for number in range(492, 522)}
    if subtree != expected:
        raise ValueError("The preceding development subtree differs from the approved move.")
    for subject, predicate, value in Graph().parse(HERE / "remove.ttl"):
        if set(graph.objects(subject, predicate)) != {value}:
            raise ValueError(f"Unexpected preceding Core statement for {subject} {predicate}")
    traces = {}
    for ident, status in ((DEVELOPMENT, "retained"), (MARKETING, "modified")):
        found = [row for row in rows if row["new_iri"] == str(PROCESS[ident])]
        if len(found) != 1 or found[0]["status"] != status or DECISION in found[0]["note"]:
            raise ValueError(f"Expected one preceding migration trace for {ident}")
        traces[ident] = found[0]
    return traces


def build():
    prior = previous_batch()
    graph, rows, approved, term_rows, source_rows, fact_rows, removals, table = prior.build()
    traces = verify_predecessor(graph, rows)
    b93 = prior.previous_batch()
    changes = b93.load_batch(b93.NOMINATION_BATCH)
    subjects = changes.apply_changes(graph, HERE, "product development placement")
    traces[DEVELOPMENT]["note"] += f"; moved from {MARKETING} to {OPERATIONS} ({DECISION})"
    traces[MARKETING]["note"] += f"; recorded the development and retail scope boundaries ({DECISION})"
    return (graph, rows, approved | {subject.removeprefix(str(PROCESS)) for subject in subjects},
            term_rows, source_rows, fact_rows, removals, table)


if __name__ == "__main__":
    b93 = previous_batch().previous_batch()
    writer = b93.load_batch(b93.NOMINATION_BATCH)._previous_batch()
    parser = argparse.ArgumentParser(description=__doc__)
    writer.output_arguments(parser)
    writer.write_outputs(build(), parser.parse_args(), canonical_end=True)
