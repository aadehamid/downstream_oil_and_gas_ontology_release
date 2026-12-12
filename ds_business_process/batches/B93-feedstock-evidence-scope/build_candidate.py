"""Apply the feedstock source corrections after the Marketing batch."""

import argparse
import importlib.util
from pathlib import Path

HERE = Path(__file__).resolve().parent
PREVIOUS = "B92-marketing-boundaries"
NOMINATION_BATCH = "B87-nomination-information-flow"
PREFIX = "https://w3id.org/ds-bp/ontology/process/"


def load_batch(name):
    path = HERE.parent / name / "build_candidate.py"
    spec = importlib.util.spec_from_file_location(name.replace("-", "_"), path)
    batch = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(batch)
    return batch


def build():
    graph, rows, approved, term_rows, source_rows, fact_rows, removals, table = load_batch(PREVIOUS).build()
    subjects = load_batch(NOMINATION_BATCH).apply_changes(graph, HERE, "feedstock evidence scope")
    inventory, = (row for row in rows if row["new_iri"] == PREFIX + "DSBP-P-000376")
    if inventory["status"] != "retained":
        raise ValueError("Expected the retained predecessor feedstock inventory process")
    inventory["status"] = "modified"
    inventory["note"] += "; scoped the stock reporting evidence (DSBP-DEC-0218)"
    return graph, rows, approved | {subject.removeprefix(PREFIX) for subject in subjects}, term_rows, source_rows, fact_rows, removals, table


if __name__ == "__main__":
    writer = load_batch(NOMINATION_BATCH)._previous_batch()
    parser = argparse.ArgumentParser(description=__doc__)
    writer.output_arguments(parser)
    writer.write_outputs(build(), parser.parse_args(), canonical_end=True)
