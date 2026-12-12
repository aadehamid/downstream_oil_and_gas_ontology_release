"""Build Core starting from the dispatch batch."""

import argparse
import csv
from functools import cache
import importlib.util
from pathlib import Path

HERE = Path(__file__).resolve().parent


@cache
def previous_batch():
    path = HERE.parent / "B90-plant-dispatch" / "build_candidate.py"
    spec = importlib.util.spec_from_file_location("b91_previous_core", path)
    batch = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(batch)
    return batch


def apply_parent_trace_notes(rows):
    with (HERE / "parent-trace-notes.csv").open(newline="", encoding="utf-8") as stream:
        notes = {}
        for change in csv.DictReader(stream):
            key = change["baseline_iri"], change["new_iri"]
            if key in notes:
                raise ValueError(f"Duplicate parent trace for {key}")
            notes[key] = change
    for row in rows:
        key = row["baseline_iri"], row["new_iri"]
        change = notes.pop(key, None)
        if change is not None:
            if row["note"] != change["before"]:
                raise ValueError(f"Preceding parent trace differs for {key}")
            row["note"] = change["after"]
    if notes:
        raise ValueError(f"Parent traces have no preceding row: {sorted(notes)}")


def build():
    previous = previous_batch()
    graph, rows, approved, term_rows, source_rows, fact_rows, removals, table = previous.build()
    nomination = previous.previous_batch().previous_batch()
    subjects = nomination.apply_changes(graph, HERE, "feedstock evidence")
    prefix = nomination._previous_batch().d.NEW_PROC
    apply_parent_trace_notes(rows)
    return graph, rows, approved | {subject.removeprefix(prefix) for subject in subjects}, term_rows, source_rows, fact_rows, removals, table


if __name__ == "__main__":
    writer = previous_batch().previous_batch().previous_batch()._previous_batch()
    parser = argparse.ArgumentParser(description=__doc__)
    writer.output_arguments(parser)
    writer.write_outputs(build(), parser.parse_args(), canonical_end=True)
