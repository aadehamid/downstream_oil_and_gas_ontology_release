"""Read inputs from the Git tree that a historical batch reported on."""

import csv
from pathlib import Path
import os
import subprocess

REPO = Path(__file__).resolve().parents[2]
SOURCE_REGISTER = "ds_business_process/registers/sources.csv"
B22_COMMIT = "6c02e9bb5eea5f33a2ebd8188455446ec54fea9a"
B26_COMMIT = "cca49927aab17dc0518cb955abb2e579070a3383"
PRE_NOMINATION_CORE = "83e5d5043372c65511a12ca4ae1f0596608ab15c"
CORE = "ds_business_process/ontology/core/core.ttl"


def committed_file(commit, path):
    env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    return subprocess.check_output(
        ["git", "--no-replace-objects", "show", f"{commit}:{path}"], cwd=REPO, env=env,
    )


def source_rows(commit, later_batches=()):
    data = committed_file(commit, SOURCE_REGISTER).decode("utf-8")
    return [row for row in csv.DictReader(data.splitlines()) if row["listed_in"] not in later_batches]
