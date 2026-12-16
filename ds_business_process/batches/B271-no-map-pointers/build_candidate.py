"""Remove the Core description's pointer to the migration map, which does not ship (DSBP-DEC-0431, item 5)."""

import argparse
import json
from pathlib import Path
import runpy
import sys

from rdflib import Literal, URIRef

HERE = Path(__file__).resolve().parent
if __name__ == "__main__":
    sys.path.insert(0, str(HERE.parents[2]))

PREVIOUS = runpy.run_path(str(HERE.parent / "B270-history-out-of-graph/build_candidate.py"))
WRITER = PREVIOUS["WRITER"]
TERMS = PREVIOUS["TERMS"]


def rewrite(graph):
    """Apply the reviewed rewrites and return the terms they changed."""
    rules = json.loads((HERE / "core-literals.json").read_text(encoding="utf-8"))
    changed = set()
    for row in rules["rewrite"]:
        subject, predicate = URIRef(row["subject"]), URIRef(row["property"])
        before = Literal(row["before"], lang="en")
        if (subject, predicate, before) not in graph:
            raise ValueError(f"The reviewed text changed on {subject}.")
        graph.remove((subject, predicate, before))
        graph.add((subject, predicate, Literal(row["after"], lang="en")))
        changed.add(subject)
    return changed


def build():
    graph, rows, approved, terms, sources, facts, removals, table = PREVIOUS["build"]()
    changed = rewrite(graph)
    approved_terms = {str(s) if not str(s).startswith(str(TERMS)) else str(s).rsplit("/", 1)[-1] for s in changed}
    return graph, rows, approved | approved_terms, terms, sources, facts, removals, table


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    WRITER["output_arguments"](parser)
    arguments = parser.parse_args(argv)
    WRITER["write_outputs"](build(), arguments, canonical_end=True)


if __name__ == "__main__":
    main()
