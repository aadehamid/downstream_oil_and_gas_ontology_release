"""Check the archived package record and its migration entries."""

import ast
import csv
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
import re

import pytest
from rdflib import Graph, URIRef
from rdflib.namespace import RDF, SKOS

import verify_release_history as history
from build_files_map import BASELINE, PROJECT, REPO, baseline_git, regular_target


def test_archive_inventory_matches_the_protected_tree_and_the_migration_ledger():
    generated = history.history_csv(history.REPO)
    assert history.INVENTORY.read_bytes() == generated.encode("utf-8")
    inventory = list(csv.DictReader(StringIO(generated)))
    with (PROJECT / "migration/release-history-files.csv").open(newline="", encoding="utf-8") as stream:
        ledger = list(csv.DictReader(stream))
    paths = {row["predecessor_path"] for row in inventory}
    assert len(inventory) == len(ledger) == len(paths)
    assert paths == {row["path"] for row in ledger}
    core_build = {
        **dict.fromkeys(history.CORE_BUILDERS, "ds_business_process/batches/B72-release-package-inputs/assemble_preview.py"),
        **dict.fromkeys(history.CORE_BUILD_TESTS, "ds_business_process/batches/B66-release-file-map/verify_release_history.py"),
        **dict.fromkeys((*history.CORE_BUILD_SUPPORT, *history.CORE_BUILD_INPUTS), ""),
    }
    assert len(core_build) == 14
    assert {row["path"] for row in ledger if row["basis"].startswith("DSBP-DEC-0194")} == {
        f"{history.ORIGINAL_RELEASE}/{name}" for name in core_build
    }
    editorial = {f"{history.EDITORIAL_BUILD}/{name}" for name in history.EDITORIAL_SCRIPTS}
    assert len(editorial) == 10
    assert {row["path"] for row in ledger if row["basis"] == "DSBP-DEC-0195 (file exclusion awaits owner approval)"} == editorial
    tracked = set(baseline_git(REPO, "ls-files", "-z").decode("utf-8").split("\0"))
    for row in ledger:
        assert row["disposition"] == "superseded"
        assert row["kind"] == "excluded"
        assert row["reason"]
        if row["target_path"]:
            assert row["target_path"] in tracked and regular_target(REPO, row["target_path"]), row["target_path"]
        if row["basis"].startswith("DSBP-DEC-0194"):
            name = row["path"].removeprefix(history.ORIGINAL_RELEASE + "/")
            assert row["target_path"] == core_build[name]
        elif row["basis"] == "DSBP-DEC-0195 (file exclusion awaits owner approval)":
            assert row["target_path"] == "ds_business_process/migration/core-process-map.csv"
        else:
            assert row["basis"] == "Owner release-history card HC-3"
            assert not row["target_path"]
    for row in inventory:
        manifest = row["verified_by_manifest"]
        if manifest:
            assert manifest in paths and manifest.rpartition("/")[0] == row["predecessor_path"].rpartition("/")[0]


def test_history_rejects_unaccounted_build_scripts(monkeypatch):
    paths = history.tree_paths(REPO, BASELINE)
    monkeypatch.setattr(history, "tree_paths", lambda *_: paths | {f"{history.EDITORIAL_BUILD}/extra.sh"})
    with pytest.raises(ValueError, match="build script inventory differs"):
        history.history_csv(REPO)


def test_core_map_accounts_for_process_ids_in_each_protected_editorial_script():
    with (PROJECT / "migration/core-process-map.csv").open(newline="", encoding="utf-8") as stream:
        prefix = "https://w3id.org/mpc/ontology/process/"
        mapped = {row["baseline_iri"].removeprefix(prefix) for row in csv.DictReader(stream)
                  if row["baseline_iri"].startswith(prefix)
                  and ((row["status"] == "excluded" and not row["new_iri"])
                       or (row["status"] in {"retained", "relabeled", "modified", "deprecated"}
                           and row["new_iri"].startswith("https://w3id.org/ds-bp/ontology/process/")))}

    for name in history.EDITORIAL_SCRIPTS:
        path = f"{history.EDITORIAL_BUILD}/{name}"
        script = ast.parse(baseline_git(REPO, "cat-file", "blob", f"{BASELINE}:{path}"))
        mentioned = {
            node.value.replace(" ", "-").replace(".", "-")
            for node in ast.walk(script)
            if isinstance(node, ast.Constant) and isinstance(node.value, str)
            and re.fullmatch(r"(?:CM(?:-\d+){3,}|CM \d+(?:[.]\d+){2,}|L2-[a-z-]+)", node.value)
        }
        if name == "step3d-ptc001-tree-pass.py":
            mentioned |= {"L1-finance", "L1-refining", "L2-financial-planning-and-performance-management",
                          "L2-refinery-performance-and-risk-coordination"}
        assert mentioned, path
        assert mentioned <= mapped, (path, sorted(mentioned - mapped))


def test_proposal_packets_trace_to_current_core_dispositions():
    paths = history.tree_paths(REPO, BASELINE)
    directory = "business_architecture/business_process/proposals/"
    with (PROJECT / "migration/process-proposal-files.csv").open(newline="", encoding="utf-8") as stream:
        ledger = list(csv.DictReader(stream))
    assert len(ledger) == 12
    assert {row["path"] for row in ledger} == {path for path in paths if path.startswith(directory)}
    for row in ledger:
        decision = "DSBP-DEC-0204" if Path(row["path"]).name.startswith(("MPC-P10", "MPC-P11")) else "DSBP-DEC-0201"
        assert (row["disposition"], row["kind"], row["basis"]) == (
            "superseded", "excluded", f"{decision} (file exclusion awaits owner approval)")
        assert row["target_path"] == "ds_business_process/migration/process-proposal-trace.md"
        assert regular_target(REPO, row["target_path"])

    renames = baseline_git(REPO, "cat-file", "blob",
        f"{BASELINE}:{directory}MPC-P12-shared-process-names.md").decode("utf-8")
    renamed_ids = {item.replace(" ", "-").replace(".", "-")
                   for item in re.findall(r"^\| (CM \d+(?:[.]\d+)+) \|", renames, re.MULTILINE)}
    assert len(renamed_ids) == 25
    prefix = "https://w3id.org/mpc/ontology/process/"
    with (PROJECT / "migration/core-process-map.csv").open(newline="", encoding="utf-8") as stream:
        mapped = {row["baseline_iri"]: row for row in csv.DictReader(stream)}
    core = Graph().parse(PROJECT / "ontology/core/core.ttl")
    for slug in renamed_ids:
        row = mapped[prefix + slug]
        if slug in {"CM-1-1-2-6-1", "CM-1-1-2-7-1"}:
            assert row["status"] == "excluded" and not row["new_iri"]
        else:
            assert (URIRef(row["new_iri"]), RDF.type, SKOS.Concept) in core
    for slug, expected in {
        "L1-refining": "DSBP-P-000684",
        "L2-refinery-asset-reliability-and-turnaround-coordination": "DSBP-P-000688",
        "CM-1-1-3-7-13": "DSBP-P-000114",
        "CM-1-2-5-1": "DSBP-P-000360",
        "CM-1-2-5-1-5": "DSBP-P-000365",
    }.items():
        target = URIRef("https://w3id.org/ds-bp/ontology/process/" + expected)
        assert mapped[prefix + slug]["new_iri"] == str(target)
        assert (target, RDF.type, SKOS.Concept) in core


def test_customer_proposal_retains_the_exact_neutral_realizations():
    ds = "https://w3id.org/ds-bp/ontology/"
    party = Graph().parse(PROJECT / "ontology/party/party.ttl")
    stage = URIRef(ds + "lifecycle-stage/onboarding")
    assert {URIRef(ds + "process/DSBP-P-000597"), URIRef(ds + "process/DSBP-P-000603")} <= set(
        party.objects(stage, URIRef(ds + "stageProcess")))
    stream = Graph().parse(PROJECT / "ontology/value-stream/value-stream.ttl")
    credit = URIRef(ds + "value-stream-process/otc-review-credit-limit-risk-code")
    assert set(stream.objects(credit, URIRef(ds + "realizes"))) == {URIRef(ds + "process/DSBP-P-000620")}
    product = "https://w3id.org/mpc/ontology/modules/data-product/product/customer-master"
    with (PROJECT / "migration/data-product-term-map.csv").open(newline="", encoding="utf-8") as stream:
        [row] = [row for row in csv.DictReader(stream) if row["baseline_iri"] == product]
    assert row["status"] == "excluded" and not row["new_iri"]
    with (PROJECT / "batches/B60-data-product/relationship-dispositions.csv").open(newline="", encoding="utf-8") as stream:
        assert any(product in row.values()
                   and "https://w3id.org/mpc/ontology/process/CM-1-3-7-1-1" in row.values()
                   and "company layer" in row.values() for row in csv.DictReader(stream))


def test_customer_system_proposal_accounts_for_accepted_installation_links():
    proposal = "business_architecture/business_process/proposals/MPC-P11-customer-process-systems.md"
    source = baseline_git(REPO, "cat-file", "blob", f"{BASELINE}:{proposal}").decode("utf-8")
    accepted = source.split("### Proposed (strong and medium evidence)", 1)[1].split("### Not proposed", 1)[0]
    terms = {
        "Salesforce": "salesforce", "Bridger Insight": "bridger-insight", "SAP MDG": "sap-mdg",
        "MAGIC": "magic", "Information Steward": "information-steward", "Profisee": "profisee",
        "SAP S/4HANA": "sap", "RightAngle": "rightangle", "Sirion": "sirion",
        "Customer Portal (MyMPC)": "customer-portal",
    }
    links = {
        (terms[system.strip()], process.replace(" ", "-").replace(".", "-"))
        for process, names in re.findall(r"^\| (CM \d+(?:[.]\d+)+)[^|]*\| ([^|]+) \|", accepted, re.MULTILINE)
        for system in names.split(",")
    }
    assert len(links) == 21 and len({process for _, process in links}) == 12
    old_path = "business_architecture/ontology/releases/system/1.5.0/system.ttl"
    predecessor = Graph().parse(data=baseline_git(REPO, "cat-file", "blob", f"{BASELINE}:{old_path}"), format="turtle")
    prefix = "https://w3id.org/mpc/ontology/modules/system/"
    with (PROJECT / "migration/system-term-map.csv").open(newline="", encoding="utf-8") as stream:
        dispositions = {row["baseline_iri"]: row for row in csv.DictReader(stream)}
    for system, process in links:
        system_id = URIRef(prefix + "system/" + system)
        process_id = URIRef("https://w3id.org/mpc/ontology/process/" + process)
        assert (system_id, URIRef(prefix + "supports"), process_id) in predecessor
        assert dispositions[str(system_id)]["status"] == "excluded"
        assert not dispositions[str(system_id)]["new_iri"]


@pytest.mark.parametrize("change, message", [
    ("wrong-version", "wrong identity"),
    ("nonlocal-file", "invalid local file"),
    ("self-manifest", "invalid local file"),
    ("malformed-hash", "invalid digest"),
    ("additional-file", "inventory differs"),
    ("changed-bytes", "differs from its manifest"),
])
def test_archive_manifest_rejects_bad_identity_shape_and_bytes(change, message):
    prefix = f"{history.ARCHIVE}/core/2.3.0/"
    files = {prefix + "core.ttl": b"verified"}
    manifest = {
        "module": "core", "version": "2.3.0",
        "files": {"core.ttl": sha256(files[prefix + "core.ttl"]).hexdigest()},
    }
    if change == "wrong-version":
        manifest["version"] = "2.4.0"
    elif change in ("nonlocal-file", "self-manifest"):
        name = ".." if change == "nonlocal-file" else "manifest.json"
        manifest["files"][name] = "a" * 64
    elif change == "malformed-hash":
        manifest["files"]["core.ttl"] = "no digest"
    elif change == "additional-file":
        files[prefix + "other.ttl"] = b"other"
    else:
        files[prefix + "core.ttl"] = b"changed"
    files[prefix + "manifest.json"] = json.dumps(manifest).encode()

    with pytest.raises(ValueError, match=message):
        history.archive_rows("core/2.3.0", set(files), files.__getitem__)
