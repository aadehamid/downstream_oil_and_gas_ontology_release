"""Apply the reviewed Human Resources parent definition."""

import argparse
from pathlib import Path
import runpy

from rdflib import Literal
from rdflib.namespace import SKOS

HERE = Path(__file__).resolve().parent
PREVIOUS = runpy.run_path(str(HERE.parent / "B166-it-delivery-and-support/build_candidate.py"))
IDENTIFIER = "DSBP-P-000680"
TERM = PREVIOUS["PROCESS"][IDENTIFIER]
BEFORE = Literal(
    "Attract, develop and retain the company's workforce: recruit employees, train and develop them, plan "
    "succession, set their pay and benefits, and report on the workforce as disclosure rules require.",
    lang="en",
)
AFTER = Literal(
    "Recruit, develop and retain the workforce. Plan succession, set pay and benefits, manage employee and "
    "labor relations, and report workforce information under the applicable requirements.",
    lang="en",
)
NOTE = Literal("B168 revises the Human Resources definition under DSBP-DEC-0297.", lang="en")


def build():
    graph, rows, approved, terms, sources, facts, removals, table = PREVIOUS["build"]()
    if IDENTIFIER not in approved or set(graph.objects(TERM, SKOS.definition)) != {BEFORE}:
        raise ValueError("The reviewed prior Human Resources definition has changed.")
    graph.set((TERM, SKOS.definition, AFTER))
    graph.add((TERM, SKOS.changeNote, NOTE))
    return graph, rows, approved, terms, sources, facts, removals, table


if __name__ == "__main__":
    writer = runpy.run_path(str(HERE.parent / "B42-logistics-operations/build_candidate.py"))
    parser = argparse.ArgumentParser(description=__doc__)
    writer["output_arguments"](parser)
    writer["write_outputs"](build(), parser.parse_args(), canonical_end=True)
