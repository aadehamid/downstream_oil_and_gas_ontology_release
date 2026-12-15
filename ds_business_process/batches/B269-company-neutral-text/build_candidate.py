"""Rewrite Core's literals without the predecessor's tools, teams, review batches and company names (DSBP-DEC-0427)."""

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

PREVIOUS = runpy.run_path(str(HERE.parent / "B268-core-source-identity/build_candidate.py"))
WRITER = PREVIOUS["WRITER"]
TERMS = PREVIOUS["TERMS"]
# Notes that record how the predecessor and this build reached a statement. They keep their wording here, apart from
# the names of the predecessor's tools and teams; a later batch takes them out of the graph.
HISTORY_PROPERTIES = (SKOS.changeNote, SKOS.editorialNote, DCTERMS.provenance)
# Literals that cite a public source keep their wording: a title may contain "B200" as a form name.
CITATION_PROPERTIES = (DCTERMS.title, DCTERMS.publisher, DCTERMS.identifier, DCTERMS.hasVersion,
                       DCTERMS.bibliographicCitation)
OLD_CODE = re.compile(r"\bCM-\d+(?:-\d+)*\b")

# References to the predecessor's review batches inside scope notes and flows. Each pattern removes the batch number
# and keeps the rule it names, so "per the batch 04 boundary" reads "per the boundary".
NUMBER = r"\d+(?:\s*(?:[-/]|and)\s*\d+)*"
BATCH = rf"batch(?:es)? {NUMBER}(?: Q\d+)?"
BATCH_REFERENCES = (
    (re.compile(rf"\s*\((?:1\.2's )?review {BATCH}\)"), ""),
    (re.compile(rf"\s*\({BATCH}(?: [\w-]+){{0,4}}\)"), ""),
    (re.compile(rf"\s*(?:,|—|-)\s*(?:per |under )?(?:the )?{BATCH}(?: [\w-]+){{0,4}}(?=\))"), ""),
    (re.compile(rf"\s*(?:,\s*)?per {BATCH}(?=[.;,)])"), ""),
    (re.compile(rf" (?:recorded|established) in {BATCH}"), ""),
    (re.compile(rf"\b{BATCH}'s "), ""),
    (re.compile(rf"\bthe {BATCH} "), "the "),
    (re.compile(rf"\b{BATCH} "), ""),
)


def read_rules():
    return json.loads((HERE / "core-literals.json").read_text(encoding="utf-8"))


def old_codes():
    with (HERE.parents[1] / "migration/core-process-map.csv").open(encoding="utf-8", newline="") as stream:
        return {row["baseline_iri"].rsplit("/", 1)[-1]: row["new_iri"].rsplit("/", 1)[-1]
                for row in csv.DictReader(stream) if row["new_iri"]}


def replaced(text, replacements):
    for old, new in replacements:
        text = text.replace(old, new)
    return text


def neutral_text(text, replacements, codes):
    text = replaced(text, replacements)
    for pattern, new in BATCH_REFERENCES:
        text = pattern.sub(new, text)
    text = OLD_CODE.sub(lambda match: codes[match.group(0)], text)
    return re.sub(r"  +", " ", text).replace(" ;", ";").replace(" ,", ",")


def neutralize(graph):
    """Rewrite the literals in place: the reviewed exact texts and the filings they quote, then the tool and team
    names everywhere, and the review batches and old process codes outside the history notes and cited sources."""
    rules = read_rules()
    codes = old_codes()
    for row in rules["exact"]:
        subject, predicate = URIRef(row["subject"]), URIRef(row["property"])
        before = Literal(row["before"], lang="en")
        if (subject, predicate, before) not in graph:
            raise ValueError(f"The reviewed text changed on {subject}.")
        graph.remove((subject, predicate, before))
        graph.add((subject, predicate, Literal(row["after"], lang="en")))
    # An example that quotes a filing without naming the company cites the filing it quotes.
    for row in rules["sources"]:
        source = URIRef(row["source"])
        if (source, DCTERMS.title, None) not in graph:
            raise ValueError(f"No source record for {source}.")
        graph.add((URIRef(row["subject"]), DCTERMS.source, source))
    replacements = [tuple(pair) for pair in rules["replace"]]
    for subject, predicate, value in list(graph):
        if not isinstance(value, Literal) or predicate in CITATION_PROPERTIES or value.datatype:
            continue
        if predicate in HISTORY_PROPERTIES:
            text = replaced(str(value), replacements)
        else:
            text = neutral_text(str(value), replacements, codes)
        if text != str(value):
            graph.remove((subject, predicate, value))
            graph.add((subject, predicate, Literal(text, lang=value.language)))


def build():
    graph, rows, approved, terms, sources, facts, removals, table = PREVIOUS["build"]()
    before = {s: set(graph.predicate_objects(s)) for s in set(graph.subjects()) if isinstance(s, URIRef)}
    neutralize(graph)
    changed = {s for s, statements in before.items() if set(graph.predicate_objects(s)) != statements}
    approved_terms = {str(s) if not str(s).startswith(str(TERMS)) else str(s).rsplit("/", 1)[-1] for s in changed}
    return graph, rows, approved | approved_terms, terms, sources, facts, removals, table


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    WRITER["output_arguments"](parser)
    WRITER["write_outputs"](build(), parser.parse_args(), canonical_end=True)
