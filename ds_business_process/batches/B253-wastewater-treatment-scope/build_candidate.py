"""Clarify the wastewater treatment scope and cite the existing refinery reference."""

import argparse
from pathlib import Path
import runpy
import sys

from rdflib import Literal, Namespace, URIRef
from rdflib.namespace import DCTERMS, RDF, SKOS

HERE = Path(__file__).resolve().parent
if __name__ == "__main__":
    sys.path.insert(0, str(HERE.parents[2]))

PREVIOUS = runpy.run_path(str(HERE.parent / "B252-refinery-utility-systems/build_candidate.py"))
WRITER = PREVIOUS["WRITER"]
PROCESS = Namespace("https://w3id.org/ds-bp/ontology/process/")
WATER_AND_WASTE = PROCESS["DSBP-P-000732"]
SOURCE = URIRef("https://eippcb.jrc.ec.europa.eu/sites/default/files/2019-11/REF_BREF_2015.pdf")


def build():
    graph, rows, approved, terms, sources, facts, removals, table = PREVIOUS["build"]()
    if (WATER_AND_WASTE, RDF.type, SKOS.Concept) not in graph:
        raise ValueError("The approved Manage Water and Waste process is missing.")
    if (SOURCE, RDF.type, DCTERMS.BibliographicResource) not in graph:
        raise ValueError("The existing refinery reference is missing.")
    scope = (HERE / "scope.txt").read_text(encoding="utf-8").strip()
    graph.add((WATER_AND_WASTE, SKOS.scopeNote, Literal(scope, lang="en")))
    graph.add((WATER_AND_WASTE, DCTERMS.source, SOURCE))
    graph.add((WATER_AND_WASTE, SKOS.changeNote, Literal("B253 clarifies wastewater treatment under DSBP-DEC-0392.", lang="en")))
    approved.add("DSBP-P-000732")
    return graph, rows, approved, terms, sources, facts, removals, table


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    WRITER["output_arguments"](parser)
    WRITER["write_outputs"](build(), parser.parse_args(), canonical_end=True)
