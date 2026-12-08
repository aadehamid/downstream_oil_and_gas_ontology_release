"""Apply the reviewed safety reporting boundaries to Core."""

import argparse
from pathlib import Path
import runpy

from rdflib import Graph, Literal, URIRef
from rdflib.namespace import DCTERMS, SKOS

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
PREVIOUS = runpy.run_path(str(HERE.parent / "B176-internal-marketing-strategy/build_candidate.py"))
PROCESS = PREVIOUS["PROCESS"]
PARENT = PROCESS["DSBP-P-000678"]
DECISION = "DSBP-DEC-0314"

OSHA = URIRef("https://www.govinfo.gov/content/pkg/CFR-2025-title29-vol5/pdf/CFR-2025-title29-vol5-sec1904-31.pdf")
GRI = URIRef("https://www.globalreporting.org/pdf.ashx?id=12565&page=1")
API = URIRef(
    "https://www.api.org/-/media/files/oil-and-natural-gas/refining/"
    "process%20safety/api-guide-to-report-pses-2022.pdf"
)
OCCUPATIONAL = PROCESS["DSBP-P-000729"]
PROCESS_SAFETY = PROCESS["DSBP-P-000716"]
REPORTING = PROCESS["DSBP-P-000715"]
SCOPES = {
    OCCUPATIONAL: (
        "Under U.S. OSHA recordkeeping rules, an employer records qualifying cases for its payroll "
        "employees and workers it supervises day to day. Employers should coordinate to record each "
        "case once. For GRI 403-9 disclosures, distinguish employees from other workers whose work "
        "or workplace the organization controls. Keep each scheme's cases, people, hours and reporting period aligned.",
        (OSHA, GRI),
    ),
    PROCESS_SAFETY: (
        "Classify process safety events under the applicable scheme. Check the responsible party and "
        "process boundary before applying the API guide's informative adaptations for petroleum pipeline "
        "and terminal operations or for retail service stations.",
        (API,),
    ),
    REPORTING: (
        "Check the applicable legal filing obligation and use the records from the responsible function. "
        "The occupational log and its recording employer follow the applicable recordkeeping rule. "
        "A process safety classification or sustainability disclosure does not by itself establish a regulatory filing obligation.",
        (OSHA, GRI),
    ),
}


def build():
    graph, rows, approved, terms, sources, facts, removals, table = PREVIOUS["build"]()
    source_tools = PREVIOUS["PREVIOUS"]["PREVIOUS"]["SOURCE_TOOLS"]
    for record in source_tools["READ_SOURCES"](HERE / "sources.csv").values():
        source_tools["ADD_SOURCE"](graph, record)

    # Keep the existing source identity and bibliographic values from the KPI module.
    kpi = Graph().parse(PROJECT / "ontology/kpi/kpi.ttl")
    api_record = list(kpi.triples((API, None, None)))
    if not api_record:
        raise ValueError("Expected the API guide bibliography in KPI.")
    for triple in api_record:
        graph.add(triple)

    for process, (scope, references) in SCOPES.items():
        if set(graph.objects(process, SKOS.broader)) != {PARENT}:
            raise ValueError(f"Expected an Environment, Health & Safety child: {process}")
        graph.add((process, SKOS.scopeNote, Literal(scope, lang="en")))
        graph.add((process, SKOS.changeNote, Literal(f"B182 records reporting scope under {DECISION}.", lang="en")))
        for reference in references:
            graph.add((process, DCTERMS.source, reference))
        for mapping in rows:
            if mapping["new_iri"] == str(process):
                mapping["note"] += f"; recorded safety reporting scope ({DECISION})"

    return graph, rows, approved | {str(OSHA), str(GRI), str(API)}, terms, sources, facts, removals, table


if __name__ == "__main__":
    writer = runpy.run_path(str(HERE.parent / "B42-logistics-operations/build_candidate.py"))
    parser = argparse.ArgumentParser(description=__doc__)
    writer["output_arguments"](parser)
    writer["write_outputs"](build(), parser.parse_args(), canonical_end=True)
