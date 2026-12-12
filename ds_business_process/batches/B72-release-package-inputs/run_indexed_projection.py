"""Project a verified package selection to files using reversible RDF identifiers."""

from argparse import ArgumentParser
from hashlib import sha256
from importlib.metadata import version
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory

import build_index
import projection_preflight as preflight


DRIVER = "skills/ontology-to-lpg/scripts/run_projection.py"
REFERENCE_PROFILE = Path("projection/reference-profile.json")
SKILL_SOURCE = Path("migration/skills-source.json")
STEPS = ("project", "graph-type")
OUTPUTS = ("merged.ttl", "reasoned.ttl", "loadable.nt", "inferred.nt", "projection-manifest.json",
           "run-manifest.json", "shapes-in-graph.ttl", "graph-type.cypher")


def checked_copy(root, name, expected, destination):
    content = build_index.read_package_file(root, name)
    if sha256(content).hexdigest() != expected:
        raise ValueError(f"Indexed bytes changed: {name}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("xb") as stream:
        stream.write(content)


def operator_tool_paths():
    root = Path(__file__).resolve().parents[3]
    paths = [Path(__file__), Path(preflight.__file__), Path(preflight.derived.__file__),
             Path(build_index.__file__), Path(build_index.selector.__file__), Path(preflight.skills.__file__),
             Path(__file__).with_name("retain_projection_outputs.py")]
    return {path.resolve().relative_to(root).as_posix(): path for path in paths}


def operator_tools():
    """Identify source-checkout code separately from the indexed package commit."""
    return {name: sha256(build_index.read_operator_file(path)).hexdigest() for name, path in operator_tool_paths().items()}



def committed_files(commit, names):
    """Read regular projection inputs from the package index's Git tree."""
    if not isinstance(commit, str) or re.fullmatch(r"[0-9a-f]{40}", commit) is None:
        raise ValueError("The projection source commit must be a full Git SHA.")
    repo = preflight.PROJECT.parent
    paths = tuple(names)
    try:
        resolved = preflight.skills.git(repo, "rev-parse", "--verify", f"{commit}^{{commit}}").strip()
        if resolved != commit.encode("ascii"):
            raise ValueError("The projection source must identify a commit object directly.")
        metadata = {name: preflight.skills.tracked(repo, commit, name).get(name) for name in paths}
        if not all(metadata.get(name) for name in paths):
            raise ValueError("A committed projection input is missing from the package source tree.")
        return {name: preflight.skills.git(repo, "cat-file", "blob", metadata[name][1]) for name in paths}
    except subprocess.CalledProcessError as error:
        raise ValueError(f"Cannot read the committed projection inputs for {commit}.") from error


def committed_projection(index):
    """Return the effective profile, the operator hashes, and the skill recipe for this selection."""
    tools = operator_tool_paths()
    profile_path = (Path(preflight.PROJECT.name) / REFERENCE_PROFILE).as_posix()
    recipe_path = (Path(preflight.PROJECT.name) / SKILL_SOURCE).as_posix()
    blobs = committed_files(index["commit"], (*tools, profile_path, recipe_path))
    versions = {row["module"]: row["version"] for row in index["inputs"]}
    effective = preflight.effective_profile(blobs[profile_path], versions)
    return effective, {name: sha256(blobs[name]).hexdigest() for name in tools}, blobs[recipe_path]

def runtime():
    java = subprocess.run(["java", "-version"], capture_output=True, text=True, check=True).stderr.splitlines()
    return {"python": sys.version.split()[0], "java": java,
            **{name: version(name) for name in ("rdflib", "pyshacl", "pyoxigraph")}}


def verify_driver_inputs(folder, files, shapes, hashes, graph_names, *, recorded_folder=None, read_manifest=None):
    """Compare the driver's recorded graph identities and bytes to the actual selection."""
    read_manifest = read_manifest or build_index.read_regular
    run = json.loads(read_manifest(folder / "run-manifest.json"))
    project = json.loads(read_manifest(folder / "projection-manifest.json"))
    recorded_folder = recorded_folder or folder

    def recorded(path):
        return str(recorded_folder.parent / path.relative_to(folder.parent))

    expected_data = [{"path": recorded(path), "sha256": hashes[path], "graph": graph_names[path],
                      "graph_from": "owl:versionIRI"} for path in files]
    expected_shapes = [{"path": recorded(path), "sha256": hashes[path]} for path in shapes]

    def relative(paths):
        return {Path(os.path.relpath(path, folder)).as_posix(): hashes[path] for path in paths}

    if (run["mode"] != "files" or run["data"] != expected_data or run["shapes"] != expected_shapes
            or run["catalogs"] != [] or run["default_shapes"] is not False
            or project["inputs"] != relative(files) or project["shapes"] != relative(shapes)):
        raise ValueError("The projection driver's manifests name a different input selection.")
    return project


def verify_derived_selection(proof, index, index_hash, receipt_hash, phase):
    """Bind the derived files to the phase and each graph in the package index."""
    if proof["sourceIndexSha256"] != index_hash or proof["skillReceiptSha256"] != receipt_hash:
        raise ValueError("The projection preflight used a different source index or skill receipt.")
    expected_selection = [(row["module"], row["path"], row["sha256"],
                           f'{build_index.MODULE_NAMESPACE}{row["module"]}/{row["version"]}',
                           Path(row["path"]).name) for row in index["inputs"]]
    proof_selection = [tuple(row[key] for key in ("module", "source", "sourceSha256", "graph", "path"))
                       for row in proof["files"]]
    if (proof["phase"] != phase or proof.get("preview") is not (phase == "preview")
            or proof["sourceCommit"] != index["commit"]
            or type(proof["designExitStatus"]) is not int or proof["designExitStatus"] != 0
            or proof["profile"] != "projection-config.json"
            or proof_selection != expected_selection):
        raise ValueError("The derived projection proof differs from the indexed package selection.")


def offline_config(output, profile, files, shapes, robot):
    return {
        "mode": "files", "store_mode": "external", "projection_config": str(profile),
        "files": list(map(str, files)), "shapes": list(map(str, shapes)),
        "robot_jar": str(robot), "out": str(output), "separator": "_",
    }


def run(bundle, index_path, profile, authority, robot, out, *, preview=False, candidate=False):
    bundle = build_index.operator_directory(bundle)
    index_bytes = build_index.read_operator_file(index_path)
    index = build_index.verify_index_bytes(bundle, index_bytes, allow_preview=preview)
    expected_profile, tool_hashes, receipt_bytes = committed_projection(index)
    if operator_tools() != tool_hashes:
        raise ValueError("The projection tools differ from the selected source commit.")
    versions = {row["module"]: row["version"] for row in index["inputs"]}
    if preflight.effective_profile(build_index.read_operator_file(profile), versions) != expected_profile:
        raise ValueError("Use the projection reference profile committed with the package index.")
    receipt = preflight.PROJECT / SKILL_SOURCE
    if build_index.read_regular(receipt) != receipt_bytes:
        raise ValueError("The skill recipe differs from the selected source commit.")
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
    phase = "preview" if preview else "candidate" if candidate else "issued"
    verify_derived_selection(proof, index, index_hash, receipt_hash, phase)
    if proof["profileSha256"] != sha256(expected_profile).hexdigest():
        raise ValueError("The derived profile differs from the committed projection profile.")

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
    versions = runtime()
    config_bytes = build_index.document_bytes(
        offline_config(out / "projection", derived / proof["profile"], files, shape_paths, robot))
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
        env = {key: value for key, value in os.environ.items() if key not in {"PYTHONPATH", "PYTHONHOME"}}
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        subprocess.run([sys.executable, "-B", str(scratch / DRIVER), "--config", str(config),
                        "--only", ",".join(STEPS)], cwd=scratch, check=True, env=env)
        preflight.skills.verify(scratch, receipt_snapshot, allow_preview=preview)
        if build_index.read_regular(receipt_snapshot) != receipt_bytes:
            raise ValueError("The snapshotted skill receipt changed during projection.")

    if (operator_tools() != tool_hashes
            or build_index.read_operator_file(index_path) != index_bytes
            or build_index.read_regular(receipt) != receipt_bytes
            or any(sha256(build_index.read_regular(path)).hexdigest() != expected
                   for path, expected in input_hashes.items())):
        raise ValueError("The indexed projection inputs changed during the run.")
    build_index.verify_index(bundle, index, allow_preview=preview)
    preflight.skills.verify(bundle, receipt, allow_preview=preview)
    projection = out / "projection"
    graph_names = {derived / row["path"]: row["graph"] for row in proof["files"]}
    verify_driver_inputs(projection, files, shape_paths, input_hashes, graph_names)
    output_files = [projection / name for name in OUTPUTS]
    completion = build_index.document_bytes({
        "phase": proof["phase"], "sourceCommit": index["commit"], "sourceIndexSha256": index_hash,
        "skillReceiptSha256": receipt_hash, "derivedInputsSha256": input_hashes[proof_path],
        "runConfigSha256": input_hashes[config], "robotSha256": robot_hash,
        "profileSha256": proof["profileSha256"],
        "runtime": versions, "operatorTools": tool_hashes, "steps": list(STEPS),
        "packageRecords": {path.relative_to(out).as_posix(): expected
                           for path, expected in input_hashes.items()
                           if path.is_relative_to(out / "source-records")},
        "outputs": {path.relative_to(out).as_posix(): sha256(build_index.read_regular(path)).hexdigest()
                    for path in output_files},
    })
    with (out / "indexed-projection.json").open("xb") as stream:
        stream.write(completion)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--release-tree", required=True, type=Path)
    parser.add_argument("--index", required=True, type=Path)
    parser.add_argument("--profile", required=True, type=Path)
    parser.add_argument("--robot-jar", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--skolem-authority", required=True)
    phase = parser.add_mutually_exclusive_group()
    phase.add_argument("--preview", action="store_true")
    phase.add_argument("--candidate", action="store_true")
    args = parser.parse_args()
    try:
        run(args.release_tree, args.index, args.profile, args.skolem_authority, args.robot_jar, args.out,
            preview=args.preview, candidate=args.candidate)
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"{error}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
