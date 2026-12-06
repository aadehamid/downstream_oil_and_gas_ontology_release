"""Run the shipped projection design checks on the verified reference selection."""

from argparse import ArgumentParser
from contextlib import ExitStack
from hashlib import sha256
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

if __name__ == "__main__":
    sys.dont_write_bytecode = True

import build_index
import derived_projection_inputs as derived


HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
CHECKER = "skills/ontology-to-lpg/scripts/check_projection_rules.py"
CHECKER_TOOLS = {CHECKER, "skills/ontology-to-lpg/scripts/package_selection.py",
                 "skills/ontology-to-lpg/scripts/shell.py"}
SHACL_CHECKER = "skills/ontology/scripts/check_shapes.py"
SKILL_SPEC = importlib.util.spec_from_file_location(
    "projection_skill_receipt", HERE.parent / "B71-skill-bundle/stage_skills.py")
skills = importlib.util.module_from_spec(SKILL_SPEC)
SKILL_SPEC.loader.exec_module(skills)

RUN_CHECK = """
import runpy
from pathlib import Path
import sys
import traceback

script = Path(sys.argv[1])
sys.path.insert(0, str(script.parent))
try:
    status = runpy.run_path(str(script))["main"](sys.argv[2:])
except (Exception, SystemExit):
    traceback.print_exc()
    status = 2
if type(status) is not int or status not in (0, 1, 2):
    print("Invalid checker return status", file=sys.stderr)
    status = 2
sys.exit(status)
"""


def run_check(root, script, args):
    script = Path(script).absolute()
    result = subprocess.run([sys.executable, "-I", "-B", "-X", "utf8", "-c", RUN_CHECK, str(script), *args], cwd=root)
    if result.returncode not in (0, 1):
        raise ValueError(f"The packaged checker did not complete its check (exit {result.returncode}): {script.name}")
    return result.returncode


def snapshot(bundle, root, index, required, receipt, *, preview):
    verified_skills = skills.verify(bundle, receipt, allow_preview=preview)
    if not required <= verified_skills.keys():
        raise ValueError("The verified skill receipt omits tools needed for projection preflight.")
    receipt_document = json.loads(receipt.read_bytes())
    tool_hashes = {record["path"]: record["sha256"] for record in receipt_document["files"]}
    records = [*index["inputs"], *(index["packageRecords"][name]["shapes"] for name in index["modules"])]
    hashes = {row["path"]: row["sha256"] for row in records}
    hashes.update({path: tool_hashes[path] for path in required})
    for name, digest in hashes.items():
        content = build_index.read_package_file(bundle, name)
        if sha256(content).hexdigest() != digest:
            raise ValueError(f"An input changed before the projection snapshot: {name}")
        target = root / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)
    return hashes


def publish(stage, output, records, profile_bytes, manifest):
    stage = build_index.operator_directory(stage)
    expected = {item["path"]: item["sha256"] for item in records}
    if len(expected) != len(records) or {path.name for path in stage.iterdir()} != expected.keys():
        raise ValueError("The derived graph inventory changed during projection checks.")
    files = {}
    for name, digest in expected.items():
        data = build_index.read_regular(stage / name)
        if sha256(data).hexdigest() != digest:
            raise ValueError(f"A derived graph changed during projection checks: {name}")
        files[name] = data
    files[manifest["profile"]] = profile_bytes
    # Publish the completion record last. Exclusive creation protects an existing destination.
    files["derived-inputs.json"] = build_index.document_bytes(manifest)
    with ExitStack() as cleanup:
        output.mkdir()
        cleanup.callback(output.rmdir)
        for name, data in files.items():
            path = output / name
            with path.open("xb") as file:
                cleanup.callback(path.unlink)
                file.write(data)
        cleanup.pop_all()


def effective_profile(profile_bytes, versions):
    """Add the selected version pins to an authored profile."""
    profile = json.loads(profile_bytes)
    if not isinstance(profile, dict) or "packages" in profile:
        raise ValueError("Use a projection profile whose package pins come from the index.")
    profile["packages"] = versions
    return build_index.document_bytes(profile)


def check(bundle, index_path, profile_path, *, preview=False, candidate=False, authority=None, derived_out=None):
    bundle = build_index.operator_directory(bundle)
    index_bytes = build_index.read_operator_file(index_path)
    index = build_index.verify_index_bytes(bundle, index_bytes, allow_preview=preview)
    if set(index["modules"]) != build_index.MODULES:
        raise ValueError("Projection preflight needs the complete reference package selection.")
    if preview != index.get("preview", False) or (preview and candidate):
        raise ValueError("Use --preview only with a marked preview index.")
    versions = {row["module"]: row["version"] for row in index["inputs"]}
    prerelease = build_index.candidate_phase(versions.values())
    if not preview and prerelease != candidate:
        raise ValueError("Use --candidate for an unmarked candidate index. Omit it for issued packages.")
    if (authority is None) != (derived_out is None):
        raise ValueError("Use --skolem-authority and --derived-out together.")
    if derived_out is not None:
        derived.genid_prefix(authority)
        derived_out = Path(derived_out).absolute()
        if derived_out.exists() or derived_out.is_symlink():
            raise ValueError("Use a new output directory for derived RDF.")
    if derived_out is None:
        default_temp = Path.home() / "AppData/Local/Temp" if os.name == "nt" else Path("/tmp")
        output_parent = Path(os.getenv("TMPDIR") or os.getenv("TEMP") or os.getenv("TMP") or default_temp)
    else:
        output_parent = derived_out.parent
    canonical_parent = build_index.operator_directory(output_parent)
    for protected in (bundle, PROJECT.parent):
        if build_index.selector.path_uses_root(output_parent, protected):
            raise ValueError(f"The temporary workspace must be outside the protected input: {protected}")
        if derived_out is not None:
            build_index.protect_output_paths([derived_out], (), protected)
    if derived_out is not None:
        derived_out = canonical_parent / derived_out.name
    receipt = PROJECT / "migration/skills-source.json"
    receipt_bytes = build_index.read_regular(receipt)
    required = CHECKER_TOOLS if derived_out is None else CHECKER_TOOLS | {derived.SKOLEMIZER, SHACL_CHECKER}
    operator_profile = build_index.read_operator_file(profile_path)
    profile_bytes = effective_profile(operator_profile, versions)
    with TemporaryDirectory(prefix="projection-preflight-", dir=canonical_parent) as folder:
        scratch = Path(folder)
        receipt_snapshot = scratch / "skills-source.json"
        receipt_snapshot.write_bytes(receipt_bytes)
        config = scratch / "projection-config.json"
        config.write_bytes(profile_bytes)
        hashes = snapshot(bundle, scratch, index, required, receipt_snapshot, preview=preview)
        shapes = [str(scratch / index["packageRecords"][name]["shapes"]["path"]) for name in index["modules"]]
        data = [str(scratch / row["path"]) for row in index["inputs"]]
        pins = ["--releases", str(scratch / "releases"), *(["--candidate"] if prerelease else [])]
        if derived_out is not None:
            stage = scratch / "data"
            stage.mkdir()
            evidence = derived.write_graphs(scratch, index, authority, stage, skolemizer=scratch / derived.SKOLEMIZER)
            data = [str(stage / row["path"]) for row in evidence]
            if run_check(scratch, scratch / SHACL_CHECKER, ["--shapes", *shapes, "--data", *data]):
                raise ValueError("The derived graph fails the packaged SHACL shapes.")
            pins = []  # The derived files are bound to the original pins by the snapshot and manifest.
        else:
            for row in index["inputs"]:
                derived.verified_graph(scratch, row)
        shape_args = [value for path in shapes for value in ("--shapes", path)]
        status = run_check(scratch, scratch / CHECKER, ["--config", str(config), *pins, *shape_args, *data])
        if (build_index.read_regular(config) != profile_bytes
                or any(sha256(build_index.read_regular(scratch / path)).hexdigest() != digest
                       for path, digest in hashes.items())):
            raise ValueError("The verified input snapshot changed during projection checks.")
        if build_index.read_operator_file(profile_path) != operator_profile:
            raise ValueError("The projection profile changed during projection checks.")
        if (build_index.read_operator_file(index_path) != index_bytes
                or build_index.read_regular(receipt) != receipt_bytes):
            raise ValueError("The source index or skill receipt changed during projection checks.")
        build_index.verify_index(bundle, index, allow_preview=preview)
        if build_index.read_regular(receipt_snapshot) != receipt_bytes:
            raise ValueError("The verified receipt snapshot changed during projection checks.")
        skills.verify(bundle, receipt_snapshot, allow_preview=preview)
        if derived_out is not None:
            manifest = {"sourceCommit": index["commit"], "sourceIndexSha256": sha256(index_bytes).hexdigest(),
                        "preview": preview, "phase": "preview" if preview else "candidate" if candidate else "issued",
                        "skillReceiptSha256": sha256(receipt_bytes).hexdigest(),
                        "profile": config.name, "profileSha256": sha256(profile_bytes).hexdigest(),
                        "authority": authority, "designExitStatus": status, "files": evidence}
            publish(stage, derived_out, evidence, profile_bytes, manifest)
    return status


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--release-tree", required=True, type=Path)
    parser.add_argument("--index", required=True, type=Path)
    parser.add_argument("--profile", required=True, type=Path)
    phase = parser.add_mutually_exclusive_group()
    phase.add_argument("--preview", action="store_true")
    phase.add_argument("--candidate", action="store_true")
    parser.add_argument("--skolem-authority")
    parser.add_argument("--derived-out", type=Path)
    args = parser.parse_args()
    try:
        return check(args.release_tree, args.index, args.profile, preview=args.preview, candidate=args.candidate,
                     authority=args.skolem_authority, derived_out=args.derived_out)
    except (OSError, ValueError) as error:
        parser.exit(2, f"{error}\n")


if __name__ == "__main__":
    sys.exit(main())
