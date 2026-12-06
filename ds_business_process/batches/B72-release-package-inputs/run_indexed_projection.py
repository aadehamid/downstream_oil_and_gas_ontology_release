"""Project a verified package selection to files using reversible RDF identifiers."""

from argparse import ArgumentParser
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import build_index
import projection_preflight as preflight


DRIVER = "skills/ontology-to-lpg/scripts/run_projection.py"
OUTPUTS = ("merged.ttl", "reasoned.ttl", "loadable.nt", "inferred.nt", "projection-manifest.json",
           "run-manifest.json", "shapes-in-graph.ttl", "graph-type.cypher")


def checked_copy(root, name, expected, destination):
    content = build_index.read_package_file(root, name)
    if sha256(content).hexdigest() != expected:
        raise ValueError(f"Indexed bytes changed: {name}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("xb") as stream:
        stream.write(content)


def run(bundle, index_path, profile, authority, robot, out, *, preview=False, candidate=False):
    bundle = build_index.operator_directory(bundle)
    index_bytes = build_index.read_operator_file(index_path)
    index = build_index.verify_index_bytes(bundle, index_bytes, allow_preview=preview)
    receipt = preflight.PROJECT / "migration/skills-source.json"
    receipt_bytes = build_index.read_regular(receipt)
    receipt_hash = sha256(receipt_bytes).hexdigest()
    out = Path(out).absolute()
    build_index.protect_output_paths([out], (), bundle)
    build_index.protect_output_paths([out], (), preflight.PROJECT.parent)
    out = build_index.operator_directory(out.parent) / out.name
    out.mkdir()

    derived = out / "derived"
    status = preflight.check(bundle, index_path, profile, preview=preview, candidate=candidate,
                             authority=authority, derived_out=derived)
    if status:
        raise ValueError("The derived RDF did not pass the projection design checks.")
    proof_path = derived / "derived-inputs.json"
    proof_bytes = build_index.read_regular(proof_path)
    proof = json.loads(proof_bytes)
    index_hash = sha256(index_bytes).hexdigest()
    if proof["sourceIndexSha256"] != index_hash or proof["skillReceiptSha256"] != receipt_hash:
        raise ValueError("The projection preflight used a different source index or skill receipt.")

    # The driver reads derived files. The source package identity and its original RDF, shape
    # and catalog hashes are kept in an independent copy of the exact verified index.
    (out / "package-index.json").write_bytes(index_bytes)
    (out / "skills-source.json").write_bytes(receipt_bytes)
    shape_paths = []
    input_hashes = {proof_path: sha256(proof_bytes).hexdigest(),
                    derived / proof["profile"]: proof["profileSha256"]}
    files = []
    for record in proof["files"]:
        path = derived / record["path"]
        input_hashes[path] = record["sha256"]
        files.append(path)
    for module in index["modules"]:
        records = index["packageRecords"][module]
        for record in records.values():
            path = out / "source-records" / record["path"]
            checked_copy(bundle, record["path"], record["sha256"], path)
            input_hashes[path] = record["sha256"]
        shape_paths.append(out / "source-records" / records["shapes"]["path"])
    for name, expected in index.get("bundleFiles", {}).items():
        path = out / "source-records" / name
        checked_copy(bundle, name, expected, path)
        input_hashes[path] = expected

    config = out / "offline-run.json"
    robot = Path(robot).resolve()
    robot_hash = sha256(build_index.read_regular(robot)).hexdigest()
    config_bytes = build_index.document_bytes({
        "mode": "files", "store_mode": "external", "projection_config": str(derived / proof["profile"]),
        "files": list(map(str, files)), "shapes": list(map(str, shape_paths)),
        "robot_jar": str(robot), "out": str(out / "projection"),
    })
    config.write_bytes(config_bytes)
    input_hashes.update({config: sha256(config_bytes).hexdigest(), robot: robot_hash,
                         out / "package-index.json": index_hash, out / "skills-source.json": receipt_hash})
    with TemporaryDirectory(prefix="indexed-projection-tools-", dir=out.parent) as working:
        scratch = Path(working)
        receipt_snapshot = scratch / "migration/skills-source.json"
        receipt_snapshot.parent.mkdir()
        receipt_snapshot.write_bytes(receipt_bytes)
        preflight.skills.verify(bundle, receipt_snapshot, allow_preview=preview)
        for item in json.loads(receipt_bytes)["files"]:
            path = item["path"]
            checked_copy(bundle, path, item["sha256"], scratch / path)
            if item["mode"] == "100755":
                (scratch / path).chmod(0o755)
        preflight.skills.verify(scratch, receipt_snapshot, allow_preview=preview)
        if any(sha256(build_index.read_regular(path)).hexdigest() != expected
               for path, expected in input_hashes.items()):
            raise ValueError("The projection inputs changed after preflight.")
        subprocess.run([sys.executable, "-B", str(scratch / DRIVER), "--config", str(config),
                        "--only", "project,graph-type"], cwd=scratch, check=True,
                       env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})
        preflight.skills.verify(scratch, receipt_snapshot, allow_preview=preview)
        if build_index.read_regular(receipt_snapshot) != receipt_bytes:
            raise ValueError("The snapshotted skill receipt changed during projection.")

    if (build_index.read_operator_file(index_path) != index_bytes
            or build_index.read_regular(receipt) != receipt_bytes
            or any(sha256(build_index.read_regular(path)).hexdigest() != expected
                   for path, expected in input_hashes.items())):
        raise ValueError("The indexed projection inputs changed during the run.")
    build_index.verify_index(bundle, index, allow_preview=preview)
    preflight.skills.verify(bundle, receipt, allow_preview=preview)
    files = [out / "projection" / name for name in OUTPUTS]
    (out / "indexed-projection.json").write_bytes(build_index.document_bytes({
        "phase": proof["phase"], "sourceCommit": index["commit"], "sourceIndexSha256": index_hash,
        "skillReceiptSha256": receipt_hash, "derivedInputsSha256": input_hashes[proof_path],
        "runConfigSha256": input_hashes[config], "robotSha256": robot_hash,
        "packageRecords": {path.relative_to(out).as_posix(): expected
                           for path, expected in input_hashes.items()
                           if path.is_relative_to(out / "source-records")},
        "outputs": {path.relative_to(out).as_posix(): sha256(build_index.read_regular(path)).hexdigest()
                    for path in files},
    }))


def main():
    parser = ArgumentParser(description=__doc__)
    for name in ("release-tree", "index", "profile", "robot-jar", "out"):
        parser.add_argument("--" + name, required=True, type=Path)
    parser.add_argument("--skolem-authority", required=True)
    phase = parser.add_mutually_exclusive_group()
    phase.add_argument("--preview", action="store_true")
    phase.add_argument("--candidate", action="store_true")
    args = parser.parse_args()
    try:
        run(args.release_tree, args.index, args.profile, args.skolem_authority, args.robot_jar, args.out,
            preview=args.preview, candidate=args.candidate)
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"{error}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
