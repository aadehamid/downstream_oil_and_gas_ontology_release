"""Run the shipped projection design checks on the verified reference selection."""

from argparse import ArgumentParser
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import build_index
import derived_projection_inputs as derived


HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
CHECKER = "skills/ontology-to-lpg/scripts/check_projection_rules.py"
SHACL_CHECKER = "skills/ontology/scripts/check_shapes.py"
SKILL_SPEC = importlib.util.spec_from_file_location(
    "projection_skill_receipt", HERE.parent / "B71-skill-bundle/stage_skills.py")
skills = importlib.util.module_from_spec(SKILL_SPEC)
SKILL_SPEC.loader.exec_module(skills)


def check(bundle, index_path, profile_path, *, preview=False, authority=None, derived_out=None):
    bundle = Path(bundle).resolve()
    index = build_index.verify_reviewed_index(bundle, index_path, allow_preview=preview)
    if set(index["modules"]) != build_index.MODULES:
        raise ValueError("Projection preflight needs the complete reference package selection.")
    if (authority is None) != (derived_out is None):
        raise ValueError("Use --skolem-authority and --derived-out together.")
    if derived_out is not None:
        derived.genid_prefix(authority)
        derived_out = Path(derived_out).absolute()
        build_index.protect_output_paths([derived_out], (), bundle)
        if derived_out.resolve().is_relative_to(PROJECT.parent):
            raise ValueError("Use a derived output directory outside the source checkout.")
        if derived_out.exists() or derived_out.is_symlink():
            raise ValueError("Use a new output directory for derived RDF.")
    receipt = PROJECT / "migration/skills-source.json"
    required = {CHECKER}
    if derived_out is not None:
        required.update((derived.SKOLEMIZER, SHACL_CHECKER))
    allow_receipt = index.get("preview", False)
    if not required <= skills.verify(bundle, receipt, allow_preview=allow_receipt).keys():
        raise ValueError("The verified skill receipt omits tools needed for projection preflight.")
    receipt_hash = sha256(receipt.read_bytes()).hexdigest()
    profile = json.loads(build_index.read_regular(profile_path))
    if not isinstance(profile, dict) or "packages" in profile:
        raise ValueError("Use a projection profile whose package pins come from the index.")
    profile["packages"] = {row["module"]: row["version"] for row in index["inputs"]}
    shapes = [str(bundle / index["packageRecords"][name]["shapes"]["path"]) for name in index["modules"]]
    data = [str(bundle / row["path"]) for row in index["inputs"]]
    output_parent = None if derived_out is None else derived_out.parent
    with TemporaryDirectory(prefix="projection-preflight-", dir=output_parent) as folder:
        scratch = Path(folder).resolve()
        config = scratch / "projection-config.json"
        config.write_bytes(build_index.document_bytes(profile))
        phase = ["--candidate"] if build_index.candidate_phase(profile["packages"].values()) else []
        pins = ["--releases", str(bundle / "releases"), *phase]
        evidence = []
        if derived_out is not None:
            stage = scratch / "data"
            stage.mkdir()
            evidence = derived.write_graphs(bundle, index, authority, stage, skolemizer=bundle / derived.SKOLEMIZER)
            data = [str(stage / row["path"]) for row in evidence]
            result = subprocess.run([sys.executable, "-B", str(bundle / SHACL_CHECKER),
                                     "--shapes", *shapes, "--data", *data])
            if result.returncode:
                raise ValueError("The derived graph fails the packaged SHACL shapes.")
            pins = []  # Selection and bytes are checked against the original index below.
        shape_args = [value for path in shapes for value in ("--shapes", path)]
        status = subprocess.run([sys.executable, "-B", str(bundle / CHECKER), "--config", str(config),
                                 *pins, *shape_args, *data]).returncode
        build_index.verify_index(bundle, index, allow_preview=preview)
        skills.verify(bundle, receipt, allow_preview=allow_receipt)
        if derived_out is not None and status in (0, 1):
            if any(sha256(build_index.read_regular(stage / row["path"])).hexdigest() != row["sha256"]
                   for row in evidence):
                raise ValueError("A derived graph changed during projection checks.")
            manifest = {"sourceCommit": index["commit"],
                        "sourceIndexSha256": sha256(build_index.document_bytes(index)).hexdigest(),
                        "skillReceiptSha256": receipt_hash,
                        "profileSha256": sha256(config.read_bytes()).hexdigest(),
                        "authority": authority, "designExitStatus": status, "files": evidence}
            (stage / "derived-inputs.json").write_bytes(build_index.document_bytes(manifest))
            if derived_out.exists() or derived_out.is_symlink():
                raise ValueError("The derived output path already exists.")
            stage.rename(derived_out)
    return status


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--release-tree", required=True, type=Path)
    parser.add_argument("--index", required=True, type=Path)
    parser.add_argument("--profile", required=True, type=Path)
    parser.add_argument("--preview", action="store_true")
    parser.add_argument("--skolem-authority")
    parser.add_argument("--derived-out", type=Path)
    args = parser.parse_args()
    try:
        return check(args.release_tree.resolve(), args.index, args.profile, preview=args.preview,
                     authority=args.skolem_authority, derived_out=args.derived_out)
    except (OSError, ValueError) as error:
        parser.exit(2, f"{error}\n")


if __name__ == "__main__":
    sys.exit(main())
