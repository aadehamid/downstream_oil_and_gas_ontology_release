"""Record statutory stockholding scope in two existing Core inventory processes."""

import argparse
from pathlib import Path
import runpy
import sys

from rdflib import Literal
from rdflib.namespace import DCTERMS, SKOS

HERE = Path(__file__).resolve().parent
if __name__ == "__main__":
    sys.path.insert(0, str(HERE.parents[2]))

PREVIOUS = runpy.run_path(str(HERE.parent / "B207-international-safety-and-spills/build_candidate.py"))
WRITER = PREVIOUS["WRITER"]
PROCESS = PREVIOUS["PROCESS"]
SOURCE_TOOLS = PREVIOUS["SOURCE_TOOLS"]
POLICY = "DSBP-P-000110"
POSITIONS = "DSBP-P-000113"
SCOPE = {
    POLICY: (
        "Where a statutory stockholding duty applies, record the obligated entity, covered product, obligation "
        "date or frequency, required quantity basis and criteria for eligible stock cover. Use the applicable "
        "rules for physically held stock and qualifying third-party arrangements.",
        "DSBP-DEC-0345",
        ("uk-compulsory-oil-stocking", "au-fuel-security-act-2021", "au-minimum-stockholding-rules-2022",
         "ireland-nora-act-stock-duty"),
    ),
    POSITIONS: (
        "For finished products and intermediates covered by a stockholding duty, track the eligible stock "
        "position against the applicable requirement. Record qualifying stocks by holding arrangement and "
        "location. Check that the same stock is counted once for the obligation and provide reconciled evidence "
        "for the applicable returns. Here a holding arrangement describes the cover used for the statutory duty. "
        "Manage Third Party Storage tracks company stock by third-party facility and storage agreement.",
        "DSBP-DEC-0346",
        ("uk-compulsory-oil-stocking", "au-fuel-security-act-2021", "au-minimum-stockholding-rules-2022"),
    ),
}


def apply_stockholding(graph):
    records = SOURCE_TOOLS["READ_SOURCES"](HERE / "sources.csv")
    used_keys = {key for _, _, keys in SCOPE.values() for key in keys}
    sources = {key: SOURCE_TOOLS["ADD_SOURCE"](graph, records[key]) for key in sorted(used_keys)}
    for identifier, (note, decision, source_keys) in SCOPE.items():
        term = PROCESS[identifier]
        if not any(graph.objects(term, SKOS.scopeNote)):
            raise ValueError(f"Missing inventory process scope for {identifier}.")
        graph.add((term, SKOS.scopeNote, Literal(note, lang="en")))
        graph.add((term, SKOS.changeNote, Literal(f"B208 records statutory stockholding scope under {decision}.", lang="en")))
        for key in source_keys:
            graph.add((term, DCTERMS.source, sources[key]))
    return set(map(str, sources.values()))


def build():
    graph, rows, approved, terms, sources, facts, removals, table = PREVIOUS["build"]()
    approved.update(apply_stockholding(graph))
    return graph, rows, approved, terms, sources, facts, removals, table


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    WRITER["output_arguments"](parser)
    WRITER["write_outputs"](build(), parser.parse_args(), canonical_end=True)
