"""Apply the reviewed refinery plan authorization wording to five Core scope notes."""

import argparse
import csv
from hashlib import sha256
from pathlib import Path
import runpy
import sys

from rdflib import Literal, URIRef
from rdflib.namespace import SKOS

HERE = Path(__file__).resolve().parent
if __name__ == "__main__":
    sys.path.insert(0, str(HERE.parents[2]))

PREVIOUS = runpy.run_path(str(HERE.parent / "B196-renewable-fuel-transfer-evidence/build_candidate.py"))
WRITER = PREVIOUS["WRITER"]
PHRASES = HERE / "approved-scope-clauses.csv"
REVIEWED_SHA256 = "9076a5188e48792d1d0bc22076777a4b9ad8dda33599b94fb818171071d4c235"


def apply_scope(graph):
    """Match each approved old phrase exactly once on its named process."""
    content = PHRASES.read_text(encoding="utf-8")
    if sha256(content.encode("utf-8")).hexdigest() != REVIEWED_SHA256:
        raise ValueError("Refinery approval wording differs from the reviewed clauses.")
    for row in csv.DictReader(content.splitlines()):
        term = URIRef(row["process_iri"])
        note = graph.value(term, SKOS.scopeNote, any=False)
        old = row["old_phrase"]
        if not isinstance(note, Literal) or str(note).count(old) != 1:
            raise ValueError(f"Expected one reviewed approval phrase in {term}.")
        updated = Literal(str(note).replace(old, row["proposed_phrase"]), lang=note.language, datatype=note.datatype)
        graph.set((term, SKOS.scopeNote, updated))


def build():
    result = PREVIOUS["build"]()
    apply_scope(result[0])
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    WRITER["output_arguments"](parser)
    WRITER["write_outputs"](build(), parser.parse_args(), canonical_end=True)
