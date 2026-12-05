"""Build Transport Mode with the shared marine applicability citation supplied by Core."""

import argparse
import hashlib
import importlib.util
import json
from pathlib import Path

from rdflib import Graph, URIRef
from rdflib.namespace import DCTERMS

HERE = Path(__file__).resolve().parent
TRANSPORT = HERE.parent / "B39-trading-additions/build_transport_followup.py"
RULE = URIRef("https://www.ecfr.gov/current/title-33/section-154.100")


def build(core):
    spec = importlib.util.spec_from_file_location("b39_transport_snapshot", TRANSPORT)
    preceding = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(preceding)
    outputs = preceding.build()
    graph = Graph().parse(data=outputs["transport-mode.ttl"], format="turtle")
    owned = set(graph.triples((RULE, None, None)))
    if not owned or not owned.issubset(core):
        raise ValueError("Core must supply the complete marine applicability source record.")
    if not list(graph.subjects(DCTERMS.source, RULE)):
        raise ValueError("Transport Mode must still cite the shared applicability rule.")
    graph.remove((RULE, None, None))
    module = graph.serialize(format="turtle")
    manifest = json.loads(outputs["manifest.json"])
    manifest["decisions"].append("DSBP-DEC-0117")
    manifest["triples"] = len(graph)
    manifest["files"]["transport-mode.ttl"] = hashlib.sha256(module.encode("utf-8")).hexdigest()
    return {**outputs, "transport-mode.ttl": module, "manifest.json": json.dumps(manifest, indent=2) + "\n"}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--core", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args()
    artifacts = build(Graph().parse(args.core))
    args.out_dir.mkdir(parents=True, exist_ok=True)
    for name, text in artifacts.items():
        (args.out_dir / name).write_bytes(text.encode("utf-8"))
