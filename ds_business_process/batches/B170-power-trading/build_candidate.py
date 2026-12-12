"""Add the approved power trading process and clarify the forecast handoff."""

import argparse
from pathlib import Path
import runpy

from rdflib import Literal, Namespace
from rdflib.namespace import SKOS

HERE = Path(__file__).resolve().parent
PROCESS = Namespace("https://w3id.org/ds-bp/ontology/process/")
PREVIOUS = runpy.run_path(str(HERE.parent / "B169-refinery-scheduling-definition/build_candidate.py"))
HELPER = runpy.run_path(str(HERE.parent / "B129-petrochemical-production/build_candidate.py"))
POWER = "DSBP-P-000909"
PARENT = PROCESS["DSBP-P-000229"]
FORECAST = PROCESS["DSBP-P-000237"]
HANDOFF = {
    "power trade execution and settlement, owned by Trade Capture (DSBP-P-000250) and the Settlements cluster.":
        "power trade execution, trade capture and settlement, assigned to Trade Electric Power (DSBP-P-000909), "
        "Trade Capture (DSBP-P-000250) and the applicable settlement process respectively.",
    "power trade execution and settlement (DSBP-P-000250, Settlements)":
        "power trade execution, trade capture and settlement (DSBP-P-000909, DSBP-P-000250, applicable settlement process)",
}
NOTE = Literal("B170 clarifies power trade execution, capture and settlement under DSBP-DEC-0300.", lang="en")


def build():
    graph, rows, approved, terms, sources, facts, removals, table = PREVIOUS["build"]()
    scope = graph.value(FORECAST, SKOS.scopeNote, any=False)
    text = str(scope)
    if any(text.count(phrase) != 1 for phrase in HANDOFF):
        raise ValueError("The prior power forecast handoff has changed.")
    for old, new in HANDOFF.items():
        text = text.replace(old, new)
    approved = HELPER["apply_process_additions"](graph, approved, HERE, (POWER,), PARENT, expected_level=3)
    graph.set((FORECAST, SKOS.scopeNote, Literal(text, lang="en")))
    graph.add((FORECAST, SKOS.changeNote, NOTE))
    return graph, rows, approved, terms, sources, facts, removals, table


if __name__ == "__main__":
    writer = runpy.run_path(str(HERE.parent / "B42-logistics-operations/build_candidate.py"))
    parser = argparse.ArgumentParser(description=__doc__)
    writer["output_arguments"](parser)
    writer["write_outputs"](build(), parser.parse_args(), canonical_end=True)
