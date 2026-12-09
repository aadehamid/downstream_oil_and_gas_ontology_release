"""Clarify flare operation, emissions controls and reporting in Core."""

import argparse
from pathlib import Path
import runpy
import sys

from rdflib import Literal, Namespace, URIRef
from rdflib.namespace import DCTERMS, RDF, SKOS

HERE = Path(__file__).resolve().parent
if __name__ == "__main__":
    sys.path.insert(0, str(HERE.parents[2]))

PREVIOUS = runpy.run_path(str(HERE.parent / "B253-wastewater-treatment-scope/build_candidate.py"))
WRITER = PREVIOUS["WRITER"]
PROCESS = Namespace("https://w3id.org/ds-bp/ontology/process/")
AIR_EMISSIONS = PROCESS["DSBP-P-000730"]
UNIT_OPERATIONS = PROCESS["DSBP-P-000733"]
SOURCE = URIRef("https://eippcb.jrc.ec.europa.eu/sites/default/files/2019-11/REF_BREF_2015.pdf")
OLD_PHRASE = "permit conditions, flare operation and fenceline monitoring"
NEW_PHRASE = "permit conditions, emissions operating requirements for flares and fenceline monitoring"


def build():
    graph, rows, approved, terms, sources, facts, removals, table = PREVIOUS["build"]()
    notes = [
        note for note in graph.objects(AIR_EMISSIONS, SKOS.scopeNote)
        if str(note).startswith("Covers emission monitoring, calculation and control,")
    ]
    if len(notes) != 1 or str(notes[0]).count(OLD_PHRASE) != 1 or notes[0].language != "en":
        raise ValueError("Expected the previous general scope of Manage Air Emissions and Greenhouse Gases.")
    if (SOURCE, RDF.type, DCTERMS.BibliographicResource) not in graph:
        raise ValueError("The existing refinery reference is missing.")
    if (UNIT_OPERATIONS, RDF.type, SKOS.Concept) not in graph:
        raise ValueError("The approved refinery process unit concept is missing.")
    graph.remove((AIR_EMISSIONS, SKOS.scopeNote, notes[0]))
    graph.add((AIR_EMISSIONS, SKOS.scopeNote, Literal(str(notes[0]).replace(OLD_PHRASE, NEW_PHRASE), lang="en")))
    for process, filename in ((AIR_EMISSIONS, "emissions-scope.txt"), (UNIT_OPERATIONS, "refining-scope.txt")):
        scope = (HERE / filename).read_text(encoding="utf-8").strip()
        graph.add((process, SKOS.scopeNote, Literal(scope, lang="en")))
        graph.add((process, DCTERMS.source, SOURCE))
        graph.add((process, SKOS.changeNote, Literal("B254 clarifies the flare boundary under DSBP-DEC-0393.", lang="en")))
        approved.add(process.split("/")[-1])
    return graph, rows, approved, terms, sources, facts, removals, table


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    WRITER["output_arguments"](parser)
    WRITER["write_outputs"](build(), parser.parse_args(), canonical_end=True)
