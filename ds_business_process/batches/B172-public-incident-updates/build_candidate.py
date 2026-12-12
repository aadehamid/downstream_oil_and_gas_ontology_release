"""Apply the approved public incident update scope and citations."""

import argparse
from pathlib import Path
import runpy
import sys

from rdflib import Literal, Namespace, URIRef
from rdflib.namespace import DCTERMS, SKOS

HERE = Path(__file__).resolve().parent

sys.path.insert(0, str(HERE.parents[1] / "validation"))
from dsbp_checks import BASELINE_CORE, load, read_map
from packaged_core import ARCHIVE_MAP, prune_archived_stubs

PROCESS = Namespace("https://w3id.org/ds-bp/ontology/process/")
PREVIOUS = runpy.run_path(str(HERE.parent / "B171-ngl-fractionation/build_candidate.py"))
READ_SOURCES = runpy.run_path(str(HERE.parent / "B48-refining-depth/build_candidate.py"))["read_sources"]
ADD_SOURCE = runpy.run_path(str(HERE.parent / "B46-transport-lanes/build_candidate.py"))["add_source"]
IDENTIFIER = "DSBP-P-000902"
TERM = PROCESS[IDENTIFIER]
PREVIOUS_END = "This scope leaves public incident updates for a separate decision."
APPROVED_END = (
    "Prepare and issue approved public status updates about incidents and recovery using information confirmed "
    "by the responsible functions. Emergency warnings, incident command and statutory filings follow their "
    "assigned authorities and processes."
)


def build():
    graph, rows, approved, terms, sources, facts, removals, table = PREVIOUS["build"]()
    prior_scope = graph.value(TERM, SKOS.scopeNote, any=False)
    if IDENTIFIER not in approved or not isinstance(prior_scope, Literal) or not str(prior_scope).endswith(PREVIOUS_END):
        raise ValueError("The prior public communications scope has changed.")

    records = READ_SOURCES(HERE / "sources.csv")
    urls = {row["url"] for row in records.values()}
    if len(urls) != 3 or urls & approved or graph.all_nodes() & {URIRef(url) for url in urls}:
        raise ValueError("Expected three new public incident update sources.")
    for record in records.values():
        graph.add((TERM, DCTERMS.source, ADD_SOURCE(graph, record)))

    updated = str(prior_scope).removesuffix(PREVIOUS_END) + APPROVED_END
    graph.set((TERM, SKOS.scopeNote, Literal(updated, lang=prior_scope.language)))
    graph.add((TERM, SKOS.changeNote, Literal(
        "B172 adds the public incident update scope under DSBP-DEC-0302.", lang="en",
    )))
    prune_archived_stubs(read_map(ARCHIVE_MAP), facts, load(BASELINE_CORE), graph)
    return graph, rows, approved | urls, terms, sources, facts, removals, table


if __name__ == "__main__":
    writer = runpy.run_path(str(HERE.parent / "B42-logistics-operations/build_candidate.py"))
    parser = argparse.ArgumentParser(description=__doc__)
    writer["output_arguments"](parser)
    writer["write_outputs"](build(), parser.parse_args(), canonical_end=True)
