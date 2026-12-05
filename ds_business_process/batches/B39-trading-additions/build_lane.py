"""Write the lane candidate using the canonical CCRO source in the core."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path

from rdflib import Graph

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
spec = importlib.util.spec_from_file_location(
    "b52_lane_builder", HERE.parent / "B52-actualization-note" / "build_candidate.py")
b52 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(b52)
b29 = b52.b29


def build(core: Graph) -> dict:
    previous = b52.build()
    lane = Graph().parse(data=previous["module"], format="turtle")
    description = set(lane.triples((b29.CCRO, None, None)))
    if not description or not description <= set(core.triples((b29.CCRO, None, None))):
        raise ValueError("The core must describe the same CCRO source before the lane record can move.")
    for statement in description:
        lane.remove(statement)
    module = lane.serialize(format="turtle")
    manifest = json.loads(previous["manifest"])
    manifest["decisions"].append("DSBP-DEC-0114")
    manifest["requires"]["core"]["purpose"] = "Process targets and the CCRO source record."
    manifest["triples"] = len(lane)
    manifest["files"]["lane.ttl"] = hashlib.sha256(module.encode("utf-8")).hexdigest()
    return {"module": module, "manifest": json.dumps(manifest, indent=2) + "\n"}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path, default=PROJECT)
    args = parser.parse_args()
    paths = {key: args.out_dir / path.relative_to(PROJECT) for key, path in b52.OUT.items()}
    b29.write(build(b29.d.load(b29.d.WORKING_CORE)), paths)
