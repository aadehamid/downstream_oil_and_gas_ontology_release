"""Apply the approved definition and scope of the product development grouping."""

import argparse
from pathlib import Path
import runpy

from rdflib import Literal, URIRef
from rdflib.namespace import DCTERMS, SKOS

HERE = Path(__file__).resolve().parent
PREVIOUS = runpy.run_path(str(HERE.parent / "B174-market-sensing-definition/build_candidate.py"))
PROCESS = PREVIOUS["PREVIOUS"]["PROCESS"]
IDENTIFIER = "DSBP-P-000492"
TERM = PROCESS[IDENTIFIER]
LICENSING = PROCESS["DSBP-P-000505"]
DECISION = "DSBP-DEC-0305"
PRIOR_DEFINITION = Literal(
    "New product & service development process details step-by-step procedure to do feasibility study for a new "
    "product and conceptualize it, defines vision based on market need and developed implementation plan, and "
    "manages R&D collaboration, licensing & IP, and lifecycle management.",
    lang="en",
)
DEFINITION = Literal(
    "Guide innovation for downstream products and services. Set research and development priorities, evaluate "
    "concepts, and develop and qualify new or improved offerings. Coordinate research partnerships and the business "
    "work for technology licensing and intellectual assets. Assess existing offerings and research initiatives to "
    "recommend development, change or retirement.",
    lang="en",
)
SCOPE = Literal(
    "Includes Visioning And Implementation Planning, Concept & Feasibility Study, Product & Service Development, "
    "Manage Licensing & IP, Lifecycle Management, and R&D Collaboration. Marketing designs offers and routes to "
    "market. Legal & External Affairs handles legal work on intellectual property. The assigned operating processes "
    "run assets and deliver established products and services. Development can prepare evidence for qualification. "
    "External approval and investment, licensing and lifecycle decisions stay with the assigned authorities.",
    lang="en",
)
EXISTING_SUPPORT = (
    (PROCESS["DSBP-P-000495"], "shell.com/what-we-do/technology-and-innovation/shell-techxplorer-digest/"),
    (PROCESS["DSBP-P-000503"], "lubmarine.totalenergies.com/blog/services/early-focus-lubmarine-revamped-range-services"),
)


def build():
    graph, rows, approved, terms, sources, facts, removals, table = PREVIOUS["build"]()
    matches = [row for row in rows if row["new_iri"] == str(TERM)]
    if (
        IDENTIFIER not in approved or len(matches) != 1 or DECISION in matches[0]["note"]
        or set(graph.objects(TERM, SKOS.definition)) != {PRIOR_DEFINITION}
        or any(graph.objects(TERM, SKOS.scopeNote))
        or any(graph.objects(TERM, DCTERMS.source))
    ):
        raise ValueError("Expected the approved preceding product development grouping.")

    source_tools = PREVIOUS["SOURCE_TOOLS"]
    records = source_tools["READ_SOURCES"](HERE / "sources.csv")
    addresses = {row["url"] for row in records.values()}
    if len(addresses) != 3 or addresses & approved or {URIRef(url) for url in addresses} & graph.all_nodes():
        raise ValueError("Expected three new product development sources.")
    existing = []
    for term, prefix in EXISTING_SUPPORT:
        source, = (iri for iri in graph.objects(term, DCTERMS.source) if str(iri).startswith("https://" + prefix))
        existing.append(source)

    graph.set((TERM, SKOS.definition, DEFINITION))
    graph.add((TERM, SKOS.scopeNote, SCOPE))
    graph.add((TERM, SKOS.changeNote, Literal(f"B175 updates the definition and scope under {DECISION}.", lang="en")))
    for record in records.values():
        graph.add((TERM, DCTERMS.source, source_tools["ADD_SOURCE"](graph, record)))
    for source in existing:
        graph.add((TERM, DCTERMS.source, source))

    for predicate in (SKOS.definition, SKOS.scopeNote, SKOS.note):
        before = graph.value(LICENSING, predicate, any=False)
        if not isinstance(before, Literal) or "Legal & Corporate Communications" not in before:
            raise ValueError("Expected the former legal area name in the approved licensing boundary.")
        graph.set((LICENSING, predicate, Literal(
            str(before).replace("Legal & Corporate Communications", "Legal & External Affairs"),
            lang=before.language,
        )))

    matches[0]["note"] += f"; defined the product and service development grouping ({DECISION})"
    return graph, rows, approved | addresses, terms, sources, facts, removals, table


if __name__ == "__main__":
    writer = runpy.run_path(str(HERE.parent / "B42-logistics-operations/build_candidate.py"))
    parser = argparse.ArgumentParser(description=__doc__)
    writer["output_arguments"](parser)
    writer["write_outputs"](build(), parser.parse_args(), canonical_end=True)
