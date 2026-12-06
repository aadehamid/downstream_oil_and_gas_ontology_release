"""Run the shipped projection design checks on the verified reference selection."""

from argparse import ArgumentParser
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import build_index


HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
CHECKER = "skills/ontology-to-lpg/scripts/check_projection_rules.py"
SKILL_SPEC = importlib.util.spec_from_file_location(
    "projection_skill_receipt", HERE.parent / "B71-skill-bundle/stage_skills.py")
skills = importlib.util.module_from_spec(SKILL_SPEC)
SKILL_SPEC.loader.exec_module(skills)


def check(bundle, index_path, profile_path, *, preview=False):
    index = build_index.verify_reviewed_index(bundle, index_path, allow_preview=preview)
    if set(index["modules"]) != build_index.MODULES:
        raise ValueError("Projection preflight needs the complete reference package selection.")
    receipt = PROJECT / "migration/skills-source.json"
    if CHECKER not in skills.verify(bundle, receipt, allow_preview=index.get("preview", False)):
        raise ValueError("The verified skill receipt does not include the projection checker.")
    profile = json.loads(build_index.read_regular(profile_path))
    if not isinstance(profile, dict) or "packages" in profile:
        raise ValueError("Use a projection profile whose package pins come from the index.")
    profile["packages"] = {row["module"]: row["version"] for row in index["inputs"]}
    args = []
    for name in index["modules"]:
        args += ["--shapes", str(bundle / index["packageRecords"][name]["shapes"]["path"])]
    args += [str(bundle / row["path"]) for row in index["inputs"]]

    with TemporaryDirectory(prefix="projection-preflight-") as folder:
        config = Path(folder) / "projection-config.json"
        config.write_bytes(build_index.document_bytes(profile))
        phase = ["--candidate"] if build_index.candidate_phase(profile["packages"].values()) else []
        status = subprocess.run([sys.executable, "-B", str(bundle / CHECKER), "--config", str(config),
                                 "--releases", str(bundle / "releases"), *phase, *args]).returncode
    build_index.verify_index(bundle, index, allow_preview=preview)
    skills.verify(bundle, receipt, allow_preview=index.get("preview", False))
    return status


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--release-tree", required=True, type=Path)
    parser.add_argument("--index", required=True, type=Path)
    parser.add_argument("--profile", required=True, type=Path)
    parser.add_argument("--preview", action="store_true")
    args = parser.parse_args()
    try:
        return check(args.release_tree.resolve(), args.index, args.profile, preview=args.preview)
    except (OSError, ValueError) as error:
        parser.exit(2, f"{error}\n")


if __name__ == "__main__":
    sys.exit(main())
