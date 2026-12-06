"""Retain a verified offline projection receipt and its inferred RDF in the release tree."""

from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import build_index
import projection_preflight as preflight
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


def verify_selection(release, index_bytes, *, preview):
    index = build_index.verify_index_bytes(release, index_bytes, allow_preview=preview)
    if set(index["modules"]) != build_index.MODULES:
        raise ValueError("Projection retention needs the complete reference package selection.")
    if preview != index.get("preview", False):
        raise ValueError("Use --preview only with a marked preview index.")
    path = preflight.PROJECT / "migration/skills-source.json"
    expected = build_index.read_regular(path)
    preflight.skills.verify(release, path, allow_preview=preview)
    staged = build_index.read_package_file(release, "migration/skills-source.json")
    if expected != staged or build_index.read_regular(path) != expected:
        raise ValueError("The checked skill receipt changed during projection verification.")
    return expected


def require_exact_directory(root, expected):
    if root.is_symlink() or not root.is_dir() or {path.name for path in root.iterdir()} != expected:
        raise ValueError(f"Unexpected files or layout in the offline projection directory: {root}")


def verified_retained(release, index_bytes, *, preview=False):
    """Verify the two retained files against the selected release and staged skills."""
    release = build_index.operator_directory(release)
    directory = release / DESTINATION
    if directory.parent.is_symlink():
        raise ValueError("The projection directory must be inside the assembled bundle.")
    if not directory.exists() and not directory.is_symlink():
        return {}
    require_exact_directory(directory, {RECEIPT, INFERRED})
    receipt_path = f"{DESTINATION}/{RECEIPT}"
    inferred_path = f"{DESTINATION}/{INFERRED}"
    receipt = json.loads(build_index.read_package_file(release, receipt_path))
    skill = verify_selection(release, index_bytes, preview=preview)
    outputs = verify_receipt(receipt, index_bytes, skill)
    inferred = build_index.read_package_file(release, inferred_path)
    if sha256(inferred).hexdigest() != outputs[f"projection/{INFERRED}"]:
        raise ValueError("Retained inferred RDF differs from the recorded offline output.")
    return {path: path for path in (receipt_path, inferred_path)}


def retain(run, release, index_path, *, preview=False):
    release = build_index.operator_directory(release)
    run = build_index.operator_directory(run)
    index_bytes = build_index.read_operator_file(index_path)
    skill = verify_selection(release, index_bytes, preview=preview)
    require_exact_directory(run / "projection", set(OUTPUTS))
    receipt_bytes = build_index.read_package_file(run, RECEIPT)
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
    for protected in (preflight.PROJECT.parent, run):
        build_index.protect_output_paths([destination], (), protected)
    if (destination.parent.is_symlink() or destination.exists() or destination.is_symlink()):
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
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--release-tree", type=Path, required=True)
    parser.add_argument("--index", type=Path, required=True)
    parser.add_argument("--preview", action="store_true")
    args = parser.parse_args()
    try:
        print(retain(args.run, args.release_tree, args.index, preview=args.preview))
    except (KeyError, OSError, TypeError, ValueError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
