"""Apply the reviewed reporting and internal control wording to Core."""

import argparse
from pathlib import Path
import runpy
import sys

from rdflib import Literal, URIRef
from rdflib.namespace import DCTERMS, SKOS


HERE = Path(__file__).resolve().parent
if __name__ == "__main__":
    sys.path.insert(0, str(HERE.parents[2]))

PREVIOUS = runpy.run_path(str(HERE.parent / "B228-operating-mode-evidence/build_candidate.py"))
WRITER = PREVIOUS["WRITER"]
SOURCE_TOOLS = PREVIOUS["SOURCE_TOOLS"]
PROCESS = URIRef("https://w3id.org/ds-bp/ontology/process/DSBP-P-000771")
DEFINITION = Literal(
    "Prepare and present financial statements under the applicable reporting framework. "
    "File or publish required financial reports and maintain the controls that support reliable financial "
    "reporting and disclosures.",
    lang="en",
)
REPORTING_SCOPE = Literal(
    "Consolidate financial records and disclosures from the contributing processes. "
    "Coordinate filing or publication under the applicable reporting rules. "
    "The officers named by those rules provide required certifications. "
    "Coordinate any required independent audit or review. The auditor performs the assurance work.",
    lang="en",
)


def apply_scope(graph):
    previous = graph.value(PROCESS, SKOS.definition, any=False)
    if previous is None or "the SEC's rules" not in previous:
        raise ValueError("Expected the original financial reporting definition with the U.S. application.")
    graph.set((PROCESS, SKOS.definition, DEFINITION))
    graph.add((PROCESS, SKOS.scopeNote, Literal(f"United States application. {previous}", lang=previous.language)))
    graph.add((PROCESS, SKOS.scopeNote, REPORTING_SCOPE))
    graph.add((
        PROCESS, SKOS.changeNote,
        Literal("Generalized the financial reporting definition in B229 under DSBP-DEC-0371.", lang="en"),
    ))
    records = SOURCE_TOOLS["READ_SOURCES"](HERE / "sources.csv")
    sources = {SOURCE_TOOLS["ADD_SOURCE"](graph, row) for row in records.values()}
    for source in sources:
        graph.add((PROCESS, DCTERMS.source, source))
    return {str(resource) for resource in sources | {PROCESS}}


def build():
    graph, rows, approved, terms, sources, facts, removals, table = PREVIOUS["build"]()
    approved.update(apply_scope(graph))
    return graph, rows, approved, terms, sources, facts, removals, table


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    WRITER["output_arguments"](parser)
    WRITER["write_outputs"](build(), parser.parse_args(), canonical_end=True)
