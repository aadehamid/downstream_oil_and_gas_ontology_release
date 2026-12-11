"""Check the reviewed base-oil batch against its committed output."""

from pathlib import Path
import subprocess

from ds_business_process.validation.replay_structural_annotations import predecessor_outputs, replay

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
REPOSITORY = PROJECT.parent
APPROVED_BATCH = "b3db9e25836c1bcba12d8a3876128a6350bbe9b1"


def test_reviewed_base_oil_batch_replays_to_its_approved_output():
    files = replay("kpi", *predecessor_outputs("kpi"), through=HERE.name)
    for path, content in files.items():
        expected = subprocess.check_output(
            ["git", "show", f"{APPROVED_BATCH}:ds_business_process/{path.as_posix()}"], cwd=REPOSITORY
        )
        assert content == expected, path
