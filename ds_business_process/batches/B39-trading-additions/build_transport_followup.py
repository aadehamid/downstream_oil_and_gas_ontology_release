"""Build the Transport Mode placement update that follows the Core trading replay."""

import argparse
import csv
import importlib.util
import json
from pathlib import Path

from rdflib import Namespace

HERE = Path(__file__).resolve().parent
DS = Namespace("https://w3id.org/ds-bp/ontology/")


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def build():
    trading = load("core_trading", HERE / "build_candidate.py")
    transport = load("transport_predecessor", HERE.parent / "B46-transport-lanes/build_candidate.py")
    prior_core, *_ = trading.before()
    graph = transport.build_module(prior_core)
    with (HERE / "transport-placements.csv").open(newline="", encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    removals = {(DS[f"process/{row['process']}"], DS.transportMode, DS[f"transport-mode/{row['mode']}"])
                for row in rows}
    if len(rows) != len(removals) or not removals <= set(graph):
        raise ValueError("Each removed placement must occur once in the reviewed Transport Mode graph.")
    for triple in removals:
        graph.remove(triple)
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
