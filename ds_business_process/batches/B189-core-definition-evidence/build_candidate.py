"""Apply the approved Core definitions and shared bibliography."""

import argparse
from pathlib import Path
import runpy

from rdflib import Graph, Namespace
from rdflib.namespace import SKOS

from ds_business_process.validation.dsbp_checks import BASELINE_CORE, load, read_map
from ds_business_process.validation.packaged_core import ARCHIVE_MAP, prune_archived_stubs

HERE = Path(__file__).resolve().parent
PREVIOUS = runpy.run_path(str(HERE.parent / "B184-core-relationship-bibliography/build_candidate.py"))
WRITER = runpy.run_path(str(HERE.parent / "B42-logistics-operations/build_candidate.py"))
DSBP = Namespace("https://w3id.org/ds-bp/ontology/")


def build():
    graph, rows, approved, terms, sources, facts, removals, table = PREVIOUS["build"]()
    patch = Graph().parse(HERE / "core-definition-evidence.ttl")
    definitions = dict(patch.subject_objects(SKOS.definition))
    changed = set()
    for row in terms:
        iri = row["new_iri"]
        term = DSBP[iri.removeprefix(str(DSBP))]
        if term not in definitions:
            continue
        before = graph.value(term, SKOS.definition, any=False)
        if before is None:
            raise ValueError(f"Missing predecessor definition for {term}.")
        if before != definitions[term]:
            graph.remove((term, SKOS.definition, before))
            row["status"] = "modified"
        row["note"] += "; DSBP-DEC-0321 records the definition and public bibliography"
        changed.add(term)
    if changed != definitions.keys():
        raise ValueError("The reviewed definitions do not match the term map.")
    graph += patch
    approved |= {str(subject) for subject in patch.subjects()}
    prune_archived_stubs(read_map(ARCHIVE_MAP), facts, load(BASELINE_CORE), graph)
    return graph, rows, approved, terms, sources, facts, removals, table


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    WRITER["output_arguments"](parser)
    WRITER["write_outputs"](build(), parser.parse_args(), canonical_end=True)
