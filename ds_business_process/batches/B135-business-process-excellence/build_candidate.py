"""Apply the approved Business Process Excellence scope."""

import argparse
from pathlib import Path
import runpy

from rdflib import Literal, URIRef
from rdflib.namespace import DCTERMS, RDF, SKOS

HERE = Path(__file__).resolve().parent
PRECEDING = runpy.run_path(str(HERE.parent / "B129-petrochemical-production/build_candidate.py"))
ADDITIONS = ("DSBP-P-000893", "DSBP-P-000894")
PARENT_ID = "DSBP-P-000709"
PREDECESSOR_TEXT = {
    SKOS.definition: "Design, measure and improve how the company's work is done, and run its transformation "
    "programs, so that each process delivers its outcome reliably and at lower cost.",
    SKOS.scopeNote: "Includes process architecture and ownership, process measurement and improvement, and business "
    "transformation programs. Information Technology supplies and runs the technology those processes use.",
}
PARENT_DEFINITION = "Govern the design, measurement and improvement of business processes so they reliably deliver intended results."
PARENT_SCOPE = (
    "Record assigned process ownership. Define process boundaries, handoffs, controls and measures. "
    "Assess results and verify improvements with process owners. "
    "Lead or coordinate approved process transformation programs where assigned. "
    "Process owners and delivery teams implement the changes. "
    "Information Technology supplies and runs the technology that supports the processes."
)
PARENT_SOURCES = (
    URIRef("https://www.iso.org/files/live/sites/isoorg/files/standards/docs/en/iso_9001_2015_process_appr.pdf"),
    URIRef("https://www.chevron.com/-/media/shared-media/documents/OEMS_Overview.pdf"),
)


def require_parent_transition(graph, approved, parent):
    if PARENT_ID not in approved:
        raise ValueError("Expected an approved Business Process Excellence identity.")
    for predicate, text in PREDECESSOR_TEXT.items():
        if set(graph.objects(parent, predicate)) != {Literal(text, lang="en")}:
            raise ValueError(f"Expected the preceding Business Process Excellence text for {predicate}.")


def build():
    graph, rows, approved, terms, sources, facts, removals, table = PRECEDING["build"]()
    parent = PRECEDING["PROCESS"][PARENT_ID]
    require_parent_transition(graph, approved, parent)
    approved = PRECEDING["apply_process_additions"](graph, approved, HERE, ADDITIONS, parent)
    if any((source, RDF.type, DCTERMS.BibliographicResource) not in graph for source in PARENT_SOURCES):
        raise ValueError("Expected the reviewed public sources for Business Process Excellence.")
    graph.set((parent, SKOS.definition, Literal(PARENT_DEFINITION, lang="en")))
    graph.set((parent, SKOS.scopeNote, Literal(PARENT_SCOPE, lang="en")))
    graph.add((parent, SKOS.changeNote, Literal("DSBP-DEC-0264 revises the process scope.", lang="en")))
    graph.add((parent, SKOS.changeNote, Literal("DSBP-DEC-0266 clarifies assigned responsibilities.", lang="en")))
    for source in PARENT_SOURCES:
        graph.add((parent, DCTERMS.source, source))
    return graph, rows, approved, terms, sources, facts, removals, table


if __name__ == "__main__":
    previous = runpy.run_path(str(PRECEDING["PREVIOUS"]))
    writer = runpy.run_path(str(previous["MARKET"]))["tools"]()._previous_batch()
    parser = argparse.ArgumentParser(description=__doc__)
    writer.output_arguments(parser)
    writer.write_outputs(build(), parser.parse_args(), canonical_end=True)
