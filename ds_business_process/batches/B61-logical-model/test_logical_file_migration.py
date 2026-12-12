"""Check the Logical Model deployment exclusions against the frozen release."""

import csv
from hashlib import sha256
import json
from pathlib import Path
import subprocess

import pytest

PROJECT = Path(__file__).resolve().parents[2]
BASELINE = "ddf6b68b614c8ae5cdaeb935fe435562bf2678d0"
WORKING = "business_architecture/ontology/logical-model/models"
PUBLISHED = "business_architecture/ontology/releases/logical-model/1.0.0"
EXPORT = "customer-logical-model.erstudio.ttl"
ANNOTATIONS = "customer-logical-model.layer.ttl"
BINDINGS = "customer-logical-model.links.csv"


def predecessor_git(*args):
    return subprocess.check_output(
        ["git", "--no-replace-objects", *args], cwd=PROJECT.parent,
    )


@pytest.fixture
def predecessor_available():
    result = subprocess.run(
        ["git", "--no-replace-objects", "cat-file", "-e", f"{BASELINE}^{{tree}}"],
        cwd=PROJECT.parent, capture_output=True, check=False,
    )
    if result.returncode:
        pytest.skip("The frozen predecessor tree is unavailable in this checkout.")


def predecessor_bytes(path):
    return predecessor_git("show", f"{BASELINE}:{path}")


def test_company_deployment_disposition_covers_only_the_five_reviewed_files():
    relevant = []
    logical_prefixes = (
        "business_architecture/ontology/logical-model/",
        f"{PUBLISHED}/",
    )
    for path in (PROJECT / "migration").glob("*-files.csv"):
        with path.open(newline="", encoding="utf-8") as ledger:
            for row in csv.DictReader(ledger):
                excluded = row["kind"] == "excluded" or row["disposition"] == "exclude"
                if row["basis"] == "DSBP-DEC-0192" or (excluded and row["path"].startswith(logical_prefixes)):
                    relevant.append(row)
    assert sorted(row["path"] for row in relevant) == sorted([
        f"{WORKING}/{EXPORT}", f"{PUBLISHED}/{EXPORT}",
        f"{WORKING}/{ANNOTATIONS}", f"{PUBLISHED}/{ANNOTATIONS}",
        f"{WORKING}/{BINDINGS}",
    ])
    for row in relevant:
        assert row["basis"] == "DSBP-DEC-0192"
        assert row["disposition"] == "exclude" and row["kind"] == "excluded"
        assert not row["target_path"] and row["reason"].strip()


def test_published_export_and_annotations_match_their_working_copies_and_manifest(predecessor_available):
    manifest = json.loads(predecessor_bytes(f"{PUBLISHED}/manifest.json"))
    for name in (EXPORT, ANNOTATIONS):
        working = predecessor_bytes(f"{WORKING}/{name}")
        published = predecessor_bytes(f"{PUBLISHED}/{name}")
        assert working == published
        assert sha256(published).hexdigest() == manifest["files"][name]
    declared_export_digest, = [row["sha256"] for row in manifest["augment"]
                              if row["path"] == "customer-logical-model.ttl"]
    assert declared_export_digest == manifest["files"][EXPORT]


def test_working_bindings_have_the_documented_predecessor_digest_difference(predecessor_available):
    manifest = json.loads(predecessor_bytes(f"{PUBLISHED}/manifest.json"))
    stored_binding_digest, = [row["sha256"] for row in manifest["augment"] if row["path"] == BINDINGS]
    paths = predecessor_git("ls-tree", "-r", "-z", "--name-only", BASELINE).decode().split("\0")
    binding_path, = [path for path in paths if path.rsplit("/", 1)[-1] == BINDINGS]
    assert binding_path == f"{WORKING}/{BINDINGS}"
    working_binding_digest = sha256(predecessor_bytes(binding_path)).hexdigest()
    assert working_binding_digest != stored_binding_digest
    guide = Path(__file__).with_name("README.md").read_text(encoding="utf-8")
    assert f"`{working_binding_digest}`" in guide and f"`{stored_binding_digest}`" in guide
