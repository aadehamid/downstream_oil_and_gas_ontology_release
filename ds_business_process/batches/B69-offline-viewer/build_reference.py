"""Build the candidate's offline Horoi reference page and its source record."""

import argparse
import hashlib
import importlib.util
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
candidate_spec = importlib.util.spec_from_file_location("b69_candidate", HERE / "build_candidate.py")
candidate = importlib.util.module_from_spec(candidate_spec)
candidate_spec.loader.exec_module(candidate)
viewer = candidate.viewer

HOROI_VERSION = "0.3.2"
HOROI_COMMIT = "57212c7edf35d1ee6016284010eee8e935754f5d"
def render_data(data, *, index_bytes: bytes):
    template = (viewer.ASSETS / "horoi_page.html.in").read_text(encoding="utf-8")
    if template.count("/* EMBEDDED_DATA */") != 1:
        raise ValueError("The reference template needs exactly one data placeholder.")
    data = dict(data, horoiVersion=HOROI_VERSION, horoiCommit=HOROI_COMMIT)
    page = template.replace("/* EMBEDDED_DATA */", viewer.embed(data))
    record = {
        "release": data["release"],
        "horoi_version": HOROI_VERSION,
        "horoi_commit": HOROI_COMMIT,
        "modules": [{"name": m["name"], "version": m["version"]} for m in data["moduleInfo"]],
        "inputs": data["inputs"],
        "reference_terms": len(data["referenceTerms"]),
        "triples_available": data["triples"],
        "index_sha256": hashlib.sha256(index_bytes).hexdigest(),
        "page_sha256": hashlib.sha256(page.encode("utf-8")).hexdigest(),
    }
    if "sourceCommit" in data:
        record["source_commit"] = data["sourceCommit"]
    if "preview" in data:
        record["preview"] = data["preview"]
    return page, json.dumps(record, indent=2) + "\n"


def render(index: dict, source: Path, *, index_bytes: bytes) -> tuple[str, str]:
    data = candidate.build_data(index, source)
    supporting = set(data["supportingKinds"])
    data["referenceModules"] = [module["name"] for module in data["moduleInfo"]]
    data["referenceTerms"] = [node["id"] for node in data["nodes"] if node["kind"] not in supporting]
    return render_data(data, index_bytes=index_bytes)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--index", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--check", action="store_true", help="compare the page and build record without writing")
    parser.add_argument("--preview", action="store_true", help="accept an index marked as a preview")
    args = parser.parse_args(argv)
    index, index_bytes = candidate.read_index_with_bytes(args.index, args.preview, args.source)
    page, record = render(index, args.source, index_bytes=index_bytes)
    outputs = {args.out / "index.html": page, args.out / "build.json": record}
    for name in ("LICENSE.txt", "NOTICE.txt"):
        outputs[args.out / name] = (viewer.ASSETS / f"horoi-{name}").read_bytes().decode("utf-8")
    candidate.protect_outputs(outputs, args.index, index, args.source)
    return candidate.write_or_check(outputs, args.check)


if __name__ == "__main__":
    raise SystemExit(main())
