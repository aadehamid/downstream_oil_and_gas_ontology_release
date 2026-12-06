"""Verify the release copies are bound to the selected offline run."""

from hashlib import sha256
import json

import pytest

import retain_projection_outputs as retention


def make_receipt(root):
    index = json.dumps({
        "preview": True, "commit": "a" * 40, "inputs": [],
        "packageRecords": {"core": {"shapes": {"path": "releases/core/shapes.ttl", "sha256": "b" * 64}}},
    }).encode()
    skill = b"skill receipt"
    source = root / "migration"
    source.mkdir()
    (source / "skills-source.json").write_bytes(skill)
    path = root / retention.DESTINATION
    path.mkdir(parents=True)
    inferred = b"<urn:s> <urn:p> <urn:o> .\n"
    (path / retention.INFERRED).write_bytes(inferred)
    receipt = {
        "phase": "preview", "sourceCommit": "a" * 40,
        "sourceIndexSha256": sha256(index).hexdigest(),
        "skillReceiptSha256": sha256(skill).hexdigest(),
        "packageRecords": {"source-records/releases/core/shapes.ttl": "b" * 64},
        "steps": list(retention.STEPS),
        "outputs": {f"projection/{name}": sha256(inferred).hexdigest() for name in retention.OUTPUTS},
    }
    return index, path, receipt


def test_retained_files_are_checked_and_a_missing_folder_is_unresolved(tmp_path):
    assert retention.verified_retained(tmp_path, b"") == {}
    index, path, receipt = make_receipt(tmp_path)
    (path / retention.RECEIPT).write_text(json.dumps(receipt))
    assert set(retention.verified_retained(tmp_path, index)) == {
        f"{retention.DESTINATION}/{name}" for name in (retention.RECEIPT, retention.INFERRED)
    }
    (path / retention.INFERRED).write_bytes(b"changed")
    with pytest.raises(ValueError, match="inferred RDF differs"):
        retention.verified_retained(tmp_path, index)


@pytest.mark.parametrize("key,value,message", [
    ("sourceCommit", "c" * 40, "does not match"),
    ("sourceIndexSha256", "c" * 64, "does not match"),
    ("phase", "issued", "does not match"),
    ("skillReceiptSha256", "c" * 64, "does not match"),
    ("steps", ["project"], "does not match"),
    ("packageRecords", {}, "does not match"),
    ("outputs", {"../unexpected": "b" * 64}, "complete offline output set"),
])
def test_retained_projection_rejects_changed_proof(tmp_path, key, value, message):
    index, path, receipt = make_receipt(tmp_path)
    receipt[key] = value
    (path / retention.RECEIPT).write_text(json.dumps(receipt))
    with pytest.raises(ValueError, match=message):
        retention.verified_retained(tmp_path, index)
