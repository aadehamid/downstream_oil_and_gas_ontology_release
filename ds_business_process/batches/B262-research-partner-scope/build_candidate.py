"""Generalize the research collaboration and contractual authority boundary."""

import argparse
from pathlib import Path
import runpy
import sys

from rdflib import Literal, URIRef
from rdflib.namespace import DCTERMS, SKOS

HERE = Path(__file__).resolve().parent
if __name__ == "__main__":
    sys.path.insert(0, str(HERE.parents[2]))

PREVIOUS = runpy.run_path(str(HERE.parent / "B261-canonical-fact-definitions/build_candidate.py"))
WRITER = PREVIOUS["WRITER"]
READ_SOURCES = runpy.run_path(str(HERE.parent / "B48-refining-depth/build_candidate.py"))["read_sources"]
ADD_SOURCE = runpy.run_path(str(HERE.parent / "B46-transport-lanes/build_candidate.py"))["add_source"]
TERMS = PREVIOUS["TERMS"]
ID = "DSBP-P-000520"
TERM = TERMS[f"process/{ID}"]
PARENT = TERMS["process/DSBP-P-000517"]
OLD_DEFINITION = Literal(
    "Collaborate with external research partners — universities, institutes, suppliers, and technology providers — "
    "on research and development of mutual interest, under agreements Legal executes and the IP framework governs.",
    lang="en",
)
REPLACEMENTS = (
    (
        "operating joint work under Legal-executed agreements sourced through Procurement (batch 25 boundary)",
        "conducting joint work under agreements executed by the assigned contractual authority",
    ),
    (
        "Partner selection and contracting follow Procurement and Legal; IP allocation positions are business input to Legal's drafting.",
        "Follow applicable partner selection and contracting controls. Refer selection and contracting decisions to the assigned authorities. "
        "Provide proposed intellectual-property positions to the function responsible for legal terms.",
    ),
    (
        "Excludes partner contracting and agreement execution (Procurement, Legal); IP legal terms (Legal); "
        "the research/development work governance (DSBP-P-000500, DSBP-P-000502).",
        "Excludes contracting decisions and agreement execution, decisions on legal intellectual-property terms, "
        "and research and development governance (DSBP-P-000500, DSBP-P-000502).",
    ),
    (
        "Out of scope: Contracting/agreement execution (Procurement, Legal) | IP legal terms (Legal) | "
        "research/development governance (DSBP-P-000500, DSBP-P-000502)",
        "Out of scope: Contracting decisions and agreement execution | decisions on legal intellectual-property terms | "
        "research and development governance (DSBP-P-000500, DSBP-P-000502)",
    ),
)


def build():
    graph, rows, approved, terms, sources, facts, removals, table = PREVIOUS["build"]()
    if (
        (TERM, SKOS.broader, PARENT) not in graph
        or any(graph.objects(TERM, TERMS.businessDomain))
        or set(graph.objects(TERM, SKOS.definition)) != {OLD_DEFINITION}
    ):
        raise ValueError("Expected the approved research collaboration and open domain classification.")
    scope = str(graph.value(TERM, SKOS.scopeNote, any=False))
    for before, after in REPLACEMENTS:
        if scope.count(before) != 1:
            raise ValueError(f"The prior research collaboration scope changed: {before}")
        scope = scope.replace(before, after)

    records = READ_SOURCES(HERE / "sources.csv")
    urls = {r["url"] for r in records.values()}
    if len(urls) != 3 or urls & approved or graph.all_nodes() & {URIRef(url) for url in urls}:
        raise ValueError("Expected three new operator sources for research collaboration.")
    for record in records.values():
        graph.add((TERM, DCTERMS.source, ADD_SOURCE(graph, record)))
    definition = (HERE / "definition.txt").read_text(encoding="utf-8").strip()
    graph.set((TERM, SKOS.definition, Literal(definition, lang="en")))
    graph.set((TERM, SKOS.scopeNote, Literal(scope, lang="en")))
    graph.add((TERM, SKOS.changeNote, Literal("B262 clarifies the research collaboration scope under DSBP-DEC-0402.", lang="en")))
    return graph, rows, approved | urls | {ID}, terms, sources, facts, removals, table


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    WRITER["output_arguments"](parser)
    WRITER["write_outputs"](build(), parser.parse_args(), canonical_end=True)
