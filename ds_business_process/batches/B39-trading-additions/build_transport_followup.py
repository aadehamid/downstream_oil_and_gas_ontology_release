"""Build the Transport Mode placement update that follows the Core trading replay."""

import argparse
import csv
import importlib.util
import json
from pathlib import Path

from rdflib import Literal, Namespace, SKOS

HERE = Path(__file__).resolve().parent
DS = Namespace("https://w3id.org/ds-bp/ontology/")
STALE_MARINE_NOTE = ", as the core's processes for vessel and barge actualization and settlement do,"


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def build(placements=None):
    trading = load("core_trading", HERE / "build_candidate.py")
    transport = load("transport_predecessor", HERE.parent / "B46-transport-lanes/build_candidate.py")
    prior_core, *_ = trading.before()
    graph = transport.build_module(prior_core)
    if placements is None:
        with (HERE / "transport-placements.csv").open(newline="", encoding="utf-8") as stream:
            placements = list(csv.DictReader(stream))
    removals = {(DS[f"process/{row['process']}"], DS.transportMode, DS[f"transport-mode/{row['mode']}"])
                for row in placements}
    if len(placements) != len(removals) or not removals <= set(graph):
        raise ValueError("Each removed placement must occur once in the reviewed Transport Mode graph.")
    for triple in removals:
        graph.remove(triple)
    current_core = trading.build()[0]
    current_processes = trading.d.processes(current_core)
    dangling = sorted(str(process) for process in set(graph.subjects(DS.transportMode)) - current_processes)
    if dangling:
        raise ValueError(f"Retired processes still have Transport Mode placements: {', '.join(dangling)}")
    multi_mode = {DS["process/DSBP-P-000297"], DS["process/DSBP-P-000310"]}
    if still_tagged := sorted(str(process) for process in multi_mode if (process, DS.transportMode, None) in graph):
        raise ValueError(f"Multi-mode survivors still have Transport Mode placements: {', '.join(still_tagged)}")
    marine = DS["transport-mode/marine"]
    note = graph.value(marine, SKOS.scopeNote, any=False)
    if note is None or str(note).count(STALE_MARINE_NOTE) != 1:
        raise ValueError("The historical Marine scope note changed.")
    updated_note = str(note).replace(STALE_MARINE_NOTE, "")
    graph.set((marine, SKOS.scopeNote, Literal(updated_note, lang=note.language)))
    ontology = graph.serialize(format="turtle")
    shapes = transport.build_shapes().serialize(format="turtle")
    manifest = json.loads(transport.manifest(ontology.encode(), shapes.encode(), len(graph)))
    manifest["decisions"].append("DSBP-DEC-0152")
    return {
        "transport-mode.ttl": ontology,
        "transport-mode-shapes.ttl": shapes,
        "manifest.json": json.dumps(manifest, indent=2) + "\n",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path, required=True)
    options = parser.parse_args()
    options.out_dir.mkdir(parents=True, exist_ok=True)
    for name, text in build().items():
        (options.out_dir / name).write_bytes(text.encode("utf-8"))


if __name__ == "__main__":
    main()
