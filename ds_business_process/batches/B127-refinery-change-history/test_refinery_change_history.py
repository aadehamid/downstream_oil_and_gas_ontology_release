"""Verify the refinery change inventory against Git and the current Core map."""

from collections import Counter
import csv
from hashlib import sha256
from io import StringIO
from pathlib import Path
import runpy

from rdflib import Graph, URIRef
from rdflib.namespace import RDF, SKOS

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
BUILD = "business_architecture/ontology/build"
REGISTER = f"{BUILD}/r1/r1-path-compatibility-register.csv"
HELPER = runpy.run_path(str(HERE.parent / "B66-release-file-map/build_files_map.py"))
REPO = HELPER["REPO"]
BASELINE = HELPER["BASELINE"]


def csv_rows(path):
    with path.open(encoding="utf-8", newline="") as data:
        return list(csv.DictReader(data))


def test_inventory_retains_each_original_file_and_proposes_owner_review():
    entries = HELPER["tree_entries"](REPO, BASELINE)
    historical = {
        path for path in entries
        if path.startswith((f"{BUILD}/r1/", f"{BUILD}/scripts/r1-"))
    }
    receipts = csv_rows(HERE / "history.csv")
    ledger = csv_rows(PROJECT / "migration/refinery-change-history-files.csv")
    assert len(receipts) == len(ledger) == len(historical) == 9
    assert {row["predecessor_path"] for row in receipts} == historical
    assert {row["path"] for row in ledger} == historical
    for row in receipts:
        path = row["predecessor_path"]
        original = HELPER["committed_blob"](REPO, BASELINE, path)
        assert sha256(original).hexdigest() == row["sha256"], path
        assert entries[path][0].decode("ascii") == row["git_mode"], path
    successor = str((HERE / "README.md").relative_to(REPO))
    for row in ledger:
        assert (row["disposition"], row["kind"]) == ("superseded", "excluded")
        assert row["basis"] == "DSBP-DEC-0254 (file exclusion awaits owner approval)"
        assert row["reason"].strip()
        assert row["target_path"] == successor


def test_current_core_accounts_for_every_compatibility_register_identifier():
    original = HELPER["committed_blob"](REPO, BASELINE, REGISTER)
    rows = list(csv.DictReader(StringIO(original.decode("utf-8"))))
    assert len(rows) == len({row["slug"] for row in rows}) == 42
    prefix = "https://w3id.org/mpc/ontology/process/"
    mapped = {row["baseline_iri"]: row for row in csv_rows(PROJECT / "migration/core-process-map.csv")}
    core = Graph().parse(PROJECT / "ontology/core/core.ttl")
    dispositions = Counter()
    for row in rows:
        trace = mapped[prefix + row["slug"]]
        dispositions[trace["status"]] += 1
        if trace["status"] == "excluded":
            assert not trace["new_iri"] and trace["note"].strip()
        else:
            assert (URIRef(trace["new_iri"]), RDF.type, SKOS.Concept) in core
    assert dispositions == {"retained": 16, "modified": 11, "excluded": 15}
