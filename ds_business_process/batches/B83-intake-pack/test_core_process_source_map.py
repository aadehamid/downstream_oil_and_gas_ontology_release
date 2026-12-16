"""Check where a Core source patch takes the migration map from: the selected commit, the local copy when only it has
the map (the patch says so), or neither (the step stops with the reason). The package tools and the rebuild are
stubbed; the map overlay, the roster it supplies and the patch preamble are real."""
from functools import partial
from hashlib import sha256
import json

import pytest
from rdflib import Graph

from ds_business_process.intake import core_process_source as core
from ds_business_process.intake import source_patch
from ds_business_process.validation import migration_map

COMMIT = "a" * 40
ROSTER = b"DSBP-P-000230\n"
IDENTITY = b"new_iri\n"
REQUIRE = source_patch.require_migration_map


def map_folder(root, files):
    folder = root / source_patch.PROJECT / "migration"
    folder.mkdir(parents=True, exist_ok=True)
    for name, data in files.items():
        (folder / name).write_bytes(data)
    return folder


def checkout_with(root, *, has_map):
    files = {migration_map.RECEIPT: b"{}\n"}
    if has_map:
        files.update({core.APPROVED.name: ROSTER, core.IDENTITY_MAP.name: IDENTITY})
    map_folder(root, files)
    for path, data in ((core.CORE, b""), (source_patch.PROJECT / "intake/core_process_source.py", b"")):
        (root / path).parent.mkdir(parents=True, exist_ok=True)
        (root / path).write_bytes(data)
    return root


@pytest.fixture
def local(tmp_path, monkeypatch):
    """A local map folder outside the repository, which require_migration_map reads in place of this checkout's."""
    def use(has_map):
        files = {migration_map.RECEIPT: b"{}\n"}
        if has_map:
            files.update({core.APPROVED.name: ROSTER, core.IDENTITY_MAP.name: IDENTITY})
        folder = map_folder(tmp_path / "local", files)
        monkeypatch.setattr(source_patch, "require_migration_map", partial(REQUIRE, local=folder))
        return folder
    return use


@pytest.mark.parametrize("commit_has_map, local_has_map", [(True, False), (False, True)])
def test_source_additions_read_the_roster_from_whichever_holds_the_map(
        tmp_path, local, monkeypatch, commit_has_map, local_has_map):
    local(local_has_map)
    checkout = checkout_with(tmp_path / "source", has_map=commit_has_map)
    monkeypatch.setattr(core, "addition", lambda graph, proposal, identifiers, decision: Graph())
    proposal = {"processes": [{}], "businessArea": None}
    _, before, after, identifiers = core.source_additions(checkout, proposal, Graph(), decision="TRAINING-7")
    assert (before, identifiers) == (ROSTER, ["DSBP-P-000231"])
    assert after == b"DSBP-P-000230\nDSBP-P-000231\n"


def test_source_additions_stop_with_the_reason_when_neither_holds_the_map(tmp_path, local):
    local(False)
    checkout = checkout_with(tmp_path / "source", has_map=False)
    with pytest.raises(ValueError, match="neither the selected commit nor this checkout holds it") as stopped:
        core.source_additions(checkout, {"processes": [{}], "businessArea": None}, Graph(), decision="TRAINING-7")
    assert migration_map.REASON in str(stopped.value)


@pytest.fixture
def staged(tmp_path, monkeypatch):
    """build_patch with the package tools and the rebuild stubbed; returns a function that builds the patch."""
    index_bytes = b"{}\n"
    manifest = json.dumps({"ontology_iri": "https://example.org/core", "version": "1", "issued": "",
                           "depends_on": []}).encode()

    class Verifier:
        def read_operator_file(self, path):
            return index_bytes

        def verify_index_bytes(self, root, data, allow_preview):
            return {"commit": COMMIT, "inputs": [{"module": "core", "sha256": "b" * 64}],
                    "packageRecords": {"core": {"manifest": {"path": "core/manifest.json",
                                                             "sha256": sha256(manifest).hexdigest()},
                                                "shapes": {"path": "core/shapes.ttl"}}}}

        def read_package_file(self, root, path):
            return manifest

    monkeypatch.setattr(core.build_picklists, "package_index", lambda: Verifier())
    monkeypatch.setattr(core.build_picklists, "read_graph", lambda root, entry: Graph())
    monkeypatch.setattr(core, "prepared", lambda *args, **kwargs: Graph())
    monkeypatch.setattr(core, "isomorphic", lambda a, b: True)
    monkeypatch.setattr(core, "addition", lambda graph, proposal, identifiers, decision: Graph())
    monkeypatch.setattr(core, "refresh_registers", lambda checkout: {})
    monkeypatch.setattr(core, "refresh_answers", lambda checkout, root, selected, rebuilt: {})

    def build(commit_has_map):
        monkeypatch.setattr(source_patch, "restore_commit",
                            lambda commit, workspace: checkout_with(workspace / "source", has_map=commit_has_map))
        document = {"selection": {"commit": COMMIT, "preview": True,
                                  "packageIndexSha256": sha256(index_bytes).hexdigest()},
                    "proposal": {"moduleGraphSha256": "b" * 64, "processes": [{}], "businessArea": None}}
        return core.build_patch(tmp_path, tmp_path / "index.json", document, proposal_digest="c" * 64,
                                approval_digest="d" * 64, decision="TRAINING-7")
    return build


def test_a_patch_from_a_commit_with_the_map_does_not_name_the_local_copy(staged, local):
    local(True)
    patch = staged(commit_has_map=True).decode()
    assert patch.startswith(f"Core process-map addition (rehearsal)\nSource commit: {COMMIT}\nDecision: TRAINING-7\n")
    assert source_patch.LOCAL_MAP not in patch
    assert "+DSBP-P-000231" in patch


def test_a_patch_from_a_later_commit_says_the_map_is_the_local_copy(staged, local):
    local(True)
    patch = staged(commit_has_map=False).decode()
    assert patch.startswith(f"Core process-map addition (rehearsal)\nSource commit: {COMMIT}\n"
                            f"{source_patch.LOCAL_MAP}Decision: TRAINING-7\n")
    assert "+DSBP-P-000231" in patch
    assert core.IDENTITY_MAP.as_posix() not in patch  # the overlaid map is read, not patched


def test_a_patch_stops_with_the_reason_when_neither_holds_the_map(staged, local):
    local(False)
    with pytest.raises(ValueError, match="neither the selected commit nor this checkout holds it") as stopped:
        staged(commit_has_map=False)
    assert migration_map.REASON in str(stopped.value)
