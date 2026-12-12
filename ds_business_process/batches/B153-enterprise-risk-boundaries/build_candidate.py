"""Apply the approved enterprise and site risk responsibility boundaries."""

import argparse
import csv
from pathlib import Path
import runpy

from rdflib import Graph, Literal, URIRef
from rdflib.namespace import DCTERMS, RDF, SKOS

HERE = Path(__file__).resolve().parent
PRECEDING = runpy.run_path(str(HERE.parent / "B152-process-scope-clarifications/build_candidate.py"))
SHARED = PRECEDING["SHARED"]
PROCESS = SHARED["PROCESS"]
PARENT = PROCESS["DSBP-P-000711"]
SITE = PROCESS["DSBP-P-000146"]
GOVERNANCE = PROCESS["DSBP-P-000897"]
ASSESSMENT = PROCESS["DSBP-P-000898"]
STANDARD = URIRef("https://www.iso.org/standard/65694.html")
PREVIOUS_SITE_SCOPE = Literal(
    "It is part of Enterprise Risk Management, which sets the common way risks are assessed and reported across the company.",
    lang="en",
)
STALE_PROVENANCE = "The taxonomy holds no enterprise risk capability; this row must not be read as one."
HISTORICAL_PROVENANCE = "The 1.2 taxonomy had no separate enterprise risk capability."
PARENT_DEFINITION = (
    'Establish how the enterprise manages risk, assess and monitor enterprise exposure, and coordinate '
    'site business risk so the organization can act on risks to its objectives.'
)
PARENT_SCOPE = (
    'Includes Set Enterprise Risk Governance and Criteria, Assess and Monitor Enterprise Risks, and '
    'Coordinate Site Business Risk Management. The assigned site and specialist authorities retain risk '
    'treatment and controls.'
)
SITE_SCOPE_ADDITION = (
    'Use Set Enterprise Risk Governance and Criteria for the enterprise framework and Assess and Monitor '
    'Enterprise Risks for the assessment of combined enterprise exposure. Coordinate local inputs and '
    'follow-up under the assigned site arrangements.'
)
GOVERNANCE_SCOPE = (
    'Top management is accountable for managing risk. Oversight bodies are accountable for overseeing '
    'risk management. Set criteria for the amount and type of risk the organization may or may not take '
    'in pursuit of its objectives. Define how to evaluate risk significance. Review the criteria as '
    'obligations and context change. Use Assess and Monitor Enterprise Risks to apply the criteria to '
    'enterprise exposure.'
)
ASSESSMENT_SCOPE = (
    'Identify and assess significant or emerging risks at enterprise level, including risks that arise '
    'across sites or domains. Consider how risks interact. Aggregate relevant site and specialist '
    'assessments as inputs and evaluate enterprise exposure against the criteria set by Set Enterprise '
    'Risk Governance and Criteria. Coordinate Site Business Risk Management coordinates local assessment '
    'and follow-up. Site and specialist risk owners retain treatment and controls. Independent assurance '
    'is outside this process.'
)


def apply(graph, approved):
    if set(graph.subjects(SKOS.broader, PARENT)) != {SITE, GOVERNANCE, ASSESSMENT}:
        raise ValueError("Expected the three reviewed Enterprise Risk Management children.")
    if (STANDARD, RDF.type, DCTERMS.BibliographicResource) not in graph:
        raise ValueError("Expected the registered ISO 31000 source.")
    if (SITE, SKOS.scopeNote, PREVIOUS_SITE_SCOPE) not in graph:
        raise ValueError("Expected the existing site-to-enterprise scope statement.")
    provenance = graph.value(SITE, DCTERMS.provenance, any=False)
    if not isinstance(provenance, Literal) or not str(provenance).endswith(STALE_PROVENANCE):
        raise ValueError("Expected the original site risk provenance note.")

    updates = {
        ("DSBP-P-000711", "definition"): PARENT_DEFINITION,
        ("DSBP-P-000711", "scopeNote"): PARENT_SCOPE,
        ("DSBP-P-000897", "scopeNote"): GOVERNANCE_SCOPE,
        ("DSBP-P-000898", "scopeNote"): ASSESSMENT_SCOPE,
    }
    with (HERE / "prior-text.csv").open(newline="", encoding="utf-8") as stream:
        reader = csv.DictReader(stream, strict=True)
        if reader.fieldnames != ["notation", "field", "text"]:
            raise ValueError("Unexpected prior risk scope columns.")
        rows = list(reader)
    expected = {(row["notation"], row["field"]): row["text"] for row in rows}
    if len(expected) != len(rows) or expected.keys() != updates.keys():
        raise ValueError("The prior risk scope roster differs.")
    scheme = SHARED["AUTHORITY"]["core_scheme"](graph)
    changes = []
    for (notation, field), revised in updates.items():
        node, predicate = PROCESS[notation], SKOS[field]
        SHARED["AUTHORITY"]["process_identity"](graph, node, scheme)
        if (notation not in approved or SHARED["AUTHORITY"]["deprecated"](graph, node)
                or set(graph.objects(node, predicate)) != {Literal(expected[notation, field], lang="en")}):
            raise ValueError(f"The approved predecessor risk text differs for {notation} {field}.")
        changes.append((node, predicate, Literal(revised, lang="en")))
    for change in changes:
        graph.set(change)
    graph.remove((SITE, SKOS.scopeNote, PREVIOUS_SITE_SCOPE))
    graph.add((SITE, SKOS.scopeNote, Literal(f"{PREVIOUS_SITE_SCOPE} {SITE_SCOPE_ADDITION}", lang="en")))
    graph.set((SITE, DCTERMS.provenance, Literal(
        str(provenance).removesuffix(STALE_PROVENANCE) + HISTORICAL_PROVENANCE, lang=provenance.language
    )))
    for concept in (GOVERNANCE, ASSESSMENT):
        graph.add((concept, DCTERMS.source, STANDARD))
    for concept in (PARENT, SITE, GOVERNANCE, ASSESSMENT):
        graph.add((concept, SKOS.changeNote, Literal("DSBP-DEC-0270 clarifies risk responsibilities.", lang="en")))


def build():
    graph, *release_data = PRECEDING["build"]()
    apply(graph, release_data[1])
    return (graph, *release_data)


if __name__ == "__main__":
    previous = runpy.run_path(str(SHARED["PREVIOUS"]))
    writer = runpy.run_path(str(previous["MARKET"]))["tools"]()._previous_batch()
    parser = argparse.ArgumentParser(description=__doc__)
    writer.output_arguments(parser)
    writer.write_outputs(build(), parser.parse_args(), canonical_end=True)
