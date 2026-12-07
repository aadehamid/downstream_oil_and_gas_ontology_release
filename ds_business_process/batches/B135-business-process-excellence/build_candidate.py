"""Apply the approved Business Process Excellence scope."""

import argparse
from pathlib import Path
import runpy

from rdflib import Literal, URIRef
from rdflib.namespace import DCTERMS, SKOS

HERE = Path(__file__).resolve().parent
PRECEDING = runpy.run_path(str(HERE.parent / "B129-petrochemical-production/build_candidate.py"))
ADDITIONS = ("DSBP-P-000893", "DSBP-P-000894")
PARENT_DEFINITION = "Govern the design, measurement and improvement of business processes so they reliably deliver intended results."
PARENT_SCOPE = (
    "Define process ownership, boundaries, handoffs, controls and measures. "
    "Assess results and verify improvements with process owners. "
    "Lead or coordinate approved process transformation programs. "
    "Process owners and delivery teams implement the changes."
)
PARENT_SOURCES = (
    URIRef("https://www.iso.org/files/live/sites/isoorg/files/standards/docs/en/iso_9001_2015_process_appr.pdf"),
    URIRef("https://www.chevron.com/-/media/shared-media/documents/OEMS_Overview.pdf"),
)


def build():
    graph, rows, approved, terms, sources, facts, removals, table = PRECEDING["build"]()
    parent = PRECEDING["PROCESS"]["DSBP-P-000709"]
    approved = PRECEDING["apply_process_additions"](graph, approved, HERE, ADDITIONS, parent)
    graph.set((parent, SKOS.definition, Literal(PARENT_DEFINITION, lang="en")))
    graph.set((parent, SKOS.scopeNote, Literal(PARENT_SCOPE, lang="en")))
    graph.add((parent, SKOS.changeNote, Literal("DSBP-DEC-0264 revises the process scope.", lang="en")))
    for source in PARENT_SOURCES:
        graph.add((parent, DCTERMS.source, source))
    return graph, rows, approved, terms, sources, facts, removals, table


if __name__ == "__main__":
    previous = runpy.run_path(str(PRECEDING["PREVIOUS"]))
    writer = runpy.run_path(str(previous["MARKET"]))["tools"]()._previous_batch()
    parser = argparse.ArgumentParser(description=__doc__)
    writer.output_arguments(parser)
    writer.write_outputs(build(), parser.parse_args(), canonical_end=True)
