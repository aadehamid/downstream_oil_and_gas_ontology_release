"""Check the archived package record and its migration entries."""

import ast
import csv
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
import re

import migration_map  # validation/migration_map.py, which ds_business_process/conftest.py loads
import pytest
from rdflib import Graph, Literal, Namespace, URIRef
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
    proposal_ledger = PROJECT / "migration/process-proposal-files.csv"
    with proposal_ledger.open(newline="", encoding="utf-8") as stream:
        proposals = {row["path"] for row in csv.DictReader(stream)}
    history_paths = {row["path"] for row in ledger}
    assert not history_paths & proposals
    assert len(inventory) == len(paths) == len(ledger) + len(proposals)
    assert paths == history_paths | proposals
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
    # Git ignores the migration map, so its files count where this copy has them (validation/migration_map.py).
    tracked = set(baseline_git(REPO, "ls-files", "-z").decode("utf-8").split("\0")) | migration_map.files()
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
    directory = history.PROPOSALS
    with (PROJECT / "migration/process-proposal-files.csv").open(newline="", encoding="utf-8") as stream:
        ledger = list(csv.DictReader(stream))
    assert len(ledger) == 12
    assert {row["path"] for row in ledger} == {path for path in paths if path.startswith(directory)}
    # Git ignores the migration map, so its files count where this copy has them (validation/migration_map.py).
    tracked = set(baseline_git(REPO, "ls-files", "-z").decode("utf-8").split("\0")) | migration_map.files()
    trace_path = "ds_business_process/migration/process-proposal-trace.md"
    trace = (REPO / trace_path).read_text(encoding="utf-8")
    sections = {line.split()[1]: line for line in trace.splitlines() if re.match(r"^\| P[0-9]+ ", line)}
    assert set(sections) == {"P02", "P03", "P04", "P10", "P11", "P12"}
    for row in ledger:
        name = Path(row["path"]).name
        proposal = name.split("-")[1]
        decision = "DSBP-DEC-0204" if proposal in {"P10", "P11"} else "DSBP-DEC-0201"
        assert (row["disposition"], row["kind"], row["basis"]) == (
            "superseded", "excluded", f"{decision} (file exclusion awaits owner approval)")
        assert row["reason"].strip()
        assert row["target_path"] == trace_path and trace_path in tracked
        assert regular_target(REPO, trace_path)
        protected = baseline_git(REPO, "cat-file", "blob", f"{BASELINE}:{row['path']}").decode("utf-8")
        assert f"MPC-{proposal}" in protected
        if name.endswith(".html"):
            assert "</html>" in protected
        else:
            assert protected.startswith("# ")

    renames = baseline_git(REPO, "cat-file", "blob",
        f"{BASELINE}:{directory}MPC-P12-shared-process-names.md").decode("utf-8")
    rename_rows = re.findall(r"^\| (CM [0-9.]+) \| ([^|]+?) \| ([^|]+?) \|", renames, re.MULTILINE)
    assert len(rename_rows) == 25
    prefix = "https://w3id.org/mpc/ontology/process/"
    ds = Namespace("https://w3id.org/ds-bp/ontology/")
    with (PROJECT / "migration/core-process-map.csv").open(newline="", encoding="utf-8") as stream:
        mapped = {row["baseline_iri"].removeprefix(prefix): row for row in csv.DictReader(stream)}
    core = Graph().parse(PROJECT / "ontology/core/core.ttl")

    def concept(number):
        return ds[f"process/DSBP-P-{number:06}"]

    for notation, former, preferred in rename_rows:
        slug = notation.replace(" ", "-").replace(".", "-")
        row = mapped[slug]
        if slug in {"CM-1-1-2-6-1", "CM-1-1-2-7-1"}:
            assert row["status"] == "excluded" and not row["new_iri"]
        else:
            target = URIRef(row["new_iri"])
            assert row["status"] in {"retained", "modified", "relabeled"}
            assert (target, RDF.type, SKOS.Concept) in core
            assert (target, SKOS.prefLabel, Literal(preferred, lang="en")) in core
            assert (target, ds.priorPreferredLabel, Literal(former, lang="en")) in core
    assert core.value(concept(295), SKOS.prefLabel) == Literal("Record Actual Quantities on Trades", lang="en")

    for slug, expected in {
        "L1-refining": 684,
        "L2-refinery-asset-reliability-and-turnaround-coordination": 688,
        "CM-1-1-4": 128,
        "CM-1-1-7": 213,
        "CM-1-1-4-6-3": 146,
        "CM-1-1-3-7-13": 114,
        "CM-1-2-3": 295,
        "CM-1-2-5-1": 360,
        "CM-1-2-5-1-5": 365,
    }.items():
        assert mapped[slug]["new_iri"] == str(concept(expected))
        assert (concept(expected), RDF.type, SKOS.Concept) in core
    for slug, rationale in {
        "L2-refinery-performance-and-risk-coordination": "DSBP-P-000711",
        "CM-1-1-3-7-2": "DSBP-P-000110",
        "CM-1-1-5-1-2-5": "company-specific",
        "CM-1-2-4-1-18": "DSBP-P-000307",
    }.items():
        assert mapped[slug]["status"] == "excluded"
        assert not mapped[slug]["new_iri"]
        assert rationale in mapped[slug]["note"]
    for index, status in enumerate(("relabeled", "retained", "relabeled", "relabeled", "retained"), 1):
        row = mapped[f"RF-1-2-{index}"]
        assert row["status"] == status and row["new_iri"] == str(concept(702 + index))
        assert (concept(702 + index), SKOS.broader, concept(688)) in core
    for child, parent in {128: 2, 146: 711, 213: 684, 739: 688, 365: 864, 348: 347, 349: 347,
                          860: 676, 861: 860, 862: 860, 863: 860, 864: 860}.items():
        assert core.value(concept(child), SKOS.broader) == concept(parent)
    for proposal, required in {
        "P02": ("P02b", "DSBP-DEC-0022", "DSBP-DEC-0027", "DSBP-DEC-0081", "DSBP-DEC-0112"),
        "P03": ("DSBP-DEC-0069", "coverage gap", "DSBP-DEC-0114", "DSBP-DEC-0117"),
        "P04": ("DSBP-DEC-0129", "DSBP-P-000359", "DSBP-P-000365", "DSBP-P-000861",
                "DSBP-P-000862", "DSBP-P-000863", "DSBP-P-000864"),
        "P12": ("DSBP-DEC-0081", "DSBP-P-000295"),
    }.items():
        assert all(item in sections[proposal] for item in required), proposal


def test_customer_proposal_retains_the_exact_neutral_realizations():
    path = history.PROPOSALS + "MPC-P10-customer-lifecycle.md"
    proposal = baseline_git(REPO, "cat-file", "blob", f"{BASELINE}:{path}").decode()
    assert all(item in proposal for item in ("MPC-P10.1", "MPC-P10.2", "MPC-P10.3",
                                              "CM 1.3.7.1.7", "CM 1.3.7.4.2", "CM 1.3.7.1.1"))
    ds = "https://w3id.org/ds-bp/ontology/"
    party = Graph().parse(PROJECT / "ontology/party/party.ttl")
    stage = URIRef(ds + "lifecycle-stage/onboarding")
    assert {URIRef(ds + "process/DSBP-P-000597"), URIRef(ds + "process/DSBP-P-000603")} <= set(
        party.objects(stage, URIRef(ds + "stageProcess")))
    stream = Graph().parse(PROJECT / "ontology/value-stream/value-stream.ttl")
    credit = URIRef(ds + "value-stream-process/otc-review-credit-limit-risk-code")
    assert set(stream.objects(credit, URIRef(ds + "realizes"))) == {URIRef(ds + "process/DSBP-P-000620")}
    authority = json.loads((PROJECT / "process-authority/value_stream_order_to_cash.json").read_text())
    [review] = [process for stage in authority["stages"] for process in stage["processes"]
                if process["iri"] == str(credit)]
    assert review["linkedProcessIds"] == ["DSBP-P-000620"]
    product = "https://w3id.org/mpc/ontology/modules/data-product/product/customer-master"
    with (PROJECT / "migration/data-product-term-map.csv").open(newline="", encoding="utf-8") as stream:
        [row] = [row for row in csv.DictReader(stream) if row["baseline_iri"] == product]
    assert row["status"] == "excluded" and not row["new_iri"]
    with (PROJECT / "batches/B60-data-product/relationship-dispositions.csv").open(newline="", encoding="utf-8") as stream:
        [binding] = [row for row in csv.DictReader(stream)
                     if row["subject"] == product
                     and row["predicate"] == "https://w3id.org/mpc/ontology/modules/data-product/producedBy"
                     and row["object"] == "https://w3id.org/mpc/ontology/process/CM-1-3-7-1-1"]
    assert binding["disposition"] == "company layer"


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
    predecessor_party = Graph().parse(data=baseline_git(
        REPO, "cat-file", "blob", f"{BASELINE}:business_architecture/ontology/releases/party/2.1.0/party.ttl"),
        format="turtle")
    with (PROJECT / "migration/party-term-map.csv").open(newline="", encoding="utf-8") as stream:
        party_dispositions = {row["baseline_iri"]: row for row in csv.DictReader(stream)}
    with (PROJECT / "migration/core-process-map.csv").open(newline="", encoding="utf-8") as stream:
        process_dispositions = {row["baseline_iri"]: row for row in csv.DictReader(stream)}
    current = Graph().parse(PROJECT / "ontology/system/system.ttl")
    core = Graph().parse(PROJECT / "ontology/core/core.ttl")
    supports = URIRef(prefix + "supports")
    assert dispositions[str(supports)]["status"] == "excluded"
    current_nodes = set(current.all_nodes())
    assert supports not in current_nodes
    for system, process in links:
        system_id = URIRef(prefix + "system/" + system)
        process_id = URIRef("https://w3id.org/mpc/ontology/process/" + process)
        assert (system_id, supports, process_id) in predecessor
        assert dispositions[str(system_id)]["status"] == "excluded"
        assert not dispositions[str(system_id)]["new_iri"]
        assert system_id not in current_nodes
        slug = "sap-s4hana" if system == "sap" else system
        party_id = URIRef("https://w3id.org/mpc/ontology/modules/party/system/" + slug)
        assert set(predecessor_party.subjects(SKOS.exactMatch, system_id)) == {party_id}
        assert party_dispositions[str(party_id)]["status"] == "excluded"
        assert not party_dispositions[str(party_id)]["new_iri"]
        term = process_dispositions[str(process_id)]
        assert term["status"] == "retained"
        assert (URIRef(term["new_iri"]), RDF.type, SKOS.Concept) in core
    ds = Namespace("https://w3id.org/ds-bp/ontology/")
    cap = ds["system-capability/sanctions-screening"]
    assert (cap, ds.capabilityUsedIn, ds["process/DSBP-P-000624"]) in current
    # B269 (DSBP-DEC-0427) replaced the product page with an example of the work that names no product or vendor.
    vendor = URIRef("https://lexisnexisrisk.com/en-us/business-services/products/bridger-insight-xg")
    assert vendor not in current_nodes
    examples = list(current.objects(cap, SKOS.example))
    assert examples and all(isinstance(example, Literal) and example.language == "en" for example in examples)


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
