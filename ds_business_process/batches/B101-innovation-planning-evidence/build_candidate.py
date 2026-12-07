"""Attach verified innovation priorities and contextual planning evidence."""

import argparse
from pathlib import Path
import runpy

HERE = Path(__file__).resolve().parent
BATCHES = HERE.parent
PREVIOUS = BATCHES / "B100-supplier-site-safety" / "build_candidate.py"
B97 = BATCHES / "B97-service-development-pilots" / "build_candidate.py"
PROCESSES = {
    "https://w3id.org/ds-bp/ontology/process/DSBP-P-000494",
    "https://w3id.org/ds-bp/ontology/process/DSBP-P-000496",
}


def tools():
    return runpy.run_path(str(B97))["load_batch"]("B87-nomination-information-flow")


def build():
    graph, rows, approved, terms, sources, facts, removals, table = runpy.run_path(str(PREVIOUS))["build"]()
    traces = [row for row in rows if row["new_iri"] in PROCESSES]
    if len(traces) != 2 or {row["new_iri"] for row in traces} != PROCESSES:
        raise ValueError("Expected one predecessor trace per innovation process.")
    tools().apply_changes(graph, HERE, "innovation evidence")
    for row in traces:
        row["note"] += "; attached scoped innovation planning evidence (DSBP-DEC-0225)"
    return graph, rows, approved, terms, sources, facts, removals, table


if __name__ == "__main__":
    writer = tools()._previous_batch()
    parser = argparse.ArgumentParser(description=__doc__)
    writer.output_arguments(parser)
    writer.write_outputs(build(), parser.parse_args(), canonical_end=True)
