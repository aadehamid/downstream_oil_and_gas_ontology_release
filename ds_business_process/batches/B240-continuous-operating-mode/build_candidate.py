"""Clarify the operating-mode scheme and preserve the existing assignments."""
import argparse
from pathlib import Path
import runpy
import sys

from rdflib import Literal, Namespace, URIRef
from rdflib.namespace import DCTERMS, RDF, SKOS


HERE = Path(__file__).resolve().parent
if __name__ == "__main__":
    sys.path.insert(0, str(HERE.parents[2]))

PREVIOUS = runpy.run_path(str(HERE.parent / "B233-enterprise-tax/build_candidate.py"))
WRITER = PREVIOUS["WRITER"]
SOURCE_TOOLS = PREVIOUS["SOURCE_TOOLS"]
DS = Namespace("https://w3id.org/ds-bp/ontology/")
CONTINUOUS = DS["operating-mode/continuous"]
MODES = {CONTINUOUS, DS["operating-mode/periodic"], DS["operating-mode/event-driven"]}
TRIGGER_SOURCE = URIRef("https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-37r2.pdf")
DEFINITIONS = {
    DS.OperatingMode: "The operation or initiation pattern recorded for a process.",
    CONTINUOUS: (
        "An operating mode for work that continues throughout its operating scope, "
        "including between individual scheduled or event-triggered activities."
    ),
}
PREDECESSOR_DEFINITIONS = {
    DS.OperatingMode: "How a process is set off (Q6).",
    CONTINUOUS: "Runs without stopping.",
}
SCOPE = (
    "Use this value for ongoing work. Individual activities may run at scheduled times or begin in response to events. "
    "Record the timing of those activities in the process scope. State required operating hours "
    "or uninterrupted service separately."
)


def apply_operating_mode(graph):
    if (set(graph.subjects(SKOS.inScheme, DS.OperatingMode)) != MODES
            or set(graph.objects(DS.OperatingMode, SKOS.hasTopConcept)) != MODES
            or (TRIGGER_SOURCE, RDF.type, DCTERMS.BibliographicResource) not in graph):
        raise ValueError("Expected the three reviewed operating modes and the registered NIST trigger example.")

    for concept, old in PREDECESSOR_DEFINITIONS.items():
        if graph.value(concept, SKOS.definition, any=False) != Literal(old, lang="en"):
            raise ValueError(f"Expected the previous operating-mode definition on {concept}.")
        graph.set((concept, SKOS.definition, Literal(DEFINITIONS[concept], lang="en")))

    records = SOURCE_TOOLS["READ_SOURCES"](HERE / "sources.csv")
    source = SOURCE_TOOLS["ADD_SOURCE"](graph, records["nist-continuous-monitoring-2011"])
    graph.add((CONTINUOUS, SKOS.scopeNote, Literal(SCOPE, lang="en")))
    graph.add((CONTINUOUS, DCTERMS.source, source))
    graph.add((DS.OperatingMode, DCTERMS.source, source))
    graph.add((DS.OperatingMode, DCTERMS.source, TRIGGER_SOURCE))
    return {str(resource) for resource in (*DEFINITIONS, source)}


def build():
    graph, rows, approved, terms, sources, facts, removals, table = PREVIOUS["build"]()
    approved.update(apply_operating_mode(graph))
    for row in terms:
        if row["new_iri"] in {str(concept) for concept in DEFINITIONS}:
            row["status"] = "modified"
            row["note"] = "DSBP-DEC-0380 distinguishes ongoing operation from scheduled or triggered process instances."
            if row["new_iri"] == str(DS.OperatingMode):
                row["note"] += " The definition drops the (Q6) cross-reference and the decision records the trace."
    return graph, rows, approved, terms, sources, facts, removals, table


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    WRITER["output_arguments"](parser)
    WRITER["write_outputs"](build(), parser.parse_args(), canonical_end=True)
