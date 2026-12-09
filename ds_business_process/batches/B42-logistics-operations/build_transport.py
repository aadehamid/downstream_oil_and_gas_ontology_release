"""Build the working Transport Mode module with shared bibliography owners."""

import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import runpy
import sys

from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import SH

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
sys.path.insert(0, str(PROJECT / "validation"))
import dsbp_checks as d  # noqa: E402
TRANSPORT = HERE.parent / "B39-trading-additions/build_transport_followup.py"
RULE = URIRef("https://www.ecfr.gov/current/title-33/section-154.100")
SHAPES = Namespace("https://w3id.org/ds-bp/ontology/modules/transport-mode/shapes/")


SHARED = {
    "organization": URIRef("https://www.ecfr.gov/current/title-49/subtitle-B/chapter-I/subchapter-D/part-195/subpart-A/section-195.2"),
    "party": URIRef("https://www.ecfr.gov/current/title-26/chapter-I/subchapter-D/part-48/subpart-H/subject-group-ECFRfec64af5287e9f1/section-48.4081-1"),
}


def historical_party_bibliography():
    party_builder = runpy.run_path(str(HERE.parent / "B32-party-module/build_candidate.py"))
    source = party_builder["sources"]()["ecfr-26-48-4081-1"]
    graph = Graph()
    party_builder["source_record"](graph, source)
    return graph


def build(core, *, organization=None, party=None):
    spec = importlib.util.spec_from_file_location("b39_transport_snapshot", TRANSPORT)
    preceding = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(preceding)
    outputs = preceding.build()
    graph = Graph().parse(data=outputs["transport-mode.ttl"], format="turtle")
    d.reuse_public_bibliography(graph, core, RULE)
    # B247 corrects the current Party edition after this historical replay.
    owners = {
        "organization": organization,
        "party": party if party is not None else historical_party_bibliography(),
    }
    manifest = json.loads(outputs["manifest.json"])
    for name, source in SHARED.items():
        path = PROJECT / "ontology" / name / f"{name}.ttl"
        owner = owners[name] if owners[name] is not None else d.load(path)
        d.reuse_public_bibliography(graph, owner, source)
        manifest["requires"][name] = {
            "path": path.relative_to(PROJECT.parent).as_posix(),
            "version": "working module; pin the exact package at release",
            "purpose": "public source records",
        }
    module = graph.serialize(format="turtle")
    shapes_name = "transport-mode-shapes.ttl"
    shape_graph = Graph().parse(data=outputs[shapes_name], format="turtle")
    placement = SHAPES["PlacedProcess-transportMode"]
    shape_graph.add((SHAPES.PlacedProcess, SH.property, placement))
    shape_graph.add((placement, SH.path, d.DSBP.transportMode))
    shape_graph.add((placement, SH.minCount, Literal(0)))
    shapes = shape_graph.serialize(format="turtle")
    manifest["decisions"].extend(("DSBP-DEC-0117", "DSBP-DEC-0162"))
    manifest["triples"] = len(graph)
    manifest["files"]["transport-mode.ttl"] = hashlib.sha256(module.encode("utf-8")).hexdigest()
    manifest["files"][shapes_name] = hashlib.sha256(shapes.encode("utf-8")).hexdigest()
    return {**outputs, "transport-mode.ttl": module, shapes_name: shapes,
            "manifest.json": json.dumps(manifest, indent=2) + "\n"}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--core", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args()
    artifacts = build(Graph().parse(args.core))
    args.out_dir.mkdir(parents=True, exist_ok=True)
    for name, text in artifacts.items():
        (args.out_dir / name).write_bytes(text.encode("utf-8"))
