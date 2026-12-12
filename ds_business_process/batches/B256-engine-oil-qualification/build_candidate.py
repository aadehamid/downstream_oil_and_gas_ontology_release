"""Distinguish technical qualification from authorization of a formulation change."""

import argparse
from pathlib import Path
import runpy
import sys

from rdflib import Literal, Namespace
from rdflib.namespace import DCTERMS, RDF, SKOS

HERE = Path(__file__).resolve().parent
if __name__ == "__main__":
    sys.path.insert(0, str(HERE.parents[2]))

PREVIOUS = runpy.run_path(str(HERE.parent / "B255-evidence-property-definitions/build_candidate.py"))
SOURCE_TOOLS = runpy.run_path(str(HERE.parent / "B172-public-incident-updates/build_candidate.py"))
WRITER = PREVIOUS["WRITER"]
PROCESS = Namespace("https://w3id.org/ds-bp/ontology/process/")
DEVELOPMENT = PROCESS["DSBP-P-000503"]
CHANGE = PROCESS["DSBP-P-000504"]
FORMER_EXCLUSION = "controlled change to existing or released offerings (DSBP-P-000504)"
REVIEWED_EXCLUSION = "governance and authorization of controlled changes to existing or released offerings (DSBP-P-000504)"


def build():
    graph, rows, approved, terms, sources, facts, removals, table = PREVIOUS["build"]()
    notes = [
        note for note in graph.objects(DEVELOPMENT, SKOS.scopeNote)
        if str(note).startswith("Covers per-product and per-service development execution:")
    ]
    if len(notes) != 1 or notes[0].language != "en" or str(notes[0]).count(FORMER_EXCLUSION) != 1:
        raise ValueError("Expected the previous development scope exclusion.")
    if (CHANGE, RDF.type, SKOS.Concept) not in graph:
        raise ValueError("The approved change-control process is missing.")
    records = SOURCE_TOOLS["READ_SOURCES"](HERE / "sources.csv")
    if records.keys() != {"atiel-formulation-qualification", "api-1509-formulation-qualification"}:
        raise ValueError("Expected the two reviewed engine-oil source records.")
    citations = [SOURCE_TOOLS["ADD_SOURCE"](graph, record) for record in records.values()]
    graph.remove((DEVELOPMENT, SKOS.scopeNote, notes[0]))
    graph.add((DEVELOPMENT, SKOS.scopeNote, Literal(str(notes[0]).replace(FORMER_EXCLUSION, REVIEWED_EXCLUSION), lang="en")))
    for process, name in ((DEVELOPMENT, "development-scope.txt"), (CHANGE, "change-scope.txt")):
        scope = (HERE / name).read_text(encoding="utf-8").strip()
        graph.add((process, SKOS.scopeNote, Literal(scope, lang="en")))
        graph.add((process, SKOS.changeNote, Literal("B256 clarifies engine-oil qualification under DSBP-DEC-0395.", lang="en")))
        for citation in citations:
            graph.add((process, DCTERMS.source, citation))
        approved.add(process.split("/")[-1])
    approved.update(map(str, citations))
    return graph, rows, approved, terms, sources, facts, removals, table


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    WRITER["output_arguments"](parser)
    WRITER["write_outputs"](build(), parser.parse_args(), canonical_end=True)
