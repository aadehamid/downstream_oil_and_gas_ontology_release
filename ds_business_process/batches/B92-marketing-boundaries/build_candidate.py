"""Apply the approved Marketing definition and scope to Core."""
import argparse
from functools import cache
import importlib.util
from pathlib import Path

HERE = Path(__file__).resolve().parent
PREVIOUS = "B91-feedstock-arrival-sources"
MARKETING = "https://w3id.org/ds-bp/ontology/process/DSBP-P-000399"


@cache
def previous_batch():
    path = HERE.parent / PREVIOUS / "build_candidate.py"
    spec = importlib.util.spec_from_file_location("b92_previous_core", path)
    batch = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(batch)
    return batch


def build():
    prior = previous_batch()
    graph, rows, approved, term_rows, source_rows, fact_rows, removals, table = prior.build()
    nomination = prior.previous_batch().previous_batch().previous_batch()
    subjects = nomination.apply_changes(graph, HERE, "marketing scope")
    prefix = nomination._previous_batch().d.NEW_PROC
    traces = [row for row in rows if row["new_iri"] == MARKETING]
    if len(traces) != 1 or traces[0]["status"] != "retained":
        raise ValueError("Expected one retained predecessor Marketing process")
    traces[0]["status"] = "modified"
    traces[0]["note"] += "; scope and public evidence revised (DSBP-DEC-0219)"
    return graph, rows, approved | {subject.removeprefix(prefix) for subject in subjects}, term_rows, source_rows, fact_rows, removals, table


if __name__ == "__main__":
    writer = previous_batch().previous_batch().previous_batch().previous_batch()._previous_batch()
    parser = argparse.ArgumentParser(description=__doc__)
    writer.output_arguments(parser)
    writer.write_outputs(build(), parser.parse_args(), canonical_end=True)
