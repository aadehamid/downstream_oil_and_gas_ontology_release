"""Apply the verified supplier monitoring boundary after B95."""

import argparse
import importlib.util
from pathlib import Path

from rdflib import Graph

HERE = Path(__file__).resolve().parent


def previous_batch():
    path = HERE.parent / "B95-product-development-placement" / "build_candidate.py"
    spec = importlib.util.spec_from_file_location("b96_previous_core", path)
    batch = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(batch)
    return batch


def apply(graph):
    (subject, predicate, expected), = Graph().parse(HERE / "remove.ttl")
    if set(graph.objects(subject, predicate)) != {expected}:
        raise ValueError("Unexpected preceding supplier scope note.")
    b93 = previous_batch().previous_batch().previous_batch()
    b93.load_batch(b93.NOMINATION_BATCH).apply_changes(graph, HERE, "supplier monitoring boundary")


def build():
    result = previous_batch().build()
    apply(result[0])
    return result


if __name__ == "__main__":
    b93 = previous_batch().previous_batch().previous_batch()
    writer = b93.load_batch(b93.NOMINATION_BATCH)._previous_batch()
    parser = argparse.ArgumentParser(description=__doc__)
    writer.output_arguments(parser)
    writer.write_outputs(build(), parser.parse_args(), canonical_end=True)
