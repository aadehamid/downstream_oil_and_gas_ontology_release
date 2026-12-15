"""Move the predecessor's working history out of Core into the migration records (DSBP-DEC-0427)."""

import argparse
import csv
import json
from pathlib import Path
import re
import runpy
import sys

from rdflib import Literal, URIRef
from rdflib.namespace import DCTERMS, SKOS

HERE = Path(__file__).resolve().parent
if __name__ == "__main__":
    sys.path.insert(0, str(HERE.parents[2]))

PREVIOUS = runpy.run_path(str(HERE.parent / "B269-company-neutral-text/build_candidate.py"))
WRITER = PREVIOUS["WRITER"]
TERMS = PREVIOUS["TERMS"]
HISTORY_FILE = HERE.parents[1] / "migration/core-history-notes.csv"
HISTORY_COLUMNS = ("subject", "property", "value", "language")
MODULE_HISTORY_FILE = HERE.parents[1] / "migration/module-history-notes.csv"
MODULE_HISTORY_COLUMNS = ("module", *HISTORY_COLUMNS)
# The modules whose reviewed patch in this batch removes or rewrites a literal.
MODULES = ("kpi", "lane", "organization", "party", "system", "value-stream")
# Notes that record how the predecessor and this build reached a statement, not what a term means.
HISTORY_PROPERTIES = PREVIOUS["HISTORY_PROPERTIES"]
# A property's citation of the predecessor's own modelling records or reviewers.
INTERNAL_CITATION = re.compile(r"1\.2's|subject matter expert|^the decision of ")


def history_row(subject, predicate, value):
    # A blank node has no stable name, so a row could not say which term the note left.
    if not isinstance(subject, URIRef):
        raise ValueError(f"The history files keep notes of named terms only, not of {subject!r}.")
    # The files keep a value and its language. Every note that leaves is a language-tagged string, so no datatype
    # is lost; anything else stops the build rather than being kept without its type.
    if not isinstance(value, Literal) or not value.language or value.datatype is not None:
        raise ValueError(f"The history files keep language-tagged text only, not {value!r} on {subject}.")
    return {"subject": str(subject), "property": str(predicate), "value": str(value), "language": value.language}


def remove_history(graph):
    """Remove the history notes and the citations of the predecessor's own records, rewrite the source comments and
    the definition that cite its records, and return what left as rows for the migration file."""
    removed = []
    for predicate in HISTORY_PROPERTIES:
        for subject, value in list(graph.subject_objects(predicate)):
            removed.append(history_row(subject, predicate, value))
            graph.remove((subject, predicate, value))
    for subject, value in list(graph.subject_objects(DCTERMS.bibliographicCitation)):
        if INTERNAL_CITATION.search(str(value)):
            removed.append(history_row(subject, DCTERMS.bibliographicCitation, value))
            graph.remove((subject, DCTERMS.bibliographicCitation, value))
    rules = json.loads((HERE / "core-literals.json").read_text(encoding="utf-8"))
    for row in rules["rewrite"]:
        subject, predicate = URIRef(row["subject"]), URIRef(row["property"])
        before = Literal(row["before"], lang="en")
        if (subject, predicate, before) not in graph:
            raise ValueError(f"The reviewed text changed on {subject}.")
        graph.remove((subject, predicate, before))
        graph.add((subject, predicate, Literal(row["after"], lang="en")))
        removed.append(history_row(subject, predicate, before))
    for row in rules["remove"]:
        triple = (URIRef(row["subject"]), URIRef(row["property"]), Literal(row["before"], lang="en"))
        if triple not in graph:
            raise ValueError(f"The reviewed text changed on {row['subject']}.")
        graph.remove(triple)
        removed.append(history_row(*triple))
    return sorted(removed, key=lambda row: tuple(row.values()))


def build_with_history():
    """The candidate, and the history notes it removes, which the migration file keeps."""
    graph, rows, approved, terms, sources, facts, removals, table = PREVIOUS["build"]()
    removed = remove_history(graph)
    changed = {URIRef(row["subject"]) for row in removed}
    approved_terms = {str(s) if not str(s).startswith(str(TERMS)) else str(s).rsplit("/", 1)[-1] for s in changed}
    return (graph, rows, approved | approved_terms, terms, sources, facts, removals, table), removed


def build():
    return build_with_history()[0]


def write_history(removed, path=HISTORY_FILE):
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=HISTORY_COLUMNS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(removed)


def module_history():
    """The literals each module's patch in this batch removes or rewrites, as rows for the migration file. Each
    module is replayed from its predecessor's build through B269 and through this batch, and the two are compared."""
    from rdflib import Graph
    from rdflib.compare import graph_diff, to_isomorphic

    from ds_business_process.validation import replay_structural_annotations as replays

    rows = []
    for module in MODULES:
        relative = Path(f"ontology/{module}/{module}.ttl")
        outputs, paths = replays.predecessor_outputs(module)
        before = replays.replay(module, outputs, paths, through="B269-company-neutral-text")[relative]
        after = replays.replay(module, outputs, paths, through=HERE.name)[relative]
        _, gone, _ = graph_diff(to_isomorphic(Graph().parse(data=before, format="turtle")),
                                to_isomorphic(Graph().parse(data=after, format="turtle")))
        rows += [{"module": module, **history_row(*triple)} for triple in gone]
    return sorted(rows, key=lambda row: tuple(row.values()))


def write_module_history(rows, path=MODULE_HISTORY_FILE):
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=MODULE_HISTORY_COLUMNS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def main(argv=None, history_path=HISTORY_FILE, module_history_path=MODULE_HISTORY_FILE):
    """Build everything first, then write, so a build that stops leaves every file as it was."""
    parser = argparse.ArgumentParser(description=__doc__)
    WRITER["output_arguments"](parser)
    arguments = parser.parse_args(argv)
    result, removed = build_with_history()
    module_rows = module_history()
    WRITER["write_outputs"](result, arguments, canonical_end=True)
    write_history(removed, history_path)
    write_module_history(module_rows, module_history_path)


if __name__ == "__main__":
    main()
