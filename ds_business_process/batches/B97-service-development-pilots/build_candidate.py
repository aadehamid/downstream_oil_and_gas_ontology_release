"""Record the approved product and service development wording after B96."""

import argparse
import importlib.util
from pathlib import Path

from rdflib import Graph

HERE = Path(__file__).resolve().parent
PREVIOUS = "B96-supplier-monitoring-boundary"
DEVELOPMENT = "https://w3id.org/ds-bp/ontology/process/DSBP-P-000503"


def load_batch(name):
    path = HERE.parent / name / "build_candidate.py"
    spec = importlib.util.spec_from_file_location(name.replace("-", "_"), path)
    batch = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(batch)
    return batch


def apply(graph):
    for subject, predicate, value in Graph().parse(HERE / "remove.ttl"):
        if set(graph.objects(subject, predicate)) != {value}:
            raise ValueError(f"Unexpected preceding development statement for {subject} {predicate}")
    return load_batch("B87-nomination-information-flow").apply_changes(graph, HERE, "service development pilots")


def build():
    result = load_batch(PREVIOUS).build()
    graph, rows, approved, term_rows, source_rows, fact_rows, removals, table = result
    traces = [row for row in rows if row["new_iri"] == DEVELOPMENT]
    if len(traces) != 1 or traces[0]["status"] != "retained":
        raise ValueError("Expected one retained predecessor development process.")
    subjects = apply(graph)
    traces[0]["status"] = "modified"
    traces[0]["note"] += "; relabeled Conduct Product and Service Development and recorded pilot evidence (DSBP-DEC-0222)"
    prefix = DEVELOPMENT.rsplit("/", 1)[0] + "/"
    return (graph, rows, approved | {subject.removeprefix(prefix) for subject in subjects},
            term_rows, source_rows, fact_rows, removals, table)


if __name__ == "__main__":
    writer = load_batch("B87-nomination-information-flow")._previous_batch()
    parser = argparse.ArgumentParser(description=__doc__)
    writer.output_arguments(parser)
    writer.write_outputs(build(), parser.parse_args(), canonical_end=True)
