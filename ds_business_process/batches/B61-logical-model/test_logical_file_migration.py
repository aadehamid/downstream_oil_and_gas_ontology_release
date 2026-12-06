"""Check the Logical Model deployment exclusions against the frozen release."""

import csv
from hashlib import sha256
import json
from pathlib import Path
import subprocess

PROJECT = Path(__file__).resolve().parents[2]
BASELINE = "ddf6b68b614c8ae5cdaeb935fe435562bf2678d0"
WORKING = "business_architecture/ontology/logical-model/models"
PUBLISHED = "business_architecture/ontology/releases/logical-model/1.0.0"
EXPORT = "customer-logical-model.erstudio.ttl"
ANNOTATIONS = "customer-logical-model.layer.ttl"
BINDINGS = "customer-logical-model.links.csv"


def predecessor_bytes(path):
    return subprocess.check_output(["git", "show", f"{BASELINE}:{path}"], cwd=PROJECT.parent)


def test_company_deployment_disposition_covers_only_the_five_reviewed_files():
    with (PROJECT / "migration/logical-model-files.csv").open(newline="", encoding="utf-8") as ledger:
        excluded = [row for row in csv.DictReader(ledger) if row["disposition"] == "exclude"]
    assert sorted(row["path"] for row in excluded if row["basis"] == "DSBP-DEC-0192") == sorted([
        f"{WORKING}/{EXPORT}", f"{PUBLISHED}/{EXPORT}",
        f"{WORKING}/{ANNOTATIONS}", f"{PUBLISHED}/{ANNOTATIONS}",
        f"{WORKING}/{BINDINGS}",
    ])
    assert all(row["kind"] == "excluded" and not row["target_path"] and row["reason"].strip()
               for row in excluded if row["basis"] == "DSBP-DEC-0192")
    assert all("/example/" not in row["path"] and not row["path"].endswith(".py") for row in excluded)


def test_published_export_and_annotations_match_their_working_copies_and_manifest():
    manifest = json.loads(predecessor_bytes(f"{PUBLISHED}/manifest.json"))
    for name in (EXPORT, ANNOTATIONS):
        working = predecessor_bytes(f"{WORKING}/{name}")
        published = predecessor_bytes(f"{PUBLISHED}/{name}")
        assert working == published
        assert sha256(published).hexdigest() == manifest["files"][name]



def test_working_bindings_have_the_documented_predecessor_digest_difference():
    manifest = json.loads(predecessor_bytes(f"{PUBLISHED}/manifest.json"))
    stored_binding_digest, = [row["sha256"] for row in manifest["augment"] if row["path"] == BINDINGS]
    assert stored_binding_digest == "65b811c9dd9f2ebee98037c89872688c613cc1c95517b00a29cb3256a1ee4cc7"
    working_binding_digest = sha256(predecessor_bytes(f"{WORKING}/{BINDINGS}")).hexdigest()
    assert working_binding_digest == "1ba6dd3a553ce1b392c10b25401db715e3c7b7ec5cf0433ab2072a2a01efa011"
    assert working_binding_digest != stored_binding_digest
