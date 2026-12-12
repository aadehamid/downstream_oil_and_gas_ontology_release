"""Apply the reviewed Process definition and record the standards comparisons."""

import argparse
from pathlib import Path
import runpy
import sys

from rdflib import Literal, Namespace, URIRef
from rdflib.namespace import DCTERMS, RDF, SKOS


HERE = Path(__file__).resolve().parent
if __name__ == "__main__":
    sys.path.insert(0, str(HERE.parents[2]))

PREVIOUS = runpy.run_path(str(HERE.parent / "B245-workforce-reporting-scope/build_candidate.py"))
WRITER = PREVIOUS["WRITER"]
SOURCE_TOOLS = PREVIOUS["SOURCE_TOOLS"]
KIND = Namespace("https://w3id.org/ds-bp/ontology/concept-kind/")
PROCESS = KIND.process
OLD_DEFINITION = Literal("A real business process, with inputs, outputs and a cadence.", lang="en")
DEFINITION = Literal(
    "Classification for a set of interrelated or interacting activities that transform inputs into outputs.",
    lang="en",
)
SCOPE = Literal(
    "Record a cadence when the source gives a frequency for periodic work. A cadence is optional for this classification.",
    lang="en",
)


def apply_concept_kind(graph):
    if graph.value(PROCESS, SKOS.definition, any=False) != OLD_DEFINITION or (PROCESS, SKOS.scopeNote, None) in graph:
        raise ValueError("Expected the previous Process definition and no separate cadence scope.")

    sources = SOURCE_TOOLS["READ_SOURCES"](HERE / "sources.csv")
    bpmn = URIRef("https://www.omg.org/spec/BPMN/2.0.2/PDF")
    archimate = URIRef("https://www.opengroup.org/sites/default/files/docs/downloads/n221p.pdf")
    for source in (bpmn, archimate):
        if (source, RDF.type, DCTERMS.BibliographicResource) not in graph:
            raise ValueError(f"Expected the registered comparison source {source}.")

    iso = SOURCE_TOOLS["ADD_SOURCE"](graph, sources["iso-process-approach-544r3"])
    graph.set((PROCESS, SKOS.definition, DEFINITION))
    graph.add((PROCESS, SKOS.scopeNote, SCOPE))
    graph.add((PROCESS, DCTERMS.source, iso))
    graph.add((PROCESS, DCTERMS.references, bpmn))
    graph.add((KIND.capability, DCTERMS.references, archimate))
    graph.add((KIND["structural-anchor"], DCTERMS.references, archimate))
    return {str(resource) for resource in (PROCESS, KIND.capability, KIND["structural-anchor"], iso)}


def build():
    graph, rows, approved, terms, sources, facts, removals, table = PREVIOUS["build"]()
    approved.update(apply_concept_kind(graph))
    process_term, = (row for row in terms if row["new_iri"] == str(PROCESS))
    process_term["status"] = "modified"
    process_term["note"] = "DSBP-DEC-0386 defines the Process classification and clarifies that cadence is optional."
    return graph, rows, approved, terms, sources, facts, removals, table


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    WRITER["output_arguments"](parser)
    WRITER["write_outputs"](build(), parser.parse_args(), canonical_end=True)
