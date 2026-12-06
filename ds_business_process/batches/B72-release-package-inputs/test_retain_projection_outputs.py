"""Verify the release copies are bound to the selected offline run."""

from hashlib import sha256
import json

import pytest

import retain_projection_outputs as retention


@pytest.fixture
def receipt_only(monkeypatch):
    monkeypatch.setattr(retention, "verify_selection", lambda *args, **kwargs: b"skill receipt")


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


def test_retained_files_are_checked_and_a_missing_folder_is_unresolved(tmp_path, receipt_only):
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
def test_retained_projection_rejects_changed_proof(tmp_path, receipt_only, key, value, message):
    index, path, receipt = make_receipt(tmp_path)
    receipt[key] = value
    (path / retention.RECEIPT).write_text(json.dumps(receipt))
    with pytest.raises(ValueError, match=message):
        retention.verified_retained(tmp_path, index)


@pytest.mark.parametrize("modules, selected_preview, preview, problem", [
    ({"core"}, True, True, "complete reference package selection"),
    (retention.build_index.MODULES, False, True, "marked preview index"),
    (retention.build_index.MODULES, True, True, None),
])
def test_selection_checks_phase_and_complete_modules(tmp_path, monkeypatch, modules, selected_preview, preview, problem):
    monkeypatch.setattr(retention.preflight, "PROJECT", tmp_path)
    path = tmp_path / "migration/skills-source.json"
    path.parent.mkdir()
    path.write_bytes(b"receipt")
    index = {"modules": list(modules), "preview": selected_preview}
    monkeypatch.setattr(retention.build_index, "verify_index_bytes", lambda *args, **kwargs: index)
    calls = []
    monkeypatch.setattr(retention.preflight.skills, "verify",
                        lambda release, receipt, **opts: calls.append((release, receipt, opts)))
    if problem:
        with pytest.raises(ValueError, match=problem):
            retention.verify_selection(tmp_path, b"index", preview=preview)
        assert calls == []
    else:
        assert retention.verify_selection(tmp_path, b"index", preview=preview) == b"receipt"
        assert calls == [(tmp_path, path, {"allow_preview": preview})]


def test_retained_projection_directory_rejects_a_store_report(tmp_path, receipt_only):
    index, path, receipt = make_receipt(tmp_path)
    (path / retention.RECEIPT).write_text(json.dumps(receipt))
    (path / "projection-report.json").write_text("{}")
    with pytest.raises(ValueError, match="Unexpected files"):
        retention.verified_retained(tmp_path, index)
