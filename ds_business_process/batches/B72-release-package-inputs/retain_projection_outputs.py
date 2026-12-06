"""Retain a verified offline projection receipt and its inferred RDF in the release tree."""

from argparse import ArgumentParser
import ast
from hashlib import sha256
import json
import os
import re
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from rdflib import Graph, URIRef
from rdflib.exceptions import ParserError
from rdflib.namespace import OWL, RDF, RDFS
from rdflib.plugins.parsers.notation3 import BadSyntax

import build_index
import projection_preflight as preflight
import run_indexed_projection as indexed

RECEIPT = "indexed-projection.json"
INFERRED = "inferred.nt"
DESTINATION = "projection/offline"
REFERENCE_PROFILE = indexed.REFERENCE_PROFILE
HASH_FIELDS = {"sourceIndexSha256", "skillReceiptSha256", "derivedInputsSha256", "runConfigSha256", "robotSha256", "profileSha256"}
RECEIPT_FIELDS = HASH_FIELDS | {"phase", "sourceCommit", "steps", "runtime", "operatorTools", "packageRecords", "outputs"}
RUNTIME_FIELDS = {"python", "java", "rdflib", "pyshacl", "pyoxigraph"}


def digest(value):
    return isinstance(value, str) and re.fullmatch(r"[a-f0-9]{64}", value) is not None


def read_receipt(data):
    receipt = json.loads(data)
    if (not isinstance(receipt, dict) or receipt.keys() != RECEIPT_FIELDS
            or data != build_index.document_bytes(receipt)):
        raise ValueError("Expected a complete, canonical offline projection receipt.")
    runtime = receipt["runtime"]
    tools = receipt["operatorTools"]
    if (not all(digest(receipt[key]) for key in HASH_FIELDS)
            or not isinstance(runtime, dict) or runtime.keys() != RUNTIME_FIELDS
            or not all(isinstance(runtime[key], str) and runtime[key] for key in RUNTIME_FIELDS - {"java"})
            or not isinstance(runtime["java"], list) or not runtime["java"]
            or not all(isinstance(line, str) and line for line in runtime["java"])
            or not isinstance(tools, dict) or tools.keys() != indexed.operator_tool_paths().keys()
            or not all(map(digest, tools.values()))):
        raise ValueError("The offline projection receipt has incomplete tool or input provenance.")
    return receipt



def verify_receipt(receipt, index_bytes, skill_bytes):
    """Match the offline output receipt to the selected package and skill inputs."""
    index = json.loads(index_bytes)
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
            or receipt.get("packageRecords") != package_records or receipt.get("steps") != list(indexed.STEPS)):
        raise ValueError("Projection receipt does not match the selected package index, skill receipt and offline steps.")
    if (not isinstance(outputs, dict) or set(outputs) != {f"projection/{name}" for name in indexed.OUTPUTS}
            or not all(map(digest, outputs.values()))):
        raise ValueError("Projection receipt does not record the complete offline output set.")
    profile, tools, recipe = indexed.committed_projection(index)
    if (receipt["profileSha256"] != sha256(profile).hexdigest() or receipt["operatorTools"] != tools
            or skill_bytes != recipe):
        raise ValueError("Projection profile, operator tools or skill recipe differ from the selected source commit.")
    return outputs, profile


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


def verified_ntriples(content):
    """Read sorted, unique N-Triples in the spelling used by the offline runner."""
    try:
        data = Graph().parse(data=content, format="nt")
    except (ParserError, UnicodeError) as error:
        raise ValueError("Invalid offline N-Triples.") from error
    canonical = [line for line in data.serialize(format="nt", encoding="utf-8").splitlines() if line.strip()]
    if content != b"".join(line + b"\n" for line in sorted(canonical)):
        raise ValueError("Offline N-Triples must be sorted canonical triples without duplicates.")
    return data


def kept_inference(triple):
    subject, predicate, obj = triple
    return (predicate in (RDF.type, RDFS.subClassOf)
            and isinstance(subject, URIRef) and isinstance(obj, URIRef)
            and not str(obj).startswith((str(OWL), str(RDFS))))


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
    receipt = read_receipt(build_index.read_package_file(release, receipt_path))
    skill = verify_selection(release, index_bytes, preview=preview)
    outputs, _ = verify_receipt(receipt, index_bytes, skill)
    verify_robot_pin(release, receipt, skill)
    inferred = build_index.read_package_file(release, inferred_path)
    if sha256(inferred).hexdigest() != outputs[f"projection/{INFERRED}"]:
        raise ValueError("Retained inferred RDF differs from the recorded offline output.")
    if any(not kept_inference(triple) for triple in verified_ntriples(inferred)):
        raise ValueError("The retained RDF contains a triple outside the kept-inference policy.")
    return {path: path for path in (receipt_path, inferred_path)}


def verify_robot_pin(release, receipt, skill):
    """Read the pinned jar digest from the staged driver without executing it."""
    script = build_index.read_package_file(release, indexed.DRIVER)
    hashes = [item["sha256"] for item in json.loads(skill)["files"] if item["path"] == indexed.DRIVER]
    if hashes != [sha256(script).hexdigest()]:
        raise ValueError("The offline driver bytes differ from its staged skill receipt.")
    assignments = [node.value for node in ast.parse(script).body if isinstance(node, ast.Assign)
                   and any(isinstance(target, ast.Name) and target.id == "ROBOT_SHA256" for target in node.targets)]
    if (len(assignments) != 1 or not isinstance(assignments[0], ast.Constant)
            or receipt["robotSha256"] != assignments[0].value):
        raise ValueError("The recorded ROBOT checksum differs from the staged driver pin.")



def normalized_manifest_settings(release, profile_bytes, skill_bytes, *, run=None):
    """Use the staged projection checker's Config rules for the manifest comparison."""
    command = """
import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(sys.argv[1]).parent))
from check_projection_rules import Config
config = Config(json.load(sys.stdin))
print(json.dumps({"rule4": config.rule4, "rule4_reason": config.rule4_reason,
                  "release_exceptions": config.exceptions, "versions": config.versions}))
"""
    records = {row["path"]: row["sha256"] for row in json.loads(skill_bytes)["files"]}
    default_temp = Path.home() / "AppData/Local/Temp" if os.name == "nt" else Path("/tmp")
    temp_path = Path(os.getenv("TMPDIR") or os.getenv("TEMP") or os.getenv("TMP") or default_temp)
    protected = [release, preflight.PROJECT.parent]
    if run is not None:
        protected.append(run)
    for tree in protected:
        if build_index.selector.path_uses_root(temp_path, tree):
            raise ValueError(f"The temporary workspace must be outside the protected input: {tree}")
    scratch_parent = build_index.operator_directory(temp_path)
    with TemporaryDirectory(prefix="projection-profile-check-", dir=scratch_parent) as folder:
        root = Path(folder)
        for name in sorted(preflight.CHECKER_TOOLS):
            if name not in records:
                raise ValueError(f"The skill recipe does not include the projection tool: {name}")
            indexed.checked_copy(release, name, records[name], root / name)
        result = subprocess.run(
            [sys.executable, "-I", "-B", "-X", "utf8", "-c", command, str(root / preflight.CHECKER)],
            cwd=root, input=profile_bytes, capture_output=True,
        )
        if result.returncode:
            raise ValueError("The staged projection checker could not normalize the committed profile.")
    return json.loads(result.stdout)

def verify_working_evidence(run, release, index_bytes, receipt, skill, expected_profile):
    """Verify the full evidence chain before copying the two release artifacts."""
    def checked(name, expected):
        content = build_index.read_package_file(run, name)
        if sha256(content).hexdigest() != expected:
            raise ValueError(f"Offline run file differs from the recorded bytes: {name}")
        return content

    verify_robot_pin(release, receipt, skill)
    index = json.loads(index_bytes)
    proof = json.loads(checked("derived/derived-inputs.json", receipt["derivedInputsSha256"]))
    indexed.verify_derived_selection(
        proof, index, receipt["sourceIndexSha256"], receipt["skillReceiptSha256"], receipt["phase"])
    profile_path = "derived/" + proof["profile"]
    profile_bytes = checked(profile_path, proof["profileSha256"])
    if profile_bytes != expected_profile:
        raise ValueError("The run used an effective profile other than the committed projection profile.")
    profile = normalized_manifest_settings(release, profile_bytes, skill, run=run)
    prefix = preflight.derived.genid_prefix(proof["authority"])
    derived = {}
    graph_names = {}
    used_identifiers = set()
    asserted_graph = Graph()
    for row, record in zip(index["inputs"], proof["files"], strict=True):
        path = run / "derived" / record["path"]
        content = checked(path.relative_to(run).as_posix(), record["sha256"])
        source, graph_iri = preflight.derived.verified_graph(release, row)
        restored = preflight.derived.read_graph(content, graph_iri)
        minted = preflight.derived.reverse(source, restored, prefix)
        if type(record["minted"]) is not int or len(minted) != record["minted"]:
            raise ValueError(f"The derived RDF minted a different number of identifiers: {row['module']}")
        if used_identifiers & minted:
            raise ValueError("Two derived packages minted the same identifier.")
        used_identifiers.update(minted)
        # The output driver reads Turtle with RDFLib's normal literal handling.
        asserted_graph.parse(data=content, publicID=graph_iri, format="turtle")
        derived[path] = record["sha256"]
        graph_names[path] = graph_iri

    shapes = {}
    shapes_fingerprint = sha256()
    for module in index["modules"]:
        record = index["packageRecords"][module]["shapes"]
        path = run / "source-records" / record["path"]
        shapes[path] = record["sha256"]
        shapes_fingerprint.update(checked(path.relative_to(run).as_posix(), record["sha256"]))

    config_bytes = checked("offline-run.json", receipt["runConfigSha256"])
    config = json.loads(config_bytes)
    recorded_folder = Path(config["out"])
    robot = Path(config["robot_jar"])
    def recorded(path):
        return recorded_folder.parent / path.relative_to(run)

    expected = indexed.offline_config(recorded_folder, recorded(run / profile_path),
                                      map(recorded, derived), map(recorded, shapes), robot)
    if (not recorded_folder.is_absolute() or recorded_folder.name != "projection" or not robot.is_absolute()
            or config_bytes != build_index.document_bytes(expected)):
        raise ValueError("The recorded run configuration differs from the file-only plan.")

    def read_manifest(path):
        name = path.relative_to(run).as_posix()
        return checked(name, receipt["outputs"][name])

    project = indexed.verify_driver_inputs(run / "projection", list(derived), list(shapes), derived | shapes,
                                           graph_names, recorded_folder=recorded_folder, read_manifest=read_manifest)
    inferred = checked(f"projection/{INFERRED}", receipt["outputs"][f"projection/{INFERRED}"])
    loadable = checked("projection/loadable.nt", receipt["outputs"]["projection/loadable.nt"])
    if (project["input_fingerprint"] != sha256(loadable + inferred).hexdigest()
            or type(project["inferred_triples"]) is not int or project["inferred_triples"] != inferred.count(b"\n")
            or type(project["loadable_triples"]) is not int or project["loadable_triples"] != loadable.count(b"\n")
            or project["shapes_fingerprint"] != shapes_fingerprint.hexdigest()
            or any(project[field] != profile[field] for field in
                   ("rule4", "rule4_reason", "release_exceptions", "versions"))):
        raise ValueError("The inferred and loadable RDF do not match the projection manifest.")

    def recorded_graph(name):
        path = f"projection/{name}"
        content = checked(path, receipt["outputs"][path])
        try:
            graph = Graph().parse(data=content, format="turtle")
        except (ParserError, BadSyntax, UnicodeError) as error:
            raise ValueError(f"Invalid recorded projection Turtle: {path}") from error
        return preflight.derived.rdf11_strings(graph)

    asserted = set(preflight.derived.rdf11_strings(asserted_graph))
    merged = set(recorded_graph("merged.ttl"))
    if asserted != merged or set(preflight.derived.rdf11_strings(verified_ntriples(loadable))) != merged:
        raise ValueError("The merged or loadable RDF differs from the verified derived graphs.")
    reasoned = set(recorded_graph("reasoned.ttl"))
    if not reasoned or any(kept_inference(triple) for triple in merged - reasoned):
        raise ValueError("The reasoned graph is empty or omits asserted named type or subclass facts.")
    expected_inferred = {triple for triple in reasoned - merged if kept_inference(triple)}
    if set(verified_ntriples(inferred)) != expected_inferred:
        raise ValueError("The inferred RDF differs from the kept inferences of the recorded reasoned graph.")
    return inferred

def retain(run, release, index_path, *, preview=False):
    release = build_index.operator_directory(release)
    run = build_index.operator_directory(run)
    index_bytes = build_index.read_operator_file(index_path)
    skill = verify_selection(release, index_bytes, preview=preview)
    require_exact_directory(run / "projection", set(indexed.OUTPUTS))
    receipt_bytes = build_index.read_package_file(run, RECEIPT)
    receipt = read_receipt(receipt_bytes)
    outputs, profile = verify_receipt(receipt, index_bytes, skill)
    if receipt["operatorTools"] != indexed.operator_tools():
        raise ValueError("The retention checkout differs from the indexed projection operator tools.")
    if (build_index.read_package_file(run, "package-index.json") != index_bytes
            or build_index.read_package_file(run, "skills-source.json") != skill):
        raise ValueError("The offline run kept different index or skill receipt bytes.")
    for name, digest in (receipt["packageRecords"] | outputs).items():
        if sha256(build_index.read_package_file(run, name)).hexdigest() != digest:
            raise ValueError(f"Offline run file differs from the recorded bytes: {name}")
    inferred = verify_working_evidence(run, release, index_bytes, receipt, skill, profile)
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
