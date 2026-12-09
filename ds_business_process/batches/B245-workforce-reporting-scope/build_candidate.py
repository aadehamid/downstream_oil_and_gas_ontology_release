"""Apply the approved workforce reporting scope and citations."""

import argparse
from pathlib import Path
import runpy
import sys

from rdflib import Literal, Namespace, URIRef
from rdflib.namespace import DCTERMS, RDF, SKOS


HERE = Path(__file__).resolve().parent
if __name__ == "__main__":
    sys.path.insert(0, str(HERE.parents[2]))

PREVIOUS = runpy.run_path(str(HERE.parent / "B240-continuous-operating-mode/build_candidate.py"))
WRITER = PREVIOUS["WRITER"]
SOURCE_TOOLS = PREVIOUS["SOURCE_TOOLS"]
PROCESS = Namespace("https://w3id.org/ds-bp/ontology/process/")
WORKFORCE = PROCESS["DSBP-P-000784"]
GRI_SAFETY = URIRef("https://www.globalreporting.org/pdf.ashx?id=12565&page=1")
OLD_SCOPE = Literal(
    "Human Resources supplies the workforce content of the annual report's human capital description; "
    "Finance's statutory reporting files the report.", lang="en",
)
SCOPE = Literal(
    "For each disclosure, record the reporting entity, worker population, counting method and reporting period. "
    "Distinguish employees from any separately reported workers who are not employees. "
    "Use the applicable reporting rule to determine who is included, including control of the work or the workplace "
    "where the rule uses those criteria. Human Resources supplies the workforce content of the annual report's "
    "human capital description. Finance's statutory reporting files the report. Site safety and supplier "
    "management stay with their assigned processes.", lang="en",
)


def apply_workforce_scope(graph):
    if (
        graph.value(WORKFORCE, SKOS.scopeNote, any=False) != OLD_SCOPE
        or graph.value(WORKFORCE, SKOS.broader, any=False) != PROCESS["DSBP-P-000680"]
        or (GRI_SAFETY, RDF.type, DCTERMS.BibliographicResource) not in graph
    ):
        raise ValueError("Expected the reviewed workforce scope and placement and the existing GRI 403 source.")
    records = SOURCE_TOOLS["READ_SOURCES"](HERE / "sources.csv")
    general = SOURCE_TOOLS["ADD_SOURCE"](graph, records["gri-2-general-disclosures-2021"])
    graph.set((WORKFORCE, SKOS.scopeNote, SCOPE))
    graph.add((WORKFORCE, DCTERMS.source, general))
    graph.add((WORKFORCE, DCTERMS.source, GRI_SAFETY))
    return {str(WORKFORCE), str(general), str(GRI_SAFETY)}


def build():
    graph, rows, approved, terms, sources, facts, removals, table = PREVIOUS["build"]()
    approved.update(apply_workforce_scope(graph))
    return graph, rows, approved, terms, sources, facts, removals, table


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    WRITER["output_arguments"](parser)
    WRITER["write_outputs"](build(), parser.parse_args(), canonical_end=True)
