"""Name participating functions separately from control interfaces."""

import argparse
import csv
from pathlib import Path
import re
import runpy

from rdflib import Graph, Literal, Namespace
from rdflib.namespace import SKOS

HERE = Path(__file__).resolve().parent
BATCHES = HERE.parent
PREVIOUS = BATCHES / "B101-innovation-planning-evidence" / "build_candidate.py"
B98 = BATCHES / "B98-development-contributors" / "add.ttl"
B97 = BATCHES / "B97-service-development-pilots" / "build_candidate.py"
DS = Namespace("https://w3id.org/ds-bp/ontology/")
PROCESS = Namespace(DS["process/"])
IDENTS = {f"DSBP-P-{n:06}" for n in (*range(493, 505), *range(512, 522))}
DECISION = "DSBP-DEC-0226"
BOUNDARY = ("Names participating functional domains only; formal RACI assignments, company posts, "
            "and decision authority belong to the Organization module or the company layer.")
ASSIGNMENT = re.compile(r"\b(?:responsible|accountable|consulted|informed|approv\w*|owns?|decides?|decisions?|determines?|authority)\b", re.I)


def contributor_notes():
    with (HERE / "contributors.csv").open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    if len(rows) != len(IDENTS) or {row["process_id"] for row in rows} != IDENTS:
        raise ValueError("Expected one contributor row for each process retagged in B95.")
    notes = {}
    for row in rows:
        participants = row["participants"].split(" | ")
        interfaces = row["interfaces"].split(" | ") if row["interfaces"] else []
        functions = participants + interfaces
        normalized = {label.strip().casefold() for label in functions}
        if (len(participants) < 2 or len(functions) != len(normalized)
                or any(not label.strip() or ASSIGNMENT.search(label) for label in functions)):
            raise ValueError(f"Invalid scope of named functions for {row['process_id']}.")
        detail = f"Participating functions include {', '.join(participants)} as applicable."
        if interfaces:
            detail += f" Control or interface input can come from {', '.join(interfaces)}."
        notes[PROCESS[row["process_id"]]] = Literal(f"Cross-functional domain detail: {detail} {BOUNDARY}", lang="en")
    return notes


def apply(graph, rows, approved):
    notes = contributor_notes()
    prior = Graph().parse(B98)
    old_notes = {subject: prior.value(subject, SKOS.note, any=False) for subject in notes}
    subjects = {str(subject) for subject in notes}
    traces = [row for row in rows if row["new_iri"] in subjects]
    if (len(traces) != len(notes) or {row["new_iri"] for row in traces} != subjects
            or any("DSBP-DEC-0223" not in row["note"] or DECISION in row["note"] for row in traces)):
        raise ValueError("Unexpected contributor trace in the predecessor map.")
    if not IDENTS <= approved:
        raise ValueError("A development process is missing from the Core approved list.")
    for subject, value in old_notes.items():
        if (value is None or set(graph.objects(subject, SKOS.note)) != {value}
                or set(graph.objects(subject, DS.businessDomain)) != {DS["business-domain/cross-functional"]}):
            raise ValueError(f"Unexpected predecessor note or domain on {subject}.")
    for subject, note in notes.items():
        graph.remove((subject, SKOS.note, old_notes[subject]))
        graph.add((subject, SKOS.note, note))
    for trace in traces:
        trace["note"] += f"; distinguished participating functions and control interfaces ({DECISION})"


def build():
    graph, rows, approved, terms, sources, facts, removals, table = runpy.run_path(str(PREVIOUS))["build"]()
    apply(graph, rows, approved)
    return graph, rows, approved, terms, sources, facts, removals, table


if __name__ == "__main__":
    writer = runpy.run_path(str(B97))["load_batch"]("B87-nomination-information-flow")._previous_batch()
    parser = argparse.ArgumentParser(description=__doc__)
    writer.output_arguments(parser)
    writer.write_outputs(build(), parser.parse_args(), canonical_end=True)
