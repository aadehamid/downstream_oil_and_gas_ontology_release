"""Document the handoff from trading market risk to enterprise assessment."""

import argparse
from pathlib import Path
import runpy
import sys

from rdflib import Literal, Namespace, URIRef
from rdflib.namespace import DCTERMS, RDF, SKOS


HERE = Path(__file__).resolve().parent
if __name__ == "__main__":
    sys.path.insert(0, str(HERE.parents[2]))

PREVIOUS = runpy.run_path(str(HERE.parent / "B229-financial-reporting-scope/build_candidate.py"))
WRITER = PREVIOUS["WRITER"]
SOURCE_TOOLS = PREVIOUS["SOURCE_TOOLS"]
PROCESS = Namespace("https://w3id.org/ds-bp/ontology/process/")
AUDIT_SOURCE = URIRef("https://www.theiia.org/globalassets/site/about-us/advocacy/three-lines-model-updated.pdf")
ENTERPRISE = PROCESS["DSBP-P-000898"]
MARKET = PROCESS["DSBP-P-000279"]
SCOPES = {
    ENTERPRISE: Literal(
        "Consider relevant trading market risk exposures in the enterprise assessment. "
        "Trading-book risk monitoring, limit administration and market-risk controls remain with the assigned "
        "Market Risk Management processes. Independent internal audit assesses governance and risk management "
        "within its assurance remit.",
        lang="en",
    ),
    MARKET: Literal(
        "Provide relevant exposure and escalation information for enterprise assessment under the reporting "
        "and escalation expectations set by Set Enterprise Risk Governance and Criteria (DSBP-P-000897).",
        lang="en",
    ),
}


def apply_scopes(graph):
    if (AUDIT_SOURCE, RDF.type, DCTERMS.BibliographicResource) not in graph:
        raise ValueError("Expected the registered IIA Three Lines Model bibliography.")
    source_rows = SOURCE_TOOLS["READ_SOURCES"](HERE / "sources.csv")
    shell = SOURCE_TOOLS["ADD_SOURCE"](graph, source_rows["shell-2024-enterprise-and-trading-risk"])
    for process, scope in SCOPES.items():
        if (process, RDF.type, SKOS.Concept) not in graph:
            raise ValueError(f"Expected existing risk process {process}.")
        graph.add((process, SKOS.scopeNote, scope))
        graph.add((process, SKOS.changeNote, Literal("B230 clarifies the trading risk handoff under DSBP-DEC-0372.", lang="en")))
        graph.add((process, DCTERMS.source, shell))
    graph.add((ENTERPRISE, DCTERMS.source, AUDIT_SOURCE))
    return {str(resource) for resource in {*SCOPES, shell}}


def build():
    graph, rows, approved, terms, sources, facts, removals, table = PREVIOUS["build"]()
    approved.update(apply_scopes(graph))
    return graph, rows, approved, terms, sources, facts, removals, table


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    WRITER["output_arguments"](parser)
    WRITER["write_outputs"](build(), parser.parse_args(), canonical_end=True)
