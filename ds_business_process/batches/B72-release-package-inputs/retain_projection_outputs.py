"""Retain a verified offline projection receipt and its inferred RDF in the release tree."""

from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import build_index
from run_indexed_projection import OUTPUTS, STEPS

RECEIPT = "indexed-projection.json"
INFERRED = "inferred.nt"
DESTINATION = "projection/offline"


def verify_receipt(receipt, index_bytes, skill_bytes):
    """Match the offline output receipt to the selected package and skill inputs."""
    index = json.loads(index_bytes)
    if not isinstance(receipt, dict):
        raise ValueError("Projection receipt must be a JSON object.")
    outputs = receipt.get("outputs")
    phase = ("preview" if index.get("preview") else
             "candidate" if build_index.candidate_phase([row["version"] for row in index["inputs"]]) else "issued")
    package_records = {
        f"source-records/{record['path']}": record["sha256"]
        for records in index["packageRecords"].values() for record in records.values()
    }
    package_records.update({f"source-records/{name}": digest for name, digest in index.get("bundleFiles", {}).items()})
    if (receipt.get("sourceCommit") != index["commit"] or receipt.get("phase") != phase
            or receipt.get("sourceIndexSha256") != sha256(index_bytes).hexdigest()
            or receipt.get("skillReceiptSha256") != sha256(skill_bytes).hexdigest()
            or receipt.get("packageRecords") != package_records or receipt.get("steps") != list(STEPS)):
        raise ValueError("Projection receipt does not match the selected package index, skill receipt and offline steps.")
    if (not isinstance(outputs, dict) or set(outputs) != {f"projection/{name}" for name in OUTPUTS}
            or any(not isinstance(digest, str) or len(digest) != 64
                   or any(char not in "0123456789abcdef" for char in digest) for digest in outputs.values())):
        raise ValueError("Projection receipt does not record the complete offline output set.")
    return outputs


def verified_retained(release, index_bytes):
    """Verify the two retained files against the selected release and staged skills."""
    if not (release / DESTINATION).exists() and not (release / DESTINATION).is_symlink():
        return {}
    receipt_path = f"{DESTINATION}/{RECEIPT}"
    inferred_path = f"{DESTINATION}/{INFERRED}"
    receipt = json.loads(build_index.read_package_file(release, receipt_path))
    skill = build_index.read_package_file(release, "migration/skills-source.json")
    outputs = verify_receipt(receipt, index_bytes, skill)
    inferred = build_index.read_package_file(release, inferred_path)
    if sha256(inferred).hexdigest() != outputs[f"projection/{INFERRED}"]:
        raise ValueError("Retained inferred RDF differs from the recorded offline output.")
    return {path: path for path in (receipt_path, inferred_path)}


def retain(run, release, index_path, *, preview=False):
    release = build_index.operator_directory(release)
    run = build_index.operator_directory(run)
    index_bytes = build_index.read_operator_file(index_path)
    build_index.verify_index_bytes(release, index_bytes, allow_preview=preview)
    receipt_bytes = build_index.read_package_file(run, RECEIPT)
    skill = build_index.read_package_file(release, "migration/skills-source.json")
    receipt = json.loads(receipt_bytes)
    outputs = verify_receipt(receipt, index_bytes, skill)
    if (build_index.read_package_file(run, "package-index.json") != index_bytes
            or build_index.read_package_file(run, "skills-source.json") != skill):
        raise ValueError("The offline run kept different index or skill receipt bytes.")
    for name, digest in (receipt["packageRecords"] | outputs).items():
        if sha256(build_index.read_package_file(run, name)).hexdigest() != digest:
            raise ValueError(f"Offline run file differs from the recorded bytes: {name}")
    inferred = build_index.read_package_file(run, f"projection/{INFERRED}")
    if sha256(inferred).hexdigest() != outputs[f"projection/{INFERRED}"]:
        raise ValueError("The offline inferred RDF changed while preparing the retained copy.")
    destination = release / DESTINATION
    if destination.resolve() != destination or destination.exists() or destination.is_symlink():
        raise ValueError("Use a bundle with a new projection/offline directory.")
    destination.parent.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=destination.parent) as scratch:
        stage = Path(scratch) / "offline"
        stage.mkdir()
        (stage / RECEIPT).write_bytes(receipt_bytes)
        (stage / INFERRED).write_bytes(inferred)
        stage.rename(destination)
    return destination


def main():
    parser = ArgumentParser(description=__doc__)
    for name in ("run", "release-tree", "index"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--preview", action="store_true")
    args = parser.parse_args()
    try:
        print(retain(args.run, args.release_tree, args.index, preview=args.preview))
    except (KeyError, OSError, TypeError, ValueError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
