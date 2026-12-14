"""Give the working Core the release identity that packaging gave only its staged copy, as issued in 1.0.0."""

import argparse
from pathlib import Path
import runpy
import sys

from rdflib.namespace import SKOS

HERE = Path(__file__).resolve().parent
if __name__ == "__main__":
    sys.path.insert(0, str(HERE.parents[2]))

PREVIOUS = runpy.run_path(str(HERE.parent / "B263-collaboration-agreement-authority/build_candidate.py"))
WRITER = PREVIOUS["WRITER"]
TERMS = PREVIOUS["TERMS"]
IDENTITY = runpy.run_path(str(HERE / "release_identity.py"))
RELEASE_HEADER = IDENTITY["RELEASE_HEADER"]
DECISION_OWNER = IDENTITY["DECISION_OWNER"]
WORKING_RIGHTS = IDENTITY["WORKING_RIGHTS"]
give_release_identity = IDENTITY["give_release_identity"]


def build():
    graph, rows, approved, terms, sources, facts, removals, table = PREVIOUS["build"]()
    give_release_identity(graph)
    # Every process's scheme link moved with the header, so V3 needs each process approved.
    moved = set(graph.subjects(SKOS.inScheme, RELEASE_HEADER)) | set(graph.subjects(SKOS.topConceptOf, RELEASE_HEADER))
    approved_terms = {str(term).rsplit("/", 1)[-1] for term in moved | {DECISION_OWNER}}
    return graph, rows, approved | approved_terms, terms, sources, facts, removals, table


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    WRITER["output_arguments"](parser)
    WRITER["write_outputs"](build(), parser.parse_args(), canonical_end=True)
